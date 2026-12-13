#!/usr/bin/env python3
"""Build or update Plan Bee's SQLite FTS5 index (harness/index/library.sqlite)
and Markdown source transcriptions (library/sources/).

Indexes under <kit>/library/:
  - PDFs (including library/local/, library/household/, library/pdf/, library/nutrition/)
  - Markdown, HTML, and text files (such as library/household/Household-Inventory.md)
  - PDFs and HTML pages embedded inside ZIM files that lack a built-in full-text index
    (e.g. zimgit collections) — requires `python-libzim` if ZIMs are present

Requires: `pip install pymupdf` (and optionally `pip install libzim`).
"""

from __future__ import annotations

import argparse
import hashlib
import os
import re
import sqlite3
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "harness/library-mcp"))
from library_mcp import html_to_text  # noqa: E402

CHUNK = 3000

SCHEMA = """
CREATE TABLE IF NOT EXISTS docs(
  id INTEGER PRIMARY KEY, path TEXT UNIQUE, title TEXT, source TEXT, url TEXT,
  kind TEXT, size INTEGER, mtime REAL, pages INTEGER, empty_pages INTEGER, sha TEXT);
CREATE INDEX IF NOT EXISTS docs_sha ON docs(sha);
CREATE TABLE IF NOT EXISTS chunks(
  id INTEGER PRIMARY KEY, doc_id INTEGER, page INTEGER, seq INTEGER);
CREATE INDEX IF NOT EXISTS chunks_doc ON chunks(doc_id, seq);
CREATE VIRTUAL TABLE IF NOT EXISTS chunks_fts USING fts5(
  title, text, tokenize='porter unicode61 remove_diacritics 2');
"""


def split_text(text: str, size: int = CHUNK) -> list[str]:
    text = text.strip()
    if len(text) <= size * 1.3:
        return [text] if text else []
    out, cur = [], ""
    for para in re.split(r"\n\s*\n", text):
        if len(cur) + len(para) > size and cur:
            out.append(cur.strip())
            cur = ""
        while len(para) > size * 1.5:
            out.append(para[:size])
            para = para[size:]
        cur += para + "\n\n"
    if cur.strip():
        out.append(cur.strip())
    return out


def clean_pdf_text(t: str) -> str:
    t = t.replace("\u00ad", "")
    t = re.sub(r"-\n(?=[a-z])", "", t)
    t = re.sub(r"[ \t]+", " ", t)
    t = re.sub(r"\n{3,}", "\n\n", t)
    return t.strip()


def pretty_title(name: str) -> str:
    base = os.path.basename(name)
    if base.lower().endswith((".pdf", ".html", ".htm", ".txt", ".md")):
        base = os.path.splitext(base)[0]
    base = re.sub(r"[_]+", " ", base)
    if " " not in base:
        base = base.replace("-", " ")
    return base.strip()


def good_meta_title(t: str) -> bool:
    if not t or len(t) < 6:
        return False
    if re.search(
        r"(?i)^(untitled|microsoft|document|title|slide|https?:|www\.)|file:|[a-z]:\\|\.(html?|docx?|pdf|indd|qxd|p65|tmp)$",
        t,
    ):
        return False
    return True


class Indexer:
    def __init__(self, kit_root: Path, rebuild: bool):
        self.kit = kit_root
        self.library = kit_root / "library"
        self.index = kit_root / "harness/index/library.sqlite"
        self.index.parent.mkdir(parents=True, exist_ok=True)
        if rebuild and self.index.exists():
            self.index.unlink()
        self.con = sqlite3.connect(self.index)
        self.con.executescript(SCHEMA)
        self.stats = {"added": 0, "skipped": 0, "chunks": 0, "empty_pdfs": []}
        self.progress_file = Path(str(self.index) + ".inprogress")
        self.bad_file = self.index.parent / "skip-files.txt"
        self.bad = (
            {line.strip() for line in self.bad_file.read_text(encoding="utf-8").splitlines() if line.strip()}
            if self.bad_file.exists()
            else set()
        )
        if self.progress_file.exists():
            crashed = self.progress_file.read_text(encoding="utf-8").strip()
            if crashed:
                print(f"  previous run crashed on {crashed}; skipping it")
                self.bad.add(crashed)
                with self.bad_file.open("a", encoding="utf-8") as fh:
                    fh.write(crashed + "\n")

    def mark_progress(self, key: str) -> None:
        self.progress_file.write_text(key, encoding="utf-8")

    def unchanged(self, key: str, size: int, mtime: float) -> bool:
        r = self.con.execute("SELECT size, mtime FROM docs WHERE path=?", (key,)).fetchone()
        return bool(r and r[0] == size and abs(r[1] - mtime) < 1)

    def remove(self, key: str) -> None:
        r = self.con.execute("SELECT id FROM docs WHERE path=?", (key,)).fetchone()
        if not r:
            return
        ids = [x[0] for x in self.con.execute("SELECT id FROM chunks WHERE doc_id=?", (r[0],))]
        self.con.executemany("DELETE FROM chunks_fts WHERE rowid=?", [(i,) for i in ids])
        self.con.execute("DELETE FROM chunks WHERE doc_id=?", (r[0],))
        self.con.execute("DELETE FROM docs WHERE id=?", (r[0],))

    def add_doc(self, key, title, source, url, kind, size, mtime, pages):
        self.remove(key)
        empty = sum(1 for _, t in pages if len(t.strip()) < 20)
        cur = self.con.execute(
            "INSERT INTO docs(path,title,source,url,kind,size,mtime,pages,empty_pages) VALUES(?,?,?,?,?,?,?,?,?)",
            (key, title, source, url, kind, size, mtime, len(pages), empty),
        )
        doc_id = cur.lastrowid
        seq = 0
        for pno, text in pages:
            for part in split_text(text):
                c = self.con.execute(
                    "INSERT INTO chunks(doc_id,page,seq) VALUES(?,?,?)", (doc_id, pno, seq)
                )
                self.con.execute(
                    "INSERT INTO chunks_fts(rowid,title,text) VALUES(?,?,?)", (c.lastrowid, title, part)
                )
                seq += 1
        self.stats["added"] += 1
        self.stats["chunks"] += seq
        if kind == "pdf" and pages and empty > 0.8 * len(pages):
            self.stats["empty_pdfs"].append(key)
        return seq

    def pdf_pages(self, data_or_path) -> tuple[str, list[tuple[int, str]]]:
        import pymupdf

        if isinstance(data_or_path, (bytes, bytearray)):
            doc = pymupdf.open(stream=data_or_path, filetype="pdf")
        else:
            doc = pymupdf.open(str(data_or_path))
        title = (doc.metadata or {}).get("title") or ""
        pages = []
        for i, page in enumerate(doc, 1):
            try:
                pages.append((i, clean_pdf_text(page.get_text("text", sort=True))))
            except Exception:
                pages.append((i, ""))
        doc.close()
        return title.strip(), pages

    def index_file(self, path: Path) -> None:
        rel = path.relative_to(self.library).as_posix()
        st = path.stat()
        key = "file:" + rel
        if self.unchanged(key, st.st_size, st.st_mtime):
            self.stats["skipped"] += 1
            return
        if key in self.bad:
            return
        self.mark_progress(key)
        source = os.path.dirname(rel) or "library"
        url = "/files/" + rel
        ext = path.suffix.lower()
        try:
            if ext == ".pdf":
                meta_title, pages = self.pdf_pages(path)
                title = meta_title if good_meta_title(meta_title) else pretty_title(path.name)
                n = self.add_doc(key, title, source, url, "pdf", st.st_size, st.st_mtime, pages)
            elif ext in (".html", ".htm"):
                raw = path.read_bytes().decode("utf-8", "replace")
                t, text = html_to_text(raw)
                n = self.add_doc(key, t or pretty_title(path.name), source, url, "html", st.st_size, st.st_mtime, [(1, text)])
            else:
                text = path.read_bytes().decode("utf-8", "replace")
                m = re.search(r"^#\s+(.+)$", text, re.M) if ext == ".md" else None
                title = m.group(1).strip() if m else pretty_title(path.name)
                n = self.add_doc(key, title, source, url, "text", st.st_size, st.st_mtime, [(1, text)])
            print(f"  indexed {rel} ({n} chunks)", flush=True)
        except Exception as e:
            print(f"  FAILED {rel}: {e}", flush=True)

    def index_zim(self, path: Path) -> None:
        try:
            from libzim.reader import Archive
        except ImportError:
            return
        st = path.stat()
        rel = path.relative_to(self.library).as_posix()
        book = path.stem
        marker = "zim:" + rel
        if self.unchanged(marker, st.st_size, st.st_mtime):
            self.stats["skipped"] += 1
            return
        try:
            arc = Archive(str(path))
        except Exception as e:
            print(f"  FAILED to open {rel}: {e}")
            return
        has_ft = arc.has_fulltext_index
        if has_ft and arc.all_entry_count > 200_000:
            self.remove(marker)
            self.con.execute(
                "INSERT INTO docs(path,title,source,url,kind,size,mtime,pages,empty_pages) VALUES(?,?,?,?,?,?,?,?,?)",
                (marker, book, "zim (kiwix full-text)", "", "zim-marker", st.st_size, st.st_mtime, 0, 0),
            )
            return
        try:
            zim_title = arc.get_metadata("Title").decode("utf-8", "replace")
        except Exception:
            zim_title = book
        done = {k for (k,) in self.con.execute("SELECT path FROM docs WHERE path LIKE ?", (f"zimdoc:{rel}:%",))}
        seen_keys = set()
        count = 0
        entries = arc.iter_efficient() if hasattr(arc, "iter_efficient") else (arc.get_entry_by_id(i) for i in range(arc.all_entry_count))
        for entry in entries:
            try:
                if entry.is_redirect:
                    continue
                item = entry.get_item()
                mt = item.mimetype
            except Exception:
                continue
            url = f"/content/{book}/{entry.path}"
            key = f"zimdoc:{rel}:{entry.path}"
            if mt != "application/pdf" and not (mt.startswith("text/html") and not has_ft):
                continue
            seen_keys.add(key)
            if key in done or key in self.bad:
                count += int(key in done)
                continue
            self.mark_progress(key)
            try:
                if mt == "application/pdf":
                    data = bytes(item.content)
                    sha = hashlib.sha256(data).hexdigest()
                    if self.con.execute("SELECT 1 FROM docs WHERE sha=? AND path!=?", (sha, key)).fetchone():
                        continue
                    meta_title, pages = self.pdf_pages(data)
                    title = meta_title if good_meta_title(meta_title) else pretty_title(entry.title or entry.path)
                    self.add_doc(key, title, zim_title, url, "pdf", item.size, st.st_mtime, pages)
                    self.con.execute("UPDATE docs SET sha=? WHERE path=?", (sha, key))
                    count += 1
                    if count % 20 == 0:
                        self.con.commit()
                elif mt.startswith("text/html") and not has_ft:
                    t, text = html_to_text(bytes(item.content).decode("utf-8", "replace"))
                    if len(text) < 200:
                        continue
                    self.add_doc(key, entry.title or t or entry.path, zim_title, url, "html", item.size, st.st_mtime, [(1, text)])
                    count += 1
            except Exception as e:
                print(f"    FAILED {entry.path}: {e}")
        for k in done - seen_keys:
            self.remove(k)
        self.remove(marker)
        self.con.execute(
            "INSERT INTO docs(path,title,source,url,kind,size,mtime,pages,empty_pages) VALUES(?,?,?,?,?,?,?,?,?)",
            (marker, zim_title, zim_title, "", "zim-marker", st.st_size, st.st_mtime, count, 0),
        )
        self.con.commit()
        print(f"  indexed {count} embedded docs from {rel}", flush=True)

    def run(self) -> None:
        seen = set()
        for root, dirs, files in os.walk(self.library):
            root_path = Path(root)
            # Never re-index generated transcriptions under library/sources/
            dirs[:] = sorted(
                d for d in dirs
                if not d.startswith(".") and not (root_path == self.library and d == "sources")
            )
            md_stems = {os.path.splitext(f)[0] for f in files if f.lower().endswith(".md") and f.lower() != "readme.md"}
            for f in sorted(files):
                if f.startswith(".") or f.lower() == "readme.md":
                    continue
                stem, ext0 = os.path.splitext(f)
                if ext0.lower() in (".html", ".htm", ".pdf", ".txt") and stem in md_stems:
                    continue
                p = root_path / f
                ext = p.suffix.lower()
                rel = p.relative_to(self.library).as_posix()
                if ext == ".zim":
                    seen.add("zim:" + rel)
                    self.index_zim(p)
                elif ext in (".pdf", ".html", ".htm", ".txt", ".md"):
                    seen.add("file:" + rel)
                    self.index_file(p)
                self.con.commit()
        for (k,) in self.con.execute("SELECT path FROM docs WHERE path LIKE 'file:%' OR path LIKE 'zim:%'").fetchall():
            if k not in seen:
                self.remove(k)
                if k.startswith("zim:"):
                    for (k2,) in self.con.execute("SELECT path FROM docs WHERE path LIKE ?", (f"zimdoc:{k[4:]}:%",)).fetchall():
                        self.remove(k2)
        self.con.commit()
        self.con.execute("INSERT INTO chunks_fts(chunks_fts) VALUES('optimize')")
        self.con.commit()
        self.con.close()
        self.progress_file.unlink(missing_ok=True)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("kit", nargs="?", type=Path, default=ROOT, help="Kit root directory (default: repo root)")
    ap.add_argument("--rebuild", action="store_true", help="Rebuild SQLite index from scratch")
    ap.add_argument("--no-sources", action="store_true", help="Skip generating library/sources/*.md transcriptions")
    args = ap.parse_args()

    kit = args.kit.resolve()
    t0 = time.time()
    ix = Indexer(kit, args.rebuild)
    print(f"Indexing {kit / 'library'} -> {ix.index}")
    ix.run()
    s = ix.stats
    print(f"Indexed in {time.time() - t0:.1f}s: {s['added']} added/updated, {s['skipped']} unchanged, {s['chunks']} chunks.")
    if s["empty_pdfs"]:
        print(f"Note: {len(s['empty_pdfs'])} scanned PDF(s) had little extractable text.")
    if not args.no_sources:
        subprocess.run([sys.executable, str(ROOT / "scripts/build_sources.py"), str(kit)], check=True)


if __name__ == "__main__":
    main()

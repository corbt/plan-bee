#!/usr/bin/env python3
"""Export the SQLite kit index to Markdown transcriptions with original-page citations.

Run against a kit root with the app stopped. Requires PyMuPDF (`pip install pymupdf`).
"""

from __future__ import annotations

import argparse
import csv
import os
import re
import sqlite3
from pathlib import Path
from urllib.parse import quote

import pymupdf

ROOT = Path(__file__).resolve().parent.parent


def maps(root: Path, db: sqlite3.Connection) -> None:
    maps_dir = root / "maps"
    if not maps_dir.is_dir():
        return
    for path in sorted(maps_dir.rglob("*.pdf")):
        rel = path.relative_to(root).as_posix()
        if (
            path.name.startswith(".")
            or db.execute("SELECT 1 FROM docs WHERE path=?", ("map:" + rel,)).fetchone()
        ):
            continue
        title = path.stem.replace("-", " ").replace("_", " ")
        with pymupdf.open(path) as pdf:
            key = db.execute(
                "INSERT INTO docs(path,title,source,url,kind,size,mtime,pages) VALUES(?,?,?,?,?,?,?,?)",
                (
                    "map:" + rel,
                    title,
                    "Printable map",
                    "/kit/" + rel,
                    "pdf",
                    path.stat().st_size,
                    path.stat().st_mtime,
                    len(pdf),
                ),
            ).lastrowid
            seq = 0
            for number, page in enumerate(pdf, 1):
                labels = " ".join(page.get_text().split())
                note = "Map labels only. Open the original map to see locations, routes and boundaries."
                for start in range(0, max(len(labels), 1), 2800):
                    text = note + "\n\n" + labels[start : start + 2800]
                    cid = db.execute(
                        "INSERT INTO chunks(doc_id,page,seq) VALUES(?,?,?)",
                        (key, number, seq),
                    ).lastrowid
                    db.execute(
                        "INSERT INTO chunks_fts(rowid,title,text) VALUES(?,?,?)",
                        (cid, title, text),
                    )
                    seq += 1


def build(root: Path) -> None:
    titles = {}
    for folder, pat in (("docs", "sources-*.tsv"), ("manifests", "*.tsv")):
        d = root / folder
        if not d.is_dir():
            continue
        for f in sorted(d.glob(pat)):
            with f.open(encoding="utf-8") as handle:
                for row in csv.DictReader(handle, delimiter="\t"):
                    if row.get("relative_path") and row.get("title"):
                        titles[row["relative_path"]] = row["title"]
    db = sqlite3.connect(root / "harness/index/library.sqlite")
    db.row_factory = sqlite3.Row
    db.executescript("""
        CREATE TABLE IF NOT EXISTS source_files(doc_id INTEGER PRIMARY KEY, path TEXT UNIQUE);
        CREATE TABLE IF NOT EXISTS source_ranges(chunk_id INTEGER PRIMARY KEY, start INTEGER, size INTEGER);
        DELETE FROM source_files;
        DELETE FROM source_ranges;
    """)
    maps(root, db)
    directory = root / "library/sources"
    count = blocks = 0
    inventory = []
    for row in db.execute(
        "SELECT * FROM docs WHERE kind IN ('pdf','text','html') ORDER BY id"
    ).fetchall():
        key = row["id"]
        path = row["path"]
        if path.startswith("file:"):
            original = root / "library" / path[5:]
            if not original.is_file():
                continue
            title = titles.get(original.relative_to(root).as_posix()) or row["title"]
            target = directory / Path(path[5:]).with_suffix(
                ".md" if original.suffix == ".pdf" else ".source.md"
            )
        elif path.startswith("map:"):
            original = root / path[4:]
            title = row["title"]
            target = directory / Path(path[4:]).with_suffix(".md")
        else:
            if not path.startswith("zimdoc:"):
                continue
            title = row["title"]
            if not title or title.lower() in ("null", "untitled", "document"):
                title = Path(row["url"]).stem.replace("_", " ")
            safe = re.sub("[^A-Za-z0-9]+", "-", title)[:70].strip("-")
            book = re.sub("[^A-Za-z0-9]+", "-", row["source"])[:34].strip("-")
            target = directory / "collections" / book / f"{key}-{safe}.md"
            original = None
        title = " ".join(title.split())
        dest = target.relative_to(root / "library").as_posix()
        if original:
            link = quote(
                Path(os.path.relpath(original, target.parent)).as_posix(), safe="/"
            )
        else:
            link = "http://127.0.0.1:8080" + quote(row["url"], safe="/%:")
        body = bytearray(f"# {title}\n\n[Original document]({link})\n".encode())
        if row["kind"] == "pdf":
            body.extend(
                b"\nSearchable transcription. Check tables, illustrations and critical details in the original.\n"
            )
        prev = None
        chunks = db.execute(
            """SELECT c.id,c.page,f.text FROM chunks c JOIN chunks_fts f ON c.id=f.rowid
               WHERE doc_id=? ORDER BY seq""",
            (key,),
        ).fetchall()
        if not chunks:
            body.extend(b"\nNo searchable text was available. Open the original.\n")
        db.execute("UPDATE docs SET title=? WHERE id=?", (title, key))
        for part in chunks:
            page = part["page"]
            if row["kind"] == "pdf" and page and prev != page:
                body.extend(f"\n## [Page {page}]({link}#page={page})\n".encode())
            prev = page
            text = part["text"].strip().replace("\x00", "")
            text = re.sub(r"(?m)^[ \t]*[•●▪]\s*", "- ", text)
            text = re.sub(r"(?m)^[ \t]+", "", text)
            encoded = text.encode()
            body.extend(b"\n")
            db.execute(
                "INSERT INTO source_ranges VALUES(?,?,?)",
                (part["id"], len(body), len(encoded)),
            )
            body.extend(encoded + b"\n")
            if row["title"] != title or text != part["text"]:
                db.execute(
                    "UPDATE chunks_fts SET title=?,text=? WHERE rowid=?",
                    (title, text, part["id"]),
                )
            blocks += 1
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(body)
        db.execute("INSERT INTO source_files VALUES(?,?)", (key, dest))
        inventory.append(
            f"- [{title.replace('[', '(').replace(']', ')')}]({quote(target.relative_to(directory).as_posix(), safe='/')})"
        )
        count += 1
    directory.mkdir(parents=True, exist_ok=True)
    (directory / "README.md").write_text(
        "# Plan Bee reference sources\n\nThese files are searchable transcriptions. Use the original for maps, tables, scanned pages and diagrams. Links to books need Plan Bee running.\n\n"
        + "\n".join(sorted(inventory))
        + "\n",
        encoding="utf-8",
    )
    db.execute("INSERT INTO chunks_fts(chunks_fts) VALUES('optimize')")
    db.execute("INSERT INTO chunks_fts(chunks_fts) VALUES('integrity-check')")
    assert db.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
    db.commit()
    db.execute("VACUUM")
    db.close()
    print(count, "Markdown documents,", blocks, "searchable passages")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("kit", nargs="?", type=Path, default=ROOT)
    build(parser.parse_args().kit.resolve())

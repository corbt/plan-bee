"""Offline library search tools for the emergency kit's local AI.

The local app imports the search and reading tools directly. They also run as
a dependency-free Model Context Protocol server over stdio.

Sources searched:
  * every ZIM file served by kiwix-serve (its full-text Xapian index), and
  * the Markdown sources under library/sources, with page and byte offsets
    indexed in harness/index/library.sqlite, including PDFs inside ZIMs.

Tools:
  search(query, max_results)   -> ranked hits with ids, titles, snippets, links
  read(id, focus, offset)      -> clean text of one article/PDF page range
  calculate(expressions)       -> exact arithmetic (doses, conversions, rationing)
  list_sources()               -> what is in the library

Configuration (environment variables):
  KIWIX_URL        default http://127.0.0.1:8080
  FILES_URL        default http://127.0.0.1:8092  (static file server over the kit folder)
  LIBRARY_INDEX    default <kit>/harness/index/library.sqlite
"""
from __future__ import annotations

import html
import json
import os
import re
import sqlite3
import sys
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from functools import lru_cache
from html.parser import HTMLParser

HERE = os.path.dirname(os.path.abspath(__file__))
KIT = os.path.abspath(os.path.join(HERE, "..", ".."))
KIWIX_URL = os.environ.get("KIWIX_URL", "http://127.0.0.1:8080").rstrip("/")
FILES_URL = os.environ.get("FILES_URL", "http://127.0.0.1:8092").rstrip("/")
INDEX_PATH = os.environ.get(
    "LIBRARY_INDEX", os.path.join(KIT, "harness", "index", "library.sqlite")
)
READ_CHARS = int(os.environ.get("LIBRARY_READ_CHARS", "7000"))
HTTP_TIMEOUT = 60

STOPWORDS = {"a", "an", "and", "are", "as", "at", "be", "but", "by", "can", "could", "do", "does", "for", "from", "had", "has", "have", "how", "i", "if", "in", "into", "is", "it", "its", "me", "my", "of", "on", "or", "our", "should", "so", "than", "that", "the", "their", "them", "then", "there", "these", "they", "this", "to", "was", "we", "what", "when", "where", "which", "who", "why", "will", "with", "would", "you", "your", "best", "ways", "way", "get", "make", "use", "using", "about", "any", "some", "much", "many", "more", "most", "very", "just", "only", "also", "other", "try"}

# --------------------------------------------------------------------------
# HTML -> readable text
# --------------------------------------------------------------------------

SKIP_TAGS = {"script", "style", "noscript", "head", "nav", "footer", "svg", "button", "form"}
BLOCK_TAGS = {
    "p", "div", "section", "article", "li", "ul", "ol", "dl", "dt", "dd", "table",
    "tr", "br", "hr", "blockquote", "pre", "figure", "figcaption", "caption", "tbody",
    "thead", "details", "summary",
}
HEAD_TAGS = {"h1": "#", "h2": "##", "h3": "###", "h4": "####", "h5": "#####", "h6": "######"}
NOISE_CLASSES = re.compile(
    r"\b(mw-editsection|reference|reflist|navbox|metadata|mbox|noprint|"
    r"mw-references-wrap|hatnote|sistersitebox|kiwix-top|kiwix_searchbar)\b"
)
VOID_TAGS = {"br", "hr", "img", "input", "meta", "link", "area", "base", "col", "embed", "source", "track", "wbr"}


class TextExtractor(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.out: list[str] = []
        self.stack: list[tuple[str, bool]] = []  # (tag, skipping)
        self.skip_depth = 0
        self.title = ""
        self._in_title = False
        self._cell_open = False

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "title":
            self._in_title = True
        if tag in VOID_TAGS:
            if tag in ("br", "hr") and not self.skip_depth:
                self.out.append("\n")
            return
        skip = tag in SKIP_TAGS or bool(NOISE_CLASSES.search(a.get("class", "") or "")) or (
            a.get("role") == "navigation"
        )
        if tag == "sup" and "reference" in (a.get("class") or ""):
            skip = True
        self.stack.append((tag, skip))
        if skip:
            self.skip_depth += 1
            return
        if self.skip_depth:
            return
        if tag in HEAD_TAGS:
            self.out.append("\n\n" + HEAD_TAGS[tag] + " ")
        elif tag == "li":
            self.out.append("\n- ")
        elif tag == "tr":
            self.out.append("\n|")
            self._cell_open = False
        elif tag in ("td", "th"):
            self.out.append(" ")
        elif tag in BLOCK_TAGS:
            self.out.append("\n")

    def handle_endtag(self, tag):
        if tag == "title":
            self._in_title = False
        if tag in VOID_TAGS:
            return
        # pop to matching tag (tolerate sloppy HTML)
        for i in range(len(self.stack) - 1, -1, -1):
            if self.stack[i][0] == tag:
                for t, s in self.stack[i:]:
                    if s:
                        self.skip_depth -= 1
                del self.stack[i:]
                break
        else:
            return
        if self.skip_depth:
            return
        if tag in ("td", "th"):
            self.out.append(" |")
        elif tag in HEAD_TAGS or tag in BLOCK_TAGS:
            self.out.append("\n")

    def handle_data(self, data):
        if self._in_title:
            self.title += data
        if self.skip_depth:
            return
        self.out.append(data)

    def text(self) -> str:
        t = "".join(self.out)
        t = re.sub(r"[ \t\r\f\v]+", " ", t)
        t = re.sub(r" *\n *", "\n", t)
        t = re.sub(r"\n{3,}", "\n\n", t)
        t = re.sub(r"\[(\d+|citation needed|edit)\]", "", t)
        return t.strip()


def html_to_text(raw: str) -> tuple[str, str]:
    p = TextExtractor()
    try:
        p.feed(raw)
        p.close()
    except (AssertionError, ValueError, RecursionError):
        return p.title.strip(), p.text()  # Preserve readable text from malformed HTML.
    return p.title.strip(), p.text()


# --------------------------------------------------------------------------
# Helpers
# --------------------------------------------------------------------------

def http_get(url: str) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": "emergency-kit-library-mcp"})
    with urllib.request.urlopen(req, timeout=HTTP_TIMEOUT) as r:
        return r.read()


def terms_of(query: str) -> list[str]:
    words = re.findall(r"[A-Za-z0-9][A-Za-z0-9'\-]*", query.lower())
    out = []
    for w in words:
        w = w.strip("'-")
        if len(w) < 2 or w in STOPWORDS:
            continue
        if w not in out:
            out.append(w)
    return out


def strip_tags(s: str) -> str:
    return html.unescape(re.sub(r"<[^>]+>", "", s or "")).strip()


def full_url(url: str, kind: str = "", page: int | None = None) -> str:
    """Absolute, percent-encoded link (spaces and parentheses break markdown links)."""
    if url.startswith("/content/"):
        url = KIWIX_URL + urllib.parse.quote(url, safe="/:%")
    elif url.startswith("/files/"):  # file under library/ (the file server serves the kit folder)
        url = FILES_URL + "/library" + urllib.parse.quote(url[len("/files"):], safe="/:%")
    elif url.startswith("/kit/"):  # kit document (docs/*.md, START-HERE)
        url = FILES_URL + urllib.parse.quote(url[len("/kit"):], safe="/:%")
    if kind == "pdf" and page:
        url += f"#page={page}"
    return url


def db() -> sqlite3.Connection | None:
    if not os.path.exists(INDEX_PATH):
        return None
    from pathlib import Path
    con = sqlite3.connect(Path(INDEX_PATH).resolve().as_uri()+"?mode=ro&immutable=1", uri=True)
    con.row_factory = sqlite3.Row
    return con


# --------------------------------------------------------------------------
# Kiwix (ZIM) search and read
# --------------------------------------------------------------------------

_books_cache: dict[str, str] | None = None
_search_books: list[str] = []
_wiki_books: list[str] = []

# ZIMs the AI should not search (still browsable in kiwix): veterinary doses
# could be mistaken for human ones; travel guides add noise. Edit
# harness/search-exclude.txt (one substring per line) to change.
EXCLUDE_FILE = os.path.join(KIT, "harness", "search-exclude.txt")


def excluded(name: str) -> bool:
    try:
        with open(EXCLUDE_FILE, encoding="utf-8") as file:
            pats = [line.strip().lower() for line in file if line.strip() and not line.startswith("#")]
    except OSError:
        pats = ["wikivet", "wikivoyage"]
    return any(p in name.lower() for p in pats)


def kiwix_books() -> dict[str, str]:
    """Map content name (ZIM file name without .zim) -> human title.

    Also fills _search_books: English-only, non-excluded books. kiwix-serve
    refuses a multi-book search that mixes languages, so we name the books."""
    global _books_cache, _search_books, _wiki_books
    if _books_cache is not None:
        return _books_cache
    books: dict[str, str] = {}
    search: list[str] = []
    try:
        raw = http_get(f"{KIWIX_URL}/catalog/v2/entries?count=-1")
        root = ET.fromstring(raw)
        ns = {"a": "http://www.w3.org/2005/Atom"}
        for e in root.findall("a:entry", ns):
            title = (e.findtext("a:title", default="", namespaces=ns) or "").strip()
            lang = (e.findtext("a:language", default="", namespaces=ns) or "").strip()
            for link in e.findall("a:link", ns):
                href = link.get("href", "")
                if link.get("type") == "text/html" and href.startswith("/content/"):
                    name = href[len("/content/"):].strip("/")
                    books[name] = title
                    if lang == "eng" and not excluded(name):
                        search.append(name)
    except (OSError, ET.ParseError, ValueError):
        return {}  # Collection service is still starting.
    # general encyclopedias are searched separately so they do not crowd out the
    # specialized medical/survival collections
    _wiki_books = [b for b in search if b.startswith(("wikipedia_en_all", "wikipedia_en-simple", "vikidia"))]
    _search_books = [b for b in search if b not in _wiki_books]
    if books:
        _books_cache = books
    return books


def kiwix_search(query: str, n: int) -> list[dict]:
    kiwix_books()
    hits = _kiwix_search_books(query, n, _search_books) if _search_books else []
    if _wiki_books:
        wiki = wikipedia_search(query, max(2, n // 3))
        errs = [h for h in hits if "error" in h]
        hits = [h for h in hits if "error" not in h][: n - min(len(wiki), max(2, n // 3))] + wiki + errs
    return hits


def _kiwix_search_books(query: str, n: int, books: list[str], start: int = 0) -> list[dict]:
    params = urllib.parse.urlencode(
        [("pattern", query), ("format", "xml"), ("pageLength", n), ("start", start)] + [("books.name", b) for b in books]
    )
    try:
        raw = http_get(f"{KIWIX_URL}/search?{params}")
    except (OSError, ValueError) as e:  # kiwix down or no full-text index
        return [{"error": f"kiwix-serve not reachable at {KIWIX_URL}: {e}"}]
    try:
        root = ET.fromstring(raw)
    except ET.ParseError:
        return []
    hits = []
    for item in root.iter("item"):
        link = item.findtext("link") or ""
        title = item.findtext("title") or ""
        d_el = item.find("description")
        desc = strip_tags("".join(d_el.itertext())) if d_el is not None else ""
        book = ""
        b = item.find("book")
        if b is not None:
            book = (b.findtext("title") or "").strip()
        desc = re.sub(r"\s+", " ", desc).strip(". ")
        hits.append(
            {
                "id": "zim:" + link,
                "title": title.strip(),
                "source": book,
                "snippet": desc[:400],
                "url": KIWIX_URL + urllib.parse.quote(link, safe="/:%#?=&"),  # parentheses get encoded
            }
        )
    return hits


@lru_cache(maxsize=64)
def _wiki_front(query: str, book: str, server: str):
    """Rank one fixed window so the order stays consistent across result pages."""
    rows = _kiwix_search_books(query, 64, [book])
    if rows and "error" in rows[0]:
        raise OSError(rows[0]["error"])
    term = query.strip('"').strip()
    key = term.casefold()
    raw_count = len(rows)
    if not any(r["title"].casefold() == key for r in rows):
        params = urllib.parse.urlencode({"content": book, "term": term, "count": 6})
        suggestions = json.loads(http_get(server + "/suggest?" + params))
        for match in suggestions:
            if match.get("kind") == "path" and match.get("value", "").casefold() == key:
                path = "/content/" + book + "/" + match["path"]
                rows.append({
                    "id": "zim:" + path,
                    "title": match["value"],
                    "source": kiwix_books().get(book, "Wikipedia"),
                    "snippet": "",
                    "url": server + urllib.parse.quote(path, safe="/%"),
                })
                break

    def rank(row):
        title = row["title"].casefold()
        if title == key:
            return 0
        if title.startswith(("category:", "template:", "portal:")):
            return 3
        return 1 if title.startswith(key + " ") else 2

    rows.sort(key=rank)
    return rows, raw_count


def wikipedia_search(query: str, n: int, start: int = 0) -> list[dict]:
    """Use the title index alongside full text on both Wikipedia editions."""
    kiwix_books()
    if not _wiki_books:
        return []
    book = _wiki_books[0]
    try:
        front, raw_count = _wiki_front(query, book, KIWIX_URL)
    except (OSError, ValueError, KeyError):
        return _kiwix_search_books(query, n, [book], start)
    page = [r.copy() for r in front[start:start + n]]
    if len(page) == n or raw_count < 64:
        return page
    # An exact title from the suggestion index may occur later in the full-text
    # ranking. Skip that duplicate while maintaining the visible offset.
    injected = len(front) > raw_count
    skip = max(0, start - len(front))
    offset = raw_count if injected else raw_count + skip
    if not injected:
        skip = 0
    while len(page) < n:
        count = min(128, skip + n - len(page) + int(injected))
        batch = _kiwix_search_books(query, count, [book], offset)
        if batch and "error" in batch[0]:
            return batch
        for hit in batch:
            if injected and hit["title"].casefold() == front[0]["title"].casefold():
                continue
            if skip:
                skip -= 1
            else:
                page.append(hit)
            if len(page) == n:
                break
        if len(batch) < count:
            break
        offset += count
    return page


def _fix_book(path: str) -> str:
    """Repair a mistyped ZIM name in /content/<book>/... (e.g. a missing 'maxi_')."""
    parts = path.split("/")
    if len(parts) < 3:
        return path
    books = kiwix_books()
    if not books or parts[2] in books:
        return path
    want = set(re.findall(r"[a-z0-9]+", parts[2].lower()))
    best = max(books, key=lambda b: len(want & set(re.findall(r"[a-z0-9]+", b.lower()))), default=None)
    if best and len(want & set(re.findall(r"[a-z0-9]+", best.lower()))) >= 2:
        parts[2] = best
    return "/".join(parts)


def kiwix_read(path: str) -> tuple[str, str, str]:
    path = _fix_book(path)
    # PDF files in a book are not HTML. Use their searchable transcription.
    if path.lower().endswith(".pdf"):
        con = db()
        if con is None:
            raise ValueError("Guide index missing")
        try:
            doc = con.execute("SELECT id,title,source FROM docs WHERE url=? AND kind='pdf'", (path,)).fetchone()
            if not doc:
                raise ValueError("No text available for this scan")
            pages = con.execute(
                """SELECT f.text FROM chunks c JOIN chunks_fts f ON f.rowid=c.id
                   WHERE c.doc_id=? ORDER BY c.seq""", (doc["id"],)
            )
            return doc["title"], "\n\n".join(r[0] for r in pages), doc["source"]
        finally:
            con.close()
    url = KIWIX_URL + urllib.parse.quote(path, safe="/:%#?=&")
    raw = http_get(url)
    try:
        s = raw.decode("utf-8")
    except UnicodeDecodeError:
        s = raw.decode("latin-1")
    title, text = html_to_text(s)
    parts = path.split("/")
    book = kiwix_books().get(parts[2] if len(parts) > 2 else "", "")
    return title or parts[-1].replace("_", " "), text, (book or (parts[2] if len(parts) > 2 else ""))


# --------------------------------------------------------------------------
# Local FTS index (PDFs, HTML, text, PDFs embedded in ZIMs)
# --------------------------------------------------------------------------

def fts_query(terms: list[str], mode: str) -> str:
    quoted = [f'"{t}"' for t in terms]
    return (" AND " if mode == "and" else " OR ").join(quoted)


def local_search(query: str, n: int, *, browse=False, offset=0) -> list[dict]:
    con = db()
    if con is None:
        return []
    if browse:
        # Preserve quoted phrases, and do not drop short terms such as "CPR"
        # or map numbers. Treat user input as text, not FTS expressions.
        terms = [
            part.strip('"') for part in re.findall(r'"[^"]+"|[^\s"]+',query)
            if any(ch.isalnum() for ch in part)
        ]
    else:
        terms = terms_of(query)
    if not terms:
        return []
    rows: list = []
    seen = set()
    for mode in (("and",) if browse else ("and", "or")):
        if len(rows) >= n or (mode == "or" and len(terms) == 1):
            break
        try:
            # A map can have dozens of OCR fragments on one page. Keep its
            # matching labels searchable but favor concise practical references.
            sql = """SELECT c.id, c.page, d.title, d.source, d.url, d.kind,
                            snippet(chunks_fts, 1, '', '', ' … ', 40) AS snip,
                            bm25(chunks_fts, 3.0, 1.0) * CASE
                                WHEN d.url LIKE '%-es.pdf' OR d.title LIKE '%Spanish%' THEN 0.62
                                WHEN d.url LIKE '/kit/maps/%' OR lower(d.title) LIKE '% map %' THEN 0.5
                                WHEN d.url LIKE '/files/household/%' THEN 1.5
                                WHEN d.url LIKE '/files/local/%' AND d.pages=1 THEN 1.85
                                WHEN d.pages BETWEEN 1 AND 16 AND (
                                    d.title LIKE '%how to%' OR d.title LIKE '%checklist%'
                                    OR d.title LIKE '%guide%' OR d.title LIKE '%fact sheet%'
                                ) THEN 1.65
                                WHEN d.url LIKE '/files/local/%' THEN 1.2
                                ELSE 1 END * CASE WHEN instr(lower(d.title),lower(?)) > 0
                                THEN 1.85 ELSE 1 END AS score
                     FROM chunks_fts JOIN chunks c ON c.id = chunks_fts.rowid
                     JOIN docs d ON d.id = c.doc_id
                     WHERE chunks_fts MATCH ?"""
            if browse:
                # One result per matching page, stable across pagination.
                sql = f"""WITH hits AS MATERIALIZED ({sql})
                          SELECT * FROM (SELECT *,row_number() OVER (
                               PARTITION BY url,page ORDER BY score,id
                          ) AS position FROM hits) WHERE position=1"""
            cur = con.execute(
                sql + " ORDER BY score, 1 LIMIT ? OFFSET ?",
                (" ".join(terms), fts_query(terms, mode), n if browse else n * 3, offset),
            )
            for r in cur:
                if r["id"] in seen:
                    continue
                seen.add(r["id"])
                rows.append(r)
        except sqlite3.OperationalError:
            if browse:
                raise
            continue
    # Downweight bibliography/reference-list pages (which repeat medical terms in
    # citation titles) during AI tool search so clinical/instructional pages rank first.
    if not browse and rows:
        bib_re = re.compile(
            r"(?:\bet al\.|\bdoi:|\bISBN\b|;\s*\d{1,3}\(\d+\):\s*\d+|\b(?:19|20)\d{2};\d+:|"
            r"\bJ\s+[A-Z][a-z]+\s+[A-Z]|\bResuscitation\.\s*(?:19|20)\d{2}|"
            r"\bTable of Contents\b)",
            re.IGNORECASE,
        )
        rows.sort(
            key=lambda r: (
                1 if len(bib_re.findall(r["snip"] or "")) >= 2 else 0,
                r["score"],
                r["id"],
            )
        )
    # keep at most 2 hits per document so one book does not drown the rest
    per_doc: dict[str, int] = {}
    hits = []
    books = {} if browse else kiwix_books()
    for r in rows:
        key = r["url"]
        if not available(key, books):
            continue  # this part of the library was not copied to this computer
        if not browse and per_doc.get(key, 0) >= 2:
            continue
        per_doc[key] = per_doc.get(key, 0) + 1
        url = full_url(r["url"], r["kind"], r["page"])
        title = r["title"] + (f" (page {r['page']})" if r["kind"] == "pdf" else "")
        hits.append(
            {
                "id": f"doc:{r['id']}",
                "title": title,
                "source": r["source"],
                "snippet": re.sub(r"\s+", " ", r["snip"] or "")[:400],
                "url": url,
            }
        )
        if len(hits) >= n:
            break
    return hits


LIBRARY_DIR = os.path.join(KIT, "library")


def available(url: str, books: dict[str, str]) -> bool:
    """Is the document behind this index URL present on this computer?"""
    if url.startswith("/content/"):
        book = url.split("/")[2]
        return not books or book in books  # if kiwix is down, keep everything
    if url.startswith("/files/"):
        return os.path.exists(os.path.join(LIBRARY_DIR, urllib.parse.unquote(url[len("/files/"):])))
    if url.startswith("/kit/"):
        return os.path.exists(os.path.join(KIT, urllib.parse.unquote(url[len("/kit/"):])))
    return True


def markdown_read(con, hit, span):
    from pathlib import Path
    root = Path(LIBRARY_DIR).resolve()
    doc = con.execute("SELECT path FROM source_files WHERE doc_id=?", (hit["doc_id"],)).fetchone()
    if not doc:
        raise ValueError("Transcription not present")
    source = (root / doc["path"]).resolve()
    if not source.is_relative_to(root / "sources"):
        raise ValueError("Invalid source path")
    rows = con.execute(
        """SELECT c.page, sr.start, sr.size
           FROM chunks c JOIN source_ranges sr ON sr.chunk_id = c.id
           WHERE c.doc_id=? AND c.seq BETWEEN ? AND ? ORDER BY c.seq""",
        (hit["doc_id"],hit["seq"]-1,hit["seq"]+span-1)
    )
    parts=[]
    last=None
    with source.open("rb") as md:
        for row in rows:
            if row["page"] != last and hit["kind"] == "pdf":
                parts.append("## Page " + str(row["page"]))
                last=row["page"]
            md.seek(row["start"])
            data=md.read(row["size"])
            if len(data)!=row["size"]:
                raise ValueError("Incomplete source")
            parts.append(data.decode("utf-8"))
    if not parts:
        raise ValueError("Missing source text")
    return (hit["title"], "\n\n".join(parts), hit["source"], full_url(hit["url"], hit["kind"], hit["page"]))


def local_read(chunk_id: int, span: int = 3) -> tuple[str, str, str, str]:
    con = db()
    if con is None:
        raise ValueError("local index not found")
    r = con.execute(
        "SELECT c.doc_id, c.page, c.seq, d.title, d.source, d.url, d.kind FROM chunks c "
        "JOIN docs d ON d.id=c.doc_id WHERE c.id=?",
        (chunk_id,),
    ).fetchone()
    if r is None:
        raise ValueError(f"no such document id doc:{chunk_id}")
    # Retrieve the selected Markdown passages by byte range, including nearby
    # context without sending an entire book to the model. The searchable text
    # in SQLite is a fallback if a transcription was moved.
    use_sources = bool(con.execute("SELECT 1 FROM sqlite_master WHERE name='source_ranges'").fetchone())
    if use_sources:
        try:
            return markdown_read(con, r, span)
        except (OSError, ValueError, UnicodeError):
            pass
    rows = con.execute(
        "SELECT c.page, f.text FROM chunks c JOIN chunks_fts f ON f.rowid = c.id "
        "WHERE c.doc_id=? AND c.seq BETWEEN ? AND ? ORDER BY c.seq",
        (r["doc_id"], r["seq"] - 1, r["seq"] + span - 1),
    ).fetchall()
    parts = []
    for row in rows:
        label = f"[page {row['page']}]" if r["kind"] == "pdf" else ""
        parts.append((label + "\n" + row["text"]).strip())
    url = full_url(r["url"], r["kind"], r["page"])
    return r["title"], "\n\n".join(parts), r["source"], url


# --------------------------------------------------------------------------
# Focus: pick the passages of a long text that match the question
# --------------------------------------------------------------------------

def focus_text(text: str, focus: str, budget: int) -> str:
    terms = terms_of(focus)
    if not terms:
        return text[:budget]
    paras = [p for p in re.split(r"\n\s*\n|\n(?=#)", text) if p.strip()]
    heading = ""
    scored = []
    for i, p in enumerate(paras):
        if p.lstrip().startswith("#"):
            heading = p.strip().split("\n")[0]
        low = p.lower()
        hits = sum(1 for t in terms if t in low)
        stems = sum(1 for t in terms if len(t) > 4 and t[:-1] in low)
        score = hits * 2 + stems + (1 if any(t in heading.lower() for t in terms) else 0)
        scored.append((score, i, heading))
    best = sorted([s for s in scored if s[0] > 0], key=lambda s: (-s[0], s[1]))
    chosen: set[int] = set()
    used = 0
    for score, i, _ in best:
        for j in (i, i + 1):  # include following paragraph (tables often follow headings)
            if j < len(paras) and j not in chosen:
                if j != i and paras[j].lstrip().startswith("#"):
                    continue
                if used + len(paras[j]) > budget and chosen:
                    continue
                chosen.add(j)
                used += len(paras[j])
        if used >= budget:
            break
    if not chosen:
        return text[:budget]
    out, last_head = [], None
    for i in sorted(chosen):
        h = scored[i][2]
        if h and h != last_head and not paras[i].lstrip().startswith("#"):
            out.append(h)
        last_head = h
        out.append(paras[i].strip())
    return "\n\n".join(out)[: budget + 500]


# --------------------------------------------------------------------------
# Tool implementations
# --------------------------------------------------------------------------

def ranked_guides(query: str, question: str, n: int) -> list[dict]:
    """Combine FTS results so a rephrased search retains the reader's key terms."""
    if not question or query == question:
        return local_search(query, n)
    scores = {}
    hits = {}
    best_rank = {}
    for keywords in (query, question[:400]):
        seen = set()
        for rank, hit in enumerate(local_search(keywords, n * 2)):
            # Two queries can find different pages of the same guide. Combine
            # evidence at the document level, keeping the best matching page.
            key = hit["url"].split("#", 1)[0]
            if key in seen:
                continue
            seen.add(key)
            if rank < best_rank.get(key, n * 2):
                hits[key] = hit
                best_rank[key] = rank
            scores[key] = scores.get(key, 0) + 1 / (4 + rank)
    # Give extra weight to guides explicitly about the topic, beyond passing
    # mentions in the body of a long book.
    keywords = set(terms_of((question[:400] + " " + query).replace("-", " ")))
    for key, hit in hits.items():
        overlap = keywords.intersection(terms_of(hit["title"].replace("-", " ")))
        scores[key] *= 1 + 0.2 * min(len(overlap), 4)
    return [hits[key] for key in sorted(scores, key=scores.get, reverse=True)[:n]]


def tool_search(args: dict) -> str:
    query = str(args.get("query", "")).strip()
    if not query:
        return "Error: query is required."
    n = max(1, min(int(args.get("max_results", 8) or 8), 15))
    kh = kiwix_search(query, n)
    err = [h for h in kh if "error" in h]
    kh = [h for h in kh if "error" not in h]
    lh = local_search(query, n)
    # Start with the two best guide matches, then alternate with book results.
    merged, seen = [], set()
    for pair in zip(lh + [None] * n, [None] + kh + [None] * n):
        for h in pair:
            if h and h["url"] not in seen:
                seen.add(h["url"])
                merged.append(h)
    merged = merged[:n]
    if not merged:
        msg = f'No results for "{query}".'
        if err:
            msg += " (" + err[0]["error"] + ")"
        return msg + " Try different or fewer keywords, synonyms, or a more general term."
    lines = [f'Results for "{query}":']
    for k, h in enumerate(merged, 1):
        lines.append(
            f"{k}. {h['title']} — {h['source']}\n   id: {h['id']}\n   link: {h['url']}\n   {h['snippet']}"
        )
    lines.append("Use library_read with the exact id. Prefer the most directly applicable current guide. If results are weak, try fewer terms.")
    return "\n".join(lines)


def tool_read(args: dict) -> str:
    rid = str(args.get("id", "")).strip()
    focus = str(args.get("focus", "") or "").strip()
    offset = max(0, int(args.get("offset", 0) or 0))
    if not rid:
        return "Error: id is required (copy it from a search result)."
    try:
        if rid.startswith("doc:"):
            title, text, source, url = local_read(int(rid[4:]))
        else:
            path = rid.removeprefix("zim:")
            path = path.removeprefix(KIWIX_URL)
            if not path.startswith("/"):
                path = "/" + path
            path = _fix_book(urllib.parse.unquote(path.split("#")[0]))
            title, text, source = kiwix_read(path)
            url = full_url(path)
    except (urllib.error.URLError, ValueError, OSError) as e:
        return f"Error reading {rid}: {e}"
    total = len(text)
    if focus and offset == 0 and total > READ_CHARS:
        body = focus_text(text, focus, READ_CHARS)
        note = (
            f"[Showing the passages most relevant to '{focus}' from a {total}-character document. "
            f"Call read with offset=0 and no focus, or a different focus, for other parts.]"
        )
    else:
        body = text[offset : offset + READ_CHARS]
        end = offset + len(body)
        note = (
            f"[Characters {offset}-{end} of {total}. Call read with offset={end} for more.]"
            if end < total
            else f"[End of document, {total} characters.]"
        )
    page_m = re.search(r"#page=(\d+)$", url)
    cite_label = f"{title} p. {page_m.group(1)}" if page_m else title
    cite = f"[{cite_label}]({url})"
    return f"# {title}\nSource: {source}\nLink: {url}\nCite as: {cite}\n\n{body}\n\n{note}"


def tool_list_sources(args: dict) -> str:
    lines = ["Offline library contents:"]
    books = kiwix_books()
    if books:
        lines.append("ZIM collections (served by kiwix-serve):")
        for k, v in sorted(books.items(), key=lambda kv: kv[1]):
            lines.append(f"- {v} [{k}]")
    else:
        lines.append(f"(kiwix-serve not reachable at {KIWIX_URL})")
    con = db()
    if con is not None:
        rows = con.execute(
            "SELECT source, kind, COUNT(*) n FROM docs GROUP BY source, kind ORDER BY source"
        ).fetchall()
        lines.append("Indexed documents (PDF/HTML/text):")
        for r in rows:
            lines.append(f"- {r['source']}: {r['n']} {r['kind']} file(s)")
    return "\n".join(lines)



# --------------------------------------------------------------------------
# Calculator (exact arithmetic for doses, conversions, rationing)
# --------------------------------------------------------------------------
import ast
import math
import operator

_OPS = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul,
        ast.Div: operator.truediv, ast.Pow: operator.pow, ast.Mod: operator.mod,
        ast.FloorDiv: operator.floordiv, ast.USub: operator.neg, ast.UAdd: operator.pos}
_FUNCS = {"round": round, "min": min, "max": max, "sqrt": math.sqrt, "ceil": math.ceil,
          "floor": math.floor, "abs": abs}


def _eval(node):
    if isinstance(node, ast.Expression):
        return _eval(node.body)
    if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)):
        return node.value
    if isinstance(node, ast.BinOp) and type(node.op) in _OPS:
        a, b = _eval(node.left), _eval(node.right)
        if isinstance(node.op, ast.Pow) and abs(b) > 100:
            raise ValueError("exponent too large")
        return _OPS[type(node.op)](a, b)
    if isinstance(node, ast.UnaryOp) and type(node.op) in _OPS:
        return _OPS[type(node.op)](_eval(node.operand))
    if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id in _FUNCS:
        return _FUNCS[node.func.id](*[_eval(a) for a in node.args])
    raise ValueError("only numbers, + - * / ** % ( ) and round/min/max/sqrt/ceil/floor/abs are allowed")


def tool_calculate(args: dict) -> str:
    lines = []
    exprs = args.get("expressions") or [args.get("expression", "")]
    if isinstance(exprs, str):
        exprs = [exprs]
    for e in exprs[:20]:
        e = str(e).strip()
        if not e:
            continue
        label, _, expr = e.rpartition("=") if "=" in e and not e.rstrip().endswith("=") else ("", "", e)
        try:
            v = _eval(ast.parse(expr.strip().replace("^", "**").replace(",", ""), mode="eval"))
            v = round(v, 6) if isinstance(v, float) else v
            lines.append(f"{(label.strip() + ' = ') if label.strip() else ''}{expr.strip()} = {v:g}" if isinstance(v, float)
                         else f"{(label.strip() + ' = ') if label.strip() else ''}{expr.strip()} = {v}")
        except (ArithmeticError, LookupError, SyntaxError, TypeError, ValueError, RecursionError) as ex:
            lines.append(f"{e}: error: {ex}")
    return "\n".join(lines) or "Error: give an expression, e.g. '18 * 15' or 'days = 84 / 6'."

GAPCHECK = os.path.join(KIT, "library", "nutrition", "tools", "gapcheck.py")
GROUPS = ["child_1_3", "child_4_8", "boy_9_13", "girl_9_13", "boy_14_18", "girl_14_18",
          "man_19_50", "woman_19_50", "pregnancy_19_50", "lactation_19_50"]


FOODS_CSV = os.path.join(KIT, "library", "nutrition", "food-composition", "foods-key-nutrients.csv")
FOOD_SYNONYMS = {
    "oatmeal": "oats", "porridge": "oats", "rolled oats": "oats", "powdered milk": "milk dry nonfat instant",
    "dry milk": "milk dry nonfat instant", "nonfat dry milk": "milk dry nonfat", "white rice": "rice white",
    "brown rice": "rice brown", "pinto beans": "beans pinto", "black beans": "beans black",
    "kidney beans": "beans kidney", "lentils": "lentils mature", "flour": "wheat flour white all-purpose enriched",
    "white flour": "wheat flour white all-purpose enriched", "canned corn": "corn sweet yellow canned",
    "canned tomatoes": "tomatoes red ripe canned", "peanut butter": "peanut butter smooth",
    "egg": "egg whole", "eggs": "egg whole", "potato": "potatoes flesh and skin", "potatoes": "potatoes flesh and skin",
}
_FOOD_ROWS: list | None = None
_PREFER = ("cooked", "boiled", "enriched", "regular", "plain", "raw", "dry", "mature")
_AVOID = ("babyfood", "fast foods", "restaurant", "school lunch", "gerber", "calcium reduced")


def match_food(name: str) -> str | None:
    """Best USDA SR Legacy description for a free-text food name."""
    import csv
    global _FOOD_ROWS
    if _FOOD_ROWS is None:
        with open(FOODS_CSV, encoding="utf-8", newline="") as file:
            _FOOD_ROWS = [r["description"] for r in csv.DictReader(file)]
    q = name.lower().strip()
    for k, v in FOOD_SYNONYMS.items():
        q = re.sub(rf"\b{re.escape(k)}\b", v, q)
    words = [w for w in re.findall(r"[a-z]+", q) if w not in ("of", "and", "with", "the", "a")]
    if not words:
        return None
    best, best_score = None, 0.0
    for d in _FOOD_ROWS:
        dl = d.lower()
        dw = set(re.findall(r"[a-z]+", dl))
        hit = sum(1 for w in words if w in dw or (len(w) > 4 and w.rstrip("s") in dw))
        if hit == 0:
            continue
        score = hit / len(words) + 0.15 * (dl.split(",")[0].strip() in words or words[0] in dl.split(",")[0])
        score += 0.03 * sum(1 for p in _PREFER if p in dl) - 0.5 * any(a in dl for a in _AVOID)
        score -= 0.002 * len(dl)
        if score > best_score:
            best, best_score = d, score
    return best if best_score >= 0.5 else None


def tool_nutrition_check(args: dict) -> str:
    import subprocess
    if not os.path.exists(GAPCHECK):
        return "Nutrition data (library/nutrition) is not on this computer."
    group = str(args.get("group", "")).strip()
    if group not in GROUPS:
        return "Error: group must be one of " + ", ".join(GROUPS)
    foods = args.get("foods") or []
    if isinstance(foods, str):
        foods = [foods]
    items, unmatched = [], []
    for f in foods[:30]:
        f = str(f).strip()
        if "=" not in f:
            f += "=100"
        name, _, g = f.rpartition("=")
        g = "".join(ch for ch in g if ch.isdigit() or ch == ".") or "100"
        desc = match_food(name)
        if desc:
            items.append(f"{desc}={g}")
        else:
            unmatched.append(name.strip())
    note = ("No USDA match (left out of the totals): " + ", ".join(unmatched) + "\n\n") if unmatched else ""
    if not items:
        return note + "Error: no foods matched. Use simple names like 'rice white cooked=300', 'oats=40'."
    try:
        out = subprocess.run([sys.executable, "-I", GAPCHECK, group, *items], capture_output=True,
                             text=True, timeout=60, check=False)
        text = (out.stdout or "") + (out.stderr or "")
    except (OSError, ValueError, subprocess.SubprocessError) as e:
        return f"Tool error: {e}"
    return (note + text.strip() + "\n\nData: USDA SR Legacy food composition and US Dietary Reference Intakes "
            "(library/nutrition). Food names were matched to the closest USDA entry shown above; "
            "re-run with a more specific name if a match is wrong. Cite as: "
            f"[USDA nutrient data]({FILES_URL}/library/nutrition/food-composition/staples-nutrient-table.html) and [DRI tables]({FILES_URL}/library/nutrition/dri/dri-by-age.html)")


TOOLS = [
    {
        "name": "search",
        "description": (
            "Search offline Markdown guides, local information, map labels, medical encyclopedias, first-aid "
            "and practical manuals, cooking, water, radio, repair, and more. Returns numbered "
            "results with an id, title, source, link and snippet. Use short keyword queries "
            "(2-6 words, e.g. 'ibuprofen dose children', 'water purification bleach'). Run "
            "several searches with different wording when the first results are weak."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "query": {"type": "string", "description": "Keywords to search for."},
                "max_results": {"type": "integer", "description": "1-15, default 8."},
            },
            "required": ["query"],
        },
    },
    {
        "name": "read",
        "description": (
            "Read Markdown passages or a book article using the id from library_search. Cite its original link. Pass 'focus' "
            "(keywords such as 'dose weight children') to get the most relevant passages of a "
            "long article, or 'offset' to page through it. Always read a source before "
            "quoting facts or numbers from it."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "id": {"type": "string", "description": "Result id, e.g. 'zim:/content/...' or 'doc:123'."},
                "focus": {"type": "string", "description": "Optional keywords to jump to relevant passages."},
                "offset": {"type": "integer", "description": "Optional character offset for paging."},
            },
            "required": ["id"],
        },
    },
    {
        "name": "calculate",
        "description": (
            "Exact calculator. Use it for ALL arithmetic: medicine doses (mg/kg, mL of a liquid), "
            "unit conversions (lb to kg = lb / 2.2046), water and food rationing (days left), fuel use. "
            "Give one or more expressions, optionally labeled, e.g. ['kg = 40 / 2.2046', "
            "'dose_mg = 18.1 * 15', 'mL = 272 / 160 * 5']."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "expressions": {"type": "array", "items": {"type": "string"},
                                "description": "Arithmetic expressions such as 'days = 84 / (6 * 1)'."},
            },
            "required": ["expressions"],
        },
    },
    {
        "name": "nutrition_check",
        "description": (
            "Nutrition gap check with real data: totals a day's foods (USDA nutrient tables) and compares "
            "them with the daily needs (DRI) of one age group, flagging LOW nutrients. Use one food at "
            "100 g to look up its nutrients. Run once per age group (e.g. child_1_3 for a 2-year-old, "
            "child_4_8 for ages 4-8, boy_9_13/girl_9_13, man_19_50, woman_19_50)."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "group": {"type": "string", "enum": GROUPS},
                "foods": {"type": "array", "items": {"type": "string"},
                          "description": "Foods eaten per day as 'name=grams', e.g. 'rice white cooked=300', 'beans pinto cooked=150'."},
            },
            "required": ["group", "foods"],
        },
    },
    {
        "name": "list_sources",
        "description": "List the books and collections available in the offline library.",
        "inputSchema": {"type": "object", "properties": {}},
    },
]

HANDLERS = {"search": tool_search, "read": tool_read, "calculate": tool_calculate,
            "nutrition_check": tool_nutrition_check,
            "list_sources": tool_list_sources}


# --------------------------------------------------------------------------
# MCP JSON-RPC over stdio
# --------------------------------------------------------------------------

def respond(msg_id, result=None, error=None):
    out = {"jsonrpc": "2.0", "id": msg_id}
    if error is not None:
        out["error"] = error
    else:
        out["result"] = result
    sys.stdout.write(json.dumps(out) + "\n")
    sys.stdout.flush()


def handle(msg: dict):
    method = msg.get("method")
    mid = msg.get("id")
    if method == "initialize":
        params = msg.get("params") or {}
        respond(
            mid,
            {
                "protocolVersion": params.get("protocolVersion", "2025-06-18"),
                "capabilities": {"tools": {"listChanged": False}},
                "serverInfo": {"name": "library", "version": "1.0"},
            },
        )
    elif method == "tools/list":
        respond(mid, {"tools": TOOLS})
    elif method == "tools/call":
        params = msg.get("params") or {}
        name = params.get("name")
        fn = HANDLERS.get(name)
        if fn is None:
            respond(mid, error={"code": -32602, "message": f"unknown tool {name}"})
            return
        try:
            text = fn(params.get("arguments") or {})
            respond(mid, {"content": [{"type": "text", "text": text}], "isError": False})
        except Exception as e:  # noqa: BLE001 - isolate each external RPC request
            respond(mid, {"content": [{"type": "text", "text": f"Tool error: {e}"}], "isError": True})
    elif method == "ping":
        respond(mid, {})
    elif mid is not None and not str(method).startswith("notifications/"):
        respond(mid, error={"code": -32601, "message": f"method not found: {method}"})


def main():
    if len(sys.argv) > 2 and sys.argv[1] == "--call":  # CLI testing helper
        print(HANDLERS[sys.argv[2]](json.loads(sys.argv[3] if len(sys.argv) > 3 else "{}")))
        return
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        try:
            msg = json.loads(line)
        except json.JSONDecodeError:
            continue
        handle(msg)


if __name__ == "__main__":
    main()

"""Resolve the reader's selected document or map pin from the local kit only."""

import json
import math
from urllib.parse import parse_qs, unquote, urljoin, urlsplit

import library_mcp as lib


def _pdf(path, fragment, question):
    link = (
        unquote(path).replace("/files/library/", "/files/", 1)
        if path.startswith("/files/library/")
        else unquote(path)
    )
    db = lib.db()
    if not db:
        raise ValueError("The reference index is unavailable.")
    try:
        doc = db.execute(
            "SELECT id, title, url FROM docs WHERE url=? AND kind='pdf'",
            (link,),
        ).fetchone()
        if not doc:
            raise ValueError(
                "This map or scan has no text to read. Please choose a different guide."
            )
        page = parse_qs(fragment).get("page", [""])[0]
        selected = int(page) if page.isdigit() and len(page) < 7 else 0
        keep = []

        def add(rows):
            for row in rows:
                if row["id"] not in keep:
                    keep.append(row["id"])

        def by_page(n):
            return db.execute(
                "SELECT id FROM chunks WHERE doc_id=? AND page=? ORDER BY seq LIMIT 3",
                (doc["id"], n),
            )

        if selected:
            add(by_page(selected))
            if not keep:
                raise ValueError(
                    "This page has no searchable text. Try a different page or the full guide."
                )
        else:
            terms = lib.terms_of(question)[:14]
            if terms:
                add(
                    db.execute(
                        """SELECT c.id FROM chunks c JOIN chunks_fts f ON f.rowid=c.id
                    WHERE c.doc_id=? AND chunks_fts MATCH ? ORDER BY bm25(chunks_fts,0,1) LIMIT 3""",
                        (doc["id"], lib.fts_query(terms, "or")),
                    )
                )
            add(
                db.execute(
                    "SELECT id FROM chunks WHERE doc_id=? ORDER BY seq LIMIT 3",
                    (doc["id"],),
                )
            )
        if not keep:
            raise ValueError("This PDF has no searchable text.")
        passages = []
        for i in keep[:3]:
            row = db.execute(
                "SELECT c.page,f.text FROM chunks c JOIN chunks_fts f ON c.id=f.rowid WHERE c.id=?",
                (i,),
            ).fetchone()
            url = lib.full_url(doc["url"], "pdf", row["page"])
            if not passages:
                first = url
            passages.append(
                f"[{doc['title']} p. {row['page']}]({url}) (library_read id doc:{i})\n{row['text'][:2500]}"
            )
        return doc["title"], first, "\n\n".join(passages)
    finally:
        db.close()


def _pin(params, facilities):
    try:
        lat, lon = float(params["lat"][0]), float(params["lon"][0])
    except (KeyError, IndexError, TypeError, ValueError):
        raise ValueError("Select a point on the map.")
    if not (-85 <= lat <= 85 and -180 <= lon <= 180):
        raise ValueError("The map point is out of range.")
    url = f"http://127.0.0.1:8081/?lat={lat}&lon={lon}&zoom=15"
    rows = []
    for ft in facilities:
        x, y = ft["geometry"]["coordinates"]
        a = (
            math.sin(math.radians(y - lat) / 2) ** 2
            + math.cos(math.radians(lat))
            * math.cos(math.radians(y))
            * math.sin(math.radians(x - lon) / 2) ** 2
        )
        miles = 7918 * math.asin(min(1, math.sqrt(a)))
        if miles > 12:
            continue
        p = ft["properties"]
        rows.append(
            (
                miles,
                {
                    "name": p["name"],
                    "address": p["address"],
                    "category": p["type"],
                    "miles": round(miles, 2),
                    "url": f"http://127.0.0.1:8081/?lat={y}&lon={x}&zoom=15",
                },
            )
        )
    rows.sort(key=lambda r: r[0])
    subset = [
        r for i, (_, r) in enumerate(rows) if i < 8 or r["category"] == "hospital"
    ]
    return (
        "Selected map pin",
        url,
        f"Pin at {lat}, {lon}. Selected offline directory entries by straight-line distance in miles. This list is incomplete. It cannot establish open roads, travel times, live availability or safe routes.\n"
        + json.dumps(subset, ensure_ascii=False),
    )


def resolve(context, question, facilities):
    raw = str(context.get("url", ""))
    if not raw or len(raw) > 3000:
        raise ValueError("Select a local reference.")
    u = urlsplit(urljoin("http://127.0.0.1:8095/", raw))
    path = unquote(u.path)
    if (
        u.scheme != "http"
        or u.hostname not in ("127.0.0.1", "localhost")
        or u.username
        or u.password
        or ".." in path.split("/")
        or "\\" in path
    ):
        raise ValueError("Choose a source inside the offline guide.")
    if (
        u.port == 8095
        and path.startswith("/files/library/")
        and path.lower().endswith(".pdf")
    ):
        return _pdf(u.path, u.fragment, question)
    if u.port == 8081 and path == "/":
        return _pin(parse_qs(u.query), facilities)
    parts = path.split("/", 3)
    if (
        u.port == 8080
        and len(parts) == 4
        and parts[1] == "content"
        and parts[2] in lib.kiwix_books()
        and parts[3]
    ):
        if path.lower().endswith(".pdf"):
            return _pdf(u.path, u.fragment, question)
        title, text, book = lib.kiwix_read(path)
        if not text.strip():
            raise ValueError("Open an article with readable text and try again.")
        body = lib.focus_text(text, question, 5400) if len(text) > 6500 else text
        return (
            title,
            lib.full_url(path),
            f"{book} · library_read id zim:{u.path}\n{text[:850]}\n{body}"
            if len(text) > 6500
            else body,
        )
    raise ValueError("Open an article, guide or map pin inside Plan Bee first.")

#!/usr/bin/env python3
"""Config-driven verification check against a running Plan Bee instance.

Pass --chat to exercise the local LLM, or --examples to test all homepage prompts.
"""

from __future__ import annotations

import argparse
import json
import time
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import quote, urlencode, urlsplit
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parent.parent
BASE = "http://127.0.0.1:8095"


def get(path: str):
    with urlopen(BASE + "/api/" + path, timeout=90) as r:
        return json.load(r)


class Questions(HTMLParser):
    def __init__(self):
        super().__init__()
        self.examples = []
        self.prompt = None

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == "button" and "data-example" in attrs:
            self.prompt = ""

    def handle_data(self, text):
        if self.prompt is not None:
            self.prompt += text

    def handle_endtag(self, tag):
        if tag == "button" and self.prompt is not None:
            self.examples.append(self.prompt.strip())
            self.prompt = None


def check_chat(prompt: str, *, session_id=None, messages=None, model=None):
    payload = {"messages": messages or [{"role": "user", "content": prompt}]}
    if session_id:
        payload["session_id"] = session_id
    if model:
        payload["model"] = model
    req = Request(
        BASE + "/api/chat",
        data=json.dumps(payload).encode(),
        headers={"Content-Type": "application/json"},
    )
    with urlopen(req, timeout=900) as response:
        events = [json.loads(line) for line in response]
    answer = ""
    meta = {}
    for e in events:
        if e["type"] == "delta":
            answer += e["text"]
        elif e["type"] == "reset":
            answer = ""
        elif e["type"] == "replace":
            answer = e["text"]
        elif e["type"] == "meta":
            meta = e
    print(prompt, answer, sep="\n")
    assert events[-1]["type"] == "done" and answer.strip(), events[-4:]
    assert "</think>" not in answer.lower() and "<think>" not in answer.lower(), answer
    searches = [
        i for i, e in enumerate(events)
        if e["type"] == "status" and e["text"].startswith("Searching for ")
    ]
    reads = [
        i for i, e in enumerate(events)
        if e["type"] == "source" and "/files/library/" in e.get("url", "")
    ]
    assert searches and reads and min(searches) < max(reads), events[:12]
    return answer, meta


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--chat", action="store_true", help="Run a live local-model chat check")
    ap.add_argument("--examples", action="store_true", help="Run live chats for each configured example prompt")
    opts = ap.parse_args()

    cfg = get("config")
    st_cfg = cfg.get("smoke_test") or {}
    contacts = cfg.get("contacts") or {}

    for _ in range(30):
        status = get("status")
        if status["maps"] or status["library"] or status["pdfs"]:
            break
        time.sleep(1)
    print("Status:", status)
    assert isinstance(get("chats")["chats"], list)

    files = get("references")["items"]
    assert len(files) == status["pdfs"], (len(files), status["pdfs"])

    sheet_name = contacts.get("sheet_filename") or "Emergency-contacts.pdf"
    sheet_url = "/files/library/local/" + quote(sheet_name)
    if any(f["url"] == sheet_url for f in files):
        with urlopen(Request(BASE + sheet_url, headers={"Range": "bytes=0-4"}), timeout=15) as r:
            assert r.status == 206 and r.read() == b"%PDF-"
        print("Verified printable contact sheet:", sheet_url)

    place_q = st_cfg.get("place_query") or cfg.get("location", {}).get("city") or ""
    if place_q and status["maps"]:
        res = get("find?" + urlencode({"scope": "places", "q": place_q, "offset": 0}))["results"]
        assert any("lat=" in r["url"] for r in res), res
        print("Verified offline place search for:", place_q)

    expected_hosps = set(st_cfg.get("expected_hospitals") or [])
    if expected_hosps:
        found = {p["name"] for p in get("places?q=hospital")["results"]}
        assert expected_hosps <= found, (expected_hosps, found)
        print("Verified local hospital overlay:", sorted(expected_hosps))

    if status["library"]:
        wiki = get("wiki?q=Earthquake")["results"]
        assert wiki and urlsplit(wiki[0]["url"]).path.startswith("/content/"), wiki
        print("Verified offline Wikipedia search.")

    if opts.chat:
        q = st_cfg.get("chat_question") or "The power is back. Can I refreeze salmon that still has ice crystals?"
        answer, meta = check_chat(q)
        for needle in st_cfg.get("chat_expect") or []:
            assert needle in answer, f"Expected {needle!r} in answer"
        cid = meta.get("chat_id")
        assert cid, meta
        urlopen(Request(BASE + "/api/chats/" + cid, method="DELETE"), timeout=15).close()
        print("Verified live local LLM chat + disk persistence.")

    if opts.examples:
        for ex in cfg.get("examples") or []:
            _, meta = check_chat(ex["prompt"])
            if meta.get("chat_id"):
                urlopen(Request(BASE + "/api/chats/" + meta["chat_id"], method="DELETE"), timeout=15).close()
        print("Verified all example prompts.")

    print("All checks passed.")


if __name__ == "__main__":
    main()

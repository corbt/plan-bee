#!/usr/bin/env python3
"""Install the pinned PDF.js fallback viewer into harness/ui/assets/pdf/.

This is a build step. The kit itself runs fully offline. Pass a local
pdfjs-dist-6.5.438.tgz path as the first argument to build without internet.
"""

import hashlib
import io
import sys
import tarfile
from pathlib import Path
from urllib.request import urlopen

ROOT = Path(__file__).resolve().parent.parent
BASE = ROOT / "harness/ui/assets/pdf"
URL = "https://registry.npmjs.org/pdfjs-dist/-/pdfjs-dist-6.5.438.tgz"
SHA256 = "7461aefcd27c4ef0dd76f9ca5760f09466eb6b3f934432670c12132e7b3d6faa"


def main():
    data = (
        Path(sys.argv[1]).read_bytes()
        if len(sys.argv) > 1
        else urlopen(URL, timeout=60).read()
    )
    if hashlib.sha256(data).hexdigest() != SHA256:
        raise ValueError("Unexpected PDF.js package digest")
    with tarfile.open(fileobj=io.BytesIO(data), mode="r:gz") as archive:
        for m in archive:
            if not m.isfile():
                continue
            rel = m.name.removeprefix("package/")
            if rel in (
                "build/pdf.min.mjs",
                "build/pdf.worker.min.mjs",
                "build/pdf.renderer.min.mjs",
            ):
                rel = Path(rel).name
            elif rel != "LICENSE" and not rel.startswith(
                ("cmaps/", "wasm/", "standard_fonts/")
            ):
                continue
            if rel in ("wasm/quickjs-eval.js", "wasm/quickjs-eval.wasm"):
                continue
            dest = BASE / rel
            if not dest.resolve().is_relative_to(BASE.resolve()):
                raise ValueError(rel)
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(archive.extractfile(m).read())
    print("Installed PDF.js fallback viewer to", BASE)


if __name__ == "__main__":
    main()

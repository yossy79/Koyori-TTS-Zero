# SPDX-License-Identifier: Apache-2.0
"""Explicit one-time setup of the optional PC-side Japanese front end."""

from pathlib import Path
import hashlib
import shutil
import tempfile
import urllib.request

ROOT = Path(__file__).resolve().parents[1]
ASSETS = ROOT / ".mecari"
BASE = (
    "https://huggingface.co/Yossy79/Koyori-TTS-Large/resolve/"
    "9f80654b5a17678cd4b09d59ffe369ed1485f114/"
)
HASHES = {
    "wrap.js": "fbe89a8e06d1f5d9e489d2cc743d406f877d68fb1ed5dcecf58fca666ed03bc9",
    "mecari_wasm_wrapper.wasm": "69c14d61eba02209a4a400afef22d891a5647f79cde2496fe0b2b48e3bcadc1e",
    "model.xz": "661a8400f6e15a846ba435a8cb00023c32d87fa724ef3b0850cb06c93bcef3d8",
}


def valid(file):
    return (
        file.is_file()
        and hashlib.sha256(file.read_bytes()).hexdigest() == HASHES[file.name]
    )


def installed():
    return bool(shutil.which("node")) and all(valid(ASSETS / f) for f in HASHES)


def main():
    if not shutil.which("node"):
        raise SystemExit("Install Node.js and add node to PATH first.")
    ASSETS.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=ASSETS) as temp:
        for name in HASHES:
            target = ASSETS / name
            if valid(target):
                continue
            print("Downloading", name)
            tmp = Path(temp) / name
            with (
                urllib.request.urlopen(BASE + name, timeout=90) as source,
                tmp.open("wb") as dest,
            ):
                shutil.copyfileobj(source, dest)
            if not valid(tmp):
                raise SystemExit(f"{name}: checksum mismatch. Not installed.")
            tmp.replace(target)
    from mecari import Reader

    with Reader() as reader:
        print("Mecari OK:", reader.convert("今日はいい天気ですね。"))


if __name__ == "__main__":
    main()

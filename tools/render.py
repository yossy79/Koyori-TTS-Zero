# SPDX-License-Identifier: Apache-2.0
"""Listen on a PC. Use the same phonetic input and synthesis as on the Uno."""

import argparse
import struct
import subprocess
import wave
from pathlib import Path

from build import HOST

PHONES = "I N U _ a b by ch d e f g gy h hy i j k ky m my n ny o p py q r ry s sh t ts u w y z".split()


def encode_phones(text):
    result = bytearray()
    for item in text.split():
        flag = 192 if item.endswith("^") else 64 if item.endswith("+") else 0
        base = item[:-1] if flag else item
        if base not in PHONES:
            raise ValueError("Unknown phone: " + item)
        result.append(PHONES.index(base) | flag)
    return bytes(result)


def render(text, phones=False):
    if not HOST.is_file():
        raise SystemExit("Run python tools/build.py host first.")
    data = encode_phones(text) if phones else text.encode("utf-8")
    if not 1 <= len(data) <= 511 or (
        not phones and any(x in data for x in (0, 10, 13))
    ):
        raise ValueError("Expected one reading, 1 to 511 bytes")
    args = [HOST, "--phones"] if phones else [HOST]
    proc = subprocess.run(args, input=data, capture_output=True)
    if proc.returncode:
        raise ValueError("Use phonetic kana or romaji. See docs/input.md.")
    return proc.stdout.lstrip(bytes([125]))


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("text")
    p.add_argument("-o", "--output", type=Path, default=Path("zero.wav"))
    p.add_argument("--phones", action="store_true", help="Space-separated phone tokens")
    args = p.parse_args()
    try:
        raw = render(args.text, args.phones)
    except ValueError as e:
        p.error(str(e))
    if not raw:
        p.error("No non-silent samples")
    with args.output.open("xb") as f, wave.open(f, "wb") as wav:
        wav.setparams((1, 2, 16000, 0, "NONE", "NONE"))
        # Expand each 8-bit PWM duty value to signed 16-bit PCM.
        wav.writeframes(b"".join(struct.pack("<h", (n - 125) * 256) for n in raw))
    print(f"{args.output} / {len(raw) / 16000:.3f} s")


if __name__ == "__main__":
    main()

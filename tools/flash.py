# SPDX-License-Identifier: Apache-2.0
"""Check the bundled Uno R3 image. Writing requires an explicit port and --write."""

import argparse
import hashlib
from pathlib import Path
import re
import subprocess

from build import REFERENCE, tool

SHA256 = "2a33ec6295173f9b31de9967a0eb6942a7989b62ada47b582c0ca38669f4e808"


def check_image():
    if hashlib.sha256(REFERENCE.read_bytes()).hexdigest() != SHA256:
        raise SystemExit("Unexpected firmware hash. Use the unmodified HEX.")
    print("Koyori-TTS Zero / Uno R3 / ATmega328P / SHA-256 OK")


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--port", help="e.g. COM4 or /dev/ttyACM0")
    p.add_argument("--bin", type=Path, help="Directory containing avrdude")
    p.add_argument("--config", type=Path, help="Path to avrdude.conf")
    p.add_argument("--write", action="store_true", help="Replace the current sketch")
    args = p.parse_args()
    check_image()
    if not args.write:
        print("Check only. No serial port was opened.")
        return
    if not args.port or not re.fullmatch(
        r"COM[0-9]+|/dev/(?:tty|cu)[\w.-]+", args.port
    ):
        p.error("Select the Uno R3 with --port.")
    exe = tool("avrdude", args.bin)
    conf = args.config or Path(exe).parents[1] / "etc/avrdude.conf"
    cmd = [exe]
    if args.config or conf.is_file():
        cmd.extend(["-C", str(conf.resolve())])
    # avrdude verifies Flash by default. Use a relative file name to avoid
    # drive-letter parsing in -U. No EEPROM, bootloader or fuse writes.
    cmd += [
        "-p",
        "atmega328p",
        "-c",
        "arduino",
        "-P",
        args.port,
        "-b",
        "115200",
        "-D",
        "-U",
        f"flash:w:{REFERENCE.name}:i",
    ]
    subprocess.run(cmd, check=True, cwd=REFERENCE.parent)


if __name__ == "__main__":
    main()

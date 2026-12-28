# SPDX-License-Identifier: Apache-2.0
"""Build Zero without accessing a serial port. Python 3.10+, no packages."""

import argparse
import hashlib
import os
from pathlib import Path
import shutil
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "build"
MODEL = ROOT / "speakers/koyori/model"
REFERENCE = ROOT / "firmware/koyori-zero-uno.hex"
HOST = OUT / ("zero-host.exe" if os.name == "nt" else "zero-host")
TOOLS = {"avr-gcc": "7.3.0-atmel3.6.1-arduino7", "avrdude": "8.0.0-arduino1"}


def tool(name, folder=None):
    """Prefer an explicit bin directory, then Arduino AVR Boards, then PATH."""
    exe = name + (".exe" if os.name == "nt" else "")
    if folder:
        return str(Path(folder).resolve() / exe)
    if sys.platform == "win32":
        home = (
            Path(os.environ.get("LOCALAPPDATA", Path.home() / "AppData/Local"))
            / "Arduino15"
        )
    elif sys.platform == "darwin":
        home = Path.home() / "Library/Arduino15"
    else:
        home = Path.home() / ".arduino15"
    base = home / "packages/arduino/tools"
    package = "avrdude" if name == "avrdude" else "avr-gcc"
    candidate = base / package / TOOLS[package] / "bin" / exe
    if candidate.is_file():
        return str(candidate)
    if path := shutil.which(name):
        return path
    raise SystemExit(f"{name} was not found. See docs/build.md.")


def host(cc):
    OUT.mkdir(exist_ok=True)
    subprocess.run(
        [
            cc,
            "-O2",
            "-std=gnu11",
            "-Wall",
            "-Werror",
            "-I",
            MODEL,
            ROOT / "src/zero.c",
            "-o",
            HOST,
        ],
        check=True,
    )
    print(HOST)


def avr(folder, verify):
    OUT.mkdir(exist_ok=True)

    def run(name, *args):
        return subprocess.check_output([tool("avr-" + name, folder), *args], cwd=OUT)

    print(run("gcc", "--version").decode().splitlines()[0])
    cpu = "-mmcu=atmega328p"
    run(
        "gcc",
        cpu,
        "-DF_CPU=16000000UL",
        "-Os",
        "-std=gnu11",
        "-Wall",
        "-Werror",
        "-ffunction-sections",
        "-fdata-sections",
        "-I",
        MODEL,
        "-c",
        ROOT / "src/zero.c",
        "-o",
        "zero.o",
    )
    run(
        "gcc",
        cpu,
        "-Wl,--gc-sections,--relax,-Map,zero.map",
        "zero.o",
        "-o",
        "zero.elf",
    )
    run("objcopy", "-O", "ihex", "-R", ".eeprom", "zero.elf", "zero.hex")
    (OUT / "symbols.txt").write_bytes(run("nm", "-S", "-n", "zero.elf"))
    size = run("size", "zero.elf").decode("ascii")
    text, data, bss = map(int, size.splitlines()[-1].split()[:3])
    print(f"Flash {text + data} / 32256 B, static SRAM {data + bss} / 2048 B")
    if text + data > 32256 or data + bss > 2048:
        raise SystemExit("Image does not fit Uno R3")
    payload = (OUT / "zero.hex").read_bytes()
    print("HEX SHA-256", hashlib.sha256(payload).hexdigest())
    if verify:
        if payload.splitlines() != REFERENCE.read_bytes().splitlines():
            raise SystemExit(
                "HEX differs from the tested firmware. Check the toolchain."
            )
        print("All Intel HEX records match the tested Uno firmware.")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("target", choices=["host", "avr", "all"], nargs="?", default="all")
    p.add_argument(
        "--bin", type=Path, help="Directory containing avr-gcc and avr-objcopy"
    )
    p.add_argument("--cc", default=os.environ.get("CC", "gcc"))
    p.add_argument(
        "--verify", action="store_true", help="Compare AVR output with bundled HEX"
    )
    args = p.parse_args()
    if args.target != "host":
        avr(args.bin, args.verify)
    if args.target != "avr":
        host(args.cc)

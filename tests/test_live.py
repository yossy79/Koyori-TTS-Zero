# SPDX-License-Identifier: Apache-2.0
"""Exercise the GUI and local reading converter. Do not open any physical port."""

import sys
import time
import subprocess
from pathlib import Path
import tkinter as tk

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from serial.tools import list_ports
from live import Console, SAMPLES, packet, installed
from build import HOST
from types import SimpleNamespace
from unittest.mock import patch


class Port:
    def __init__(self, *args, **kw):
        self.pending = [b"", b"RE", b"ADY\n"]
        self.is_open = True
        self.sent = []
        self._timeout = kw["timeout"]

    @property
    def timeout(self):
        return self._timeout

    @timeout.setter
    def timeout(self, value):
        raise AssertionError("Do not reconfigure the open serial port")

    def reset_input_buffer(self):
        pass

    def write(self, b):
        assert b.endswith(b"\n")
        self.sent.append(b[:-1])
        self.pending.extend([b"PLAY\n", b"", b"DO", b"NE\n", b"READY\n"])

    def readline(self):
        return self.pending.pop(0)

    def close(self):
        self.is_open = False


def wait():
    start = time.monotonic()
    while app.busy:
        win.update()
        assert time.monotonic() - start < 15
        time.sleep(0.025)
    assert app.status.cget("text").endswith("READY"), app.note.cget("text")
    assert app.note.cget("text").startswith("DONE")


if __name__ == "__main__":
    auto_test = installed()
    with (
        patch("serial.Serial", Port),
        patch.object(
            list_ports,
            "comports",
            lambda: [SimpleNamespace(device="MOCK", vid=0x2341, pid=0x0043)],
        ),
    ):
        win = tk.Tk()
        win.withdraw()
        app = Console(win)
        win.update_idletasks()
        for i, (_, text, direct) in enumerate(SAMPLES):
            for auto in (True, False) if auto_test else (False,):
                app.auto.set(auto)
                app.mode()
                app.fill(i)
                app.go.invoke()
                wait()
                buf = app.link.p.sent[-1]
                assert buf == app.wire.get().encode()
                r = subprocess.run([HOST], input=buf, capture_output=True, check=True)
                assert len(r.stdout) > 16000
                if not auto:
                    assert buf == direct.encode()
                if auto:
                    expected = [
                        "konnichiwa^,koyori^desu,kyo^owa|i^i|te^nkidesune.",
                        "i^ma,konobade^|shabe^qteimasu.",
                        "akamaki^gami,aomaki^gami,kimaki^gami.",
                    ]
                    assert buf == expected[i].encode()
                print(i, auto, len(buf), len(r.stdout))
        app.stop()
        for s in ("", "a\nb", "あ" * 171):
            try:
                packet(s)
            except ValueError:
                continue
            raise AssertionError(s)
        print("GUI mock OK")

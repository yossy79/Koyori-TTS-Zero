# SPDX-License-Identifier: Apache-2.0
"""Local Zero console. pyserial + Tk. Optional kanji via Mecari."""

from queue import Queue, Empty
from threading import Thread
import time
import serial
from serial.tools import list_ports
import tkinter as tk
from tkinter import ttk
from mecari import Reader
from setup_mecari import installed

UNO_IDS = {(0x2341, 0x0043), (0x2A03, 0x0043), (0x2341, 0x0001)}
SAMPLES = [
    (
        "あいさつ",
        "こんにちは、こよりです。今日はいい天気ですね。",
        "コンニチワ^、コヨリ^デス。キョ^ーワ|イー^|テ^ンキデスネ。",
    ),
    (
        "その場で合成",
        "今、この場でしゃべっています。",
        "いま、コノバデ|しゃべっていま^す。",
    ),
    (
        "早口言葉",
        "赤巻紙、青巻紙、黄巻紙。",
        "アカマキガミ、アオマキガミ、キマキガミ。",
    ),
]


def packet(s):
    s = s.strip()
    if not s or any(c in s for c in "\r\n\0") or not any(c.isalnum() for c in s):
        raise ValueError("1行の文を入力してください")
    b = s.encode("utf8")
    if len(b) > 511:
        raise ValueError("送信上限は511バイトです。文を分けてください")
    return b + b"\n"


class Link:
    def __init__(self, post):
        self.p = None
        self.mec = None
        self.post = post

    def close(self):
        if self.p is not None:
            self.p.close()
            self.p = None

    def receive(self, seconds=4):
        # Changing Serial.timeout on an open port calls SetCommState on Windows,
        # even for an unchanged value. Keep UART settings stable between lines.
        deadline = time.monotonic() + seconds
        buf = bytearray()
        while time.monotonic() < deadline:
            buf.extend(self.p.readline())
            if buf.endswith(b"\n"):
                return buf.decode("ascii", "replace").strip()
        raise TimeoutError("UNOから応答がありません。接続とポートを確認してください")

    def connect(self, name):
        if self.p is not None:
            return
        if not any(
            p.device == name and (p.vid, p.pid) in UNO_IDS
            for p in list_ports.comports()
        ):
            raise ValueError("UNO R3のポートを選択してください")
        self.post("status", "接続中")
        try:
            self.p = serial.Serial(name, 115200, timeout=0.25, write_timeout=1)
        except serial.SerialException as e:
            raise serial.SerialException(
                f"{name} を開けません。他のZero画面やシリアルモニターの接続を確認してください。"
            ) from e
        self.p.dtr = False
        time.sleep(0.2)
        self.p.reset_input_buffer()
        self.p.dtr = True
        if self.receive() != "READY":
            raise TimeoutError("Zeroシリアル版のREADYを確認できません")

    def send(self, name, text, auto):
        if auto:
            self.post("status", "読みを変換中")
            if self.mec is None:
                self.mec = Reader()
            text = self.mec.convert(text)
        b = packet(text)
        self.post("wire", text, len(b) - 1)
        self.connect(name)
        self.post("status", "送信中")
        start = time.perf_counter()
        self.p.write(b)
        code = self.receive()
        t = time.perf_counter()
        if code == "ERR":
            if self.receive() != "READY":
                raise TimeoutError("再接続してください")
            if auto:
                raise ValueError(
                    "ERR　UNOが送信した読みを受理できませんでした。画面の送信文字列を確認してください"
                )
            raise ValueError("ERR　発音どおりのかな・ローマ字で試してください")
        if code != "PLAY":
            raise TimeoutError("PLAYを確認できません　" + code)
        self.post("play", round(1000 * (t - start), 1), t)
        result = self.receive(240)
        duration = time.perf_counter() - t
        if result not in ("DONE", "UNDERRUN") or self.receive() != "READY":
            raise TimeoutError("再生完了を確認できません")
        self.post("done", result, duration)


BG = "#f2f5f3"
INK = "#162e30"
DIM = "#526c70"
TEAL = "#006c60"
MINT = "#d9f2e8"


class Console:
    def __init__(self, win):
        self.win = win
        self.busy = False
        self.playing = None
        self.events = Queue()
        self.link = Link(lambda *row: self.events.put(row))
        win.title("Koyori-TTS Zero  ·  Arduino UNO R3")
        win.configure(bg=BG)
        scale = max(1, win.winfo_fpixels("1i") / 96)
        win.geometry(f"{round(820 * scale)}x{round(565 * scale)}")
        win.minsize(round(740 * scale), round(545 * scale))
        win.option_add("*Font", "{Yu Gothic UI} 11")

        def label(master, text="", size=11, color=INK, bold=False, **kw):
            return tk.Label(
                master,
                text=text,
                bg=master.cget("bg"),
                fg=color,
                font=("Yu Gothic UI", size, "bold" if bold else "normal"),
                **kw,
            )

        def btn(parent, txt, fn, bg="white", fg=INK):
            return tk.Button(
                parent,
                text=txt,
                command=fn,
                relief="flat",
                bd=0,
                bg=bg,
                fg=fg,
                activebackground=MINT,
                activeforeground=INK,
                padx=13,
                pady=6,
                cursor="hand2",
            )

        top = tk.Frame(win, bg=INK, padx=26, pady=14)
        top.pack(fill="x")
        label(top, "Koyori  /  Zero", 19, "white", True).pack(side="left")
        label(top, "UNO R3    ·    16 kHz    ·    D9", 11, "#a7dbcc").pack(
            side="left", padx=22
        )
        self.status = label(top, "未接続", 12, MINT, True)
        self.status.pack(side="right")
        body = tk.Frame(win, bg=BG, padx=26, pady=16)
        body.pack(fill="both", expand=1)
        row = tk.Frame(body, bg=BG)
        row.pack(fill="x")
        self.port = ttk.Combobox(
            row, width=10, state="readonly", postcommand=self.refresh
        )
        self.refresh()
        self.port.pack(side="left")
        self.connection = btn(row, "接続", self.toggle)
        self.connection.pack(side="left", padx=8)
        label(row, "115200 bps", 10, DIM).pack(side="left")
        self.auto = tk.BooleanVar(value=installed())
        for value, txt in [(False, "読みを直接送る"), (True, "日本語を読み変換")]:
            tk.Radiobutton(
                row,
                text=txt,
                value=value,
                variable=self.auto,
                bg=BG,
                fg=INK,
                command=self.mode,
                activebackground=BG,
                selectcolor="white",
            ).pack(side="right", padx=3)
        label(body, "話す文", 12, INK, True).pack(anchor="w", pady=(14, 5))
        editor = tk.Frame(body, bg="white", padx=12, pady=9)
        editor.pack(fill="x")
        self.go = btn(editor, "▶  話す", self.send, TEAL, "white")
        self.go.pack(side="right", padx=(10, 0))
        self.entry = tk.Entry(
            editor,
            bg="white",
            fg=INK,
            font=("Yu Gothic UI", 15),
            borderwidth=0,
            insertbackground=TEAL,
        )
        self.entry.pack(fill="x", expand=1, side="left")
        self.entry.bind("<Return>", lambda e: self.send())
        ex = tk.Frame(body, bg=BG)
        ex.pack(fill="x", pady=(9, 10))
        for i, (title, _, _) in enumerate(SAMPLES):
            btn(ex, title, lambda i=i: self.fill(i)).pack(side="left", padx=(0, 7))
        label(ex, "Enter で送信", 10, DIM).pack(side="right")
        self.fill(1)
        stats = tk.Frame(body, bg="white", pady=10)
        stats.pack(fill="x")
        self.fields = []
        for i, k in enumerate(["送信開始 → PLAY", "再生時間", "送信した読み"]):
            stats.columnconfigure(i, weight=1, uniform="fields")
            label(stats, k, 10, DIM).grid(row=0, column=i)
            f = label(stats, "—", 19, TEAL, True)
            f.grid(row=1, column=i)
            self.fields.append(f)
        label(body, "UNO に送った文字列", 10, DIM).pack(anchor="w", pady=(11, 2))
        self.wire = tk.StringVar(value="—")
        tk.Entry(
            body,
            textvariable=self.wire,
            state="readonly",
            relief="flat",
            readonlybackground=BG,
            fg=INK,
            font=("Yu Gothic UI", 11),
        ).pack(fill="x")
        self.note = label(
            body,
            "シリアルモニターを閉じてから接続してください。接続時にUNOがリセットされます。",
            10,
            TEAL,
            True,
            anchor="w",
            justify="left",
            wraplength=675,
        )
        self.note.pack(anchor="w", pady=(8, 4))
        label(
            body,
            "話者 Koyori  ·  音声合成はUNOで実行  ·  計測値はUSB通信込み  ·  音声利用条件は speakers/koyori/NOTICE.md",
            10,
            DIM,
        ).pack(anchor="w")
        win.after(25, self.tick)
        win.protocol("WM_DELETE_WINDOW", self.stop)

    def refresh(self):
        values = [p.device for p in list_ports.comports() if (p.vid, p.pid) in UNO_IDS]
        self.port["values"] = values
        if self.port.get() not in values:
            self.port.set(values[0] if values else "")

    def fill(self, i):
        if self.busy:
            return
        self.entry.delete(0, "end")
        self.entry.insert(0, SAMPLES[i][1 if self.auto.get() else 2])
        self.entry.focus_set()
        self.entry.selection_range(0, "end")

    def mode(self):
        if self.busy:
            return
        for i, (_, txt, raw) in enumerate(SAMPLES):
            if self.entry.get() in [txt, raw]:
                self.fill(i)
                break
        self.note.config(
            text="漢字交じりの文を入力できます"
            if self.auto.get()
            else "発音どおりに入力します。 ^ はアクセント核の直後、 | は区切りです"
        )

    def run(self, fn):
        if self.busy:
            return
        self.busy = True
        self.go.config(state="disabled")
        self.connection.config(state="disabled")
        self.note.config(text="")
        self.playing = None

        def task():
            try:
                fn()
            except Exception as e:
                if (
                    not isinstance(e, ValueError)
                    or self.link.p
                    and not self.link.p.is_open
                ):
                    self.link.close()
                self.events.put(("error", str(e)))
            finally:
                self.events.put(("idle",))

        Thread(target=task, daemon=True).start()

    def toggle(self):
        port = self.port.get()
        self.run(self.link.close if self.link.p else lambda: self.link.connect(port))

    def send(self):
        if self.busy:
            return
        if not self.port.get():
            self.refresh()
        args = (self.port.get(), self.entry.get().strip(), self.auto.get())
        self.run(lambda: self.link.send(*args))

    def tick(self):
        try:
            while True:
                k, *v = self.events.get_nowait()
                if k == "status":
                    self.status.config(text=v[0])
                elif k == "wire":
                    self.wire.set(v[0])
                    self.fields[2].config(text=f"{v[1]} B")
                    for f in self.fields[:2]:
                        f.config(text="—")
                elif k == "play":
                    self.status.config(text="●  再生中")
                    self.playing = v[1]
                    self.fields[0].config(text=f"{v[0]:.1f} ms")
                elif k == "done":
                    self.playing = None
                    self.note.config(
                        text="DONE    再生が完了しました"
                        if v[0] == "DONE"
                        else "UNDERRUN    再生が途切れました"
                    )
                    self.fields[1].config(text=f"{v[1]:.2f} s")
                elif k == "error":
                    self.playing = None
                    self.note.config(text=v[0][:120])
                elif k == "idle":
                    self.busy = False
                    active = self.link.p is not None
                    self.go.config(state="normal")
                    self.port.config(state="disabled" if active else "readonly")
                    self.connection.config(
                        state="normal", text="切断" if active else "接続"
                    )
                    self.status.config(text="●  READY" if active else "未接続")
        except Empty:
            pass
        if self.playing:
            self.fields[1].config(text=f"{time.perf_counter() - self.playing:.2f} s")
        self.win.after(25, self.tick)

    def stop(self):
        self.link.close()
        if self.link.mec and not self.busy:
            self.link.mec.close()
        self.win.destroy()


def main():
    win = tk.Tk()
    Console(win)
    win.mainloop()


if __name__ == "__main__":
    main()

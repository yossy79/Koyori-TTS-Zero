# SPDX-License-Identifier: Apache-2.0
"""Adapted from Koyori-TTS Large. Only convert pronunciations to Zero text.
See third_party/mecari/NOTICE. No acoustic model inference takes place here.
"""

import json
import re
import subprocess
import unicodedata
from pathlib import Path

from setup_mecari import ASSETS, installed

ROWS = [
    "あいうえお",
    "かきくけこ",
    "がぎぐげご",
    "さしすせそ",
    "ざじずぜぞ",
    "たちつてと",
    "だぢづでど",
    "なにぬねの",
    "はひふへほ",
    "ばびぶべぼ",
    "ぱぴぷぺぽ",
    "まみむめも",
    "らりるれろ",
    "や ゆ よ",
    "わゐ ゑを",
]
SPECIAL = dict(し="sh", ち="ch", つ="ts", じ="j", ぢ="j", づ="z", ふ="f", を="")
PH = {}
for c, row in zip(
    ["", "k", "g", "s", "z", "t", "d", "n", "h", "b", "p", "m", "r", "y", "w"], ROWS
):
    for kana, vowel in zip(row, "aiueo"):
        if kana != " ":
            PH[kana] = list(filter(None, [SPECIAL.get(kana, c), vowel]))
PH.update({"っ": ["q"], "ん": ["N"], "ゔ": ["b", "u"], "ゎ": ["w", "a"]})
for small, full in zip("ぁぃぅぇぉゃゅょゕゖ", "あいうえおやゆよかけ"):
    PH[small] = PH[full]
for base, c in zip(
    "きぎしじちぢにひびぴみりてでふゔ",
    "ky gy sh j ch j ny hy by py my ry ch j f by".split(),
):
    for kana, vowel in zip("ゃゅょ", "auo"):
        PH[base + kana] = [c, vowel]
for base, c in zip(
    "うくぐしじちつてでとどふゔすずい", "w k g sh j ch ts t d t d f b s z y".split()
):
    for kana, vowel in zip("ぁぃぅぇぉ", "aiueo"):
        PH[base + kana] = [c, vowel]
PH.update({"くゎ": ["k", "a"], "ぐゎ": ["g", "a"]})


def moras(text):
    text = "".join(chr(ord(c) - 96) if "ァ" <= c <= "ヶ" else c for c in text)
    i = 0
    while i < len(text):
        pair = text[i : i + 2]
        m = pair if len(pair) == 2 and pair in PH else text[i]
        if m not in PH and m != "ー":
            raise ValueError(f"Unsupported Mecari pronunciation {m!r} in {text!r}")
        yield m
        i += len(m)


def encode(rows):
    groups = [[]]
    for _, pron, start, accent, has in rows:
        if not has:
            if pron.startswith("sil") and groups[-1]:
                groups.append([])
            continue
        if start or not groups[-1]:
            groups[-1].append([[], 0])
        phrase = groups[-1][-1]
        if accent:
            phrase[1] = len(phrase[0]) + accent
        phrase[0].extend(moras(pron))

    out = []
    for group in groups:
        last = None
        if not group:
            continue
        if out:
            out.append(",")
        for pos, (syllables, peak) in enumerate(group):
            if pos:
                out.append("|")
            peak = peak or len(syllables)
            if not 1 <= peak <= len(syllables):
                raise ValueError(
                    "読みのアクセントを判定できません。直接入力をお試しください"
                )
            for i, syllable in enumerate(syllables, 1):
                if syllable == "ー":
                    if last is None or last not in "aiueoN":
                        raise ValueError("長音の前に母音が必要です")
                    phones = [last]
                else:
                    phones = PH[syllable]
                if out and out[-1] == "N" and phones[0][0] in "yaeiou":
                    out.append("'")
                out.extend(phones)
                last = phones[-1]
                if i == peak:
                    out.append("^")
    if not out:
        raise ValueError("読みを推定できません。かなを直接入力してください")
    return "".join(out).replace("N", "n")


class Reader:
    def __init__(self):
        if not installed():
            raise RuntimeError(
                "漢字変換には Node.js と python tools/setup_mecari.py が必要です"
            )
        self.p = subprocess.Popen(
            ["node", str(Path(__file__).with_name("worker.cjs")), str(ASSETS)],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            text=True,
            encoding="utf8",
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
        if self.p.stdout.readline().strip() != "ready":
            self.close()
            raise RuntimeError("Mecari を起動できませんでした")

    def convert(self, text):
        chunks = []
        for part in re.split(r"[。！？!?\n]+", unicodedata.normalize("NFC", text)):
            if not part.strip():
                continue
            self.p.stdin.write(json.dumps(part) + "\n")
            self.p.stdin.flush()
            line = self.p.stdout.readline()
            if not line:
                raise RuntimeError(
                    "Mecari が終了しました。入力画面を開き直してください"
                )
            rows = json.loads(line)
            if isinstance(rows, dict):
                raise ValueError(rows["error"])
            chunks.append(encode(rows))
        return ",".join(chunks) + "."

    def close(self):
        try:
            self.p.stdin.close()
            self.p.wait(timeout=3)
        except (BrokenPipeError, subprocess.TimeoutExpired):
            self.p.kill()
            self.p.wait()
        finally:
            self.p.stdout.close()

    def __enter__(self):
        return self

    def __exit__(self, *args):
        self.close()

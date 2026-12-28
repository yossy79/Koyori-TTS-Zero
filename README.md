# Koyori-TTS Zero

**Arduino Uno R3 に文字を送ると、こよりがその場で話します。**

8ビット・16 MHz の ATmega328P で動く日本語音声合成エンジンです。Koyori-TTS Large が学習した発声の動きを、音素の前後関係で選べる表に移しました。「Zero」は、音声合成時のニューラルネットワーク推論が **0 回** という意味です。

[配線図](docs/speaker.svg) · [ビルド済み HEX](firmware/koyori-zero-uno.hex) · [入力の書き方](docs/input.md) · [仕組みと実測値](docs/design.md) · [利用条件](LICENSING.md)

| 項目 | Uno R3 版 |
| --- | --- |
| 音声 | 16 kHz モノラル、D9 から 64 kHz PWM |
| Flash | 32,234 / 32,256 B（話者データ・文字変換・通信・出力込み） |
| SRAM | 静的 1,189 B、スタック込みで最大 1,273 B をシミュレータで観測 |
| 実機の応答 | 改行を送ってから `PLAY` を受け取るまで 32〜38 ms（3文、USB通信込み） |
| 入力 | ひらがな・カタカナ・ローマ字。漢字の読み変換はPCのオプション |

音声は数ミリ秒ずつ生成しながら再生します。Uno に渡すのは文字列だけです。録音データ、外部メモリ、ネットワーク接続は使いません。

## Uno R3 で試す

**対象は ATmega328P 搭載の Uno R3 です。** Uno R4 用ではありません。タイマーとシリアルを直接使う単独のファームウェアで、書き込むと現在のスケッチが置き換わります。

1. [リポジトリを ZIP でダウンロード](https://github.com/yossy79/Koyori-TTS-Zero/archive/refs/heads/main.zip)して展開します。Arduino IDE のボードマネージャーで Arduino AVR Boards をインストールし、Uno のポート名を確認します。
2. 電源を切ってから、[音声出力回路](docs/hardware.md)を配線します。**8 Ω スピーカーを D9 に直結しないでください。**
3. USB を接続し、シリアルモニターを閉じます。Python 3.10 以降で、展開したフォルダーから以下を実行します。

```sh
python tools/flash.py
python tools/flash.py --port COM4 --write
```

1行目は同梱 HEX の照合だけです。2行目の `COM4` を自分のポート名に置き換えてください。書き込みには Arduino AVR Boards 付属の AVRDUDE を使います。[ツールが見つからない場合](docs/build.md)

4. シリアルモニターを **115200 bps、改行あり** で開きます。`READY` が出たら、次の例を1行ずつ送ってください。

```text
こより^です。
いま、コノバデ|しゃべっていま^す。
kyo^owa|ii^|te^nkidesune.
```

`PLAY` で再生が始まり、`DONE` の後に `READY` が出たら次の文を送れます。1行は UTF-8 で 511 バイトまで。発話中は次の入力を受け付けません。

`^` はアクセントの核の直後、`|` は休止を挟まない区切りです。記号は省略できます。[かな・ローマ字の例とエラーの対処](docs/input.md)

## 漢字交じりの文を送る

付属の入力画面 **Zero Live** では、実際に送った読み、送信から応答までの時間、再生時間を表示します。PC側で漢字を読みに直す場合は Node.js と Mecari を使います。

```sh
python -m pip install -r requirements.txt
python tools/setup_mecari.py
python tools/live.py
```

かな・ローマ字だけなら2行目と Node.js は不要です。初回の読み変換用ファイル取得後はオフラインで使えます。シリアルモニターは閉じてください。[詳しい手順](docs/input.md)

## PC だけで試す

GCC と Python があれば、同じC言語の発声器で WAV を作れます。Arduino は不要です。

```sh
python tools/build.py host
python tools/render.py "こんにちわ、こより^です。" -o hello.wav
```

[音素列からの合成・AVR ビルド・テスト](docs/build.md)

## どうやって話すのか

「か」の /k/ の後に「あ」が来るときと「き」の /k/ の後に「い」が来るときでは、音の移り変わりが違います。Zero では前後の音素を使って決定木をたどり、1音素につき5時点の発声動作を選びます。声帯の振動に相当する周期成分と、息や摩擦音の非周期成分を別々に重ねます。

[Koyori-TTS Pico](https://github.com/yossy79/Koyori-TTS-Pico) は996バイトのニューラル音声モデルを使います。Zero は話者制御表に28,283バイトを割り当て、16 kHzで直接合成します。実装にあたっては ksasao さんの [Arduino 移植版](https://github.com/ksasao/koyori-tts-pico-for-arduino) と [MSX 移植版](https://github.com/ksasao/koyori-tts-pico-for-msx) を参考にしました。

## ライセンス

| 対象 | 条件 |
| --- | --- |
| 自作コード | [Apache-2.0](LICENSE)・[NOTICE](NOTICE) |
| 自作の解説・測定資料・配線図 | [CC BY 4.0](LICENSING.md) |
| 話者データと HEX 内のモデル部分 | [Koyori Model License 2.0](LICENSE-model.md)・[話者規約](speakers/koyori/NOTICE.md) |
| Koyori の生成音声 | [Koyori Voice Terms 1.0](speakers/koyori/NOTICE.md) |

HEX を製品に組み込む場合も、[利用条件](LICENSING.md)と[第三者の権利表示](THIRD_PARTY_NOTICES.md)をご確認ください。話者の由来と制限は[モデルカード](speakers/koyori/MODEL_CARD.md)にまとめています。

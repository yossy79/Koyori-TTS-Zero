# ビルドと検証

[トップへ](../README.md) · [入力仕様](input.md)

すべてリポジトリのルートで実行します。Python 3.10 以降を使用します。環境に合わせて `python` を `python3` に読み替えてください。

## ファームウェアを書き込む

ビルド済みの [koyori-zero-uno.hex](../firmware/koyori-zero-uno.hex) が使えます。Arduino IDE のボードマネージャーで Arduino AVR Boards をインストールしてください。動作確認時の構成は Arduino AVR Boards 1.8.7、AVRDUDE 8.0.0-arduino1 です。

```sh
python tools/flash.py
python tools/flash.py --port COM4 --write
```

最初のコマンドで SHA-256 を検証します。2行目は既存スケッチを上書きします。必要なスケッチを保管し、ボードとポートを確認して実行してください。Linuxでは `/dev/ttyACM0`、macOSでは `/dev/cu.usbmodem...` など環境で異なります。書き込み後に AVRDUDE が照合します。自動バックアップは行いません。

AVRDUDE が見つからない場合は `--bin` に実行ファイルのあるディレクトリ、必要なら `--config` に `avrdude.conf` を指定します。例として Windows の標準配置は `%LOCALAPPDATA%\Arduino15\packages\arduino\tools\avrdude\8.0.0-arduino1\bin` です。

## ソースからのビルド

```sh
python tools/build.py avr --verify
```

付属の AVR GCC 7.3.0（7.3.0-atmel3.6.1-arduino7）か PATH 上の AVR GCC を使います。別の場所にある場合は `--bin` に `avr-gcc` のあるディレクトリを指定します。プログラムは Arduino コアを使用しません。[src/zero.c](../src/zero.c) がエントリーポイントです。

生成物は `build/zero.hex`、`build/zero.elf`、`build/zero.map`、`build/symbols.txt` です。`--verify` は各 HEX レコードが配布版と一致することを確認します。最適化設定やツールの違いで容量とバイナリが変わることがあります。ビルドは USB ポートを開きません。`flash.py` は検証済みの同梱 HEX 専用です。

## PCでの試聴と音素指定

ホスト側では通常の GCC を使います。必要に応じて `--cc` を指定します。

```sh
python tools/build.py host
python tools/render.py "こより^です。" -o kana.wav
python tools/render.py --phones "_ k o y+ o+ r^ i^ d e s u _" -o phones.wav
python tests/test_host.py
```

WAV は16 kHz、モノラル、16ビットの容器に PWM 更新値を拡大して格納します。スピーカーの録音ではありません。既存のファイルは上書きしません。

`--phones` はPC用の音素入力で、空白で区切り、`_` で休止、`+` で高音、`^` でアクセント核を表します。[音素一覧](../tools/render.py)の `I` と `U` は内部で `i` と `u` に統合します。Uno のシリアル入力には [読み](input.md) を送ってください。

## 実機を使わない検証

```sh
python tools/build.py all --verify
python tests/test_host.py
node tests/avr.mjs
```

Node.js で[命令シミュレータ](../third_party/avrsim/)を実行します。18入力をリセットなしで送り、正常11件の全標本がPC版と一致すること、異常7件で音声を出さずに復帰することを検査します。シリアル受信はポーリングでモデル化しており、USBドライバーの挙動は含みません。

入力画面は、Tk が利用できるデスクトップで `python -m pip install -r requirements.txt`、`python tests/test_live.py` の順に実行すると模擬通信で検査できます。Mecari 導入済みなら自動変換も対象に加わります。

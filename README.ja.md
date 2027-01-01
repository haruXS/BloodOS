# BloodOS

[English](README.md)

![QEMU 上の BloodOS v0.6 デスクトップ](docs/images/desktop.png)

**[Blood 0.0.26](https://github.com/anomalyco/blood)** でカーネルとユーザーシェルを作る、x86-64 UEFI 向けの実験 OS です。**v0.9** は BloodFS の PCM16 WAV ファイルをシェルと Files から再生できます。オプトインの QEMU AC97 出力と Sound ウィンドウも利用できます。E1000 ネットワーク、容量制限付き HTTP クライアント、Web ウィンドウも利用できます。独自のデスクトップ、Files、限定的な日本語入力を備えた Editor、ユーザーシェルに接続する Terminal も利用できます。永続 BloodFS と対応 ELF の実行も利用できます。

UEFI ローダーは独自の C、ハードウェア境界はアセンブリです。既存 OS カーネル、libc、Blood のホスト用ランタイムはリンクしません。公式 Blood コンパイラはホストで実行し、freestanding adapter が到達可能な LLVM IR を検査してホスト依存を拒否します。

## ビルドと起動

Debian 13 (trixie) の x86-64 Linux、Python 3、GNU make、curl、tar、sha256sum、apt-get、dpkg-deb が必要です。公式 Blood バイナリには Haswell / Zen 相当以降の CPU が必要です。初回はネットワークと空き容量、画面試験には Pillow が必要です。チェックアウトのルートで実行します。

```sh
./scripts/setup-tools.sh
make
make run
```

ツールはホスト全体へインストールせず `/tmp/blood-tools/root` に展開します。Blood は `/tmp/blood-toolchain` に取得し、固定 SHA-256 を確認します。保存先の変更は[詳細手順](docs/history-and-advanced.ja.md)を参照してください。

既定の QEMU はソフトウェアエミュレーション、256 MiB、ネットワークなしです。シリアル端末または対応キーボードから `blood>` に入力します。終了は端末で Ctrl-C。`halt` はゲストだけを停止します。

```text
help
cpuinfo
meminfo
apps
run hello
userbench
smpbench
```

## デスクトップ

```sh
make run-desktop
```

VNC ビューアーで **127.0.0.1:5901** に接続します。既定ではループバックだけで待受け、QEMU の USB キーボードとマウスを接続し、GUI を自動起動します。VNC に認証と暗号化はないため、外部へ公開しないでください。GTK 対応ホストでは `QEMU_DISPLAY=gtk make run-desktop` でローカルウィンドウを使用できます。通常の `make run` は引き続きシリアル操作です。シェルで `desktop` と入力すると GUI に入り、Escape でコンソールへ戻ります。

ウィンドウをクリックするとフォーカスし、タイトルバーをドラッグすると移動します。`_` は最小化、`X` は閉じる操作で、ドックのアイコンから再表示できます。Files は項目を一回クリックして開き、UP または Backspace で親へ戻ります。Terminal は既存の ring-3 ユーザーシェルを使用します。描画、ウィンドウ管理、Files、Editor はカーネルモードで動作し、分離されたユーザープロセスではありません。

Editor は末尾への追記と UTF-8 一文字単位の Backspace に対応します。Save / Reload / New / パス欄、または Ctrl-S / Ctrl-O / Ctrl-N / Ctrl-L を使います。ASCII 絶対パスを入力し Enter で確定します。未保存の文書を破棄する New / Reload は再操作が必要で、別の既存パスへの上書きは拒否します。JP ON は限定的なローマ字→ひらがな変換です（例: `konnichiha` → `こんにちは`）。漢字変換、汎用 IME、全 Unicode フォント、選択、取り消し、クリップボード、任意位置へのカーソル移動はありません。未対応文字は代替枠で表示し、保存済み UTF-8 バイトは保持します。[詳細と安全上の制約](docs/desktop.md)も参照してください。

GUI 文書を永続化するには `build/` の外にデータディスクを作り、同じ画像を次回も接続します。

```sh
python3 scripts/make-data.py "$PWD/../BloodOS-my-data.img"
DATA_IMAGE="$PWD/../BloodOS-my-data.img" make run-desktop
```

`DATA_IMAGE` なしではメモリー内のメモ帳となり、Save はディスクが必要と表示します。保存した文書は次回起動後に Files から開きます。一つの書込み可能イメージを複数のゲストで同時使用しないでください。

## ローカル HTTP と Web を試す

![QEMU 上の BloodOS v0.7 Web](docs/images/web.png)

ホストの端末でループバック専用のデモサーバーを起動します。

```sh
python3 scripts/test-web.py --serve
```

別の端末で起動します。保存には専用 BloodFS データイメージが必要です。

```sh
BLOOD_NET=1 make run-desktop
# 保存する場合: DATA_IMAGE="$PWD/../BloodOS-my-data.img" BLOOD_NET=1 make run-desktop
```

Terminal で `net on` を実行し、Web を開き、`http://10.0.2.2:8000/` を入力して Enter を押します。ホスト側 URL は `http://127.0.0.1:8000/` ですが、ゲスト側では QEMU のホストゲートウェイ `10.0.2.2` を使います。`BLOOD_NET=1` は NIC を接続する指定です。ゲストは `net on` までオフラインです。既定では NIC 自体を接続しません。Ctrl-L でアドレス編集、Reload、直前のページへの Back、最初のリンクへの移動、`j` / `k` でスクロールできます。Save は BloodFS の新規 `/download.html` に保存し、既存ファイルは上書きしません。

シリアルシェルでも `netinfo`、`net on`、`net off`、`get http://10.0.2.2:8000/`、`download http://10.0.2.2:8000/ /page.html` を使えます。信頼できるローカルデモだけで試してください。ネットワークと Web は実験的なカーネル内で動作します。HTTP は平文、HTTPS は明示的に拒否します。JavaScript、CSS レイアウト、画像、フォーム、Cookie、汎用ブラウザー互換性はありません。[設定、試験、制限](docs/network.md)を参照してください。

## 音声と Sound を試す

```sh
BLOOD_AUDIO=1 make run-desktop
# シリアルシェルを使う場合: BLOOD_AUDIO=1 make run
```

上部の Sound またはドックのスピーカーアイコンから開きます。音量バー、Mute / Unmute、Test sound を操作できます。Files で `.wav` をクリックすると再生し、Play WAV (P) または P で再再生できます。シェルでは `audio play /file.wav`、`audio info`、`audio test`、`audio volume 0..100`、`audio mute`、`audio unmute` を使います。テストは独自の250ミリ秒の校正用トーンで、音量とミュートを反映します。設定は起動時に初期化されます。

音声は既定で無効です。上記の指定で QEMU 専用ドライバーをビルド時に有効化し、起動時に AC97 を接続します。出力はホストのスピーカーではなく `build/audio.wav` に保存します。QEMU を終了して WAV を確定した後、ホストのプレーヤーで再生してください。`BLOOD_AUDIO_WAV=/absolute/path/test.wav` で保存先を変更できます。対応デバイスがなくても Sound は開け、利用不可と表示します。WAV は非圧縮 PCM16、モノラル／ステレオ、8000〜48000 Hz、ヘッダー込み32768バイトまでです。再生中は呼び出したシェルやデスクトップが停止します（8 kHz モノラルで最大約2秒）。MP3、圧縮 WAV、録音、ストリーミング、プレイリスト、実機の音声には対応しません。ホスト側の変換と新規データディスクの作成例はリンク先にあります。[設定、試験、制限（英語）](docs/audio.md)を参照してください。

## 永続ストレージを試す

ビルド後に専用データイメージを作成します。既存ファイルは上書きしません。

```sh
python3 scripts/make-data.py build/my-data.img
DATA_IMAGE="$PWD/build/my-data.img" ./scripts/run-qemu.sh
```

```text
ls /
cat /readme
mkdir /notes
write /notes/hello persistent text
cat /notes/hello
run /bin/hello
```

データイメージへの変更は再起動後も残ります。`make clean` は `build/` とこの例のデータイメージを削除します。大切なイメージは `build/` の外に保存し、バックアップしてください。`DATA_IMAGE` を省略すると永続ディスクは接続しません。絶対パスは BloodFS、`cat note` と `write note ...` は揮発 RAMFS を選択します。`run hello` は組込みアプリ、`run /bin/hello` はディスクのアプリです。

## 検証

```sh
make audit
make test
make test-user
make test-storage
make test-desktop
make test-http
make test-web
make test-dns
make test-download
make test-audio
make test-wav
make test-wav-gui
python3 scripts/test-storage-recovery.py
```

依存と IR の監査、UEFI 起動、ユーザー保護、永続化、回復を検証します。ストレージ試験は一時ディスクを使い、ログは `build/logs/` に保存します。SMP、プロセス分離、ELF、USB HID、カーソル、APIC、高メモリの追加試験は[検証履歴](docs/history-and-advanced.ja.md)を参照してください。監査とエミュレーター試験は安全性や実機互換性の証明ではありません。

## 範囲と制限

ACPI CPU 検出、AP 起動と並列ジョブ、物理ページ管理、プロセス別アドレス空間、タイマーによるユーザーコンテキスト切替、`int 0x80` システムコールを実装しています。対応する静的 ELF を限定されたプロセススロットで実行します。GOP デスクトップは実験段階です。既定1280×800、最大1920×1200の固定サイズ、組込み五ウィンドウで、汎用 GUI アプリ ABI はありません。

BloodFS は最大60項目、ファイル32 KiB、ASCII絶対パス95バイトです。チェックサムと二世代のメタデータを使い、回復時に最新変更が失われる場合があります。チェックサムは改ざん防止ではありません。認証、権限、汎用 POSIX 環境、TLS、任意の Linux ELF には対応しません。分離境界は実験段階で、不信な第三者プログラムの実行には適しません。

NVMe と USB は限定実装で QEMU 上の検証です。実機、電源断耐性、一般的なコントローラー互換性は未確認です。既定 xHCI は QEMU 向けで、Intel オプションは実験的です。起動イメージとデータイメージは別です。USB へのイメージ書き込みは対象ディスクを消去するため、先に [USB の注意事項](docs/history-and-advanced.ja.md)を確認してください。プロジェクトの生成スクリプトはホストのブロックデバイスに書き込みません。

## ドキュメント

- [音声と Sound（英語）](docs/audio.md)
- [ネットワークと Web](docs/network.md)
- [UEFI ローダー](boot/README.md)
- [freestanding ツールチェーン](toolchain/README.md)
- [スクリプト](scripts/README.md)・[BloodFS と回復](scripts/BLOODFS.md)
- [xHCI の対応範囲](kernel/XHCI.md)
- [詳細設定・v0.2〜v0.6 検証履歴](docs/history-and-advanced.ja.md)

Blood はハッシュ固定、LLVM はメジャー版固定ですが、Debian の取得先はスナップショット固定ではなく、将来のバイト単位の再現性は保証しません。QEMU のベンチマークはエミュレーターの観測値です。

## ライセンス

BloodOS は [MIT License](LICENSE) です（© 2026 BloodOS contributors）。Blood などの第三者に関する表記は [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md)、貢献方法は [CONTRIBUTING.md](CONTRIBUTING.md) を参照してください。

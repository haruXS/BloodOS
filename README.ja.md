# BloodOS

[English](README.md)

![QEMU 上の BloodOS 起動とシェル](docs/images/bloodos.png)

**[Blood 0.0.25](https://github.com/anomalyco/blood)** でカーネルとユーザーシェルを作る、x86-64 UEFI 向けの実験 OS です。**v0.5** は専用 NVMe データディスク、永続 BloodFS、ディスク上の対応 ELF アプリの実行を追加しています。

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
python3 scripts/test-storage-recovery.py
```

依存と IR の監査、UEFI 起動、ユーザー保護、永続化、回復を検証します。ストレージ試験は一時ディスクを使い、ログは `build/logs/` に保存します。SMP、プロセス分離、ELF、USB HID、カーソル、APIC、高メモリの追加試験は[検証履歴](docs/history-and-advanced.ja.md)を参照してください。監査とエミュレーター試験は安全性や実機互換性の証明ではありません。

## 範囲と制限

ACPI CPU 検出、AP 起動と並列ジョブ、物理ページ管理、プロセス別アドレス空間、タイマーによるユーザーコンテキスト切替、`int 0x80` システムコールを実装しています。対応する静的 ELF を限定されたプロセススロットで実行します。GOP の文字画面と相対マウスカーソルはデスクトップ環境ではありません。

BloodFS は最大60項目、ファイル32 KiB、ASCII絶対パス95バイトです。チェックサムと二世代のメタデータを使い、回復時に最新変更が失われる場合があります。チェックサムは改ざん防止ではありません。認証、権限、汎用 POSIX 環境、ネットワーク、任意の Linux ELF には対応しません。分離境界は実験段階で、不信な第三者プログラムの実行には適しません。

NVMe と USB は限定実装で QEMU 上の検証です。実機、電源断耐性、一般的なコントローラー互換性は未確認です。既定 xHCI は QEMU 向けで、Intel オプションは実験的です。起動イメージとデータイメージは別です。USB へのイメージ書き込みは対象ディスクを消去するため、先に [USB の注意事項](docs/history-and-advanced.ja.md)を確認してください。プロジェクトの生成スクリプトはホストのブロックデバイスに書き込みません。

## ドキュメント

- [UEFI ローダー](boot/README.md)
- [freestanding ツールチェーン](toolchain/README.md)
- [スクリプト](scripts/README.md)・[BloodFS と回復](scripts/BLOODFS.md)
- [xHCI の対応範囲](kernel/XHCI.md)
- [詳細設定・v0.2〜v0.5 検証履歴](docs/history-and-advanced.ja.md)

Blood はハッシュ固定、LLVM はメジャー版固定ですが、Debian の取得先はスナップショット固定ではなく、将来のバイト単位の再現性は保証しません。QEMU のベンチマークはエミュレーターの観測値です。

## ライセンス

BloodOS は [MIT License](LICENSE) です（© 2026 BloodOS contributors）。Blood などの第三者に関する表記は [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md)、貢献方法は [CONTRIBUTING.md](CONTRIBUTING.md) を参照してください。

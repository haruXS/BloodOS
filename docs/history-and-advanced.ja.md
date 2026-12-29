# BloodOS

Blood 0.0.25 でカーネルとユーザーシェルを作る、x86-64 UEFI 向けの実験 OS です。既存 OS カーネル、libc、Blood のホスト用ランタイムはリンクしません。UEFI ローダーはプロジェクト独自の C、CPU・割込み・入出力の境界は独自のアセンブリです。「全コードが Blood」という意味ではありません。

Blood コンパイラ自体は公式リリースを利用するホスト側のビルドツールです。公式コンパイラが出力する LLVM IR から到達可能な関数を抽出し、独自の [freestanding adapter](../toolchain/freestanding.py) がホスト依存を拒否します。コンパイラ、LLVM、QEMU、OVMF は OS イメージに同梱しません。境界の詳細は [toolchain/README.md](../toolchain/README.md) と [boot/README.md](../boot/README.md) を参照してください。

## ビルド・起動

Linux x86-64（Debian 系）、Python 3（画面検証には Pillow）、GNU make、curl、tar、sha256sum、apt-get、dpkg-deb が必要です。公式 Blood バイナリの実行には Haswell / Zen 以降相当のホスト CPU が必要です。初回はネットワーク接続とホストツール用の空き容量が必要です。

```sh
./scripts/setup-tools.sh
make
make run
```

ツールはホストへインストールせず `/tmp/blood-tools/root` に展開します。Blood コンパイラはビルド時に `/tmp/blood-toolchain` へ取得し、固定 SHA-256 を検証します。別の場所を使う場合は `BLOOD_TOOL_CACHE`（取得先）、`TOOLS`（make のツールルート）、`BLOOD_TOOLS`（起動用ルート）、`BLOOD_TOOLCHAIN` を設定します。`/tmp` が消えた場合は取得手順から再実行してください。

```sh
CPUS=8 ./scripts/run-qemu.sh
make clean
make
```

配布用の単体 FAT ESP は `./scripts/make-image.sh` で生成できます。既存イメージの起動には `ESP_IMAGE=/absolute/path/BloodOS-esp.img ./scripts/run-qemu.sh` を使います。イメージは各起動時に一時コピーされます。

QEMU は `q35`、`-cpu max`、256 MiB、ネットワークなし、ソフトウェアエミュレーションで動作します。GOP 画面とシリアルコンソールへ表示し、端末のシリアル入力または PS/2 互換キーボードで `blood>` に入力します。各実行で一時 FAT イメージと OVMF 変数領域を作ります。終了は端末で Ctrl-C。`halt` はゲストの停止状態を表示するコマンドで、QEMU プロセス自体は終了しません。

## 検証

```sh
make audit
make test
make test-user
./scripts/test-boot.sh 1 2 4 8 16 32
```

`audit` は ELF の未解決シンボル、動的ライブラリ依存、ホスト用ランタイム名、ユーザー IR のハードウェア境界、アダプターの拒否動作を確認します。これはコードの完全な安全性証明ではありません。`test` は実際の UEFI 起動、ACPI CPU 数、AP 起動、シェルコマンド、終了表示を確認します。`test-user` は CPL3 シェル、システムコールの引数境界、カーネル読み取り・コード書き込み・ポート I/O の保護例外を確認します。ログは `build/logs/` に残ります。多 CPU の TCG 実行は遅く、`BOOT_TIMEOUT` で各構成の期限を変更できます。

## 現在の範囲と制限

UEFI ExitBootServices、独自ページテーブル、UEFI メモリマップ由来の物理ページ管理、ACPI MADT の CPU 検出、INIT/SIPI による AP 起動、AP への並列整数ジョブ、シリアルシェル、CPL3 と `int 0x80` のシステムコールを実装しています。BSP の LAPIC タイマーによるユーザーコンテキスト切替と、プロセス別 CR3 / ユーザーページを実装しています。`help`、`cpuinfo`、`meminfo`、`smpbench`、`ticks`、`ps` で状態を確認できます。

RAMFS は固定の `note` ファイル一つ（最大 4096 バイト）を保持し、`ls`、`cat`、`write` で操作できます。再起動で内容は失われます。v0.5 は専用 NVMe データディスク上の BloodFS と、そこからの制限付き ELF 実行に対応します。汎用ディスク形式、ネットワーク、資格情報、完全な仮想メモリ回収はありません。AP は固定ユーザージョブとカーネルのジョブを実行します。システムコール中はタイマーによるプリエンプションを行いません。固定マッピングを前提にしたポインター検査であり、第三者の不信なプログラムを安全に実行するための完成した境界ではありません。実機や各種ファームウェアへの対応は未検証です。

v0.2 は xAPIC と x2APIC、MADT type 0 / 9 の検出に対応します。高メモリ対応は 512 GiB 未満の物理アドレスを対象にしますが、実機互換性や最大容量での動作保証ではありません。詳細な確認結果は下記を参照してください。

ソースと手順からクリーンビルドできますが、Debian ツールの取得先はスナップショット固定ではありません。Blood の取得物はハッシュ固定、LLVM はメジャー版固定です。将来もバイト単位で同一のビルドを保証するものではありません。QEMU のベンチマーク値はエミュレーター上の観測値で、実機性能を示しません。

## v0.2 USB と実機確認

`make usb-image` は `build/BloodOS-usb.img` に 128 MiB の GPT ディスクイメージを作ります。UEFI 用 FAT32 ESP と標準パス `EFI/BOOT/BOOTX64.EFI` を含みます。`make test-usb` は GPT の主・副ヘッダーとテーブルの CRC を検査し、QEMU xHCI USB ストレージとして実際に起動します。

配布ファイルの SHA256SUMS を `sha256sum -c SHA256SUMS` で検証してください。USB への書き込みを行う場合は、対象 USB の型番・容量・シリアルとマウント状態を確認し、必要なデータを退避してください。ディスクイメージの書き込みは対象ディスク全体の既存データを消去します。このプロジェクトの生成・検証スクリプトはホストのブロックデバイスには書き込みません。まず QEMU で検証し、その後ディスクイメージ書き込みツールで確認した USB 全体へ書き込み、書き込み後の読み戻しを比較してください。

実機では x86-64 UEFI と GOP が必要です。署名された Secure Boot チェーンはありません。USB はファームウェアがロードする起動媒体であり、カーネルに汎用 USB / xHCI ストレージドライバーがあるという意味ではありません。GOP 表示と PS/2 互換入力があっても、xHCI の USB boot-protocol HID キーボード・マウスを実装していますが、任意のハブ・機種・コントローラーの動作保証はありません。実機起動は未確認です。

追加検証は `make test-apic`（xAPIC / x2APIC 各 28 CPU）、`make test-memory`（8 / 16 GiB で 4 GiB 超の実ページ読み書き・解放）、`make test-pci`（PCI 列挙）、`CPUS=28 make test-screen`（GOP と画面入力）です。GOP 出力、CPUID 情報、PCI 設定空間列挙を追加していますが、PCI デバイスの検出は各デバイスのドライバー実装を意味しません。

高メモリ管理は最大 1024 の UEFI conventional-memory 範囲を扱います。先頭 2 MiB の legacy 領域は UC マッピングのため、低位メモリへの頻繁なアクセスは性能に影響します。

## v0.2 配布物の確認結果

空の別ディレクトリへソースだけをコピーしたクリーンビルドと `make audit` が成功しました。同じビルドで xAPIC / x2APIC 各 28 CPU、GPT CRC と xHCI USB 起動、PCI インベントリ、8 / 16 GiB の高メモリ読み書き・解放、28 CPU GOP 入力試験（シリアルあり・完全無効）が成功しました。別途、最終ソースの 1 / 2 / 4 / 8 / 16 / 28 / 32 CPU と CPL3 保護例外復帰の回帰試験も成功しています。

## v0.3 追加機能と検証

`make test-process` はプロセス分離と障害復帰、`python3 scripts/test-userjobs.py 28` は CPL3 並列ジョブとカーネル SMP ジョブの反復、`make test-xhci` は QMP から実際の USB HID キーボード・マウス入力を検証します。`userbench` は固定ユーザージョブを実行します。プロセスは組込みイメージと固定スロットに限定され、汎用 POSIX 環境や不信コードの完全な安全境界ではありません。

画面で USB 入力を試す例（端末から文字を注入する必要はありません）:

```sh
SERIAL_BACKEND=none ./scripts/run-qemu.sh -display gtk -device qemu-xhci,id=xhci -device usb-kbd,bus=xhci.0 -device usb-mouse,bus=xhci.0
```

QEMU 画面を選択して `help` を入力します。マウスを動かして `mouse` を入力すると `MOUSE` に続くレポート数と移動集計値を表示します。これは HID 入力の観測であり、デスクトップ GUI やクリック操作の実装ではありません。ホストの QEMU に GTK 表示バックエンドが必要です。

既定の xHCI ドライバーは PCI `1b36:000d`（QEMU xHCI）のみを対象とし、最大二つの直接接続 boot-HID デバイスを扱います。USB ハブ、複合デバイス、ストレージ、ホットプラグ、他の xHCI は既定では対象外です。詳細は [kernel/XHCI.md](../kernel/XHCI.md) を参照してください。

## v0.3 配布物の確認結果

別ディレクトリのソースのみからクリーンビルドと監査が成功し、kernel.elf / user.elf の SHA-256 が最終作業ツリーのビルドと一致しました。プロセス分離、28 CPU CPL3 ジョブの反復・障害/タイムアウト復帰、USB キーボードとマウス、GPT CRC と実際の xHCI USB 起動、ユーザー保護例外、高メモリ回帰試験が成功しました。最終ソースの別試験では 16 GiB・最大32 CPU の反復と両 APIC モード32 CPU・10反復も成功しています。

## v0.4 独立 ELF アプリ・カーソル・実験的 Intel xHCI

`userspace/apps/` の独立 Blood パッケージを個別にコンパイルし、静的 ELF64 として組込みアーカイブへ収録します。`apps` で一覧、`run hello`、`run counter`、`run fault` で実行できます。カーネルの ELF ローダーは対応する PT_LOAD をプロセス別ページへ配置し、実行後はシェルに戻ります。`fault` は障害復帰を試すための意図的なページ例外です。アプリ追加はカーネルのソース変更を必要としません。形式・サイズ・配置は限定され、任意の Linux ELF やディスク上のプログラムは実行できません。

GOP 上の相対マウスカーソルは背景を保存・復元し、画面端でクリップします。USB キーボード入力、文字描画、スクロール時の背景復元を検証します。これはウィンドウシステムではなく、クリックでアプリを操作する機能はありません。

既定ビルドと `BloodOS-v0.4-usb.img` は QEMU xHCI のみを有効化します。別配布の `BloodOS-v0.4-intel-experimental.img` は次のオプションで生成し、Intel PCI ID `8086:7a60` / `8086:7ae0` を追加で許可します。

```sh
BLOOD_XHCI_INTEL=1 make
BLOOD_XHCI_INTEL=1 make test-usb
make                    # 既定の QEMU のみの構成へ戻す
make usb-image
```

Intel オプションは実機未検証です。バス0のみを探索し、ファームウェアの BAR 割当てを前提とします。所有権移譲、対応能力、有限回数の待機、専用 DMA 領域を検査しますが、実機のファームウェア・DMA・入力互換性を保証しません。実機で失敗した場合に備え、シリアルコンソールや PS/2 互換入力を用意してください。USB ハブ、ストレージ、ホットプラグは未対応です。USB イメージ書き込みの注意事項は上記と同じです。

```sh
make audit              # カーネル・シェル・全独立アプリの ELF/IR と依存を監査
make test-elf           # hello/counter/fault、再実行、形式不正の拒否と復帰
make test-cursor        # シリアル無効、実 USB HID、画面端・背景・スクロール
make test-xhci-caps     # 実ドライバーの純粋な能力判定を Blood VM で実行
make test-xhci
make test-usb           # GPT CRC と実際の UEFI USB 起動
```

`test-elf` の破損アプリは一時 ESP にのみ配置し、製品イメージは変更しません。`test-cursor` は Python Pillow を使い、QMP 経由の実 HID 入力とスクリーンショットの画素比較を行います。`test-xhci-caps` は MMIO に触れない方針試験であり、Intel 実機試験の代用ではありません。配布の tests ZIP に実行ログを収録します。

## v0.4 配布物の確認

ソースのみの別ディレクトリからクリーンビルドし、カーネル・シェル・3個の独立アプリの ELF が既定ビルドとバイト一致しました。監査はすべての ELF と IR に未解決参照・動的依存・ホストランタイム・許可以外の FFI がないことを確認します。既定と Intel オプションの両 GPT イメージで、主副 CRC と QEMU xHCI USB 経由の UEFI/CPL3 起動を確認しました。Intel イメージの確認も QEMU 上であり、Intel 実機確認ではありません。

1 / 2 / 4 / 8 / 16 / 28 / 32 CPU 起動、CPL3 保護例外、プロセス分離、正常・破損 ELF、USB HID、能力判定、PCI 列挙、8 / 16 GiB 高メモリ、xAPIC / x2APIC 各28 CPU が成功しました。シリアル無効のカーソル画素比較は、ゲスト状態を待つ入力同期と画面取得中の vCPU 停止を追加後、単独と8 CPU並行負荷の2回で成功しました（同期修正前の初回失敗ログも保存しています）。28 CPU の USB 入力デモでは hello/counter/fault を3反復し、userbench/smpbench を実行しました。アプリ実行後の割当てページ数は一定です。ユーザージョブは各 CPU の初回起動で固定マッピングを確保・保持し、次回反復では増加しないことを確認しています。

配布の `BloodOS-v0.4-SHA256SUMS` は v0.4 ファイル名を参照します。同じディレクトリで `sha256sum -c BloodOS-v0.4-SHA256SUMS` を実行してください。tests ZIP のログはエミュレーター上の観測結果であり、実機互換性や完全なセキュリティ証明ではありません。


## v0.5 NVMe・永続 BloodFS

起動用 USB/ESP と別の、64 MiB の専用 GPT データイメージを使います。配布の `BloodOS-v0.5-data.img` は `/bin/hello`（独立 ELF）と `/readme` を初期収録しています。初期状態を保管したい場合はコピーを作り、そのコピーを指定してください。指定したデータイメージへの変更は再起動後も残ります。

```sh
cp build/data.img build/my-bloodos-data.img
DATA_IMAGE=build/my-bloodos-data.img ./scripts/run-qemu.sh
```

自分で新規作成する場合はビルド後に `python3 scripts/make-data.py build/my-data.img` を実行します。既存ファイルは上書きしません。イメージ生成と起動スクリプトはホストのブロックデバイスを対象にしません。`DATA_IMAGE` はリンク数1の通常ファイルに限定し、両 GPT の CRC・配置・一致、専用パーティションと BloodFS 署名をファームウェア起動前に検査します。検証済みファイル記述子で QEMU NVMe に接続し、パス差替えによる別ディスクの接続を防ぎます。`DATA_IMAGE` を省略した起動では永続ディスクを接続しません。

```text
ls /
cat /readme
mkdir /notes
write /notes/hello persistent text
cat /notes/hello
run /bin/hello
rm /notes/hello
rm /notes
```

絶対パスが BloodFS を選択します。従来の `ls`、`cat note`、`write note ...` は揮発 RAMFS の操作です。`run hello` は組込み ELF、`run /bin/hello` は BloodFS 内の ELF を実行します。BloodFS は最大60項目、ファイル32 KiB、ASCII絶対パス95バイトに制限されます。空でないディレクトリは削除できません。権限、ユーザー認証、一般的な POSIX API、任意の Linux ELF、USB/SATA ストレージには対応しません。NVMe ドライバーは限定されたポーリング実装で、QEMU の専用データディスクで検証したものです。実機 NVMe、電源断耐性、すべてのコントローラーの動作は未検証です。

書き込みはデータの別スロットと二世代のメタデータを使い、NVMe Flush 後に確定します。マウント時は GPT、メタデータ、参照ファイルのチェックサムを検証し、完全に有効な最新世代を選びます。最新世代の破損時は以前の有効な世代へ戻るため、最新の変更が失われる場合があります。検証に失敗したディスクを自動フォーマットしません。チェックサムは破損検出であり改ざん防止ではありません。詳細は [scripts/BLOODFS.md](../scripts/BLOODFS.md) を参照してください。

```sh
make test-storage
python3 scripts/test-storage-recovery.py
CPUS=28 python3 scripts/test-userjobs.py 28
```

永続化試験は一時ディスクのみを使い、再起動後の作成・上書き・削除、階層パス、ディスク ELF を確認します。回復試験は一時コピーの最新メタデータまたはデータを破損させて旧世代への復帰を確認し、不正 GPT で書き込みを拒否しディスク全体が変化しないことを検証します。配布データイメージ自体は試験で変更しません。

v0.5 の `BloodOS-v0.5-usb.img` は既定の QEMU xHCI 構成、`BloodOS-v0.5-intel-experimental.img` は v0.4 と同じ Intel 実験オプションです。いずれも起動媒体であり、別配布のデータイメージを内包しません。Intel 実機未検証などの制限は v0.4 と同じです。配布検証は同じディレクトリで `sha256sum -c BloodOS-v0.5-SHA256SUMS` を実行してください。


## v0.5 配布物の確認

ソースのみの別ディレクトリからクリーンビルドと監査が成功し、カーネル・シェル・3個の独立アプリの ELF が作業ツリーの既定ビルドと一致しました。永続化、上書き、削除、階層パス、無効パス拒否、ディスク ELF と不正 ELF 復帰、最新世代破損からの回復、不正 GPT の書き込み拒否、28 CPU ユーザージョブ、CPL3 保護例外、組込み ELF、USB HID と能力判定を確認しました。初期データの実行・書き込み確認は専用コピーで行い、配布データの SHA-256 が変わらないことを確認しました。ファームウェアが単独の破損 GPT を修復した記録も tests ZIP に保存しています。このため通常の起動スクリプトは両 GPT をファームウェア起動前に検証します。

## v0.6 デスクトップ

独自の GOP 描画とウィンドウ管理、Files、Editor、Terminal を追加しました。起動は `make run-desktop`、VNC は既定で `127.0.0.1:5901` です。操作、カーネルモードとユーザーシェルの違い、日本語入力・保存・安全性の制限は [desktop.md](desktop.md) と [README](../README.ja.md) を参照してください。画面は実際の QEMU ゲストから取得します。

`make test-desktop` は実 USB エミュレーション入力からひらがなと ASCII を入力し、GUI Save の保存バイト、コールドブート後の Files からの再読込みを確認します。配布データイメージは試験用文書を含まない初期状態です。v0.6 の通常 USB と Intel 実験 USB は起動用で、永続データは別の `DATA_IMAGE` が必要です。Intel 実機動作は未検証です。配布物と同じディレクトリで `sha256sum -c BloodOS-v0.6-SHA256SUMS` を実行してください。

# orca_headless

[Orca](https://www.onorca.dev/) を Linux サーバー上でヘッドレス（`orca serve`）モードとして動作させ、systemd サービスとして自動管理するための Ansible ロールです。

公式ドキュメント: [Headless Linux Server (GitHub)](https://github.com/stablyai/orca/blob/main/docs/reference/headless-linux-server.md)

## 特徴・仕様

- **Electron 依存関係のバージョン自動判別**: Ubuntu 24.04+ / Debian 13+ の 64-bit `time_t` 移行（`t64` パッケージ）と、従来の Ubuntu 20.04/22.04 / Debian 12 のパッケージ差異を自動吸収します。
- **セキュリティ**: root 権限ではなく専用のシステムユーザー（デフォルト: `orca`）で動作させ、Chromium サンドボックスを有効に維持します。
- **セッション保護 (systemd lingering)**: `loginctl enable-linger` を有効化することで、Orca のバックグラウンドターミナルデーモン（PTYセッション）が独立した systemd ユーザースコープで保護され、サービス再起動時にもプロセスが生存します。
- **適切な終了シグナル**: `KillMode=mixed` を指定し、Orca が所有する仮想ディスプレイ（Xvfb）を正常終了させます。

## インストール方式 (deb / AppImage)

`orca_install_method` で選びます。**既定は `deb`** です。

| | `deb` (既定) | `appimage` |
|---|---|---|
| 入手元 | GitHub Releases の `orca-ide_<版>_<arch>.deb` を `apt: deb:` で導入 | `orca-linux.AppImage` を `/opt/orca/` に配置 |
| 実行ファイル | `/usr/bin/orca-ide` | `/opt/orca/orca-linux.AppImage` |
| 依存パッケージ | apt が解決 (追加は `orca_deb_required_packages` のみ) | `vars/` の OS 別リスト (FUSE を含む) |
| バージョン | `orca_version` で**固定必須** (`latest` 不可) | 固定または `latest` |

- Orca は apt リポジトリを提供していないため、**`apt upgrade` では更新されません**。更新は `orca_version` を書き換えて再適用します。
- `appimage` の `orca_version: "latest"` も、既存ファイルがあれば再取得しません。
- 既存の AppImage 環境から `deb` に切り替えても、`/opt/orca/` は自動では削除されません。

## 要件

- 対象 OS:
  - Ubuntu 20.04 (Focal), 22.04 (Jammy), 24.04 (Noble) 以降
  - Debian 12 (Bookworm), Debian 13 (Trixie) 以降
- 特権昇格 (`become: true`) が必要です。

## ロール変数

`defaults/main.yml` で定義されている主な変数です:

| 変数名 | デフォルト値 | 説明 |
|---|---|---|
| `orca_install_method` | `"deb"` | `deb` または `appimage` |
| `orca_version` | `"1.4.246"` | Orca のバージョン (deb は固定必須) |
| `orca_deb_url` | GitHub Releases の deb | deb のダウンロード先 URL (版とアーキテクチャから組み立て) |
| `orca_deb_required_packages` | `curl`, `file`, `jq`, `xvfb`, `zlib1g-dev`, `ca-certificates`, `git`, `qrencode` | deb 導入時の追加パッケージ |
| `orca_appimage_url` | 版つきまたは `latest` の AppImage URL | AppImage のダウンロード先 URL |
| `orca_install_dir` | `"/opt/orca"` | AppImage のインストール先ディレクトリ |
| `orca_bin_name` | `"orca-linux.AppImage"` | AppImage の配置名 |
| `orca_exec_path` | 方式に応じて自動 | systemd unit の `ExecStart` に使う実行ファイル |
| `orca_manage_user` | `true` | `false` で、既存のユーザーを使う（ユーザーとグループを作らない。アンインストールでも消さない） |
| `orca_user` | `"orca"` | サービス実行システムユーザー |
| `orca_group` | `"orca"` | サービス実行グループ |
| `orca_home` | `"/home/orca"` | 実行ユーザーのホームディレクトリ |
| `orca_enable_linger` | `true` | `loginctl enable-linger` を有効にするか |
| `orca_git_user_name` | `""` | `~orca/.gitconfig` の `user.name`。空なら設定しない |
| `orca_git_user_email` | `""` | `~orca/.gitconfig` の `user.email`。空なら設定しない |
| `orca_port` | `6768` | WebSocket リスナーのポート番号 |
| `orca_service_path` | `"{{ orca_home }}/.local/bin:/usr/local/bin:/usr/bin:/bin"` | unit の PATH。エージェント (Claude Code など) の導入先を含める。空なら出力しない |
| `orca_pairing_address` | `""` | クライアントに通知するペアリング用アドレス（LAN IP / Tailscale IP / ドメイン等）。空文字の場合はオプションを渡しません |
| `orca_service_enabled` | `true` | サービスを自動起動にするか |
| `orca_service_state` | `"started"` | サービスの実行状態 (`started` / `stopped`) |

## Playbook の使用例

### 基本例

```yaml
- hosts: servers
  become: true
  roles:
    - role: orca_headless
```

### Tailscale IP やホスト名を指定する例

```yaml
- hosts: servers
  become: true
  roles:
    - role: orca_headless
      vars:
        orca_pairing_address: "100.64.1.20"
        orca_port: 6768
```

## ペアリング URL の確認

本ロールでは、サーバーのステータスや最新のペアリング URL を手軽に確認できるヘルパースクリプト **`orca-pairing-info`**（`/usr/local/bin/orca-pairing-info`）を自動インストールします。

### ヘルパースクリプトの利用（推奨）

```bash
# 全ステータス & ペアリング URL を整形表示
orca-pairing-info

# デスクトップ版 Orca 用 Pairing URL のみを出力（クリップボード等に渡す場合）
orca-pairing-info --url

# ブラウザ用 Web Client URL のみを出力
orca-pairing-info --web

# デスクトップ版 Orca 用 URL の QR コードを表示（qrencode が必要）
orca-pairing-info --qr

# Orca Mobile 用の QR コードとリンクを発行
orca-pairing-info --mobile

# 未使用のモバイル用ペアリング申し出を作り直す
orca-pairing-info --mobile --rotate

# LAN / tailnet 外から Orca Relay 経由で接続する
orca-pairing-info --mobile --relay

# モバイル用ペアリング情報を JSON で出力
orca-pairing-info --mobile --json

# ペアリング済み端末とアクセスリンクを一覧表示
orca-pairing-info --devices

# 指定した端末またはアクセスリンクを無効化して切断
orca-pairing-info --revoke <ID>

# 未使用のデスクトップ用アクセスリンクを作り直す
orca-pairing-info --rotate
```

`--mobile`、`--devices`、`--revoke`、`--rotate` は稼働中のサービスのユーザーで Orca を実行するため、サービスの再起動は不要です。`--relay` は `--mobile` 専用で、サーバー側で事前に `orca-ide auth login` が必要です。`--json` は `--mobile`、`--devices`、`--revoke`、または `--rotate` と組み合わせて使用できます。`--mobile`、`--devices`、`--revoke`、`--url`、`--web`、`--qr` は互いに排他で、`--rotate` は単独または `--mobile` と組み合わせて使用します。`--rotate` で作り直した後も `--url` / `--web` / `--qr` は journal にある起動時の URL を表示するため、新しい URL は `--rotate` の出力を使ってください。

### 手動でログから確認する場合

```bash
# ペアリング情報（URL や QR コード等）を含む準備完了ログを表示
sudo journalctl -u orca-serve.service -o cat | jq -Rrc 'fromjson? | select(.type == "orca_server_ready")'

# 直近のログから Pairing URL を抽出
sudo journalctl -u orca-serve.service -o cat | grep -E 'Pairing URL|Web client URL' | tail -n 2
```

## 停止・アンインストール

### 1. スクリプトによるアンインストール（対象ノード上）

対象ノードにインストールされたヘルパースクリプト `orca-uninstall`（またはロール内の `files/orca-uninstall`）を実行することで、Orca サービス、ファイル、およびユーザーを安全に削除できます。

```bash
# 対話確認付きで実行
sudo orca-uninstall

# 確認をスキップして即座に削除
sudo orca-uninstall -y
```

### 2. Ansible プレイブックによるアンインストール

ロールの変数 `orca_headless_action: "uninstall"` を指定してプレイブックを実行します。

```bash
ansible-playbook -i inventory/hosts.yml playbook.yml -e "orca_headless_action=uninstall"
```

## ライセンス

MIT

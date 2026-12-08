# rtx1200_backup

Yamaha RTX1200 の `show config` を読み取り専用で取得し、ansible を実行したマシンに保存します。
ルーターの設定は変更しません。

## 前提

- 実行するマシンに `sshpass` が入っていること(`sudo apt install -y sshpass`)
- RTX1200 で SSH を有効にし、ユーザー(`ansible_user`)でログインできること
- 接続情報は `ansible-vault` で暗号化して、ansible-jarvis の `host_vars/jarvis-rtx1200.yml` に置くこと
  (`ansible_user`、暗号化した `ansible_password`、`ansible_ssh_common_args` の互換オプション)

## 仕組み

- `yamaha_network.rtx` コレクションと `network_cli` は使いません(RTX1200 は公式の対応機種外のため)。
- 実行マシンから `sshpass` 経由で SSH ログインし、対話シェルで `show config` を送って結果を受け取ります。
- 設定の内容は表示も記録もしません(タスクは `no_log`)。

## 変数

| 変数 | 既定値 | 説明 |
|---|---|---|
| `rtx_backup_dir` | `~/rtx-backups` | 保存先。ディレクトリは 0700、ファイルは 0600 |
| `rtx_target_host` | `jarvis-rtx1200` | 接続情報を読む inventory のホスト名 |
| `rtx_backup_keep` | `30` | 残す世代数(1 以上)。保存のたびに、超えた古いものを削除する |
| `rtx_backup_label` | `""` | ファイル名に付けるラベル(英数字・`_`・`-`、32 文字以内。例: `pre`、`post`) |
| `rtx_backup_save_config` | `true` | `show config` を保存する。`false` なら保存しない |
| `rtx_backup_list_configs` | `false` | ルーター内蔵フラッシュの設定ファイル一覧(`show config list`)も表示する |

## 実行

```
cd ~/work/dev/ansible-jarvis
.venv/bin/ansible-playbook -i inventory/hosts.yml rtx_backup.yml --vault-password-file ./.vault_password
```

設定ファイルの一覧だけを見る(保存しない):

```
.venv/bin/ansible-playbook -i inventory/hosts.yml rtx_backup.yml --vault-password-file ./.vault_password \
  -e rtx_backup_save_config=false -e rtx_backup_list_configs=true
```

変更の前後を、ラベル付きで残す:

```
.venv/bin/ansible-playbook -i inventory/hosts.yml rtx_backup.yml --vault-password-file ./.vault_password -e rtx_backup_label=pre
```

## 保存されるファイル

`<保存先>/<RTX の IP>-<YYYYmmdd-HHMMSS>.cfg`(ラベルありは `...-<ラベル>.cfg`)

## 世代管理

- 前回の保存と同じ内容なら、ラベルが無い限り保存しません(`unchanged:` と表示)。
- 前回と内容が違うときは、差分を表示します。パスワード・鍵・コミュニティ名・認証情報などを含みうる行は、`<masked>` に置き換えます。
- 保存のたびに、新しい順に `rtx_backup_keep` 件を残して、古いものを削除します。削除の対象は、このロールの命名規則(`<IP>-<日時>[-<ラベル>].cfg`)に合うファイルだけです。

## 注意

- 設定にはパスワードなどの秘密が含まれます。保存先をリポジトリに入れないでください。
- 取得に失敗した場合(応答が短い、エラー応答)は保存しません。
- 設定ファイル一覧(`show config list`)に出るのは、ファイル番号・日時・コメントだけです。コメントに秘密を書かないでください。
- 接続先は inventory の `ansible_host`(10.71.99.1)です。

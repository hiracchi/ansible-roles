# chezmoi

dotfiles の管理ツール [chezmoi](https://www.chezmoi.io/) を導入し、任意で dotfiles を取り込む Ansible ロールです。

## 対象
- x86_64 の Linux
- `git` と `openssh-client` の自動導入は Debian / Ubuntu だけです。ほかの OS では先に入れてください。
- facts を使うので、`gather_facts: true` が必要です。

## 主な機能

1. GitHub のリリースを、版と SHA256 を固定して `/opt/chezmoi/<版>` に展開し、`/usr/local/bin/chezmoi` にリンクします。
2. `chezmoi_dotfiles_repo` と `chezmoi_users` を指定すると、ユーザーごとに次を行います。
   - 読み取り専用の deploy key を `~/.ssh/<chezmoi_deploy_key_name>` に作ります（あれば作りません）。秘密鍵はホストから持ち出しません。
   - ホスト鍵を専用の known_hosts に書き、`StrictHostKeyChecking=yes` で使います。`~/.ssh/config` は使いません。
   - リポジトリを読めなければ、失敗にせず、登録する公開鍵と手順を表示して飛ばします。
   - source（`~/.local/share/chezmoi`）が無いときだけ `chezmoi init` し、`core.sshCommand` を設定します。
   - 既にある source は pull しません。`core.sshCommand` は、origin が指定のリポジトリで、未設定か deploy key を指すときだけ設定します。
   - `chezmoi_apply: true` のときだけ `chezmoi apply` します。

ユーザーとしての実行には `become_user` ではなく `runuser` を使います（`become: true` だけで動きます）。

## 主な変数 (`defaults/main.yml`)

| 変数名 | デフォルト値 | 説明 |
|---|---|---|
| `chezmoi_version` | `v2.75.0` | 入れる版（リリースのタグ） |
| `chezmoi_sha256` | （版に対応する値） | `chezmoi_<版>_linux_amd64.tar.gz` の SHA256 |
| `chezmoi_dotfiles_repo` | `""` | dotfiles の SSH の URL。空なら導入だけ |
| `chezmoi_users` | `[]` | 取り込むユーザー名のリスト |
| `chezmoi_apply` | `false` | `chezmoi apply` を実行するか |
| `chezmoi_deploy_key_name` | `id_ed25519_chezmoi_dotfiles` | deploy key のファイル名 |
| `chezmoi_known_hosts_name` | `known_hosts_chezmoi` | known_hosts のファイル名 |
| `chezmoi_known_hosts` | GitHub の ed25519 | 信頼するホスト鍵（known_hosts の行のリスト） |

## 使い方

```yaml
- hosts: servers
  roles:
    - role: chezmoi
      vars:
        chezmoi_dotfiles_repo: "git@github.com:example/dotfiles.git"
        chezmoi_users: [example]
```

1. 適用すると、ユーザーごとに公開鍵が表示されます。
2. リポジトリの Settings > Deploy keys に登録します（Allow write access は付けません）。
3. もう一度適用すると `chezmoi init` されます。
4. 対象ユーザーでログインし、`chezmoi diff` で確認してから `chezmoi apply` します。更新は `chezmoi update` です。

## 版を上げる

`chezmoi_version` と `chezmoi_sha256` を、いっしょに変えます。SHA256 は、リリースの `chezmoi_<版>_checksums.txt` の値です。

## 注意

- `chezmoi apply` は既存のファイルを上書きします。最初の適用の前に `chezmoi diff` で確認してください。
- `chezmoi_apply: true` では `--force` を付けないので、chezmoi が書いた後に手で変えたファイルがあると失敗します。
- `.chezmoi.<形式>.tmpl` が既定値なしで入力を求めるリポジトリは、非対話の `chezmoi init` が失敗します。
- check モードでは、まだ無いもの（バイナリ、ユーザー、鍵など）に依存する手順を飛ばします。

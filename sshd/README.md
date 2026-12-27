# sshd

OpenSSH サーバーの認証設定などを、drop-in ファイルで堅牢化する Ansible ロールです。

> [!WARNING]
> - このロールは既定でパスワード認証と root ログインを無効にします。**鍵で接続できることを確かめてから適用してください。**
> - `sshd_port` と `sshd_allow_users` は、指定を誤ると SSH から締め出されます。

## 対象 OS
- Debian / Ubuntu 前提です（サービス名として `ssh` を使います）。
- tasks に `os_family` の条件はないため、他の OS でもタスクはスキップされません。適用しないでください。
- OpenSSH サーバーは導入済みである必要があります（このロールはインストールしません）。

## 主な機能・設定内容

1. **drop-in の読み込み設定**
   - `/etc/ssh/sshd_config` に `Include /etc/ssh/sshd_config.d/*.conf` の行を用意します。
   - 該当する行（コメントアウトされた行を含む）があれば置き換え、なければファイルの先頭に追加します。

2. **堅牢化設定の配置**
   - `/etc/ssh/sshd_config.d/00-ansible-hardening.conf` を配置します。
   - `PasswordAuthentication`、`ChallengeResponseAuthentication`、`PermitRootLogin` を出力します。
   - `Port` は `sshd_port` が 22 以外のときだけ出力します。22 のときは `Port` 行を出力しないため、他の設定ファイルにある `Port` 指定はそのまま残ります。
   - `AllowUsers` は `sshd_allow_users` が空でないときだけ出力します。

3. **検証と反映**
   - どちらのファイルも、書き込み前に `/usr/sbin/sshd -t` で検証します。
   - drop-in ファイルが変更されたときは `ssh` サービスを reload します。`Include` 行の変更だけでは reload しません。

## 主な変数 (`defaults/main.yml`)

| 変数名 | デフォルト値 | 説明 |
|---|---|---|
| `sshd_password_authentication` | `false` | パスワード認証を許可するか |
| `sshd_challenge_response_authentication` | `false` | チャレンジレスポンス認証を許可するか |
| `sshd_permit_root_login` | `false` | root ログインを許可するか |
| `sshd_port` | `22` | 待ち受けポート。22 のときは `Port` 行を出力しない |
| `sshd_allow_users` | `[]` | ログインを許可するユーザー（リストまたは文字列）。空なら `AllowUsers` 行を出力しない |

## 使い方

### 通常の利用

```yaml
- hosts: servers
  roles:
    - role: sshd
```

### ポートと許可ユーザーを指定する場合

`sshd_allow_users` には、Ansible の接続に使うユーザーを必ず含めてください。

このロールはファイアウォールを設定しません。`ufw` ロールと併用してポートを変える場合は、`ufw_ssh_port` にも同じ値を指定してください。

```yaml
- hosts: servers
  roles:
    - role: ufw
      vars:
        ufw_ssh_port: 2222
    - role: sshd
      vars:
        sshd_port: 2222
        sshd_allow_users:
          - example-user
```

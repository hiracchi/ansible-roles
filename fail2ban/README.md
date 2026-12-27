# fail2ban

fail2ban を導入し、sshd の jail を有効にする Ansible ロールです。

> [!IMPORTANT]
> 既定の `banaction` は `ufw` です。**`ufw` ロールを適用した後に**このロールを適用してください。

## 対象 OS
- Debian / Ubuntu (`ansible_facts['os_family'] == "Debian"`)
- それ以外の OS では、すべてのタスクがスキップされます。

## 主な機能・設定内容

1. `fail2ban` パッケージをインストールします。
2. `/etc/fail2ban/jail.d/zz-ansible.local` を配置します。
   - `[DEFAULT]`: `banaction`, `bantime`, `findtime`, `maxretry`, `ignoreip`
   - `[sshd]`: `enabled = true`（`port` は指定しません）
3. `fail2ban` サービスを起動し、自動起動を有効にします。
4. 設定ファイルが変更されたときは `fail2ban` を再起動します。

## 主な変数 (`defaults/main.yml`)

| 変数名 | デフォルト値 | 説明 |
|---|---|---|
| `fail2ban_banaction` | `ufw` | BAN に使うアクション |
| `fail2ban_bantime` | `1h` | BAN する時間 |
| `fail2ban_findtime` | `10m` | 失敗回数を数える期間 |
| `fail2ban_maxretry` | `5` | BAN するまでの失敗回数 |
| `fail2ban_ignoreip` | `"127.0.0.1/8 ::1"` | BAN の対象外にするアドレス（空白区切り）。空文字にすると `ignoreip` 行を出力しない |

## 使い方

### 通常の利用

```yaml
- hosts: servers
  roles:
    - role: ufw
    - role: fail2ban
```

### BAN の対象外を追加する場合

指定した値で既定値が置き換わるため、ループバックアドレスも含めて指定します。

```yaml
- hosts: servers
  roles:
    - role: ufw
    - role: fail2ban
      vars:
        fail2ban_ignoreip: "127.0.0.1/8 ::1 203.0.113.0/24"
```

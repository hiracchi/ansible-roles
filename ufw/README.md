# ufw

ufw（Uncomplicated Firewall）を導入し、SSH を許可したうえで有効化する Ansible ロールです。

## 対象 OS
- Debian / Ubuntu (`ansible_facts['os_family'] == "Debian"`)
- それ以外の OS では、すべてのタスクがスキップされます。

## 必要なもの
- `community.general` コレクション

```sh
ansible-galaxy collection install community.general
```

## 主な機能・設定内容

次の順に実行します。

1. `ufw` パッケージをインストールします。
2. `ufw_ssh_port` の TCP 受信を許可します。締め出しを防ぐため、**有効化より先に**行います。
3. `ufw_rules` のルールを追加します。
4. 受信と送信の既定ポリシーを設定します。**受信の既定は `deny`**、送信の既定は `allow` です。
5. ufw の状態を `ufw_state` にします（既定は有効化）。

## 主な変数 (`defaults/main.yml`)

| 変数名 | デフォルト値 | 説明 |
|---|---|---|
| `ufw_state` | `enabled` | ufw の状態 |
| `ufw_default_direction_incoming` | `deny` | 受信の既定ポリシー |
| `ufw_default_direction_outgoing` | `allow` | 送信の既定ポリシー |
| `ufw_ssh_port` | `"{{ ansible_port \| default(22) }}"` | 許可する SSH のポート。`ansible_port` が未定義なら 22 |
| `ufw_rules` | `[]` | 追加するルールのリスト |

SSH が 22 以外で待ち受けていて `ansible_port` を定義していない場合は、`ufw_ssh_port` を明示してください。指定を誤ると締め出されます。

## `ufw_rules` の書き方

各項目には次のキーを指定できます。

| キー | 省略時 | 説明 |
|---|---|---|
| `rule` | `allow` | `allow`, `deny`, `reject`, `limit` など |
| `port` | 指定なし | 宛先ポート |
| `proto` | `tcp` | プロトコル（`udp` などは明示する） |
| `src` | 指定なし | 送信元アドレス |
| `dest` | 指定なし | 宛先アドレス |
| `direction` | 指定なし | `in` または `out` |
| `comment` | 指定なし | ルールのコメント |

> [!IMPORTANT]
> `ufw_rules` から項目を消しても、実機の許可は削除されません。不要になったルールは実機で削除してください。`ufw_ssh_port` を変更した場合の古い許可も同様です。

## 使い方

### 通常の利用（SSH のみ許可）

```yaml
- hosts: servers
  roles:
    - role: ufw
```

### ルールを追加する場合

```yaml
- hosts: servers
  roles:
    - role: ufw
      vars:
        ufw_rules:
          - port: 443
            comment: "HTTPS"
          - rule: allow
            port: 5432
            proto: tcp
            src: 203.0.113.0/24
            direction: in
            comment: "PostgreSQL from example network"
```

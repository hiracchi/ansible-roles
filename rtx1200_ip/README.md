# rtx1200_ip

Yamaha RTX1200 の SNMP (`ipAdEntIfIndex`, OID `1.3.6.1.2.1.4.20.1.2`) を走査し、
インターフェース番号 (ifIndex) ごとの IPv4 アドレスを取得します。
ルーターの設定は変更しません(読み取り専用)。

## 前提

- ansible を実行する Python (`ansible_playbook_python`) に `pysnmp` が入っていること
  (ansible-jarvis の `.venv` に `pip install pysnmp` で導入する)
- RTX1200 で SNMP (v2c) が有効で、読み取り用コミュニティが設定されていること
- コミュニティ文字列は、ansible-jarvis の `host_vars/jarvis-rtx1200.yml` に `rtx_snmp_community` として置く
  (既定の `public` など、秘密でないものは平文でよい。秘密にするなら `ansible-vault` で暗号化する)

## 仕組み

- `files/rtx_ip_snmp.py` を実行マシン上で動かし、ipAdEntIfIndex の表から指定した ifIndex に属する IP を集めます。
- コミュニティ文字列は環境変数 `RTX_SNMP_COMMUNITY` で渡し、引数や表示には出しません。
- 取得に失敗した場合は空の結果を返さず、タスクを失敗させます。

## 変数

| 変数 | 既定値 | 説明 |
|---|---|---|
| `rtx_ip_target_host` | `jarvis-rtx1200` | 接続先の inventory ホスト名(`ansible_host` を使う) |
| `rtx_ip_community` | `hostvars[...].rtx_snmp_community` | SNMP コミュニティ(未設定だと失敗) |
| `rtx_ip_snmp_version` | `hostvars[...].rtx_snmp_version`(無ければ `2c`) | SNMP バージョン (`1` または `2c`)。RTX1200-1 は v1 だけに応答する |
| `rtx_ip_timeout` | `2` | タイムアウト秒数 |
| `rtx_ip_retries` | `2` | リトライ回数 |
| `rtx_ip_ifindexes` | `hostvars[...].rtx_snmp_ifindexes`(無ければ `[1, 2, 3]`) | 取得する ifIndex の一覧。LAN 分割後は vlan が 5 などになる |

## 実行

ansible-jarvis の `rtx_ip.yml` から呼び出します。

```
cd ~/work/dev/ansible-jarvis
.venv/bin/ansible-playbook rtx_ip.yml --vault-password-file ./.vault_password
```

ifIndex を変えて実行する例:

```
.venv/bin/ansible-playbook rtx_ip.yml --vault-password-file ./.vault_password \
  -e '{"rtx_ip_ifindexes": [1, 2, 3, 4]}'
```

## 注意

- `ifIndex 1〜3 = LAN1〜LAN3` は前提であり、実機の対応は確認が必要です。WAN 側 (`pp` 系) の ifIndex は実機で特定し、`rtx_ip_ifindexes` で指定してください。
- 1 つの ifIndex に複数の IP がある場合は、すべて一覧で返します。
- 接続先は inventory の `ansible_host`(10.71.99.1)です。

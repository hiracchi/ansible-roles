# rtx1200_config

Yamaha RTX1200 の設定を、変数の内容に合わせます。今のところ管理するのは
**DHCP の固定割り当て**(`dhcp scope bind`)だけです。

既定は**確認のみ**で、ルーターには何も書き込みません。`rtx_apply: true` のときだけ変更します。
`yamaha_network.rtx` コレクションと `network_cli` は使いません(RTX1200 は公式の対応機種外のため)。
接続の仕組みは `rtx1200_backup` と同じで、`sshpass` 経由で SSH ログインし、対話シェルでコマンドを送ります。

## 前提

- `rtx1200_backup` が使えること(変更の前後の保存に使います)
- `sshpass` が入っていること
- `administrator` のパスワードがあること。変更するときだけ必要で、`host_vars/jarvis-rtx1200.yml` に
  `rtx_admin_password` として `ansible-vault` で暗号化して置く

## 変数

| 変数 | 既定値 | 説明 |
|---|---|---|
| `rtx_apply` | `false` | `true` で実際に変更する |
| `rtx_dhcp_scope` | `1` | 対象の DHCP スコープ番号(`hostvars` から読む) |
| `rtx_dhcp_bindings` | `[]` | 望ましい固定割り当て `[{ip, mac, name}]`(`hostvars` から読む) |
| `rtx_dhcp_prune` | `false` | `true` で、一覧に無い既存の割り当てを削除する。既定は削除しない |
| `rtx_admin_password` | `""` | administrator のパスワード(`hostvars` から読む) |
| `rtx_config_timer` | `600` | 時限再起動までの秒数(1〜3600)。RTX1200 に「+秒」の書式は無いので、ルーターの現在時刻にこの秒数を足し、**分に切り上げた日時**で設定する |
| `rtx_config_schedule_id` | `99` | 時限再起動に使う `schedule at` の番号。設定に既にある番号とは別にする |
| `rtx_config_verify_targets` | ルーターの 22 番 | 変更後に接続を確認する先。クラスタのノードなどを足せる |
| `rtx_config_verify_timeout` | `60` | 接続確認の待ち秒数 |

`rtx_target_host`、`rtx_host`、`rtx_user`、`rtx_password` は `rtx1200_backup` と同じです。

`host_vars/jarvis-rtx1200.yml` の例:

```yaml
rtx_dhcp_scope: 1
rtx_dhcp_bindings:
  - { ip: "10.71.99.71", mac: "58:27:8c:bf:e0:fd", name: "jarvis-imac2015" }
```

`name` はメモです。ルーターには送りません。

## 実行

```
cd ~/work/dev/ansible-jarvis
./rtx_config.sh                                # 差分を表示するだけ
./rtx_config.sh apply                          # 差分を適用して保存する
./rtx_config.sh apply -e rtx_dhcp_prune=true   # 一覧に無い既存の割り当ても削除する
```

## 変更の流れ(`rtx_apply: true`)

1. 現在の設定(`show config`)と一覧を比べる。差分が 0 件なら、ここで終わる(何も送らない)。
2. 変更前の設定を、ラベル `pre` で保存する(`rtx1200_backup`)。
3. `schedule at <月/日> <時:分> * restart` で、時限再起動を設定する(ルーターの現在時刻 + `rtx_config_timer` 秒を、分に切り上げた時刻)。
4. 差分のコマンドを送る。削除(`no dhcp scope bind`)を先に、追加を後に送る。**まだ保存しない。**
5. ルーターなどへの接続を確認し、もう一度比べて差分が 0 件になったことを確認する。
6. 時限再起動を取り消し(`no schedule at`)、`save` する。
7. 変更後の設定を、ラベル `post` で保存する。

**途中で失敗すると、`save` せずに終わります。** 時限再起動が残るので、設定した時刻(約 `rtx_config_timer` 秒後)にルーターが
再起動して、保存済みの設定に戻ります。このとき、クラスタの通信が 1 分ほど止まります。
変更前の設定は、保存先の `pre` のファイルと、ルーター内の世代(`0.1`、`0.2`)に残ります。

## 差分の判定

- 現在の設定の `dhcp scope bind <scope> <IP> [ethernet] <MAC>` の行と、一覧を比べます。
  `text` 形式や `ipcp` 形式など、MAC で書かれていない行は管理の対象外です(件数だけ表示し、触りません)。
- 同じ IP で MAC が違うものは、`no dhcp scope bind` で消してから、登録し直します。
- 1 つの MAC を複数の IP に割り当てることはできません(RTX が拒否します)。適用前の確認で見つけて、
  何も送らずに止まります。
- IP が DHCP スコープの範囲外、IP や MAC の重複、MAC の形式の誤りも、適用前に止まります。

## 秘密の扱い

- パスワードは、環境変数で渡します(引数や出力には出しません)。タスクは `no_log` です。
- 表示するのは、差分の要約(IP、MAC、名前)と、スクリプトの終了状態だけです。設定の全文は表示しません。

## 注意

- `schedule at` の番号(既定 99)が設定で既に使われていると、何も送らずに止まります。
- 時限再起動は、日付つきの `schedule at` なので、取り消さずに残ると、翌年の同じ日に再起動します。
  `finalize` は必ず `no schedule at` で取り消します(失敗したときは、再起動で消えます)。
- ルーターに SSH で入る部分は、`~/.ssh/config` の接続共有(ControlMaster)を使いません。
  改行は CR だけを送ります(CR+LF だと、`administrator` のパスワード欄に、空の入力が先に送られます)。
- 変更を元に戻すときは、`pre` のファイルの内容を見て一覧を直し、もう一度適用するのが基本です。
  ルーター内の世代に戻すなら、`restart 0.1` のように、世代を指定して再起動します(手動)。

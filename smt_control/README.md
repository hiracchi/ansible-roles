# smt_control

Linux の SMT（ハイパースレッディング）を再起動せずに有効・無効に切り替えるロールです。BIOS で SMT を有効にしたまま、起動時の既定を無効にし、後から `smt` コマンドで有効にもできます。

## 要件

- Linux と systemd
- BIOS で SMT が有効であること。BIOS で無効の場合は `notsupported` となり、このロールは何もしません。

## 主な変数 (`defaults/main.yml`)

| 変数名 | デフォルト値 | 説明 |
|---|---|---|
| `smt_control_default` | `"off"` | 起動時の既定の状態（`on` または `off`） |
| `smt_control_command_path` | `/usr/local/sbin/smt` | コマンドの配置先 |
| `smt_control_service_name` | `smt-control` | systemd サービス名 |

## 使用例

```yaml
- hosts: servers
  roles:
    - role: smt_control
      vars:
        smt_control_default: "off"
```

## コマンドの使い方

```sh
smt status
sudo smt on
sudo smt off
```

起動時の既定の状態は `smt_control_default` で決まります。手動で切り替えた状態は、再起動すると既定に戻ります。

## 注意点

- 切り替えると論理 CPU の数が変わります。計算ジョブが走っているノードでは、ジョブを止めてから切り替えてください。Slurm を使っている場合、切り替え後に slurmd の再起動が必要になることがあります（未確認）。
- カーネルパラメーター `nosmt` と違い、このロールは GRUB を変更しません。起動の途中まで SMT は有効で、systemd が起動した後に `off` になります。
- `forceoff` の場合は再起動するまで `on` に戻せません。
* 起動時は、systemd のユニットが slurmd.service より前に SMT を既定の状態にする（Before=slurmd.service）。slurmd は、論理 CPU の数が確定してから起動する。

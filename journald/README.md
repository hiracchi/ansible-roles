# journald

systemd-journald が、ジャーナルに使うディスクの上限と、保持する期間を設定するロールです。

既定のままだと、ジャーナルは、ファイルシステムの 10%(最大 4 GB)まで増えます。設定の誤りでエラーが
大量に出たときなどに、小さなルートディスクが埋まるのを防ぐために使います。

## 仕組み

`/etc/systemd/journald.conf.d/10-limit.conf` を作り、`SystemMaxUse` と `MaxRetentionSec` を設定します。
設定が変わると、`systemd-journald` を再起動します。`/etc/systemd/journald.conf` は触りません
(`journald.conf.d` の設定が優先されます)。

## 変数

| 変数                      | 既定値   | 説明                                            |
| :------------------------ | :------- | :---------------------------------------------- |
| `journald_system_max_use` | `500M`   | 永続的なジャーナル(`/var/log/journal`)の上限  |
| `journald_max_retention`  | `1month` | ジャーナルを保持する期間                        |

## 使い方

```yaml
- hosts: all
  roles:
    - role: journald
      vars:
        journald_system_max_use: 1G
```

## 注意

- 一時的なジャーナル(`/run/log/journal`)の上限(`RuntimeMaxUse`)は、設定しません。
- すでに上限を超えているジャーナルは、再起動のときに、古いものから削除されます。すぐに減らしたいときは、
  `journalctl --vacuum-size=200M` を実行します。

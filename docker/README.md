# docker Role

Ubuntu/Debian ターゲットホストに対して Docker CE (Community Edition) をインストールし、指定したユーザーを `docker` グループに追加する汎用ロールです。

## 特徴

- **Debian/Ubuntu ファミリー対応**: リポジトリキーのインストールやパッケージ導入を自動化します。
- **グループへの自動登録**: `docker_users` 変数により、一般ユーザーを非特権でDocker実行可能にする設定を簡略化します。
- **最新版のプラグイン構成**: `docker-buildx-plugin` および `docker-compose-plugin`（`docker compose` コマンド）も標準でインストールされます。

## ロール変数

`defaults/main.yml` で定義されている変数です。

| 変数名 | デフォルト値 | 説明 |
|---|---|---|
| `docker_enabled` | `true` | ロール全体の有効・無効フラグ |
| `docker_users` | `[]` | `docker` グループに追加したいシステムユーザーのリスト（配列） |
| `docker_data_root` | `/var/lib/docker` | Docker のイメージ/コンテナデータ保存先（`/etc/docker/daemon.json` の `data-root`） |
| `docker_containerd_root` | `""` | containerd の保存先。Docker 29 はイメージを containerd に置くので、ルートが小さいホストでは別ディスクを指定する。指定すると既定の場所のデータを移す（その間コンテナが短時間止まる） |
| `docker_required_mount` | `""` | 指定パスがマウントポイントでないと containerd と docker を起動させない。空なら何もしない。`/etc/systemd/system/{containerd,docker}.service.d/10-mounts.conf` に `RequiresMountsFor=` と `AssertPathIsMountPoint=` を書く。指定パスが未マウントなら、role は最初の変更の前に失敗する |
| `docker_insecure_registry` | `""` | 安全でないレジストリ（`daemon.json` の `insecure-registries`）。空なら設定しない |

### マウント待ちの注意点

- `10-mounts.conf` には、`docker_containerd_root`（指定時）と `docker_required_mount`（指定時）の条件を書きます。
- drop-in の変更では、サービスは再起動しません。変更は次回起動から効きます。
- `docker.socket` 経由の起動も、`docker.service` の条件で防がれます。
- `docker_required_mount` を空に戻しても、`docker_containerd_root` も空のときは drop-in が自動で消えない場合があります。その場合は、`/etc/systemd/system/{containerd,docker}.service.d/10-mounts.conf` を手で削除してください。

## 使用例

### 単体での利用例

```yaml
- name: Setup Docker hosts
  hosts: all
  roles:
    - role: docker
      vars:
        docker_data_root: /data/docker
        docker_users:
          - toshi
          - student1
```

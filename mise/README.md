# mise

ツールのバージョン管理 [mise](https://mise.jdx.dev/) を入れるロールです。
GitHub のリリース（linux-x64）を、チェックサムを確かめて `/opt/mise/<版>` に展開し、`/usr/local/bin/mise` にリンクします。

## 変数

| 変数                   | 既定                | 内容                                                                                       |
| :--------------------- | :------------------ | :----------------------------------------------------------------------------------------- |
| `mise_version`         | `v2026.12.6`        | 入れる版（リリースのタグ）                                                                 |
| `mise_sha256`          | （版に対応する値）  | `mise-<版>-linux-x64.tar.gz` の SHA256。リリースの `SHASUMS256.txt` と照合する             |
| `mise_data_dir`        | `""`                | ツールの保存先（`MISE_DATA_DIR`）。空なら、各ユーザーの `~/.local/share/mise`              |
| `mise_profile_enabled` | `true`              | `mise_data_dir` が空でないとき、`/etc/profile.d/mise.sh` に書く                            |

## 版を上げる

`mise_version` と `mise_sha256` を、いっしょに変えます。SHA256 は、リリースの `SHASUMS256.txt` の `mise-<版>-linux-x64.tar.gz` の行です。

## 共有の保存先を使うときの注意

- NFS の共有場所（例: `/mnt/nfs1/toshi/mise`）を `mise_data_dir` に指定すると、全ノードで、同じ版のツールが使えます。
- ツールの取得（`mise install`）は、1 台のノードだけで行ってください。複数のノードが同時に取得すると、衝突します。ほかのノードは、読むだけにします。
- 小さなファイルが多いツール（Python など）は、NFS では、起動が遅くなることがあります。

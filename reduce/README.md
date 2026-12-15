# reduce

[reduce](https://github.com/rlabduke/reduce)（PDB に水素を足し、Asn、Gln、His の向きを直すツール。Apache 2.0）を、GitHub のタグからソースを取得してビルドし、共有の場所に入れるロールです。Environment Modules（`module load reduce/<版>`）に対応します。

## 使い方

```yaml
- hosts: asuka-01
  roles:
    - role: reduce
      vars:
        reduce_version: "v4.15"
        reduce_prefix: /mnt/nfs1/toshi/local/reduce/4.15
        reduce_user: toshi
        reduce_build: true
```

- ビルドは、`reduce_build: true` のホスト（1 台）だけで行い、ほかのホストは、モジュールファイルだけが入ります。入れ先（`reduce_prefix`）は、全ホストから見える場所（NFS など）にします。
- 水素の辞書（`reduce_wwPDB_het_dict.txt`）は、`<prefix>` の直下に入ります。実行ファイルに、その場所が埋め込まれ、モジュールファイルは、環境変数 `REDUCE_HET_DICT` でも指します。

## 主な変数

| 変数 | 既定 | 内容 |
| :-- | :-- | :-- |
| `reduce_version` | `v4.15` | GitHub のタグ（ブランチ、コミットも可） |
| `reduce_repo` | `https://github.com/rlabduke/reduce.git` | 取得元 |
| `reduce_name` | version の先頭の `v` を除いたもの | モジュールの版の名前 |
| `reduce_prefix` | `/opt/reduce/<name>` | 入れる場所 |
| `reduce_build_dir` | `/var/tmp/reduce-build` | ビルドの作業場所（ローカルのディスク） |
| `reduce_user` | `""` | ビルドと書き込みを行うユーザー（必須） |
| `reduce_build` | `false` | `true` のホストだけが、ビルドする |
| `reduce_jobs` | `0` | 並列数。0 なら CPU の数 |
| `reduce_cmake_options` | Release | cmake の引数 |
| `reduce_setup_modulefile` | `true` | モジュールファイルを置く |
| `reduce_module_default` | `false` | この版を、`module load reduce` だけで読まれる版にする |

## 注意

- `<prefix>/bin/reduce` があれば、ビルドを飛ばします。版を上げるときは、`reduce_version` と `reduce_prefix` を変えます。
- ジョブ（`sbatch`）では、`source /usr/share/modules/init/bash` のあと、`module load reduce/<版>` を使います。

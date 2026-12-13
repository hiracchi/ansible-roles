# ambertools

AmberTools を、ソースから 1 回だけビルドして、共有の場所（NFS）に入れるロールです。全ノードは、同じ場所を使います。

## 使い方

1. ソースの `ambertools<版>.tar.bz2` を、<https://ambermd.org/GetAmber.php> から手でダウンロードして、ビルドするホストから見える場所に置く。
2. ビルドするホスト（1 台）では、`ambertools_build: true` にする。ほかのホストは、環境の設定（`/etc/profile.d/ambertools.sh`）だけ入る。

```yaml
- hosts: asuka-01
  roles:
    - role: ambertools
      vars:
        ambertools_build: true
        ambertools_tarball: /path/to/ambertools26.tar.bz2
        ambertools_user: toshi
        ambertools_prefix: /mnt/nfs1/toshi/amber/ambertools26
```

## 変数

| 変数 | 既定 | 内容 |
| :-- | :-- | :-- |
| `ambertools_version` | `"26"` | 版。展開されるフォルダ名（`ambertools<版>_src`）に使う |
| `ambertools_tarball` | `""` | ソースの tar.bz2（必須。ビルドするとき） |
| `ambertools_prefix` | `/mnt/nfs1/amber/ambertools<版>` | 入れる場所（全ノードから見える所） |
| `ambertools_build_dir` | `/var/tmp/ambertools-build` | ビルドの作業場所（ローカルのディスク） |
| `ambertools_user` | `""` | ビルドと書き込みを行うユーザー（必須。ビルドするとき） |
| `ambertools_build` | `false` | `true` のホストだけが、ビルドする |
| `ambertools_jobs` | `0` | `make -j` の数。0 なら、CPU の数 |
| `ambertools_cmake_options` | OpenMP のみ | cmake の引数。MPI は `-DMPI=TRUE` に変える |
| `ambertools_profile_enabled` | `true` | ログインシェルで `amber.sh` を読み込む |

## 注意

- ビルドは、数十分から数時間かかる。`prefix` に `amber.sh` があれば、ビルドを飛ばす（版を上げるときは、`ambertools_version` と `ambertools_prefix` を変える）。
- ビルド中に、Miniconda を取得する（`-DDOWNLOAD_MINICONDA=TRUE`）。ネットワークが必要。
- ジョブ（`sbatch`）は、ログインシェルではないので、`/etc/profile.d` が読まれない。ジョブのスクリプトに `source <prefix>/amber.sh` を書く。
- GPU 版の `pmemd.cuda` は、AmberTools に含まれない（有償の Amber が必要）。

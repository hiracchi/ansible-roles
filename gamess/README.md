# gamess

[GAMESS](https://www.msg.chem.iastate.edu/gamess/) をソース tarball からビルドしてインストールする Ansible ロールです。

## 特徴・仕様

- コントローラ上のソース tarball(`gamess_tarball_src`)を転送して展開します。tarball はリポジトリに含めません。
- 対話式の `config` を使わず、`bin/create-install-info.py` で `install.info` を非対話に生成します。
- `make ddi` と `make -j` でビルドします。ビルド済み(`gamess.<版>.x` がある)なら、再実行しても何もしません。
- 既定の構成は gfortran + OpenBLAS + `sockets`(1 ノード内の並列、Slurm のシングルノード利用)です。
- `rungms` の `SCR` / `USERSCR` / `GMSPATH` を、変数の値に書き換えます。
- environment-modules 用の modulefile を作ります。

## クラスタでの使い方(NFS 共有)

`gamess_install_dir` を NFS 上のパスにして、**head ノード 1 台だけ**にこのロールを適用します。
ビルドは 1 回で済み、他のノードは同じパスから実行できます。

```yaml
- hosts: jarvis-01
  roles:
    - role: gamess
      vars:
        gamess_install_dir: /mnt/home1/apps/gamess   # 例
```

### 注意

- **実行するノードにも、`tcsh` が必要です。** `rungms` は csh スクリプトで、シバンを `/usr/bin/tcsh`(`gamess_tcsh_path`)に書き換えます。Ubuntu の `/bin/csh` は BSD csh になることがあり、`rungms` を解釈できません(`Illegal variable name`)。
- **実行するノードにも、`libgfortran5` が必要です。** OpenBLAS は静的リンクなので不要ですが、Fortran の実行時ライブラリは動的リンクです。
- **コンパイラは gcc-14 / gfortran-14 を使います**(`gamess_gcc_version`)。GAMESS 2024R2 は gfortran 14 までしか認識せず、GCC 15(Ubuntu 26.04 の既定)は C23 が既定になって DDI のコンパイルに失敗するためです。`<install_dir>/.toolchain/bin` に `gcc` / `cc` / `gfortran` のリンクを作り、ビルド時だけ PATH の先頭に置きます。
- OpenBLAS は `libopenblas64-pthread-dev` の、64 ビット整数(ILP64)版スタティックライブラリ(`openblas64-pthread/libopenblas64.a`)を使います。GAMESS は 64 ビット整数版を要求します。
- NFS が `root_squash` の場合は、`gamess_become_user` に、その NFS へ書き込めるユーザーを指定します。
- `gamess_scr_dir` は、**実行するノードのローカル**に存在するディレクトリを指定します(既定 `/tmp`)。
- 構成(`gamess_math` など)を変えて再ビルドするときは、`install.info` と `gamess.<版>.x` などを削除してから実行します。
- modulefile は、既定でインストール先の `modulefiles/` に作ります。利用側は `module use <gamess_install_dir>/modulefiles` の後、`module load gamess` で使います。

## ロール変数

`defaults/main.yml` を参照してください。主な変数:

| 変数名 | 既定値 | 説明 |
|---|---|---|
| `gamess_tarball_src` | `~/gamess-2024R2.tar.gz` | コントローラ上のソース tarball |
| `gamess_install_dir` | `/opt/gamess` | 展開・ビルド・実行に使うディレクトリ |
| `gamess_become_user` | `root` | ビルド等を行うユーザー |
| `gamess_exec_version` | `00` | 実行ファイルの版番号(`gamess.00.x`) |
| `gamess_gcc_version` | `14` | 使う gcc / gfortran のバージョン(空ならシステム既定) |
| `gamess_math` / `gamess_mathlib_path` | `openblas` / `/usr/lib/<arch>-linux-gnu/openblas64-pthread` | 数学ライブラリ |
| `gamess_ddi_comm` | `sockets` | DDI の通信方式 |
| `gamess_scr_dir` / `gamess_userscr_dir` | `/tmp` / `~` | `rungms` のスクラッチ |
| `gamess_run_smoke_test` | `false` | ビルド後に exam01 を実行して確認する |

## 実行例

```sh
rungms exam01.inp 00 4 > exam01.log
```

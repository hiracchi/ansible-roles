# proteindf_toolchain

ProteinDF などの計算化学プログラムを、ビルドして動かすための道具を入れるロールです。
コンパイラ、MPI、数値ライブラリ、uv を入れます。ProteinDF 自体のビルドと、結果の置き場所は扱いません。

対象は Debian / Ubuntu 系です。

## 入るもの

| 区分             | 内容                                                                                         |
| :--------------- | :------------------------------------------------------------------------------------------- |
| コンパイラ       | build-essential、gfortran、cmake、pkg-config                                                  |
| MPI              | OpenMPI(`mpirun` と、Slurm の `srun --mpi=pmix` のどちらでも使える)                          |
| 数値ライブラリ   | BLAS、LAPACK、ScaLAPACK(OpenMPI 版)、Eigen、HDF5(OpenMPI 版)、ViennaCL                       |
| 開発ツール       | clang、llvm、flex、bison、git-lfs、rust-all、python3-matplotlib                              |
| Python           | Python 3.14(apt)、uv(GitHub のリリースを `/opt/uv/<版>` に展開し、`/usr/local/bin` にリンク) |
| LibCint          | Ubuntu のパッケージが無いので、ソースから `/usr/local` にビルドして入れる                    |

MPI のライブラリは、実行する側のノードにも必要なので、ビルドする場所と、計算するノードの両方に適用します。

## 主な変数

| 変数                              | 既定値                                | 説明                              |
| :-------------------------------- | :------------------------------------ | :-------------------------------- |
| `proteindf_toolchain_packages`          | (上の表の apt パッケージ)             | apt で入れるパッケージ            |
| `proteindf_toolchain_uv_enabled`        | `true`                                | uv を入れる                       |
| `proteindf_toolchain_uv_version`        | `0.13.14`                             | uv の版(`..._sha256` も合わせる)  |
| `proteindf_toolchain_libcint_enabled`   | `true`                                | LibCint をビルドして入れる        |
| `proteindf_toolchain_libcint_version`   | `6.2.1`                               | LibCint の版(`..._sha256` も合わせる) |
| `proteindf_toolchain_libcint_prefix`    | `/usr/local`                          | LibCint のインストール先          |

版を上げるときは、`..._sha256` も新しいアーカイブの値に変えます。LibCint は、版ごとの印(`<prefix>/lib/.libcint-<版>.installed`)があれば、ビルドをやり直しません。

## 使い方

```yaml
- name: Setup development tools
  hosts: all
  roles:
    - proteindf_toolchain
```

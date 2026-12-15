# proteindf_system

ProteinDF システム（ProteinDF、ProteinDF_bridge、ProteinDF_pytools、QCLObot の 4 つ）を、ソースからビルドして、版ごとのフォルダに入れ、Environment Modules（`module load proteindf/<版>`）で切り替えるロールです。

- ProteinDF（C++）は、CMake でビルドして、`<prefix>` に入れます。Eigen、ViennaCL、BLAS、LAPACK、ScaLAPACK は、変数で指定できます（空なら自動で探します）。
- 3 つの Python パッケージは、`uv` で、`<prefix>/.venv`（指定した Python の版）に入れます。
- 版ごとに、別の `<prefix>` を使うので、複数の版が共存できます。

## 前提

- ビルドの道具（コンパイラ、CMake、OpenMPI、BLAS、LAPACK、ScaLAPACK、Eigen、HDF5、LibCint、uv）は、`proteindf_toolchain` ロールで先に入れておきます。
- ビルドは、`proteindf_system_build: true` の 1 台だけで行い、ほかのホストは、モジュールファイルだけが入ります。入れ先（`prefix`）は、全ホストから見える場所（NFS など）にします。

## 使い方

```yaml
- hosts: asuka-01
  roles:
    - role: proteindf_system
      vars:
        proteindf_system_name: "2025.3.0"
        proteindf_system_root: /mnt/nfs1/toshi/local/proteindf
        proteindf_system_python_version: "3.14"
        proteindf_system_user: toshi
        proteindf_system_build: true
        proteindf_system_components:
          proteindf:         { repo: "https://github.com/ProteinDF/ProteinDF.git", version: "2025.3.0", enabled: true }
          proteindf_bridge:  { repo: "https://github.com/ProteinDF/ProteinDF_bridge.git", version: "2024.03.0", enabled: true }
          proteindf_pytools: { repo: "https://github.com/ProteinDF/ProteinDF_pytools.git", version: "2024.03.0", enabled: true }
          qclobot:           { repo: "https://github.com/ProteinDF/QCLObot.git", version: "2024.03.0", enabled: true }
```

利用する側は、`module load proteindf/2025.3.0`（`PDF_HOME`、`PATH`、`VIRTUAL_ENV`、`LD_LIBRARY_PATH` などが入る）。

## 主な変数

| 変数 | 既定 | 内容 |
| :-- | :-- | :-- |
| `proteindf_system_name` | `""` | この版のラベル（必須）。モジュール名と、入れ先のフォルダ名になる |
| `proteindf_system_root` | `/opt/proteindf` | 版のフォルダを置く親。入れ先（`PDF_HOME`）は、`<root>/<name>` |
| `proteindf_system_python_version` | `"3.14"` | `.venv` の Python の版（uv で指定） |
| `proteindf_system_python_install_dir` | `<root>/python` | uv が取得する Python の置き場。全ノードから見える場所にする |
| `proteindf_system_components` | 4 つ | 各ソフトの `repo`、`version`（タグ、ブランチ、コミット。必須）、`enabled` |
| `proteindf_system_cmake_options` | Release、`-O3 -DNDEBUG` | ProteinDF の cmake の引数 |
| `proteindf_system_use_eigen` | `true` | `-DUSE_EIGEN`。Eigen を使う |
| `proteindf_system_eigen3_dir` | `""` | `-DEigen3_DIR`（Eigen3 の cmake の場所。空なら自動） |
| `proteindf_system_use_viennacl` | `false` | `-DUSE_VIENNACL`。ViennaCL を使う（Boost が必要） |
| `proteindf_system_viennacl_root` | `""` | 環境変数 `VIENNACL_ROOT` として渡す（空なら自動） |
| `proteindf_system_blas_vendor` | `""` | `-DBLA_VENDOR`（例: `OpenBLAS`） |
| `proteindf_system_blas_libraries` | `""` | `-DBLAS_LIBRARIES` |
| `proteindf_system_lapack_libraries` | `""` | `-DLAPACK_LIBRARIES` |
| `proteindf_system_scalapack_libraries` | `""` | `-DSCALAPACK_LIBRARIES` |
| `proteindf_system_extra_library_paths` | `[]` | 実行のとき、モジュールファイルの `LD_LIBRARY_PATH` に足す場所（`<prefix>/lib` は自動） |
| `proteindf_system_build_dir` | `/var/tmp/proteindf-build` | ビルドの作業場所（ローカルのディスク） |
| `proteindf_system_user` | `""` | ビルドと書き込みを行うユーザー（ビルドするとき必須） |
| `proteindf_system_build` | `false` | `true` のホストだけが、ビルドする |
| `proteindf_system_jobs` | `0` | make の並列数。0 なら CPU の数 |
| `proteindf_system_setup_modulefile` | `true` | モジュールファイルを置く |
| `proteindf_system_module_default` | `false` | この版を、`module load proteindf` だけで読まれる版（default）にする |

## 注意

- 版ごとの印（`<prefix>/.ansible/<ソフト>-<版>`）があれば、そのソフトは、ビルドをやり直しません。タグを変えると、そのソフトだけを、同じ `<prefix>` に、入れ直します（ProteinDF が古いファイルを残す可能性があるので、きれいに入れ直すときは、`name` を変えて、別の `<prefix>` に入れてください）。
- Python のパッケージは、PyPI から依存関係を取得します（ネットワークが必要）。
- ジョブ（`sbatch`）では、`module` を初期化してから使います: `source /usr/share/modules/init/bash` のあと `module load proteindf/<版>`。

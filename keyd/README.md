# keyd

Ubuntu 向けに `keyd` を導入し、システム全体のキーリマップを設定するロールです。  
デフォルトでは、US キーボード上で Mac 風の英数／かな切替を行うための設定を配置します。

- 左 Win (`leftmeta`) 単押し → `muhenkan`（英語 / IME オフ）、同時押し → Super
- 右 Win (`rightmeta`) 単押し → `henkan`（日本語 / IME オン）、同時押し → Super

## 要件

- Ubuntu（`keyd` パッケージが APT リポジトリから利用可能であること。Ubuntu 26.04 では `universe` に含まれます）

## 主な変数 (`defaults/main.yml`)

| 変数名 | デフォルト値 | 説明 |
|---|---|---|
| `keyd_package_name` | `keyd` | インストールするパッケージ名 |
| `keyd_config_dir` | `/etc/keyd` | 設定ディレクトリ |
| `keyd_config_path` | `/etc/keyd/default.conf` | 設定ファイルパス |
| `keyd_ids` | `["*"]` | `[ids]` セクションに指定する対象デバイス ID |
| `keyd_main_mappings` | `leftmeta` / `rightmeta` のマッピング | `[main]` セクションのキー定義 |
| `keyd_extra_sections` | `{}` | 追加セクション定義（辞書形式） |
| `keyd_service_name` | `keyd` | systemd サービス名 |
| `keyd_service_enabled` | `true` | サービスの自動起動設定 |
| `keyd_service_state` | `started` | サービスの状態 |

## 使用例

```yaml
- hosts: desktops
  roles:
    - role: keyd
```

CapsLock を Ctrl/Esc にする設定を追加する例：

```yaml
- hosts: desktops
  roles:
    - role: keyd
      vars:
        keyd_main_mappings:
          leftmeta: overload(meta, muhenkan)
          rightmeta: overload(meta, henkan)
          capslock: overload(control, esc)
```

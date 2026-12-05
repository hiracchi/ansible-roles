# fcitx5_mozc

Ubuntu 向けに Fcitx5 と Mozc を導入し、対象ユーザーの入力メソッドと切替ホットキーを設定するロールです。  
`keyd` ロールと組み合わせることで、US キーボード上で Mac 風の英数／かな切替（`Muhenkan` で英語 / IME オフ、`Henkan` で日本語 / IME オン）を実現します。

## 主な変数 (`defaults/main.yml`)

| 変数名 | デフォルト値 | 説明 |
|---|---|---|
| `fcitx5_mozc_packages` | `fcitx5`, `fcitx5-mozc`, `fcitx5-config-qt`, `fcitx5-frontend-all`, `im-config` | インストールするパッケージ一覧 |
| `fcitx5_mozc_users` | `["{{ ansible_user_id }}"]` | Fcitx5 設定を適用する対象ユーザー一覧 |
| `fcitx5_mozc_configure_im_config` | `true` | `im-config -n fcitx5` を実行するかどうか |
| `fcitx5_mozc_default_layout` | `us` | デフォルトのキーボード配列 |
| `fcitx5_mozc_keyboard_im` | `keyboard-us` | 直接入力（英語）側の入力メソッド名 |
| `fcitx5_mozc_trigger_keys` | `[]` | トグル切替キー一覧（空で無効） |
| `fcitx5_mozc_activate_keys` | `["Henkan"]` | 日本語入力（IME オン）にするキー一覧 |
| `fcitx5_mozc_deactivate_keys` | `["Muhenkan"]` | 英語直接入力（IME オフ）にするキー一覧 |

## 使用例

`keyd` ロールと併用する例：

```yaml
- hosts: desktops
  roles:
    - role: keyd
    - role: fcitx5_mozc
      vars:
        fcitx5_mozc_users:
          - toshi
```

## 適用後の注意

- `im-config` の変更を反映するには、デスクトップセッションからの **再ログイン（または再起動）** が必要です。
- Fcitx5 が起動している状態で `~/.config/fcitx5/{config,profile}` を書き換えた場合、ログアウト時に既存の Fcitx5 プロセスが設定を上書きすることがあります。Fcitx5 稼働中に設定を変更したい場合は、事前に `fcitx5` を停止してから適用してください。

# ibus_mozc_overlay

ibus-mozc（Ubuntu GNOME の標準の入力方式）で、Henkan キーを IME オン、Muhenkan キーを IME オフにするロールです。  
Mozc の設定ファイル `~/.config/mozc/config1.db` の `overlay_keymaps` に、Mozc 公式のオーバーレイ `OVERLAY_HENKAN_MUHENKAN_TO_IME_ON_OFF`（値 100）を追加します。  
オーバーレイは選択中の標準キーマップ（MS-IME など）の上に重ねて動作するため、標準のキーマップやほかのキー設定はそのまま残ります。

`keyd` ロール（左右の Win を単押しで `muhenkan` / `henkan`、押したままで Super）と組み合わせて使うことを想定しています。

## 要件

- Ubuntu GNOME + ibus-mozc
- 対象ユーザーが一度 Mozc を使い、`~/.config/mozc/config1.db` が存在すること  
  存在しない場合は設定を飛ばします（失敗にはなりません）。

## 主な変数 (`defaults/main.yml`)

| 変数名 | デフォルト値 | 説明 |
|---|---|---|
| `ibus_mozc_overlay_user` | `""`（空） | 対象ユーザー。**必須**。空の場合はエラーになります |
| `ibus_mozc_overlay_home` | `/home/{{ ibus_mozc_overlay_user }}` | 対象ユーザーのホームディレクトリ |

## 使用例

`keyd` ロールと組み合わせる例：

```yaml
- hosts: desktops
  roles:
    - keyd
    - role: ibus_mozc_overlay
      vars:
        ibus_mozc_overlay_user: toshi
```

## 注意点

- Mozc の設定ファイルを書き換えます。初回だけ `~/.config/mozc/config1.db.bak-ansible` に元の設定を残します。
- オーバーレイが優先されるため、Henkan / Muhenkan の元の割り当て（変換、かな種別の切り替えなど）は使えなくなります。US 配列のキーボードにはこれらのキーがないため、通常は影響しません。
- 右 Win を押したときの入力モード（ひらがな / 英数）は、Mozc の IMEOn に任せています。
- F13 以降のファンクションキーは、xkb で XF86 系のキー（F13 = `XF86Tools` など）に読み替えられ、GNOME が設定アプリを開くため、IME の切り替えには使わないでください。
- 反映されない場合は `ibus restart` か再ログインを試してください。

## 戻し方

```sh
cp -p ~/.config/mozc/config1.db.bak-ansible ~/.config/mozc/config1.db
pkill -x mozc_server
```

バックアップはコピーで戻すので残ります。ロールを再実行すると、オーバーレイがまた追加されます。

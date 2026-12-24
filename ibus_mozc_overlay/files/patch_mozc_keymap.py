#!/usr/bin/env python3
"""Mozc の config1.db (protobuf) の overlay_keymaps に、Henkan / Muhenkan のオーバーレイを追加する。

Mozc の Config にある overlay_keymaps (フィールド 68、repeated enum、packed) に
SessionKeymap の値を入れると、選んだキーマップの上に重ねて適用される。
値 100 (OVERLAY_HENKAN_MUHENKAN_TO_IME_ON_OFF) は、Henkan を IMEOn、Muhenkan を IMEOff にする。
session_keymap (フィールド 41) が何であっても効き、MS-IME などの標準キーマップはそのまま残る。

既存のレコードはバイト単位でそのまま残し、末尾に新しいレコードを追加する。
protobuf では同じ packed フィールドが複数回現れてもよく、値は連結されるため、これで正しい。

使い方: patch_mozc_keymap.py [--check] <config1.db>
標準出力: "changed" または "unchanged"。解析できないときは何も書かず exit 1。
"""
import os
import shutil
import sys
import tempfile

OVERLAY_FIELD = 68  # Config.overlay_keymaps
OVERLAY_HENKAN_MUHENKAN_TO_IME_ON_OFF = 100  # SessionKeymap の値


def read_varint(data, pos):
    result = 0
    shift = 0
    while True:
        if pos >= len(data) or shift > 63:
            raise ValueError("varint が不正")
        b = data[pos]
        pos += 1
        result |= (b & 0x7F) << shift
        if not b & 0x80:
            return result, pos
        shift += 7


def encode_varint(value):
    out = bytearray()
    while True:
        b = value & 0x7F
        value >>= 7
        if value:
            out.append(b | 0x80)
        else:
            out.append(b)
            return bytes(out)


def parse(data):
    """トップレベルのフィールドを (番号, タグの開始, ペイロード開始, 終了) の一覧にする。"""
    fields = []
    pos = 0
    while pos < len(data):
        start = pos
        tag, pos = read_varint(data, pos)
        number, wire = tag >> 3, tag & 7
        if number == 0:
            raise ValueError("フィールド番号が 0")
        if wire == 0:
            payload = pos
            _, pos = read_varint(data, pos)
        elif wire == 1:
            payload = pos
            pos += 8
        elif wire == 2:
            length, pos = read_varint(data, pos)
            payload = pos
            pos += length
        elif wire == 5:
            payload = pos
            pos += 4
        else:
            raise ValueError("未対応の wire type")
        if pos > len(data):
            raise ValueError("末尾が合わない")
        fields.append((number, start, payload, pos))
    return fields


def overlay_values(data):
    """フィールド 68 の値を全部集めて set で返す。"""
    values = set()
    for number, start, payload, end in parse(data):
        if number != OVERLAY_FIELD:
            continue
        wire = read_varint(data, start)[0] & 7
        if wire == 2:
            # packed: 中身は varint の列
            pos = payload
            while pos < end:
                value, pos = read_varint(data, pos)
                if pos > end:
                    raise ValueError("overlay_keymaps の packed の中身が合わない")
                values.add(value)
        elif wire == 0:
            # packed でない形: 1 つの varint
            values.add(read_varint(data, payload)[0])
        else:
            raise ValueError("overlay_keymaps の wire type が想定外")
    return values


def build_record():
    """overlay_keymaps に値 100 を 1 つ入れる、packed のレコードを作る。"""
    payload = encode_varint(OVERLAY_HENKAN_MUHENKAN_TO_IME_ON_OFF)
    tag = encode_varint((OVERLAY_FIELD << 3) | 2)
    return tag + encode_varint(len(payload)) + payload


def main():
    args = sys.argv[1:]
    check = "--check" in args
    args = [a for a in args if a != "--check"]
    if len(args) != 1:
        print("usage: patch_mozc_keymap.py [--check] config1.db", file=sys.stderr)
        return 1
    path = args[0]

    try:
        with open(path, "rb") as f:
            data = f.read()
        if OVERLAY_HENKAN_MUHENKAN_TO_IME_ON_OFF in overlay_values(data):
            print("unchanged")
            return 0
    except (OSError, ValueError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 1

    if check:
        print("changed")
        return 0

    try:
        new_data = data + build_record()
        directory = os.path.dirname(os.path.abspath(path))

        backup = os.path.join(directory, "config1.db.bak-ansible")
        if not os.path.exists(backup):
            shutil.copy2(path, backup)

        mode = os.stat(path).st_mode & 0o7777
        fd, tmp = tempfile.mkstemp(dir=directory, prefix=".config1.db.")
        try:
            with os.fdopen(fd, "wb") as f:
                f.write(new_data)
            os.chmod(tmp, mode)
            os.replace(tmp, path)
        except BaseException:
            if os.path.exists(tmp):
                os.unlink(tmp)
            raise

        with open(path, "rb") as f:
            verify = f.read()
        if OVERLAY_HENKAN_MUHENKAN_TO_IME_ON_OFF not in overlay_values(verify):
            raise ValueError("書き込み後の確認に失敗")
    except (OSError, ValueError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 1

    print("changed")
    return 0


if __name__ == "__main__":
    sys.exit(main())

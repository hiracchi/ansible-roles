#!/usr/bin/env python3
"""Yamaha RTX の設定を読み取り専用で取得する。

使い方:
  rtx_show_config.py <ホスト> <ユーザー> <保存先ディレクトリ>
      [--command config|config-list|environment] [--label LABEL] [--keep N]

  config       show config を取得し、保存先に 0600 で書き出す(既定)。
               直前の保存と同じ内容で --label が無ければ保存しない。
               内容が違えば差分(秘密を含みうる行は伏せる)を表示する。
               保存後、新しい順に --keep 件を残して古いものを削除する。
  config-list  show config list を取得して表示する。保存はしない。
  environment  show environment(ファームウェアの版など)を取得して表示する。保存はしない。
               ルーター内の設定ファイル番号・日時・コメントの一覧。

パスワードは環境変数 SSHPASS から sshpass -e で渡す(引数・表示には出さない)。
設定の内容は表示しない。表示するのは保存先パス・行数・伏せた差分だけ。
ルーターには何も書き込まない(実行するのは show 系コマンドのみ)。
"""
import argparse
import difflib
import os
import re
import select
import subprocess
import sys
import time
from datetime import datetime

SSH_OPTIONS = [
    "-o", "ConnectTimeout=10",
    "-o", "UserKnownHostsFile=/dev/null",
    "-o", "StrictHostKeyChecking=no",
    # RTX は古い鍵交換方式(SHA-1)と ssh-rsa しか提示しないため、互換オプションを有効にする
    "-o", "KexAlgorithms=+diffie-hellman-group14-sha1,diffie-hellman-group1-sha1",
    "-o", "HostKeyAlgorithms=+ssh-rsa",
    "-o", "PubkeyAcceptedAlgorithms=+ssh-rsa",
    "-o", "PubkeyAuthentication=no",
    "-o", "ControlMaster=no",
    "-o", "ControlPath=none",
]

# 実行を許すコマンド(読み取り専用の show 系だけ)
COMMANDS = {
    "config": "show config",
    "config-list": "show config list",
    "environment": "show environment",
}

# 差分表示で行ごと伏せる語(パスワード・鍵・コミュニティ名・認証情報など)
SENSITIVE = re.compile(
    r"password|secret|key|community|myname|auth|encrypted|user\s|crypt|token",
    re.IGNORECASE,
)
MAX_DIFF_LINES = 200
LABEL_RE = re.compile(r"^[A-Za-z0-9_-]{1,32}$")


def read_for(proc, seconds, until_prompt=False):
    out = b""
    end = time.time() + seconds
    while time.time() < end:
        ready, _, _ = select.select([proc.stdout], [], [], 0.3)
        if ready:
            chunk = os.read(proc.stdout.fileno(), 65536)
            if not chunk:
                break
            out += chunk
            if b"--More--" in chunk:
                proc.stdin.write(b" ")
                proc.stdin.flush()
            if until_prompt and re.search(rb"\r?\n> ?$", out):
                break
    return out


def fetch(host, user, command):
    cmd = ["sshpass", "-e", "ssh", "-tt", *SSH_OPTIONS, f"{user}@{host}"]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                            stderr=subprocess.STDOUT)
    read_for(proc, 4)
    proc.stdin.write(command.encode() + b"\r\n")
    proc.stdin.flush()
    raw = read_for(proc, 60, until_prompt=True)
    proc.stdin.write(b"exit\r\n")
    proc.stdin.flush()
    read_for(proc, 2)
    proc.kill()
    return raw


def clean(raw, command):
    text = raw.decode(errors="replace")
    text = re.sub(r"\x1b\[[0-9;?]*[A-Za-z]", "", text).replace("\r", "")
    text = text.replace("--More--", "")
    lines = text.split("\n")
    if lines and lines[0].strip().startswith(command):
        lines = lines[1:]
    while lines and lines[-1].strip() in (">", ""):
        lines.pop()
    return lines


def looks_failed(lines, minimum):
    return len(lines) < minimum or any(l.startswith(("Error", "Invalid")) for l in lines[:3])


def list_backups(backup_dir, host):
    """保存済みファイルを古い順に返す(ファイル名の日時で並べる)。"""
    pattern = re.compile(r"^%s-(\d{8}-\d{6})(?:-[A-Za-z0-9_-]+)?\.cfg$" % re.escape(host))
    found = []
    try:
        names = os.listdir(backup_dir)
    except FileNotFoundError:
        return []
    for name in names:
        m = pattern.match(name)
        if m:
            found.append((m.group(1), name))
    found.sort()
    return [os.path.join(backup_dir, name) for _, name in found]


def masked_diff(old_lines, new_lines):
    out = []
    for line in difflib.unified_diff(old_lines, new_lines, "previous", "current",
                                     lineterm="", n=0):
        if line.startswith(("+++", "---", "@@")):
            out.append(line)
        elif SENSITIVE.search(line):
            out.append(line[0] + "<masked>")
        else:
            out.append(line)
    if len(out) > MAX_DIFF_LINES:
        extra = len(out) - MAX_DIFF_LINES
        out = out[:MAX_DIFF_LINES] + ["... (%d 行省略)" % extra]
    return out


def do_config(args):
    lines = clean(fetch(args.host, args.user, COMMANDS["config"]), COMMANDS["config"])
    # 失敗時(エラー応答・空応答)は保存しない。内容は表示しない
    if looks_failed(lines, 5):
        print("取得に失敗したため保存しませんでした(応答の行数: %d)" % len(lines), file=sys.stderr)
        return 1

    body = "\n".join(lines).strip() + "\n"
    os.makedirs(args.backup_dir, mode=0o700, exist_ok=True)
    os.chmod(args.backup_dir, 0o700)

    existing = list_backups(args.backup_dir, args.host)
    if existing:
        with open(existing[-1]) as f:
            previous = f.read()
        if previous == body and not args.label:
            print("unchanged: %s (前回と同じ内容のため保存しません)" % existing[-1])
            return 0
        if previous != body:
            print("diff against %s:" % os.path.basename(existing[-1]))
            for line in masked_diff(previous.splitlines(), body.splitlines()):
                print(line)

    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    suffix = "-" + args.label if args.label else ""
    path = os.path.join(args.backup_dir, f"{args.host}-{stamp}{suffix}.cfg")
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, "w") as f:
        f.write(body)
    print(f"saved: {path} lines: {body.count(chr(10))}")

    # 保存した後で、新しい順に keep 件を残して古いものを削除する
    files = list_backups(args.backup_dir, args.host)
    stale = files[:-args.keep] if len(files) > args.keep else []
    for old in stale:
        os.remove(old)
    if stale:
        print("pruned: %d" % len(stale))
    return 0


def do_show(args):
    command = COMMANDS[args.command]
    lines = clean(fetch(args.host, args.user, command), command)
    if looks_failed(lines, 2):
        print("取得に失敗しました(応答の行数: %d)" % len(lines), file=sys.stderr)
        return 1
    for line in lines:
        print(line)
    return 0


def parse_args():
    p = argparse.ArgumentParser(description="RTX の設定を読み取り専用で取得する")
    p.add_argument("host")
    p.add_argument("user")
    p.add_argument("backup_dir")
    p.add_argument("--command", choices=sorted(COMMANDS), default="config")
    p.add_argument("--label", default="", help="ファイル名に付けるラベル(例: pre, post)")
    p.add_argument("--keep", type=int, default=30, help="残す世代数(1 以上)")
    args = p.parse_args()
    if args.label and not LABEL_RE.match(args.label):
        p.error("--label は英数字・_・- の 1〜32 文字にしてください")
    if args.keep < 1:
        p.error("--keep は 1 以上にしてください")
    return args


def main():
    args = parse_args()
    if "SSHPASS" not in os.environ:
        print("SSHPASS が設定されていません", file=sys.stderr)
        return 2
    if args.command in ("config-list", "environment"):
        return do_show(args)
    return do_config(args)


if __name__ == "__main__":
    sys.exit(main())

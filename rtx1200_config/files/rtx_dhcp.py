#!/usr/bin/env python3
"""Yamaha RTX の DHCP 固定割り当て(dhcp scope bind)を、望ましい一覧に合わせる。

使い方:
  rtx_dhcp.py <ホスト> <ユーザー> --phase plan|apply|finalize --scope N
      [--prune] [--timer 秒] [--schedule-id N]

  環境変数:
    SSHPASS              ログインパスワード(sshpass -e で渡す)
    RTX_ADMIN_PASSWORD   administrator のパスワード(apply / finalize で必要)
    RTX_DHCP_BINDINGS    望ましい固定割り当ての JSON  [{"ip","mac","name"}, ...]

  plan      現在の設定(show config)と比べて、差分を表示する。何も書き込まない。
  apply     時限再起動(schedule at <月/日> <時:分> * restart)を仕掛けてから、差分のコマンドを送る。
            保存はしない。失敗したときは、時限再起動に任せて元の設定に戻る。
  finalize  時限再起動を取り消して、設定を保存する(save)。

差分の最終行は  "changes: <件数>"  。
終了コード: 0 正常 / 1 取得・接続の失敗 / 2 引数・入力の誤り / 3 適用の失敗(時限再起動が残る)
パスワードは表示しない。設定の全文も表示しない(表示するのは差分の要約だけ)。
"""
import argparse
import datetime
import ipaddress
import json
import os
import re
import select
import subprocess
import sys
import time

SSH_OPTIONS = [
    "-o", "ConnectTimeout=10",
    "-o", "UserKnownHostsFile=/dev/null",
    "-o", "StrictHostKeyChecking=no",
    # RTX は古い鍵交換方式(SHA-1)と ssh-rsa しか提示しないため、互換オプションを有効にする
    "-o", "KexAlgorithms=+diffie-hellman-group14-sha1,diffie-hellman-group1-sha1",
    "-o", "HostKeyAlgorithms=+ssh-rsa",
    "-o", "PubkeyAcceptedAlgorithms=+ssh-rsa",
    "-o", "PubkeyAuthentication=no",
    # ~/.ssh/config の接続共有(ControlMaster)を使わない(別の接続が相乗りして一緒に閉じるため)
    "-o", "ControlMaster=no",
    "-o", "ControlPath=none",
]

PROMPT = re.compile(rb"\r?\n[>#] ?$")
PASSWORD_PROMPT = re.compile(rb"[Pp]assword ?: ?$")
MAC_RE = re.compile(r"^(?:[0-9a-f]{2}:){5}[0-9a-f]{2}$")
BIND_RE = re.compile(
    r"^dhcp scope bind (\d+) (\S+) (?:ethernet )?((?:[0-9a-fA-F]{2}:){5}[0-9a-fA-F]{2})\s*$")
BIND_ANY_RE = re.compile(r"^dhcp scope bind (\d+) (\S+)")
SCOPE_RE = re.compile(r"^dhcp scope (\d+) (\d+\.\d+\.\d+\.\d+)-(\d+\.\d+\.\d+\.\d+)")
SCHEDULE_RE = re.compile(r"^schedule at (\d+) ")


class ConfigError(Exception):
    """入力や現在の設定に問題がある(ルーターには何も書き込んでいない)。"""


class FetchError(ConfigError):
    """ルーターから設定を取得できなかった。"""


class ApplyError(Exception):
    """適用の途中で失敗した(時限再起動が残る)。"""


# ---------------------------------------------------------------------------
# 純粋な関数(ルーターに接続しない。単体で試験できる)
# ---------------------------------------------------------------------------
def normalize_desired(raw, scope_range):
    """望ましい一覧を検証し、{ip: (mac, name)} にする。"""
    desired = {}
    macs = {}
    for item in raw:
        try:
            ip = str(ipaddress.IPv4Address(str(item["ip"]).strip()))
        except (KeyError, ValueError) as e:
            raise ConfigError("IP アドレスが不正です: %r (%s)" % (item, e))
        mac = str(item.get("mac", "")).strip().lower()
        if not MAC_RE.match(mac):
            raise ConfigError("MAC アドレスが不正です: %s (%s)" % (ip, mac))
        if ip in desired:
            raise ConfigError("IP が重複しています: %s" % ip)
        if mac in macs:
            raise ConfigError("MAC が重複しています: %s (%s と %s)" % (mac, macs[mac], ip))
        if scope_range and not (scope_range[0] <= ipaddress.IPv4Address(ip) <= scope_range[1]):
            raise ConfigError("%s は DHCP スコープの範囲外です(%s-%s)" % (ip, *scope_range))
        desired[ip] = (mac, str(item.get("name", "") or ""))
        macs[mac] = ip
    return desired


def parse_scope_range(lines, scope):
    for line in lines:
        m = SCOPE_RE.match(line)
        if m and int(m.group(1)) == scope:
            return ipaddress.IPv4Address(m.group(2)), ipaddress.IPv4Address(m.group(3))
    return None


def parse_binds(lines, scope):
    """{ip: mac} と、管理対象外(text や ipcp 形式など)の行数を返す。"""
    current = {}
    unmanaged = 0
    for line in lines:
        m = BIND_RE.match(line)
        if m and int(m.group(1)) == scope:
            current[m.group(2)] = m.group(3).lower()
            continue
        m = BIND_ANY_RE.match(line)
        if m and int(m.group(1)) == scope:
            unmanaged += 1
    return current, unmanaged


def compute_diff(current, desired, prune):
    add = {ip: desired[ip][0] for ip in desired if ip not in current}
    change = {ip: (current[ip], desired[ip][0])
              for ip in desired if ip in current and current[ip] != desired[ip][0]}
    stale = [ip for ip in current if ip not in desired]
    remove = stale if prune else []
    extra = [] if prune else stale
    return {"add": add, "change": change, "remove": remove, "extra": extra}


def check_final_state(current, diff):
    """適用後の状態で、1 つの MAC に複数の IP を持たせない(RTX は拒否する)。"""
    final = dict(current)
    for ip in diff["remove"]:
        final.pop(ip, None)
    for ip in diff["change"]:
        final.pop(ip, None)
    final.update(diff["add"])
    final.update({ip: new for ip, (_, new) in diff["change"].items()})
    seen = {}
    for ip, mac in final.items():
        if mac in seen:
            raise ConfigError(
                "MAC %s が %s と %s の両方に割り当てられます。既存の割り当てを消す "
                "(rtx_dhcp_prune)か、一覧を直してください" % (mac, seen[mac], ip))
        seen[mac] = ip


def build_commands(diff, scope):
    """削除(no ...)を先に、追加を後に並べる(同じ MAC を移すときの衝突を避ける)。"""
    cmds = []
    for ip in list(diff["remove"]) + list(diff["change"]):
        cmds.append("no dhcp scope bind %d %s" % (scope, ip))
    for ip, mac in sorted(diff["add"].items()) + [
            (ip, new) for ip, (_, new) in sorted(diff["change"].items())]:
        cmds.append("dhcp scope bind %d %s ethernet %s" % (scope, ip, mac))
    return cmds


def count_changes(diff):
    return len(diff["add"]) + len(diff["change"]) + len(diff["remove"])


def describe(diff, desired):
    out = []
    for ip in sorted(diff["add"]):
        out.append("add: %s %s %s" % (ip, diff["add"][ip], desired[ip][1]))
    for ip in sorted(diff["change"]):
        old, new = diff["change"][ip]
        out.append("change: %s %s -> %s %s" % (ip, old, new, desired[ip][1]))
    for ip in sorted(diff["remove"]):
        out.append("remove: %s" % ip)
    for ip in sorted(diff["extra"]):
        out.append("kept (not in list, prune off): %s" % ip)
    return out


def looks_like_error(lines):
    return any(l.startswith(("Error", "Invalid", "Too many", "Cannot")) for l in lines)


# ---------------------------------------------------------------------------
# ルーターとの対話
# ---------------------------------------------------------------------------
class Session:
    def __init__(self, host, user):
        cmd = ["sshpass", "-e", "ssh", "-tt", *SSH_OPTIONS, "%s@%s" % (user, host)]
        self.proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                     stderr=subprocess.STDOUT)
        self.read(PROMPT, 10)

    def read(self, until, timeout):
        out = b""
        end = time.time() + timeout
        while time.time() < end:
            ready, _, _ = select.select([self.proc.stdout], [], [], 0.3)
            if ready:
                chunk = os.read(self.proc.stdout.fileno(), 65536)
                if not chunk:
                    break
                out += chunk
                if b"--More--" in chunk:
                    self.proc.stdin.write(b" ")
                    self.proc.stdin.flush()
                if until.search(out):
                    break
        return out

    def send(self, command, timeout=20, until=PROMPT):
        self.proc.stdin.write(command.encode() + b"\r")
        self.proc.stdin.flush()
        return self.clean(self.read(until, timeout), command)

    @staticmethod
    def clean(raw, command):
        text = raw.decode(errors="replace")
        text = re.sub(r"\x1b\[[0-9;?]*[A-Za-z]", "", text).replace("\r", "")
        text = text.replace("--More--", "")
        lines = text.split("\n")
        if lines and lines[0].strip().startswith(command):
            lines = lines[1:]
        while lines and lines[-1].strip() in (">", "#", ""):
            lines.pop()
        return lines

    def become_admin(self, password):
        if not password:
            raise ConfigError("RTX_ADMIN_PASSWORD が設定されていません(administrator の"
                              "パスワードが必要です)")
        self.proc.stdin.write(b"administrator\r")
        self.proc.stdin.flush()
        raw = self.read(re.compile(PASSWORD_PROMPT.pattern + b"|" + PROMPT.pattern), 10)
        if PASSWORD_PROMPT.search(raw):
            self.proc.stdin.write(password.encode() + b"\r")
            self.proc.stdin.flush()
            raw = self.read(PROMPT, 10)
        if not re.search(rb"\n# ?$", raw):
            raise ConfigError("administrator になれませんでした(パスワードを確認してください)")

    def close(self):
        try:
            self.proc.stdin.write(b"exit\r")
            self.proc.stdin.flush()
            self.read(re.compile(rb"$^"), 2)
        except OSError:
            pass
        self.proc.kill()


def router_now(session):
    """ルーターの現在時刻(show environment の Current time)。"""
    for line in session.send("show environment"):
        m = re.search(r"Current time: (\d{4})/(\d\d)/(\d\d) (\d\d):(\d\d):(\d\d)", line)
        if m:
            return datetime.datetime(*map(int, m.groups()))
    raise ConfigError("ルーターの現在時刻を取得できませんでした")


def restart_stamp(now, seconds):
    """schedule at の「月/日 時:分」。RTX1200 に「+秒」の書式は無いので、分に切り上げる。"""
    t = now + datetime.timedelta(seconds=seconds)
    if t.second or t.microsecond:
        t = t.replace(second=0, microsecond=0) + datetime.timedelta(minutes=1)
    return "%d/%d %d:%02d" % (t.month, t.day, t.hour, t.minute)


def fetch_config(session):
    lines = session.send("show config", timeout=60)
    if len(lines) < 5 or looks_like_error(lines[:3]):
        raise FetchError("show config の取得に失敗しました(応答の行数: %d)" % len(lines))
    return lines


# ---------------------------------------------------------------------------
# 各段階
# ---------------------------------------------------------------------------
def make_plan(config_lines, args, raw_desired):
    scope_range = parse_scope_range(config_lines, args.scope)
    if scope_range is None:
        raise ConfigError("DHCP スコープ %d が現在の設定に見つかりません" % args.scope)
    desired = normalize_desired(raw_desired, scope_range)
    current, unmanaged = parse_binds(config_lines, args.scope)
    diff = compute_diff(current, desired, args.prune)
    check_final_state(current, diff)
    return desired, current, unmanaged, diff


def phase_plan(session_factory, args, raw_desired):
    session = session_factory()
    try:
        config = fetch_config(session)
    finally:
        session.close()
    desired, current, unmanaged, diff = make_plan(config, args, raw_desired)
    print("plan: scope=%d current=%d desired=%d unmanaged=%d"
          % (args.scope, len(current), len(desired), unmanaged))
    for line in describe(diff, desired):
        print(line)
    print("changes: %d" % count_changes(diff))
    return 0


def phase_apply(session_factory, args, raw_desired, admin_password):
    session = session_factory()
    try:
        config = fetch_config(session)
        desired, current, unmanaged, diff = make_plan(config, args, raw_desired)
        if count_changes(diff) == 0:
            print("changes: 0")
            return 0
        used = {int(m.group(1)) for l in config for m in [SCHEDULE_RE.match(l)] if m}
        if args.schedule_id in used:
            raise ConfigError("schedule at %d は既に使われています。--schedule-id を変えてください"
                              % args.schedule_id)
        commands = build_commands(diff, args.scope)
        session.become_admin(admin_password)

        stamp = restart_stamp(router_now(session), args.timer)
        out = session.send("schedule at %d %s * restart" % (args.schedule_id, stamp))
        if looks_like_error(out):
            raise ConfigError("時限再起動を設定できませんでした: %s" % " / ".join(out[:2]))
        print("timer: %s に自動で再起動します(約 %d 秒後。finalize で取り消し)"
              % (stamp, args.timer))

        for command in commands:
            out = session.send(command)
            if looks_like_error(out):
                print("error: %s -> %s" % (command, " / ".join(out[:2])), file=sys.stderr)
                raise ApplyError("コマンドが失敗しました。保存はしていません。%s に"
                                 "自動で再起動して、保存済みの設定に戻ります" % stamp)
        print("applied: %d コマンド(保存はまだです)" % len(commands))
        return 0
    finally:
        session.close()


def phase_finalize(session_factory, args, admin_password):
    session = session_factory()
    try:
        session.become_admin(admin_password)
        out = session.send("no schedule at %d" % args.schedule_id)
        if looks_like_error(out):
            raise ApplyError("時限再起動を取り消せませんでした: %s" % " / ".join(out[:2]))
        out = session.send("save", timeout=30)
        if looks_like_error(out):
            raise ApplyError("save に失敗しました: %s" % " / ".join(out[:2]))
        print("saved")
        return 0
    finally:
        session.close()


def parse_args(argv=None):
    p = argparse.ArgumentParser(description="RTX の DHCP 固定割り当てを一覧に合わせる")
    p.add_argument("host")
    p.add_argument("user")
    p.add_argument("--phase", choices=["plan", "apply", "finalize"], required=True)
    p.add_argument("--scope", type=int, default=1)
    p.add_argument("--prune", action="store_true", help="一覧にない既存の割り当てを削除する")
    p.add_argument("--timer", type=int, default=600, help="時限再起動までの秒数(1〜3600)")
    p.add_argument("--schedule-id", type=int, default=99)
    args = p.parse_args(argv)
    if not 1 <= args.timer <= 3600:
        p.error("--timer は 1〜3600 にしてください")
    if not 1 <= args.scope <= 65535:
        p.error("--scope は 1〜65535 にしてください")
    return args


def main(argv=None, session_factory=None):
    args = parse_args(argv)
    if "SSHPASS" not in os.environ and session_factory is None:
        print("SSHPASS が設定されていません", file=sys.stderr)
        return 2
    try:
        raw_desired = json.loads(os.environ.get("RTX_DHCP_BINDINGS", "[]"))
        if not isinstance(raw_desired, list):
            raise ValueError("リストではありません")
    except ValueError as e:
        print("RTX_DHCP_BINDINGS が不正です: %s" % e, file=sys.stderr)
        return 2
    admin_password = os.environ.get("RTX_ADMIN_PASSWORD", "")
    factory = session_factory or (lambda: Session(args.host, args.user))
    try:
        if args.phase == "plan":
            return phase_plan(factory, args, raw_desired)
        if args.phase == "apply":
            return phase_apply(factory, args, raw_desired, admin_password)
        return phase_finalize(factory, args, admin_password)
    except FetchError as e:
        print("error: %s" % e, file=sys.stderr)
        return 1
    except ConfigError as e:
        print("error: %s" % e, file=sys.stderr)
        return 2
    except ApplyError as e:
        print("error: %s" % e, file=sys.stderr)
        return 3


if __name__ == "__main__":
    sys.exit(main())

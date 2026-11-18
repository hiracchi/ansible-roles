#!/usr/bin/env bash
# Slurm ノードのトラブルシューティングを行う。slurmctld のホスト (jarvis-01) で実行する。
#
# 使い方:
#   slurm-check [-f] [-u ssh_user] [<ノード名>]
#     <ノード名>  そのノードだけを検査する
#     (省略)      sinfo で DOWN / DRAIN / FAIL / NOT_RESPONDING などの状態のノードを探し、すべて検査する
#     -f   munge / slurmd が動いていない場合、再起動を提案する。実行前に必ず y/N で確認する
#     -u   ノードへ ssh するユーザー(省略時は現在のユーザー)
#     -h   このヘルプを表示
#
# 既定は読み取り専用。設定ファイルは変更しない。再起動は -f を付け、確認に y と答えた場合のみ行う。
# sudo は「sudo -n」(パスワードなし)でのみ使う。権限がない項目は SKIP と表示する。
#
# 例:
#   slurm-check
#   slurm-check jarvis-z3-04
#   slurm-check -f jarvis-z3-04

set -uo pipefail

SLURM_CONF="${SLURM_CONF:-/etc/slurm/slurm.conf}"
SSH_OPTS=(-o BatchMode=yes -o ConnectTimeout=10)
SKEW_WARN=60    # 秒。これを超えると WARN
SKEW_NG=300     # 秒。munge はこれ以上のずれを拒否する

FIX=0
SSH_USER=""
NODE=""
NG_COUNT=0
WARN_COUNT=0

usage() {
  cat <<'EOF'
Slurm ノードのトラブルシューティングを行う。slurmctld のホスト (jarvis-01) で実行する。

使い方:
  slurm-check [-f] [-u ssh_user] [<ノード名>]
    <ノード名>  そのノードだけを検査する
    (省略)      sinfo で DOWN / DRAIN / FAIL / NOT_RESPONDING などの状態のノードを探し、すべて検査する
    -f   munge / slurmd が動いていない場合、再起動を提案する。実行前に必ず y/N で確認する
    -u   ノードへ ssh するユーザー(省略時は現在のユーザー)
    -h   このヘルプを表示

既定は読み取り専用。再起動は -f を付け、確認に y と答えた場合のみ行う。
EOF
}

while getopts ":fu:h" opt; do
  case "$opt" in
    f) FIX=1 ;;
    u) SSH_USER="$OPTARG" ;;
    h) usage; exit 0 ;;
    *) echo "不正なオプションです: -$OPTARG" >&2; usage >&2; exit 2 ;;
  esac
done
shift $((OPTIND - 1))

if [ $# -gt 1 ]; then
  usage >&2
  exit 2
fi
NODE_ARG="${1:-}"

# 結果 1 行を表示する。OK / WARN / NG / SKIP / INFO
report() {
  printf '  [%s] %s: %s\n' "$1" "$2" "$3"
  case "$1" in
    NG) NG_COUNT=$((NG_COUNT + 1)) ;;
    WARN) WARN_COUNT=$((WARN_COUNT + 1)) ;;
  esac
}

# ノード上でコマンドを実行する(ssh のみ。BatchMode のため鍵認証が必要)
remote() {
  ssh "${SSH_OPTS[@]}" ${SSH_USER:+-l "$SSH_USER"} "$NODE" "$@"
}

finish() {
  echo
  echo "== 結果: NG=${NG_COUNT} WARN=${WARN_COUNT}"
  if [ "$NG_COUNT" -gt 0 ]; then
    exit 1
  fi
  exit 0
}

# 1 台のノードを検査する。NODE に対象ノード名を入れてから呼ぶ
check_node() {
  NODE="$1"
  echo
  echo "== ノード ${NODE} (slurmctld の情報)"

  local node_info state reason node_addr slurmd_start local_hash remote_hash
  local munge_state slurmd_state key_info remote_time skew abs logs

  node_info=$(scontrol show node "$NODE" 2>&1 || true)
  if ! grep -q "NodeName=${NODE}\b" <<<"$node_info"; then
    report NG "ノード定義" "slurm.conf に ${NODE} がありません(範囲指定を含め確認してください)"
    return
  fi

  state=$(sed -n 's/.*State=\([^ ]*\).*/\1/p' <<<"$node_info" | head -n 1)
  reason=$(sed -n 's/^ *Reason=//p' <<<"$node_info" | head -n 1)
  node_addr=$(sed -n 's/.*NodeAddr=\([^ ]*\).*/\1/p' <<<"$node_info" | head -n 1)
  slurmd_start=$(sed -n 's/.*SlurmdStartTime=\([^ ]*\).*/\1/p' <<<"$node_info" | head -n 1)

  case "$state" in
    *DOWN*|*DRAIN*|*NOT_RESPONDING*)
      report WARN "ノード状態" "${state} (理由: ${reason:-なし})" ;;
    *)
      report OK "ノード状態" "${state}" ;;
  esac

  if [ -n "$node_addr" ] && getent hosts "$node_addr" >/dev/null 2>&1; then
    report OK "名前解決" "${node_addr} -> $(getent hosts "$node_addr" | awk '{print $1}' | head -n 1)"
  else
    report NG "名前解決" "NodeAddr=${node_addr:-(なし)} を解決できません"
  fi

  if [ -n "$slurmd_start" ] && [ "$slurmd_start" != "None" ]; then
    report OK "slurmd 登録" "SlurmdStartTime=${slurmd_start}"
  else
    report WARN "slurmd 登録" "slurmd が slurmctld に登録されていません(SlurmdStartTime=None)"
  fi

  echo "  -- ノードへの ssh 検査"
  if ! remote true >/dev/null 2>&1; then
    report NG "ssh" "接続できません(ネットワーク、鍵、ユーザー -u を確認してください)"
    return
  fi
  report OK "ssh" "接続できました"

  munge_state=$(remote 'systemctl is-active munge' 2>/dev/null || true)
  slurmd_state=$(remote 'systemctl is-active slurmd' 2>/dev/null || true)

  if [ "$munge_state" = "active" ]; then
    report OK "munge" "active"
  else
    report NG "munge" "${munge_state:-不明}"
  fi

  if [ "$slurmd_state" = "active" ]; then
    report OK "slurmd" "active"
  else
    report NG "slurmd" "${slurmd_state:-不明}"
  fi

  if remote 'getent passwd munge' >/dev/null 2>&1; then
    report OK "munge ユーザー" "存在します"
  else
    report NG "munge ユーザー" "存在しません(systemd の status=217/USER の原因になります)"
  fi

  key_info=$(remote 'sudo -n stat -c "%U:%G %a" /etc/munge/munge.key' 2>/dev/null || true)
  if [ -z "$key_info" ]; then
    report SKIP "munge.key" "sudo -n で確認できません"
  elif [ "$key_info" = "munge:munge 400" ]; then
    report OK "munge.key" "${key_info}"
  else
    report WARN "munge.key" "${key_info}(想定: munge:munge 400)"
  fi

  remote_time=$(remote 'date +%s' 2>/dev/null || true)
  if [[ "$remote_time" =~ ^[0-9]+$ ]]; then
    skew=$(( remote_time - $(date +%s) ))
    abs=${skew#-}
    if [ "$abs" -ge "$SKEW_NG" ]; then
      report NG "時刻ずれ" "${skew} 秒(munge は ${SKEW_NG} 秒以上のずれを拒否します)"
    elif [ "$abs" -ge "$SKEW_WARN" ]; then
      report WARN "時刻ずれ" "${skew} 秒"
    else
      report OK "時刻ずれ" "${skew} 秒"
    fi
  else
    report SKIP "時刻ずれ" "ノードの時刻を取得できません"
  fi

  local_hash=""
  if [ -r "$SLURM_CONF" ]; then
    local_hash=$(sha256sum "$SLURM_CONF" | cut -c1-16)
  fi
  remote_hash=$(remote "sha256sum /etc/slurm/slurm.conf" 2>/dev/null | cut -c1-16 || true)
  if [ -z "$remote_hash" ]; then
    report NG "slurm.conf (ノード)" "読めないか存在しません"
  elif [ -z "$local_hash" ]; then
    report SKIP "slurm.conf 一致" "制御ノードの slurm.conf を読めません"
  elif [ "$local_hash" = "$remote_hash" ]; then
    report OK "slurm.conf 一致" "制御ノードと同じ内容"
  else
    report NG "slurm.conf 一致" "制御ノードと内容が違います(配り直しが必要かもしれません)"
  fi

  logs=$(remote 'sudo -n journalctl -u munge -u slurmd -b --no-pager -n 10' 2>/dev/null || true)
  if [ -z "$logs" ]; then
    report SKIP "直近ログ" "sudo -n で取得できません。ノード上で journalctl を確認してください"
  else
    report INFO "直近ログ(munge / slurmd、末尾 10 行)" ""
    sed 's/^/      /' <<<"$logs"
  fi

  if [ "$FIX" -eq 1 ]; then
    echo "  -- 再起動の確認(-f 指定時のみ)"
    local svc cur ans
    for svc in munge slurmd; do
      cur=$(remote "systemctl is-active $svc" 2>/dev/null || true)
      if [ "$cur" = "active" ]; then
        continue
      fi
      ans=n
      read -r -p "  ${svc} は ${cur:-不明} です。${NODE} で ${svc} を再起動しますか? [y/N] " ans </dev/tty || ans=n
      if [[ "$ans" =~ ^[yY]$ ]]; then
        if remote "sudo -n systemctl restart $svc"; then
          echo "  ${svc} を再起動しました。結果は再度このスクリプトで確認してください"
        else
          echo "  ${svc} の再起動に失敗しました(sudo -n の権限、またはログを確認してください)"
        fi
      else
        echo "  ${svc} の再起動はスキップしました"
      fi
    done
  fi
}

echo "== 制御ノード (slurmctld)"

if scontrol ping >/dev/null 2>&1; then
  report OK "scontrol ping" "slurmctld に応答"
else
  report NG "scontrol ping" "slurmctld に応答なし。制御ノードの slurmctld を確認してください"
fi

NODES=()
if [ -n "$NODE_ARG" ]; then
  NODES=("$NODE_ARG")
else
  echo "== sinfo で問題のあるノードを検出"
  if ! command -v sinfo >/dev/null 2>&1; then
    report NG "sinfo" "コマンドが見つかりません(slurmctld のホストで実行してください)"
    finish
  fi
  mapfile -t NODES < <(sinfo -h -N -o "%N %T" 2>/dev/null \
    | awk 'tolower($2) ~ /down|drain|fail|unk|not_resp|\*$/ {print $1}' | sort -u)
  if [ "${#NODES[@]}" -eq 0 ]; then
    report OK "sinfo" "DOWN / DRAIN / 応答なしのノードはありません"
    finish
  fi
  echo "  検査対象: ${NODES[*]}"
fi

for n in "${NODES[@]}"; do
  check_node "$n"
done

echo
echo "注意: ノードが復旧して slurmd が登録されても、状態が DOWN / DRAIN のままなら、"
echo "      sudo slurm-resume-node <ノード名> で復帰させてください(このスクリプトは resume しません)。"

finish

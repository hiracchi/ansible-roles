#!/usr/bin/env python3
"""Yamaha RTX の SNMP (ipAdEntIfIndex) から、ifIndex ごとの IPv4 アドレスを読み取り専用で取得する。

使い方:
  RTX_SNMP_COMMUNITY=<コミュニティ> rtx_ip_snmp.py <ルーターIP> [-i N ...] [-v 2c] [--json]

コミュニティ文字列は環境変数 RTX_SNMP_COMMUNITY から読む(引数・表示には出さない)。
取得に失敗した場合は、空の結果を返さずに終了コード 1 で終わる。
"""
import argparse
import asyncio
import json
import os
import sys
from typing import Dict, List

from pysnmp.hlapi.v3arch.asyncio import (
    SnmpEngine,
    CommunityData,
    UdpTransportTarget,
    ContextData,
    ObjectType,
    ObjectIdentity,
    walk_cmd,
)

OID_IP_AD_ENT_IF_INDEX = "1.3.6.1.2.1.4.20.1.2"
DEFAULT_IFINDEXES = [1, 2, 3]
COMMUNITY_ENV = "RTX_SNMP_COMMUNITY"


class SnmpError(Exception):
    """SNMP の走査に失敗したことを示す例外"""


async def walk_ips_by_ifindex(
    router_ip: str,
    community: str,
    port: int,
    snmp_version: str,
    timeout: float,
    retries: int,
    wanted: List[int],
) -> Dict[int, List[str]]:
    """ipAdEntIfIndex を走査し、指定した ifIndex ごとの IP アドレス一覧を返す (非同期)"""
    mp_model = 0 if snmp_version == "1" else 1  # 0: SNMPv1, 1: SNMPv2c
    transport_target = await UdpTransportTarget.create(
        (router_ip, port), timeout=timeout, retries=retries
    )
    snmp_engine = SnmpEngine()
    result: Dict[int, List[str]] = {idx: [] for idx in wanted}

    try:
        async for (error_indication, error_status, error_index, var_binds) in walk_cmd(
            snmp_engine,
            CommunityData(community, mpModel=mp_model),
            transport_target,
            ContextData(),
            ObjectType(ObjectIdentity(OID_IP_AD_ENT_IF_INDEX)),
            lexicographicMode=False,
        ):
            if error_indication:
                raise SnmpError(str(error_indication))
            if error_status:
                raise SnmpError(
                    f"SNMP エラー: {error_status.prettyPrint()} (index {error_index})"
                )

            for name, val in var_binds:
                try:
                    if_index = int(val)
                except (ValueError, TypeError):
                    continue
                if if_index in result:
                    # OID の末尾 4 要素が IPv4 アドレス
                    ip_address = ".".join(name.prettyPrint().split(".")[-4:])
                    if ip_address not in result[if_index]:
                        result[if_index].append(ip_address)
    finally:
        snmp_engine.close_dispatcher()

    return result


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="YAMAHA RTX から SNMP 経由で ifIndex ごとの IP アドレスを取得します (読み取り専用)。"
    )
    parser.add_argument("router_ip", help="対象ルーターの IP アドレス")
    parser.add_argument("-p", "--port", type=int, default=161, help="SNMP ポート (デフォルト: 161)")
    parser.add_argument(
        "-v", "--version", choices=["1", "2c"], default="2c",
        help="SNMP バージョン (デフォルト: 2c)",
    )
    parser.add_argument("-t", "--timeout", type=float, default=2.0, help="タイムアウト秒数 (デフォルト: 2.0)")
    parser.add_argument("-r", "--retries", type=int, default=2, help="リトライ回数 (デフォルト: 2)")
    parser.add_argument(
        "-i", "--ifindex", type=int, action="append", dest="ifindexes",
        help="取得する ifIndex (複数指定可。省略時は 1 2 3)",
    )
    parser.add_argument("--json", action="store_true", help="結果を JSON 形式で出力")
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    community = os.environ.get(COMMUNITY_ENV, "")
    if not community:
        print(f"環境変数 {COMMUNITY_ENV} が未設定です", file=sys.stderr)
        return 2

    wanted = args.ifindexes or DEFAULT_IFINDEXES
    try:
        result = asyncio.run(
            walk_ips_by_ifindex(
                router_ip=args.router_ip,
                community=community,
                port=args.port,
                snmp_version=args.version,
                timeout=args.timeout,
                retries=args.retries,
                wanted=wanted,
            )
        )
    except SnmpError as exc:
        print(f"SNMP の取得に失敗しました: {exc}", file=sys.stderr)
        return 1

    if args.json:
        print(json.dumps({str(idx): result[idx] for idx in wanted}, indent=2))
    else:
        for idx in wanted:
            ips = ", ".join(result[idx]) if result[idx] else "(なし)"
            print(f"ifIndex {idx}: {ips}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

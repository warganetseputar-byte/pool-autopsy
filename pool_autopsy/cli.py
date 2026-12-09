from __future__ import annotations

import argparse
import json
import re
import sys
import time
from collections import Counter
from datetime import datetime, timedelta, timezone
from pathlib import Path

from .clients import CoinGeckoOnchain, SolanaRPC
from .memo import render_html, render_markdown
from .models import PoolSnapshot
from .scoring import evaluate

ROOT = Path(__file__).resolve().parent.parent


def load_mock(now: datetime | None = None) -> list[PoolSnapshot]:
    now = now or datetime.now(timezone.utc)
    raw = json.loads((ROOT / "data" / "mock_pools.json").read_text())
    snaps = []
    for p in raw["pools"]:
        age = p.pop("age_hours", None)
        created = (now - timedelta(hours=age)).isoformat() if age is not None else None
        snaps.append(PoolSnapshot(
            source="mock:synthetic-fixture(data/mock_pools.json)",
            rpc_source="mock:synthetic-fixture",
            pool_created_at=created, **p))
    return snaps


def fetch_live(mint: str | None, pages: int, use_rpc: bool) -> list[PoolSnapshot]:
    cg = CoinGeckoOnchain()
    snaps = cg.token_pools(mint) if mint else cg.new_solana_pools(pages)
    if use_rpc:
        rpc = SolanaRPC()
        for s in snaps:
            rpc.enrich(s)
    return snaps


def run_once(snaps, out_dir: Path | None) -> list:
    autopsies = [evaluate(s) for s in snaps]
    autopsies.sort(key=lambda a: -a.risk_score)
    for a in autopsies:
        s = a.snapshot
        risk = f"{a.risk_score:5}/100" if a.coverage_pct >= 50 else "  n/a   "
        print(f"[{a.decision:7}] {s.base_symbol:32} risk={risk} "
              f"coverage={a.coverage_pct:5}%  pool={s.pool_address}")
    if out_dir:
        out_dir.mkdir(parents=True, exist_ok=True)
        (out_dir / "report.html").write_text(render_html(autopsies))
        (out_dir / "evidence.json").write_text(
            json.dumps([a.to_dict() for a in autopsies], indent=2))
        (out_dir / "run.json").write_text(json.dumps({
            "generated_at_utc": datetime.now(timezone.utc).isoformat(),
            "pool_count": len(autopsies),
            "decisions": dict(Counter(a.decision for a in autopsies)),
            "sources": sorted({a.snapshot.source for a in autopsies}),
            "rpc_sources": sorted({a.snapshot.rpc_source for a in autopsies
                                    if a.snapshot.rpc_source}),
        }, indent=2))
        for a in autopsies:
            # Symbols repeat across pools; suffix the pool address so memos
            # never silently overwrite each other.
            slug = re.sub(r"[^a-z0-9]+", "-",
                          a.snapshot.base_symbol.lower()).strip("-") or "pool"
            name = f"{slug}-{a.snapshot.pool_address[:8].lower()}.md"
            (out_dir / name).write_text(render_markdown(a))
        print(f"\nWrote report.html, evidence.json, run.json and "
              f"{len(autopsies)} memos to {out_dir}")
    return autopsies


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="pool_autopsy",
        description="Grounded Solana new-pool risk scout. Research only; never trades.")
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name in ("scout", "watch"):
        p = sub.add_parser(name)
        p.add_argument("--mock", action="store_true",
                       help="offline synthetic fixture (labeled, not market data)")
        p.add_argument("--live", action="store_true",
                       help="live CoinGecko onchain data (key via COINGECKO_API_KEY; "
                            "keyless GeckoTerminal fallback is labeled as such)")
        p.add_argument("--mint", help="evaluate pools for one Solana mint instead of new pools")
        p.add_argument("--pages", type=int, default=1)
        p.add_argument("--no-rpc", action="store_true", help="skip Solana RPC authority/holder checks")
        p.add_argument("--out", default="out", help="output directory ('' to disable)")
        if name == "watch":
            p.add_argument("--interval", type=int, default=300, help="seconds between scans")
            p.add_argument("--iterations", type=int, default=0, help="0 = run until Ctrl-C")
    args = ap.parse_args(argv)
    if args.mock == args.live:
        ap.error("choose exactly one of --mock or --live")
    out_dir = Path(args.out) if args.out else None

    def scan():
        snaps = load_mock() if args.mock else fetch_live(args.mint, args.pages, not args.no_rpc)
        if not snaps:
            print("No pools returned by the source; nothing to evaluate.", file=sys.stderr)
            return []
        return run_once(snaps, out_dir)

    if args.cmd == "scout":
        return 0 if scan() else 1

    seen: dict[str, str] = {}  # pool -> decision, so watch only alerts on change
    iteration = 0
    while True:
        iteration += 1
        for a in scan():
            prev = seen.get(a.snapshot.pool_address)
            if prev != a.decision:
                print(f"ALERT {a.snapshot.base_symbol}: {prev or 'new'} -> {a.decision} "
                      f"(risk {a.risk_score}/100, coverage {a.coverage_pct}%)")
                seen[a.snapshot.pool_address] = a.decision
        if args.iterations and iteration >= args.iterations:
            return 0
        time.sleep(args.interval)


if __name__ == "__main__":
    raise SystemExit(main())

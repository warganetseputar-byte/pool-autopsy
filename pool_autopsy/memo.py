"""Render an Autopsy as a Markdown memo + a self-contained HTML report."""
from __future__ import annotations

import html
import json

from .models import Autopsy

DISCLAIMER = ("Research only — not financial advice. This agent never trades, "
              "signs, or moves funds. REVIEW means 'no red flag detected in the "
              "fields checked', never 'buy'.")
ATTRIBUTION = "Data by CoinGecko API (onchain) and Solana JSON-RPC."


def attribution_for(source: str) -> str:
    """Attribution must name the source actually used — never claim
    CoinGecko-key data for the no-key fallback or the mock fixture."""
    if source.startswith("coingecko-"):
        return ATTRIBUTION
    if source.startswith("geckoterminal-public"):
        return ("Data by GeckoTerminal public API (no-key fallback; "
                "not CoinGecko-key data) and Solana JSON-RPC.")
    if source.startswith("mock:"):
        return "Synthetic mock data (labeled fixture, not market data)."
    return f"Data source: {source}."


def render_markdown(a: Autopsy) -> str:
    s = a.snapshot
    lines = [
        f"# Pool Autopsy — {s.base_symbol} on {s.dex}",
        "",
        f"**Decision: {a.decision}** · risk score {a.risk_score}/100 · "
        f"evidence coverage {a.coverage_pct}%",
        "",
        f"- Pool: `{s.pool_address}`",
        f"- Base mint: `{s.base_mint}`",
        f"- Source: `{s.source}`" + (f" + `{s.rpc_source}`" if s.rpc_source else ""),
        f"- Evidence hash (sha256 of canonical snapshot): `{a.evidence_hash}`",
        "",
        "## Findings (every number cites its source field)",
        "",
        "| Rule | Verdict | Points | Claim | Evidence |",
        "|---|---|---|---|---|",
    ]
    for f in a.findings:
        ev = ", ".join(f"{k}={v}" for k, v in f.evidence.items())
        lines.append(f"| {f.rule} | {f.verdict} | {f.points:g}/{f.max_points:g} | "
                     f"{f.claim} | {ev} |")
    lines += ["", "## Counter-evidence / what would change this call", ""]
    lines += [f"- {c}" for c in a.counter_evidence]
    unknowns = [f.rule for f in a.findings if f.verdict == "unknown"]
    if unknowns:
        lines += ["", f"Unknown (abstained, not assumed safe): {', '.join(unknowns)}."]
    lines += ["", f"_{attribution_for(s.source)}_", "", f"_{DISCLAIMER}_", ""]
    return "\n".join(lines)


def render_html(autopsies: list[Autopsy], title: str = "Pool Autopsy — Solana new-pool risk scout") -> str:
    cards = []
    colors = {"AVOID": "#c0392b", "WATCH": "#d4850a", "REVIEW": "#1e8449", "ABSTAIN": "#616a6b"}
    for a in autopsies:
        s = a.snapshot
        rows = "".join(
            f"<tr><td>{html.escape(f.rule)}</td><td>{f.verdict}</td>"
            f"<td>{f.points:g}/{f.max_points:g}</td><td>{html.escape(f.claim)}</td>"
            f"<td><code>{html.escape(json.dumps(f.evidence))}</code></td></tr>"
            for f in a.findings)
        cards.append(f"""
        <section class="card">
          <h2>{html.escape(s.base_symbol)} <span class="dex">on {html.escape(s.dex)}</span>
            <span class="badge" style="background:{colors[a.decision]}">{a.decision}</span></h2>
          <p>Risk score <b>{a.risk_score}/100</b> · evidence coverage <b>{a.coverage_pct}%</b><br>
          Pool <code>{html.escape(s.pool_address)}</code> · Mint <code>{html.escape(s.base_mint)}</code><br>
          Source <code>{html.escape(s.source)}</code> · evidence hash <code>{a.evidence_hash[:16]}…</code></p>
          <table><tr><th>Rule</th><th>Verdict</th><th>Points</th><th>Claim</th><th>Evidence</th></tr>{rows}</table>
          <p><b>Counter-evidence:</b> {html.escape(' '.join(a.counter_evidence))}</p>
        </section>""")
    return f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><title>{html.escape(title)}</title>
<style>
 body{{font-family:system-ui,sans-serif;margin:2rem auto;max-width:960px;padding:0 1rem;color:#1c1c1c}}
 .card{{border:1px solid #ddd;border-radius:12px;padding:1rem 1.25rem;margin:1rem 0}}
 .badge{{color:#fff;border-radius:999px;padding:.15rem .6rem;font-size:.8rem;vertical-align:middle}}
 .dex{{color:#666;font-weight:normal}} table{{border-collapse:collapse;width:100%;font-size:.85rem}}
 td,th{{border-bottom:1px solid #eee;padding:.35rem;text-align:left;vertical-align:top}}
 code{{font-size:.78rem;word-break:break-all}}
</style></head><body>
<h1>{html.escape(title)}</h1>
<p>Autonomous scout: screens new Solana pools, cites every number to its source
field, abstains when data is missing, and never trades.</p>
{''.join(cards)}
<footer><p>{html.escape(' '.join(sorted({attribution_for(a.snapshot.source) for a in autopsies})))}</p><p><i>{DISCLAIMER}</i></p></footer>
</body></html>"""

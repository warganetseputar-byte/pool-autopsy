# Pool Autopsy — grounded Solana new-pool risk scout

An autonomous research agent for the **Long Tail: AI Agents with CoinGecko Data**
track (CoinGecko × Superteam Earn). It screens newly created Solana pools and
writes a short "autopsy" memo per pool in which **every number cites the exact
source field it came from**. When data is missing it **abstains** instead of
guessing, it always shows **counter-evidence**, and it can only ever say
`AVOID / WATCH / REVIEW / ABSTAIN` — never "buy". It never trades, signs, or
moves funds.

Built from scratch during the hackathon window (started 9 Dec 2026); this is a
new project, not a reskin of the Builder Kit recipe (the kit's AI-Agents example
is a 24/7 news/movers brief linked to a wallet; Pool Autopsy is a falsifiable
risk-evidence engine for new pools).

![Scout board (synthetic mock run)](screenshots/01-scout-board.png)
![Autopsy memo findings (synthetic mock run)](screenshots/02-autopsy-memo.png)
![Terminal run](screenshots/03-terminal.png)
![Live public run board, 9 Dec 2026](screenshots/04-live-board.png)

> Screenshots 01–03 are renders of the labeled synthetic mock fixture so the
> repo is reviewable offline; mock numbers are never presented as market
> data. Screenshot 04 is a real live run on 9 Dec 2026 through the keyless
> GeckoTerminal public fallback (labeled as such, not CoinGecko-key data);
> its full evidence is in `examples-live/`.

## Quick start (no key, offline, 10 seconds)

```bash
python3 -m pool_autopsy scout --mock          # synthetic fixture, clearly labeled
python3 -m unittest discover -s tests -v      # 14 tests
```

Output: a ranked board on stdout plus `out/report.html`, `out/evidence.json`,
and one Markdown memo per pool.

## Live mode

```bash
cp .env.example .env   # then export the values in your shell; never commit keys
export COINGECKO_API_KEY=...        # Analyst (hackathon) or Demo key
export COINGECKO_PLAN=pro           # or: demo
python3 -m pool_autopsy scout --live                 # newest Solana pools
python3 -m pool_autopsy scout --live --mint <MINT>   # pools for one token
python3 -m pool_autopsy watch --live --interval 300  # autonomous: alert on decision change
```

Without a key, `--live` falls back to the keyless GeckoTerminal public API and
labels the source `geckoterminal-public(no-key-fallback)` in every memo — it
never claims CoinGecko-key usage it did not make. A verified fallback run
(9 Dec 2026, 20 newest Solana pools: 18 WATCH, 2 REVIEW, evidence coverage
62–84%) is committed in `examples-live/` with `run.json` provenance.

## How CoinGecko API is used

CoinGecko onchain data is the core input; the agent has nothing to say without it:

- `GET /onchain/networks/solana/new_pools?include=base_token,dex` — discovery of
  new Solana pools (reserve, 24h volume, FDV, price, price change, buy/sell
  counts, pool creation time).
- `GET /onchain/networks/solana/tokens/{mint}/pools` — due-diligence mode for a
  single token mint.
- Auth: `x-cg-pro-api-key` on `pro-api.coingecko.com` (Analyst/Lite) or
  `x-cg-demo-api-key` on `api.coingecko.com` (Demo), key read from env only.

Data by CoinGecko API, attributed in every memo and report footer.

## How Solana is used

Solana is not just a network filter. For each pool's base mint the agent makes
read-only Solana JSON-RPC calls (public mainnet endpoint by default,
`SOLANA_RPC_URL` to override):

- `getAccountInfo` (jsonParsed) — is **mint authority** / **freeze authority**
  still active? (supply-inflation and freeze risk)
- `getTokenLargestAccounts` + `getTokenSupply` — **top-10 holder concentration**
  (reported as an upper bound: it includes pool vaults/LP accounts).

No wallet, no signing code path, no transactions — by design.

## How the decision works

Eight transparent rules, weights summing to 100 (mint authority 18, liquidity
depth 18, holder concentration 16, FDV-vs-liquidity 12, freeze authority 10,
volume churn 10, sell pressure 8, pool age 8). Each rule fires, passes, or
abstains (`unknown`) with cited evidence. The risk score is computed only over
evaluated weight and is always printed next to **evidence coverage**; below 50%
coverage the decision is `ABSTAIN`, so thin data can never look "safe". Each
memo carries a sha256 **evidence hash** of the canonical snapshot, so anyone can
verify exactly which inputs produced a call, plus a counter-evidence section
stating what would change it. `watch` mode re-scans on an interval and alerts
only when a pool's decision changes.

## Project layout

```
pool_autopsy/   clients.py (CoinGecko + Solana RPC) · scoring.py (rules)
                memo.py (Markdown/HTML) · cli.py (scout/watch) · models.py
data/           mock_pools.json — SYNTHETIC fixture, labeled, not market data
tests/          14 unit tests (scoring, parsing, auth modes, RPC failure=abstain)
examples/       sample memos, evidence.json, report.html, terminal.txt (mock run)
examples-live/  live public-fallback run 9 Dec 2026: memos, evidence, run.json
screenshots/    README images rendered from the mock run
scripts/        make_screenshots.py
```

Python 3.10+ standard library only — nothing to install.

## Limits, stated plainly

- Rule thresholds are heuristics, not backtested alpha; the product is evidence
  quality and abstention discipline, not prediction.
- Top-10 concentration includes pool vaults, so it overstates insider control;
  memos say so. On the public Solana RPC this call was rate-limited (HTTP 429)
  for all 20 pools in the 9 Dec 2026 live run, so the rule abstained and
  coverage capped at 84% — set `SOLANA_RPC_URL` to a dedicated endpoint to
  evaluate it reliably.
- Megafilter (Analyst-only) screening is the planned upgrade once a hackathon
  Analyst key is claimed; the current build uses new-pools + token-pools.

_Research only — not financial advice._

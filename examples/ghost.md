# Pool Autopsy — GHOST (synthetic, sparse data) on MockDEX

**Decision: ABSTAIN** · risk score 0.0/100 · evidence coverage 0.0%

- Pool: `MOCKpoolSparse44444444444444444444444444444`
- Base mint: `MOCKmintSparse444444444444444444444444444444`
- Source: `mock:synthetic-fixture(data/mock_pools.json)` + `mock:synthetic-fixture`
- Evidence hash (sha256 of canonical snapshot): `18011659a7b339fb3a6a31905c1bc95d1b32b0495e87efce38e0fd9c725b0c30`

## Findings (every number cites its source field)

| Rule | Verdict | Points | Claim | Evidence |
|---|---|---|---|---|
| mint_authority | unknown | 0/18 | Cannot evaluate mint_authority: `mint_authority` was not returned by the source. | missing_field=mint_authority, source=mock:synthetic-fixture |
| freeze_authority | unknown | 0/10 | Cannot evaluate freeze_authority: `freeze_authority` was not returned by the source. | missing_field=freeze_authority, source=mock:synthetic-fixture |
| liquidity_depth | unknown | 0/18 | Cannot evaluate liquidity_depth: `reserve_in_usd` was not returned by the source. | missing_field=reserve_in_usd, source=mock:synthetic-fixture(data/mock_pools.json) |
| holder_concentration | unknown | 0/16 | Cannot evaluate holder_concentration: `top10_holder_share_pct` was not returned by the source. | missing_field=top10_holder_share_pct, source=mock:synthetic-fixture |
| fdv_vs_liquidity | unknown | 0/12 | Cannot evaluate fdv_vs_liquidity: `fdv_usd/reserve_in_usd` was not returned by the source. | missing_field=fdv_usd/reserve_in_usd, source=mock:synthetic-fixture(data/mock_pools.json) |
| volume_churn | unknown | 0/10 | Cannot evaluate volume_churn: `volume_usd.h24/reserve_in_usd` was not returned by the source. | missing_field=volume_usd.h24/reserve_in_usd, source=mock:synthetic-fixture(data/mock_pools.json) |
| sell_pressure | unknown | 0/8 | Cannot evaluate sell_pressure: `transactions.h24.buys/sells` was not returned by the source. | missing_field=transactions.h24.buys/sells, source=mock:synthetic-fixture(data/mock_pools.json) |
| pool_age | unknown | 0/8 | Cannot evaluate pool_age: `pool_created_at` was not returned by the source. | missing_field=pool_created_at, source=mock:synthetic-fixture(data/mock_pools.json) |

## Counter-evidence / what would change this call


Unknown (abstained, not assumed safe): mint_authority, freeze_authority, liquidity_depth, holder_concentration, fdv_vs_liquidity, volume_churn, sell_pressure, pool_age.

_Data by CoinGecko API (onchain) and Solana JSON-RPC._

_Research only — not financial advice. This agent never trades, signs, or moves funds. REVIEW means 'no red flag detected in the fields checked', never 'buy'._

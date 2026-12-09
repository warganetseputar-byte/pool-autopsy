import json
import sys
import tempfile
import unittest
import urllib.error
from collections import Counter
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from pool_autopsy.cli import load_mock, run_once
from pool_autopsy.clients import CoinGeckoOnchain, SolanaRPC, parse_pools
from pool_autopsy.memo import attribution_for, render_html, render_markdown
from pool_autopsy.models import PoolSnapshot
from pool_autopsy.scoring import WEIGHTS, evaluate

NOW = datetime(2026, 12, 9, 16, 0, tzinfo=timezone.utc)


def snap(**kw):
    base = dict(pool_address="P", base_symbol="T", base_mint="M", dex="D",
                source="test", rpc_source="test-rpc",
                reserve_usd=200_000, volume_h24_usd=100_000, fdv_usd=1_000_000,
                txns_h24_buys=100, txns_h24_sells=90,
                pool_created_at=(NOW - timedelta(hours=72)).isoformat(),
                mint_authority_active=False, freeze_authority_active=False,
                top10_holder_share_pct=15.0)
    base.update(kw)
    return PoolSnapshot(**base)


class Scoring(unittest.TestCase):
    def test_weights_sum_100(self):
        self.assertEqual(sum(WEIGHTS.values()), 100)

    def test_clean_pool_is_review_never_buy(self):
        a = evaluate(snap(), now=NOW)
        self.assertEqual(a.decision, "REVIEW")
        self.assertEqual(a.coverage_pct, 100.0)
        self.assertLess(a.risk_score, 30)

    def test_rug_shaped_pool_is_avoid(self):
        a = evaluate(snap(reserve_usd=2_000, volume_h24_usd=40_000,
                          fdv_usd=3_000_000, mint_authority_active=True,
                          freeze_authority_active=True, top10_holder_share_pct=80,
                          txns_h24_buys=10, txns_h24_sells=90,
                          pool_created_at=(NOW - timedelta(minutes=20)).isoformat()),
                     now=NOW)
        self.assertEqual(a.decision, "AVOID")
        self.assertGreaterEqual(a.risk_score, 55)

    def test_sparse_data_abstains_not_safe(self):
        a = evaluate(PoolSnapshot("P", "T", "M", "D", source="test"), now=NOW)
        self.assertEqual(a.decision, "ABSTAIN")
        self.assertEqual(a.coverage_pct, 0.0)
        self.assertTrue(all(f.verdict == "unknown" for f in a.findings))

    def test_every_finding_cites_source(self):
        for a in (evaluate(snap(), now=NOW),
                  evaluate(snap(mint_authority_active=True), now=NOW)):
            for f in a.findings:
                self.assertIn("source", f.evidence, f.rule)

    def test_evidence_hash_is_deterministic_and_sensitive(self):
        h1 = evaluate(snap(), now=NOW).evidence_hash
        self.assertEqual(h1, evaluate(snap(), now=NOW).evidence_hash)
        self.assertNotEqual(h1, evaluate(snap(reserve_usd=1), now=NOW).evidence_hash)

    def test_mock_fixture_decisions(self):
        decisions = {a.snapshot.base_symbol.split()[0]: a.decision
                     for a in map(evaluate, load_mock())}
        self.assertEqual(decisions["MOONX"], "AVOID")
        self.assertEqual(decisions["HARBOR"], "REVIEW")
        self.assertEqual(decisions["GHOST"], "ABSTAIN")


class Clients(unittest.TestCase):
    PAYLOAD = {
        "data": [{"id": "solana_POOL1", "type": "pool", "attributes": {
            "address": "POOL1", "name": "ABC / SOL", "reserve_in_usd": "12345.6",
            "volume_usd": {"h24": "999.0"}, "fdv_usd": "500000",
            "base_token_price_usd": "0.01",
            "price_change_percentage": {"h1": "1.5", "h24": "-2.0"},
            "transactions": {"h24": {"buys": 12, "sells": 8}},
            "pool_created_at": "2026-12-09T00:00:00Z"},
            "relationships": {"base_token": {"data": {"id": "solana_MINT1", "type": "token"}},
                              "dex": {"data": {"id": "raydium", "type": "dex"}}}}],
        "included": [
            {"id": "solana_MINT1", "type": "token",
             "attributes": {"address": "MINT1", "symbol": "ABC"}},
            {"id": "raydium", "type": "dex", "attributes": {"name": "Raydium"}}]}

    def test_parse_pools(self):
        (s,) = parse_pools(self.PAYLOAD, "test-source")
        self.assertEqual((s.base_symbol, s.base_mint, s.dex), ("ABC", "MINT1", "Raydium"))
        self.assertEqual(s.reserve_usd, 12345.6)
        self.assertEqual(s.txns_h24_sells, 8)

    def test_coingecko_key_modes_and_headers(self):
        seen = {}
        def fake(url, headers, body):
            seen.update(url=url, headers=headers)
            return self.PAYLOAD
        cg = CoinGeckoOnchain(api_key="TESTKEY", plan="pro", transport=fake)
        cg.new_solana_pools()
        self.assertTrue(seen["url"].startswith(
            "https://pro-api.coingecko.com/api/v3/onchain/networks/solana/new_pools"))
        self.assertEqual(seen["headers"]["x-cg-pro-api-key"], "TESTKEY")
        cg = CoinGeckoOnchain(api_key="", transport=fake)
        self.assertIn("geckoterminal-public", cg.label)  # honest no-key label

    def test_solana_rpc_enrich_and_failure_abstains(self):
        def fake(url, headers, body):
            method = json.loads(body)["method"]
            if method == "getAccountInfo":
                return {"result": {"value": {"data": {"parsed": {"info": {
                    "mintAuthority": None, "freezeAuthority": "SomeKey"}}}}}}
            if method == "getTokenSupply":
                return {"result": {"value": {"uiAmount": 1000}}}
            return {"result": {"value": [{"uiAmount": 100}] * 10}}
        s = SolanaRPC(transport=fake).enrich(snap(
            mint_authority_active=None, freeze_authority_active=None,
            top10_holder_share_pct=None))
        self.assertFalse(s.mint_authority_active)
        self.assertTrue(s.freeze_authority_active)
        self.assertEqual(s.top10_holder_share_pct, 100.0)

        def boom(url, headers, body):
            raise OSError("offline")
        s = SolanaRPC(transport=boom).enrich(snap(mint_authority_active=None))
        self.assertIsNone(s.mint_authority_active)  # abstain, never guess


    def test_solana_rpc_retries_429_and_caches_per_mint(self):
        calls = Counter()
        def flaky(url, headers, body):
            method = json.loads(body)["method"]
            calls[method] += 1
            if method == "getTokenLargestAccounts" and calls[method] == 1:
                raise urllib.error.HTTPError(url, 429, "Too Many Requests", None, None)
            if method == "getAccountInfo":
                return {"result": {"value": {"data": {"parsed": {"info": {
                    "mintAuthority": None, "freezeAuthority": None}}}}}}
            if method == "getTokenSupply":
                return {"result": {"value": {"uiAmount": 1000}}}
            return {"result": {"value": [{"uiAmount": 50}] * 10}}
        rpc = SolanaRPC(transport=flaky, sleep=lambda s: None)
        kw = dict(mint_authority_active=None, freeze_authority_active=None,
                  top10_holder_share_pct=None)
        s = rpc.enrich(snap(**kw))
        self.assertEqual(s.top10_holder_share_pct, 50.0)  # recovered after 429
        before = dict(calls)
        rpc.enrich(snap(**kw))  # same mint: served from cache, no new calls
        self.assertEqual(dict(calls), before)


class Memo(unittest.TestCase):
    def test_memo_and_html_carry_attribution_and_disclaimer(self):
        a = evaluate(snap(source="coingecko-pro:onchain/networks/solana/new_pools"),
                     now=NOW)
        md, page = render_markdown(a), render_html([a])
        for text in (md, page):
            self.assertIn("Data by CoinGecko API", text)
            self.assertIn("never trades", text)
            self.assertIn(a.evidence_hash[:16], text)

    def test_attribution_names_actual_source(self):
        self.assertIn("GeckoTerminal", attribution_for(
            "geckoterminal-public(no-key-fallback):onchain/networks/solana/new_pools"))
        self.assertNotIn("Data by CoinGecko API", attribution_for(
            "geckoterminal-public(no-key-fallback):x"))
        self.assertIn("Synthetic mock", attribution_for("mock:synthetic-fixture"))
        md = render_markdown(evaluate(snap(
            source="geckoterminal-public(no-key-fallback):x"), now=NOW))
        self.assertIn("not CoinGecko-key data", md)

    def test_duplicate_symbols_get_unique_memo_files_and_run_metadata(self):
        snaps = [snap(pool_address="POOLAAAA1111"), snap(pool_address="POOLBBBB2222")]
        with tempfile.TemporaryDirectory() as td:
            run_once(snaps, Path(td))
            memos = sorted(p.name for p in Path(td).glob("*.md"))
            self.assertEqual(len(memos), 2)
            run = json.loads((Path(td) / "run.json").read_text())
            self.assertEqual(run["pool_count"], 2)
            self.assertIn("generated_at_utc", run)


if __name__ == "__main__":
    unittest.main()

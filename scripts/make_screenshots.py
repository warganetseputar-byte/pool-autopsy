"""Render README screenshots from the synthetic mock run (labeled as such).

These are honest renders of local mock output — not live market screenshots.
Re-run after `python3 -m pool_autopsy scout --mock --out examples`.
"""
import json
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
BOLD = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
MONO = "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf"
COLORS = {"AVOID": (192, 57, 43), "WATCH": (212, 133, 10),
          "REVIEW": (30, 132, 73), "ABSTAIN": (97, 106, 107)}


def canvas(title, subtitle):
    img = Image.new("RGB", (1200, 675), (16, 20, 24))
    d = ImageDraw.Draw(img)
    d.text((48, 36), title, font=ImageFont.truetype(BOLD, 34), fill=(240, 244, 248))
    d.text((48, 84), subtitle, font=ImageFont.truetype(FONT, 19), fill=(160, 175, 190))
    d.text((48, 632), "Synthetic mock data (offline demo) · Data by CoinGecko API in live mode · never trades",
           font=ImageFont.truetype(FONT, 16), fill=(130, 145, 160))
    return img, d


def main():
    evidence = json.loads((ROOT / "examples" / "evidence.json").read_text())
    out = ROOT / "screenshots"
    out.mkdir(exist_ok=True)

    # 1 — scout board
    img, d = canvas("Pool Autopsy — Solana new-pool risk scout",
                    "Every number cited to its source field · abstains on missing data")
    y = 140
    for a in evidence:
        s, dec = a["snapshot"], a["decision"]
        d.rounded_rectangle([48, y, 1152, y + 96], 14, fill=(28, 35, 43))
        d.rounded_rectangle([72, y + 26, 212, y + 70], 10, fill=COLORS[dec])
        d.text((88, y + 36), dec, font=ImageFont.truetype(BOLD, 20), fill=(255, 255, 255))
        risk = f"{a['risk_score']}/100" if a["coverage_pct"] >= 50 else "n/a (abstain)"
        d.text((240, y + 18), s["base_symbol"], font=ImageFont.truetype(BOLD, 24),
               fill=(240, 244, 248))
        d.text((240, y + 54), f"risk {risk} · evidence coverage {a['coverage_pct']}% · {s['dex']}",
               font=ImageFont.truetype(FONT, 19), fill=(170, 185, 200))
        y += 114
    img.save(out / "01-scout-board.png")

    # 2 — one memo's findings (worst pool)
    worst = evidence[0]
    img, d = canvas(f"Autopsy memo — {worst['snapshot']['base_symbol']}",
                    f"Decision {worst['decision']} · risk {worst['risk_score']}/100 · "
                    f"coverage {worst['coverage_pct']}% · hash {worst['evidence_hash'][:16]}…")
    y = 132
    for f in worst["findings"]:
        d.text((48, y), f"{f['rule']:22} {f['verdict']:7} {f['points']:g}/{f['max_points']:g}",
               font=ImageFont.truetype(MONO, 18), fill=COLORS.get(
                   "AVOID" if f["verdict"] == "risk" else "REVIEW" if f["verdict"] == "ok" else "ABSTAIN"))
        claim = f["claim"] if len(f["claim"]) <= 92 else f["claim"][:89] + "…"
        d.text((48, y + 24), claim, font=ImageFont.truetype(FONT, 17), fill=(215, 225, 235))
        y += 58
    img.save(out / "02-autopsy-memo.png")

    # 3 — terminal run
    img, d = canvas("Runs from the README in one command",
                    "python3 -m pool_autopsy scout --mock   (live: --live with COINGECKO_API_KEY)")
    y = 140
    for line in (ROOT / "examples" / "terminal.txt").read_text().splitlines():
        if line.strip():
            d.text((48, y), line[:104], font=ImageFont.truetype(MONO, 17),
                   fill=(190, 230, 190))
            y += 30
    img.save(out / "03-terminal.png")
    print("wrote", sorted(p.name for p in out.glob("*.png")))


if __name__ == "__main__":
    main()

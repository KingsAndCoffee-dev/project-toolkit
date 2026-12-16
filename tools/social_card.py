#!/usr/bin/env python3
"""Generic social/OG card SVG+HTML generator (no product-specific bleed).

Usage:
  python3 social_card.py --name "Business Name" --tagline "Tagline" --accent "#B84A27" --out card.svg
"""
import argparse
import html
from pathlib import Path


def build_svg(name: str, tagline: str, city: str, accent: str, bg: str, ink: str) -> str:
    n = html.escape(name)
    t = html.escape(tagline)
    c = html.escape(city)
    initials = "".join(w[0].upper() for w in name.split()[:2] if w[0].isalnum())[:2] or "TB"
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="1200" height="630" viewBox="0 0 1200 630">
  <rect width="1200" height="630" fill="{bg}"/>
  <rect x="64" y="64" width="72" height="72" rx="10" fill="{accent}"/>
  <text x="100" y="112" text-anchor="middle" font-family="system-ui,sans-serif" font-weight="800" font-size="30" fill="#FFFFFF">{initials}</text>
  <text x="64" y="250" font-family="system-ui,sans-serif" font-weight="800" font-size="64" fill="{ink}">{n}</text>
  <text x="64" y="320" font-family="system-ui,sans-serif" font-weight="500" font-size="32" fill="{ink}" opacity="0.8">{t}</text>
  <rect x="64" y="420" width="280" height="56" rx="6" fill="{accent}"/>
  <text x="204" y="457" text-anchor="middle" font-family="system-ui,sans-serif" font-weight="700" font-size="22" fill="#FFFFFF">{c}</text>
</svg>
"""


def main():
    ap = argparse.ArgumentParser(description="Generate a generic 1200x630 social/OG SVG card.")
    ap.add_argument("--name", required=True)
    ap.add_argument("--tagline", default="Local Service Done Right")
    ap.add_argument("--city", default="Tampa Bay, FL")
    ap.add_argument("--accent", default="#1D4ED8")
    ap.add_argument("--bg", default="#F8FAFC")
    ap.add_argument("--ink", default="#0F172A")
    ap.add_argument("--out", required=True)
    args = ap.parse_args()
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(build_svg(args.name, args.tagline, args.city, args.accent, args.bg, args.ink))
    print(f"Wrote {out}")


if __name__ == "__main__":
    main()

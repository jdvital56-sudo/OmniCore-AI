#!/usr/bin/env python3
"""
Demo for Module 1 — Dubai market analysis.

Runs the analyzer + visualizer offline and prints an agency-ready report.
Optionally exports a PNG chart when matplotlib is installed.

    python scripts/demo_market_analysis.py [area] [property_type]
"""
import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from modules.market_analysis.analyzer import analyzer
from modules.market_analysis.dld_client import dld_client, list_areas
from modules.market_analysis.visualizer import deals_table, market_heatmap, save_png


def report(area: str, prop: str) -> None:
    print("=" * 68)
    print(f"  DUBAI MARKET ANALYSIS  |  {area}  |  {prop}")
    print("=" * 68)

    res = analyzer.analyze_area(area, prop)
    if not res["found"]:
        print("No data found:", res["message"])
        return

    f = res["forecast"]
    print(f"  Median price        AED {res['median_price']:,.0f}/month")
    print(f"  Price range         AED {res['min_price']:,.0f} - {res['max_price']:,.0f}/month")
    print(f"  Transactions (12m)  {res['deal_count']}")
    print(f"  Forecast next month AED {f['next_month_price']:,.0f} ({f['direction']}, {abs(f['change_percent'])}%)")

    series = analyzer.trends(area, 12)["series"]
    print("\n  Monthly medians:")
    for s in series:
        print(f"    {s['label']:<12} AED {s['median_price']:>9,.0f}  ({s['count']} deals)")

    print("\n  Recent deals:")
    for d in deals_table(res["top_deals"]):
        print(f"    {d['date']}  {d['type'][:9]:<9} {d['bedrooms']}BR  AED {d['price']:>9,.0f}/mo")

    path = save_png(series, f"charts_{area.replace(' ', '_').lower()}.png")
    if path:
        print(f"\n  Chart exported: {path}")


def main() -> None:
    ap = argparse.ArgumentParser(description="OmniCore-AI market analysis demo")
    ap.add_argument("area", nargs="?", default="Dubai Marina")
    ap.add_argument("property_type", nargs="?", default="apartment")
    args = ap.parse_args()

    if args.area not in list_areas():
        print(f"Unknown area '{args.area}'. Available areas:")
        for a in list_areas():
            print(f"  - {a}")
        sys.exit(1)

    report(args.area, args.property_type)

    print("\n" + "=" * 68)
    print("  PRICE MAP (median 2BR rent per district)")
    print("=" * 68)
    for a in market_heatmap()["areas"]:
        bar = "#" * (a["level"] + 1)
        print(f"  {a['area']:<24} AED {a['median_price']:>9,.0f}  {bar} {a['level_label']}")


if __name__ == "__main__":
    main()

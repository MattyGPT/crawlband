#!/usr/bin/env python3
"""
CrawlBand First-Party Analytics CLI Report (Cloudflare Workers Analytics Engine).

Queries the `crawlband_events` dataset via the Cloudflare Analytics Engine SQL
API using only Python 3 stdlib (zero external packages, zero cookies/PII).

Required environment variables:
  CLOUDFLARE_ACCOUNT_ID   Your Cloudflare Account ID
  CLOUDFLARE_API_TOKEN    Read-only token with "Account Analytics: Read"

Usage:
  python3 scripts/analytics_report.py --days 7
  python3 scripts/analytics_report.py --days 30 --json

See deploy/ANALYTICS.md for setup instructions.
"""

import argparse
import json
import os
import re
import sys
import urllib.error
import urllib.request


DATASET_RE = re.compile(r"^[A-Za-z0-9_]{1,64}$")


def query_sql(account_id, api_token, sql):
    url = (
        f"https://api.cloudflare.com/client/v4/accounts/"
        f"{account_id}/analytics_engine/sql"
    )
    req = urllib.request.Request(
        url,
        data=sql.encode("utf-8"),
        method="POST",
        headers={
            "Authorization": f"Bearer {api_token}",
            "Content-Type": "text/plain; charset=utf-8",
            "User-Agent": "CrawlBand-Analytics-CLI/1.0",
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=20) as resp:
            raw = resp.read().decode("utf-8")
            payload = json.loads(raw)
            return payload.get("data", [])
    except urllib.error.HTTPError as exc:
        body = exc.read().decode("utf-8", errors="replace").strip()
        raise RuntimeError(f"Cloudflare SQL API HTTP {exc.code}: {body}") from exc
    except urllib.error.URLError as exc:
        raise RuntimeError(f"Network error contacting Cloudflare API: {exc}") from exc


def format_int(val):
    try:
        return f"{int(round(float(val))):,}"
    except (TypeError, ValueError):
        return str(val)


def print_table(title, headers, rows, right_cols=None):
    right_cols = set(right_cols or [])
    print(f"\n=== {title} ===")
    if not rows:
        print("  (no events recorded in this window)")
        return
    str_rows = [[str(c) for c in r] for r in rows]
    widths = [len(h) for h in headers]
    for r in str_rows:
        for i, cell in enumerate(r):
            if len(cell) > widths[i]:
                widths[i] = len(cell)

    def fmt_row(cols):
        parts = []
        for i, cell in enumerate(cols):
            if i in right_cols:
                parts.append(cell.rjust(widths[i]))
            else:
                parts.append(cell.ljust(widths[i]))
        return "  " + "  |  ".join(parts)

    print(fmt_row(headers))
    print("  " + "--+--".join("-" * w for w in widths))
    for r in str_rows:
        print(fmt_row(r))


def build_queries(dataset, days):
    window = f"timestamp >= NOW() - INTERVAL '{days}' DAY"
    return {
        "pageviews": f"""
            SELECT blob2 AS page,
                   ROUND(SUM(_sample_interval)) AS views
            FROM {dataset}
            WHERE {window} AND blob1 = 'pageview'
            GROUP BY page
            ORDER BY views DESC
            LIMIT 25
        """,
        "referrers": f"""
            SELECT blob4 AS referrer,
                   ROUND(SUM(_sample_interval)) AS views
            FROM {dataset}
            WHERE {window} AND blob1 = 'pageview'
            GROUP BY referrer
            ORDER BY views DESC
            LIMIT 20
        """,
        "countries": f"""
            SELECT blob7 AS country,
                   ROUND(SUM(_sample_interval)) AS views
            FROM {dataset}
            WHERE {window} AND blob1 = 'pageview'
            GROUP BY country
            ORDER BY views DESC
            LIMIT 20
        """,
        "surfaces": f"""
            SELECT blob5 AS device,
                   blob6 AS surface,
                   ROUND(SUM(_sample_interval)) AS views
            FROM {dataset}
            WHERE {window} AND blob1 = 'pageview'
            GROUP BY device, surface
            ORDER BY views DESC
            LIMIT 12
        """,
        "game_boots": f"""
            SELECT blob3 AS mode,
                   ROUND(SUM(_sample_interval)) AS boots,
                   ROUND(SUM(double2 * _sample_interval) / SUM(_sample_interval)) AS avg_ms
            FROM {dataset}
            WHERE {window} AND blob1 = 'game_boot'
            GROUP BY mode
            ORDER BY boots DESC
            LIMIT 20
        """,
        "downloads": f"""
            SELECT blob1 AS action,
                   blob3 AS target,
                   ROUND(SUM(_sample_interval)) AS count
            FROM {dataset}
            WHERE {window} AND blob1 IN ('download_click', 'install_copy')
            GROUP BY action, target
            ORDER BY count DESC
            LIMIT 20
        """,
        "catalog_tabs": f"""
            SELECT blob3 AS tab,
                   ROUND(SUM(_sample_interval)) AS views
            FROM {dataset}
            WHERE {window} AND blob1 = 'catalog_tab'
            GROUP BY tab
            ORDER BY views DESC
            LIMIT 20
        """,
        "features": f"""
            SELECT blob1 AS event,
                   blob3 AS detail,
                   ROUND(SUM(_sample_interval)) AS count
            FROM {dataset}
            WHERE {window} AND blob1 IN (
                'toggle_tiles', 'toggle_audio', 'toggle_juice',
                'pwa_install', 'save_export', 'sprint_select', 'combat_preview'
            )
            GROUP BY event, detail
            ORDER BY count DESC
            LIMIT 30
        """,
    }


def main():
    parser = argparse.ArgumentParser(
        description="Query CrawlBand Cloudflare Workers Analytics Engine summary."
    )
    parser.add_argument(
        "--days",
        type=int,
        default=7,
        help="Lookback window in days (1-90, default: 7)",
    )
    parser.add_argument(
        "--dataset",
        default="crawlband_events",
        help="Workers Analytics Engine dataset name (default: crawlband_events)",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="Emit raw JSON report instead of formatted tables",
    )
    args = parser.parse_args()

    days = max(1, min(90, args.days))
    if not DATASET_RE.match(args.dataset):
        print("Error: invalid --dataset name (expected [A-Za-z0-9_]+).", file=sys.stderr)
        return 2

    account_id = os.environ.get("CLOUDFLARE_ACCOUNT_ID", "").strip()
    api_token = os.environ.get("CLOUDFLARE_API_TOKEN", "").strip()
    if not account_id or not api_token:
        print(
            "Error: CLOUDFLARE_ACCOUNT_ID and CLOUDFLARE_API_TOKEN must be set.\n"
            "Create a read-only token with 'Account Analytics: Read' permission.\n"
            "See deploy/ANALYTICS.md for step-by-step instructions.",
            file=sys.stderr,
        )
        return 1

    queries = build_queries(args.dataset, days)
    results = {}
    for key, sql in queries.items():
        results[key] = query_sql(account_id, api_token, sql)

    if args.json:
        print(json.dumps({"dataset": args.dataset, "days": days, "data": results}, indent=2))
        return 0

    print(f"CrawlBand Analytics Report (dataset={args.dataset}, last {days} day(s))")

    print_table(
        "Pageviews by Page",
        ["Page", "Views"],
        [(r.get("page", "/"), format_int(r.get("views", 0))) for r in results["pageviews"]],
        right_cols={1},
    )
    print_table(
        "Top Referrers (Hostname Only)",
        ["Referrer Host", "Views"],
        [(r.get("referrer", "direct"), format_int(r.get("views", 0))) for r in results["referrers"]],
        right_cols={1},
    )
    print_table(
        "Top Countries",
        ["Country", "Views"],
        [(r.get("country", "XX"), format_int(r.get("views", 0))) for r in results["countries"]],
        right_cols={1},
    )
    print_table(
        "Device & Surface",
        ["Device", "Surface", "Views"],
        [
            (r.get("device", "desktop"), r.get("surface", "browser"), format_int(r.get("views", 0)))
            for r in results["surfaces"]
        ],
        right_cols={2},
    )
    print_table(
        "Game & Sprint Boots",
        ["Mode / Sprint", "Boots", "Avg Boot (ms)"],
        [
            (r.get("mode", "standard"), format_int(r.get("boots", 0)), format_int(r.get("avg_ms", 0)))
            for r in results["game_boots"]
        ],
        right_cols={1, 2},
    )
    print_table(
        "OS Downloads & install.sh Copies",
        ["Action", "Target", "Count"],
        [
            (r.get("action", ""), r.get("target", "") or "-", format_int(r.get("count", 0)))
            for r in results["downloads"]
        ],
        right_cols={2},
    )
    print_table(
        "Catalog Tabs",
        ["Tab", "Clicks"],
        [(r.get("tab", ""), format_int(r.get("views", 0))) for r in results["catalog_tabs"]],
        right_cols={1},
    )
    print_table(
        "Feature Toggles & Engagement",
        ["Event", "Detail", "Count"],
        [
            (r.get("event", ""), r.get("detail", "") or "-", format_int(r.get("count", 0)))
            for r in results["features"]
        ],
        right_cols={2},
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())

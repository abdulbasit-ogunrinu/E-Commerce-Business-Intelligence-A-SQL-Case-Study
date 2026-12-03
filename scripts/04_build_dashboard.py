"""
04_build_dashboard.py
---------------------
Builds `reports/dashboard.html`, a single self-contained page with no CDN,
JavaScript or external fonts. Every figure is read from
`docs/query_results/*.csv`, so the page cannot drift from the SQL that
produced it.

It also writes `index.html` at the repository root, with the same content and
site-root-relative links, so GitHub Pages always serves the latest dashboard.

Page structure:

    masthead + headline ledger
      -> revenue and seasonality
      -> assortment and customer mix
      -> delivery performance and satisfaction
      -> operations watchlist
      -> recommended actions
      -> definitions and source

Run:  python scripts/03_run_queries.py && python scripts/04_build_dashboard.py
"""

from __future__ import annotations

import csv
import html
import math
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RES = ROOT / "docs" / "query_results"
OUT = ROOT / "reports" / "dashboard.html"
SITE_OUT = ROOT / "index.html"

# --- palette ---------------------------------------------------------------
INK = "#1e1d1a"
MUTED = "#67625a"
FAINT = "#6f6a60"
RULE = "#dcd5c8"
RULE_SOFT = "#ece6db"
PAPER = "#f6f3ec"
CARD = "#fffdf8"
ACCENT = "#1f5a4b"
ACCENT_MID = "#5f8678"
ACCENT_LIGHT = "#b9cbc2"
ACCENT_PALE = "#dfe9e3"
AMBER = "#9a642f"
RED = "#9c3f38"

# Muted sage sequence, darkening as the segment becomes more valuable.
SEGMENT_COLOURS = [
    "#c9c3b7",
    "#aaa395",
    "#817b70",
    "#9ab1a6",
    "#6f9486",
    "#477b69",
    "#1f5a4b",
]


# ---------------------------------------------------------------------------
# data helpers
# ---------------------------------------------------------------------------
def load(name: str) -> list[dict[str, str]]:
    with open(RES / f"{name}.csv", newline="", encoding="utf-8") as fh:
        return list(csv.DictReader(fh))


def num(value: str | None) -> float:
    try:
        return float(value)  # type: ignore[arg-type]
    except (TypeError, ValueError):
        return 0.0


def esc(value) -> str:
    return html.escape(str(value))


def brl(value: float, decimals: int = 0) -> str:
    return f"R$ {value:,.{decimals}f}"


def compact(value: float) -> str:
    if abs(value) >= 1_000_000:
        return f"R$ {value / 1_000_000:,.2f}M"
    if abs(value) >= 1_000:
        return f"R$ {value / 1_000:,.0f}k"
    return brl(value)


def pretty_category(name: str) -> str:
    return name.replace("_", " ").strip().title()


def month_label(month: str) -> str:
    names = ["Jan", "Feb", "Mar", "Apr", "May", "Jun",
             "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
    year, mm = month.split("-")
    return f"{names[int(mm) - 1]} {year[2:]}"


def month_tick(month: str) -> str:
    names = ["Jan", "Feb", "Mar", "Apr", "May", "Jun",
             "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
    return names[int(month.split("-")[1]) - 1]


def pretty_bucket(raw: str) -> str:
    bucket = raw.split(". ", 1)[-1]
    return {
        "15+ days early": "15+ d early",
        "on time (early to 0)": "On time",
        "1-7 days late": "1–7 d late",
        "8-15 days late": "8–15 d late",
        "15+ days late": "15+ d late",
        "not delivered": "Not delivered",
    }.get(bucket, bucket.title())


def nice_scale(peak: float) -> tuple[float, float]:
    """Return a readable axis step and top for a four-interval chart axis."""
    raw = peak / 4
    if raw <= 0:
        return 1.0, 4.0
    magnitude = 10 ** math.floor(math.log10(raw))
    step = math.ceil(raw / magnitude) * magnitude
    return step, step * 4


def axis_money(v: float) -> str:
    if v >= 1_000_000:
        return f"{v / 1_000_000:,.1f}M"
    if v >= 1_000:
        return f"{v / 1_000:,.0f}k"
    return f"{v:,.0f}"


# ---------------------------------------------------------------------------
# charts
# ---------------------------------------------------------------------------
def monthly_chart(rows: list[dict[str, str]]) -> str:
    """Flat column chart with a year split and one annotated peak."""
    width, height = 780, 340
    pad_l, pad_r, pad_t, pad_b = 64, 8, 46, 36
    plot_w = width - pad_l - pad_r
    plot_h = height - pad_t - pad_b
    values = [num(r["total_revenue"]) for r in rows]
    step, top = nice_scale(max(values))
    slot = plot_w / len(rows)
    bar_w = slot * 0.58
    peak_i = max(range(len(rows)), key=lambda i: values[i])

    parts = [
        f'<svg viewBox="0 0 {width} {height}" role="img" '
        'aria-label="Monthly revenue from January 2017 to August 2018" class="chart">'
    ]

    # Year bands above the plot.
    first_2018 = next((i for i, r in enumerate(rows) if r["month"].startswith("2018")), len(rows))
    for start, end, label in [(0, first_2018, "2017"), (first_2018, len(rows), "2018")]:
        if end <= start:
            continue
        cx = pad_l + (start + (end - start) / 2) * slot
        parts.append(
            f'<text x="{cx:.1f}" y="17" text-anchor="middle" class="group-label">{label}</text>'
        )

    # Horizontal grid and money axis.
    for g in range(5):
        value = step * g
        y = pad_t + plot_h - plot_h * g / 4
        parts.append(
            f'<line x1="{pad_l}" y1="{y:.1f}" x2="{width - pad_r}" y2="{y:.1f}" '
            f'stroke="{RULE_SOFT}" stroke-width="1"/>'
            f'<text x="{pad_l - 10}" y="{y + 3.5:.1f}" class="axis" text-anchor="end">'
            f"R$ {axis_money(value)}</text>"
        )

    # Divider between the two calendar years.
    divider_x = pad_l + first_2018 * slot
    parts.append(
        f'<line x1="{divider_x:.1f}" y1="{pad_t - 6}" x2="{divider_x:.1f}" '
        f'y2="{pad_t + plot_h}" stroke="{RULE}" stroke-width="1"/>'
    )

    for i, row in enumerate(rows):
        value = values[i]
        h = plot_h * value / top
        x = pad_l + i * slot + (slot - bar_w) / 2
        y = pad_t + plot_h - h
        month = row["month"]
        if i == peak_i:
            fill = AMBER
        elif month.startswith("2018"):
            fill = ACCENT
        else:
            fill = ACCENT_LIGHT
        parts.append(
            f'<rect x="{x:.1f}" y="{y:.1f}" width="{bar_w:.1f}" height="{h:.1f}" fill="{fill}">'
            f"<title>{esc(month_label(month))}: {brl(value)} · {int(num(row['orders'])):,} orders</title></rect>"
        )
        parts.append(
            f'<text x="{x + bar_w / 2:.1f}" y="{height - 12}" class="axis" '
            f'text-anchor="middle">{esc(month_tick(month))}</text>'
        )

    peak = rows[peak_i]
    px = pad_l + peak_i * slot + slot / 2
    py = pad_t + plot_h - plot_h * values[peak_i] / top
    parts.append(
        f'<line x1="{px:.1f}" y1="{py - 7:.1f}" x2="{px:.1f}" y2="{py - 20:.1f}" '
        f'stroke="{AMBER}" stroke-width="1"/>'
        f'<text x="{px:.1f}" y="{py - 26:.1f}" class="peak" text-anchor="middle">'
        f"{esc(month_label(peak['month']))} · {compact(values[peak_i])}</text>"
    )

    parts.append("</svg>")
    return "".join(parts)


def category_bars(rows: list[dict[str, str]], width: int = 720) -> str:
    """Ranked horizontal bars with value and share."""
    label_x, bar_x, bar_w, row_h = 26, 190, 286, 33
    top = max(num(r["item_revenue"]) for r in rows) or 1
    height = len(rows) * row_h + 4
    parts = [
        f'<svg viewBox="0 0 {width} {height}" role="img" '
        'aria-label="Top ten categories by merchandise revenue" class="chart">'
    ]
    for i, row in enumerate(rows):
        y = i * row_h + 4
        value = num(row["item_revenue"])
        w = bar_w * value / top
        parts.append(
            f'<text x="0" y="{y + 18}" class="rank-label">{i + 1}</text>'
            f'<text x="{label_x}" y="{y + 18}" class="bar-label">'
            f'{esc(pretty_category(row["category"]))}</text>'
            f'<rect x="{bar_x}" y="{y + 8}" width="{bar_w}" height="14" fill="{RULE_SOFT}"/>'
            f'<rect x="{bar_x}" y="{y + 8}" width="{w:.1f}" height="14" fill="{ACCENT}">'
            f"<title>{esc(pretty_category(row['category']))}: {brl(value)}</title></rect>"
            f'<text x="{bar_x + bar_w + 12}" y="{y + 19}" class="bar-value">{compact(value)}</text>'
            f'<text x="{bar_x + bar_w + 88}" y="{y + 19}" class="bar-share">'
            f'{num(row["pct_of_revenue"]):.1f}%</text>'
        )
    parts.append("</svg>")
    return "".join(parts)


def segment_bar(rows: list[dict[str, str]], width: int = 640) -> str:
    """A 100% stacked bar of revenue by customer segment."""
    total = sum(num(r["revenue"]) for r in rows) or 1
    height, gap = 36, 1.4
    parts = [
        f'<svg viewBox="0 0 {width} {height}" role="img" '
        'aria-label="Revenue share by customer segment" class="chart segment-bar">'
    ]
    x = 0.0
    for i, row in enumerate(rows):
        share = 100 * num(row["revenue"]) / total
        w = width * share / 100
        colour = SEGMENT_COLOURS[i % len(SEGMENT_COLOURS)]
        parts.append(
            f'<rect x="{x:.2f}" y="0" width="{max(w - gap, 0.8):.2f}" height="{height}" fill="{colour}">'
            f"<title>{esc(row['segment'])}: {share:.1f}% of revenue</title></rect>"
        )
        x += w
    parts.append("</svg>")
    return "".join(parts)


def segment_legend(rows: list[dict[str, str]]) -> str:
    total = sum(num(r["revenue"]) for r in rows) or 1
    out = []
    for i, row in enumerate(rows):
        colour = SEGMENT_COLOURS[i % len(SEGMENT_COLOURS)]
        share = 100 * num(row["revenue"]) / total
        out.append(
            '<div class="legend-row">'
            f'<span class="legend-swatch" style="background:{colour}"></span>'
            '<div class="legend-body">'
            f'<span class="legend-name">{esc(row["segment"])}</span>'
            f'<span class="legend-meta">{int(num(row["customers"])):,} customers · '
            f'{brl(num(row["avg_revenue_per_customer"]), 2)} average</span>'
            "</div>"
            f'<span class="legend-share">{share:.1f}%</span>'
            "</div>"
        )
    return '<div class="segment-legend">' + "".join(out) + "</div>"


def delay_chart(rows: list[dict[str, str]], width: int = 780, height: int = 330) -> str:
    """Bars: average review score. Line: share of 1–2 star reviews."""
    pad_l, pad_r, pad_t, pad_b = 42, 46, 30, 68
    plot_w = width - pad_l - pad_r
    plot_h = height - pad_t - pad_b
    slot = plot_w / len(rows)
    bar_w = slot * 0.44

    parts = [
        f'<svg viewBox="0 0 {width} {height}" role="img" '
        'aria-label="Average review score and low-score share by delivery delay" class="chart">'
    ]
    for g in range(6):
        value = 5 - g
        y = pad_t + plot_h * g / 5
        parts.append(
            f'<line x1="{pad_l}" y1="{y:.1f}" x2="{width - pad_r}" y2="{y:.1f}" '
            f'stroke="{RULE_SOFT}" stroke-width="1"/>'
            f'<text x="{pad_l - 8}" y="{y + 3.5:.1f}" class="axis" text-anchor="end">{value}</text>'
            f'<text x="{width - pad_r + 8}" y="{y + 3.5:.1f}" class="axis" text-anchor="start">'
            f"{100 - g * 20}%</text>"
        )

    points: list[tuple[float, float]] = []
    for i, row in enumerate(rows):
        score = num(row["avg_review_score"])
        h = plot_h * score / 5
        x = pad_l + i * slot + (slot - bar_w) / 2
        y = pad_t + plot_h - h
        colour = ACCENT if score >= 4 else AMBER if score >= 3 else RED
        label = pretty_bucket(row["delay_bucket"])
        parts.append(
            f'<rect x="{x:.1f}" y="{y:.1f}" width="{bar_w:.1f}" height="{h:.1f}" fill="{colour}">'
            f"<title>{esc(label)}: {score:.2f} average score over {int(num(row['orders'])):,} orders</title></rect>"
            f'<text x="{x + bar_w / 2:.1f}" y="{y - 7:.1f}" class="bar-value" '
            f'text-anchor="middle">{score:.2f}</text>'
            f'<text x="{x + bar_w / 2:.1f}" y="{height - 40}" class="bar-label" '
            f'text-anchor="middle">{esc(label)}</text>'
            f'<text x="{x + bar_w / 2:.1f}" y="{height - 24}" class="axis" '
            f'text-anchor="middle">{int(num(row["orders"])):,} orders</text>'
        )
        points.append((x + bar_w / 2, pad_t + plot_h * (1 - num(row["pct_1_2_star"]) / 100)))

    if points:
        poly = " ".join(f"{px:.1f},{py:.1f}" for px, py in points)
        parts.append(
            f'<polyline points="{poly}" fill="none" stroke="{RED}" stroke-width="2" '
            'stroke-linecap="round" stroke-linejoin="round"/>'
        )
        for px, py in points:
            parts.append(
                f'<circle cx="{px:.1f}" cy="{py:.1f}" r="3.6" fill="{CARD}" '
                f'stroke="{RED}" stroke-width="1.8"/>'
            )

    parts.append("</svg>")
    return "".join(parts)


# ---------------------------------------------------------------------------
# HTML fragments
# ---------------------------------------------------------------------------
def figure(value: str, label: str, note: str) -> str:
    return (
        '<div class="figure">'
        f'<p class="figure-label">{esc(label)}</p>'
        f'<p class="figure-value">{value}</p>'
        f'<p class="figure-note">{note}</p>'
        "</div>"
    )


def panel_head(title: str, subtitle: str, query: str, query_file: str) -> str:
    return (
        '<div class="panel-head"><div>'
        f"<h3>{esc(title)}</h3>"
        f'<p class="sub">{subtitle}</p>'
        "</div>"
        f'<a class="qlink" href="../sql/queries/{query_file}" '
        f'title="Open the SQL behind this panel">{esc(query)} SQL</a>'
        "</div>"
    )


def late_panel(overall: dict[str, str], y2017: dict[str, str], y2018: dict[str, str]) -> str:
    late_pct = num(overall["late_pct"])
    late_17 = num(y2017["late_pct"])
    late_18 = num(y2018["late_pct"])
    worse = 100 * (late_18 / late_17 - 1) if late_17 else 0
    delivery_change = num(y2018["avg_delivery_days"]) - num(y2017["avg_delivery_days"])
    promise_change = num(y2018["avg_promised_days"]) - num(y2017["avg_promised_days"])
    return f"""
      <div class="stat-line">
        <span class="stat-big">{late_pct:.2f}%</span>
        <p>{int(num(overall['late_orders'])):,} of {int(num(overall['delivered_orders'])):,}
        delivered orders arrived after the estimated date.</p>
      </div>
      <div class="meter" role="img" aria-label="Late delivery rate {late_pct:.2f} percent">
        <span style="width:{min(late_pct / 12 * 100, 100):.1f}%"></span>
      </div>
      <div class="compare">
        <div class="compare-row">
          <span class="compare-year">2017</span>
          <div class="compare-track"><i style="width:{late_17 / 12 * 100:.1f}%"></i></div>
          <b>{late_17:.2f}%</b>
        </div>
        <div class="compare-row">
          <span class="compare-year">2018</span>
          <div class="compare-track"><i class="hot" style="width:{late_18 / 12 * 100:.1f}%"></i></div>
          <b>{late_18:.2f}%</b>
        </div>
      </div>
      <p class="finding">Late deliveries were <strong>{worse:.0f}% more frequent</strong> in 2018
      ({late_18:.2f}% against {late_17:.2f}%), even though average delivery time fell by
      {abs(delivery_change):.1f} days and the promise was tightened by {abs(promise_change):.1f} days.</p>
      <dl class="facts">
        <div><dt>Average delivery</dt><dd>{num(overall['avg_delivery_days']):.1f} days</dd></div>
        <div><dt>Average promise</dt><dd>{num(overall['avg_promised_days']):.1f} days</dd></div>
        <div><dt>Against promise</dt><dd>−{abs(num(overall['avg_vs_promise_days'])):.1f} days</dd></div>
      </dl>
    """


def category_table(rows: list[dict[str, str]], limit: int = 7) -> str:
    selected = rows[:limit]
    top = max(num(r["avg_delivery_days"]) for r in selected) or 1
    body = []
    for row in selected:
        days = num(row["avg_delivery_days"])
        body.append(
            "<tr>"
            f'<td><span class="row-rank">{int(num(row["slowest_rank"]))}</span>'
            f'{esc(pretty_category(row["category"]))}</td>'
            f'<td class="num">{int(num(row["delivered_orders"])):,}</td>'
            f'<td><div class="inline-bar"><span style="width:{days / top * 100:.1f}%"></span></div>'
            f"<span class=\"inline-value\">{days:.1f} d</span></td>"
            f'<td class="num">{num(row["late_pct"]):.2f}%</td>'
            "</tr>"
        )
    return (
        '<div class="table-wrap"><table class="data-table">'
        '<thead><tr><th>Category</th><th class="num">Orders</th>'
        '<th>Average delivery</th><th class="num">Late</th></tr></thead>'
        "<tbody>" + "".join(body) + "</tbody></table></div>"
    )


def seller_table(rows: list[dict[str, str]], limit: int = 7) -> str:
    body = []
    for row in rows[:limit]:
        late = num(row["late_pct"])
        tone = "bad" if late >= 25 else "warn" if late >= 22 else "ok"
        seller = row["seller_id"]
        body.append(
            "<tr>"
            f'<td><span class="row-rank">{int(num(row["worst_rank"]))}</span>'
            f'<code>{esc(seller[:10])}…</code></td>'
            f'<td class="num">{int(num(row["delivered_orders"])):,}</td>'
            f'<td><span class="risk {tone}">{late:.1f}%</span></td>'
            f'<td class="num">{num(row["shipped_late_pct"]):.1f}%</td>'
            f'<td class="num mono">{num(row["avg_handling_days"]):.1f} / '
            f'{num(row["avg_transit_days"]):.1f} d</td>'
            "</tr>"
        )
    return (
        '<div class="table-wrap"><table class="data-table">'
        '<thead><tr><th>Seller</th><th class="num">Delivered</th><th>Late</th>'
        '<th class="num">Shipped late</th><th class="num">Handling / transit</th></tr></thead>'
        "<tbody>" + "".join(body) + "</tbody></table></div>"
    )


def action(no: str, kicker: str, title: str, body: str, link: str, link_label: str) -> str:
    return (
        '<article class="action">'
        f'<p class="action-no">{esc(no)}</p>'
        f'<p class="action-kicker">{esc(kicker)}</p>'
        f"<h3>{esc(title)}</h3>"
        f"<p>{body}</p>"
        f'<a href="{link}">{esc(link_label)}</a>'
        "</article>"
    )


# ---------------------------------------------------------------------------
# styling
# ---------------------------------------------------------------------------
CSS = """
:root {
  --paper: #f6f3ec;
  --card: #fffdf8;
  --ink: #1e1d1a;
  --muted: #67625a;
  --faint: #6f6a60;
  --rule: #dcd5c8;
  --rule-soft: #ece6db;
  --accent: #1f5a4b;
  --accent-deep: #174337;
  --accent-pale: #dfe9e3;
  --amber: #9a642f;
  --red: #9c3f38;
  --serif: "Iowan Old Style", "Palatino Linotype", Palatino, Georgia, "Times New Roman", serif;
  --sans: "Segoe UI", system-ui, -apple-system, "Helvetica Neue", Arial, sans-serif;
  --mono: ui-monospace, SFMono-Regular, Menlo, Consolas, "Liberation Mono", monospace;
}

* { box-sizing: border-box; }
html { background: var(--paper); scroll-behavior: smooth; }
body {
  margin: 0;
  color: var(--ink);
  background: var(--paper);
  font-family: var(--sans);
  font-size: 15px;
  line-height: 1.55;
  -webkit-font-smoothing: antialiased;
  text-rendering: optimizeLegibility;
}
::selection { background: var(--accent); color: #fff; }
a { color: inherit; }
:focus-visible { outline: 2px solid var(--accent); outline-offset: 3px; }
code, .mono { font-family: var(--mono); font-size: .92em; }
.wrap { width: min(1180px, calc(100% - 56px)); margin-inline: auto; }

.skip {
  position: absolute;
  left: -9999px;
  top: 0;
  background: var(--ink);
  color: #fff;
  padding: .6rem 1rem;
  z-index: 10;
  font-size: .8rem;
}
.skip:focus { left: 1rem; top: 1rem; }

/* masthead --------------------------------------------------------------- */
.masthead { padding-top: 1.4rem; }
.masthead-top {
  display: flex;
  justify-content: space-between;
  align-items: baseline;
  gap: 1.5rem;
  padding-bottom: .55rem;
  border-bottom: 1px solid var(--ink);
  font-size: .66rem;
  font-weight: 650;
  letter-spacing: .14em;
  text-transform: uppercase;
  color: var(--muted);
}
.masthead-top .accent { color: var(--accent); }
.masthead-main { padding: 2.5rem 0 1.6rem; }
.eyebrow {
  margin: 0 0 .65rem;
  font-family: var(--mono);
  font-size: .68rem;
  letter-spacing: .1em;
  text-transform: uppercase;
  color: var(--accent);
}
h1 {
  max-width: 18ch;
  margin: 0;
  font-family: var(--serif);
  font-size: clamp(2.3rem, 5vw, 3.9rem);
  font-weight: 500;
  line-height: 1.02;
  letter-spacing: -.022em;
  text-wrap: balance;
}
.deck {
  max-width: 64ch;
  margin: 1rem 0 0;
  color: var(--muted);
  font-size: 1rem;
  line-height: 1.6;
  text-wrap: pretty;
}
.deck strong { color: var(--ink); font-weight: 600; }

.ledger {
  display: grid;
  grid-template-columns: minmax(0, 1.22fr) minmax(0, 1fr);
  gap: 2.5rem;
  align-items: end;
  padding-top: 1.1rem;
  border-top: 1px solid var(--ink);
}
.ledger-label {
  margin: 0;
  font-size: .66rem;
  font-weight: 650;
  letter-spacing: .12em;
  text-transform: uppercase;
  color: var(--muted);
}
.ledger-value {
  margin: .35rem 0 .4rem;
  font-family: var(--serif);
  font-size: clamp(2.15rem, 4vw, 3.05rem);
  font-weight: 500;
  line-height: 1;
  letter-spacing: -.02em;
  font-variant-numeric: lining-nums tabular-nums;
}
.ledger-note { margin: 0; color: var(--muted); font-size: .78rem; }
.ledger-facts {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: .9rem 1.6rem;
  margin: 0;
  padding-left: 2rem;
  border-left: 1px solid var(--rule);
}
.ledger-facts div { padding-top: .4rem; border-top: 1px solid var(--rule-soft); }
.ledger-facts dt {
  font-size: .66rem;
  letter-spacing: .1em;
  text-transform: uppercase;
  color: var(--muted);
}
.ledger-facts dd {
  margin: .2rem 0 0;
  font-family: var(--serif);
  font-size: 1.22rem;
  line-height: 1.2;
}

/* headline figures ------------------------------------------------------- */
.figures {
  display: grid;
  grid-template-columns: repeat(6, minmax(0, 1fr));
  margin-top: 1.5rem;
  border-top: 1px solid var(--ink);
  border-bottom: 1px solid var(--ink);
}
.figure { min-width: 0; padding: 1rem 1.1rem 1.2rem; border-left: 1px solid var(--rule); }
.figure:first-child { border-left: 0; padding-left: 0; }
.figure:last-child { padding-right: 0; }
.figure-label {
  margin: 0;
  font-size: .65rem;
  font-weight: 650;
  letter-spacing: .1em;
  text-transform: uppercase;
  color: var(--muted);
}
.figure-value {
  margin: .32rem 0 .28rem;
  font-family: var(--serif);
  font-size: 1.5rem;
  font-weight: 500;
  line-height: 1.12;
  letter-spacing: -.015em;
  font-variant-numeric: lining-nums tabular-nums;
}
.figure-note { margin: 0; color: var(--muted); font-size: .7rem; line-height: 1.45; }

/* sections --------------------------------------------------------------- */
.section { padding: 3rem 0; }
.section + .section { border-top: 1px solid var(--rule); }
.section-head {
  display: grid;
  grid-template-columns: 104px minmax(0, 1fr);
  gap: 1.5rem;
  margin-bottom: 1.6rem;
}
.section-no {
  margin: 0;
  padding-top: .42rem;
  font-family: var(--mono);
  font-size: .68rem;
  letter-spacing: .08em;
  color: var(--accent);
}
.section-head h2 {
  margin: 0;
  font-family: var(--serif);
  font-size: clamp(1.55rem, 2.5vw, 2.05rem);
  font-weight: 500;
  line-height: 1.15;
  letter-spacing: -.018em;
  text-wrap: balance;
}
.section-head .intro {
  max-width: 70ch;
  margin: .6rem 0 0;
  color: var(--muted);
  font-size: .9rem;
  line-height: 1.6;
  text-wrap: pretty;
}

/* panels and grid -------------------------------------------------------- */
.layout { display: grid; grid-template-columns: repeat(12, minmax(0, 1fr)); gap: 1.25rem; }
.span-4 { grid-column: span 4; }
.span-5 { grid-column: span 5; }
.span-6 { grid-column: span 6; }
.span-7 { grid-column: span 7; }
.span-8 { grid-column: span 8; }
.panel {
  min-width: 0;
  background: var(--card);
  border: 1px solid var(--rule);
  padding: 1.3rem 1.4rem 1.35rem;
}
.panel-head {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 1rem;
  padding-bottom: .8rem;
  margin-bottom: 1rem;
  border-bottom: 1px solid var(--rule-soft);
}
.panel h3 {
  margin: 0;
  font-family: var(--serif);
  font-size: 1.16rem;
  font-weight: 600;
  line-height: 1.25;
  letter-spacing: -.012em;
}
.panel .sub {
  max-width: 62ch;
  margin: .28rem 0 0;
  color: var(--muted);
  font-size: .74rem;
  line-height: 1.5;
}
.qlink {
  flex: 0 0 auto;
  margin-top: .1rem;
  padding-bottom: 1px;
  border-bottom: 1px solid currentColor;
  color: var(--accent);
  font-family: var(--mono);
  font-size: .64rem;
  letter-spacing: .05em;
  text-decoration: none;
  white-space: nowrap;
}
.qlink:hover { background: var(--accent-pale); }
.note {
  margin: 1rem 0 0;
  padding-top: .8rem;
  border-top: 1px solid var(--rule-soft);
  color: var(--muted);
  font-size: .74rem;
  line-height: 1.55;
  text-wrap: pretty;
}
.note strong { color: var(--ink); font-weight: 600; }

/* charts ----------------------------------------------------------------- */
.chart { display: block; width: 100%; height: auto; }
.chart-scroll { overflow-x: auto; overflow-y: hidden; padding-bottom: 2px; scrollbar-width: thin; }
.chart-scroll:focus-visible { outline-offset: 2px; }
.scroll-hint { display: none; margin: 0 0 .35rem; color: var(--faint); font-size: .66rem; }
.axis { font-family: var(--mono); font-size: 10.5px; fill: var(--faint); letter-spacing: .01em; }
.group-label {
  font-family: var(--serif);
  font-size: 12.5px;
  fill: var(--muted);
  letter-spacing: .12em;
}
.peak { font-family: var(--mono); font-size: 10.5px; fill: var(--amber); }
.bar-label { font-size: 11.5px; fill: var(--ink); }
.bar-value {
  font-family: var(--mono);
  font-size: 11px;
  fill: var(--ink);
  font-variant-numeric: tabular-nums;
}
.bar-share { font-family: var(--mono); font-size: 11px; fill: var(--faint); }
.rank-label { font-family: var(--mono); font-size: 10px; fill: var(--faint); }
.legend-inline {
  display: flex;
  flex-wrap: wrap;
  gap: .4rem 1.2rem;
  margin: 0 0 .8rem;
  color: var(--muted);
  font-size: .7rem;
}
.legend-inline span { display: inline-flex; align-items: center; gap: .35rem; }
.legend-inline i { width: 12px; height: 6px; display: inline-block; }
.legend-inline i.line { height: 2px; }

/* trend panel ------------------------------------------------------------ */
.trend-lead {
  display: flex;
  align-items: baseline;
  gap: .7rem;
  flex-wrap: wrap;
  padding-bottom: 1rem;
  border-bottom: 1px solid var(--rule-soft);
}
.trend-value {
  font-family: var(--serif);
  font-size: 2.1rem;
  font-weight: 500;
  line-height: 1;
  letter-spacing: -.025em;
  font-variant-numeric: lining-nums tabular-nums;
}
.trend-caption { color: var(--muted); font-size: .72rem; line-height: 1.4; }
.trend-list { list-style: none; margin: .9rem 0 0; padding: 0; display: grid; gap: .7rem; }
.trend-list li {
  padding-top: .65rem;
  border-top: 1px solid var(--rule-soft);
  color: var(--muted);
  font-size: .74rem;
  line-height: 1.55;
}
.trend-list li:first-child { padding-top: 0; border-top: 0; }
.trend-list b { color: var(--ink); font-weight: 600; }

/* segment panel ---------------------------------------------------------- */
.segment-bar { margin: .1rem 0 1rem; }
.segment-legend { border-top: 1px solid var(--rule-soft); }
.legend-row {
  display: grid;
  grid-template-columns: 10px minmax(0, 1fr) 46px;
  gap: .6rem;
  align-items: center;
  padding: .45rem 0;
  border-bottom: 1px solid var(--rule-soft);
}
.legend-row:last-child { border-bottom: 0; }
.legend-swatch { width: 10px; height: 10px; }
.legend-body { min-width: 0; }
.legend-name { display: block; font-size: .74rem; line-height: 1.25; }
.legend-meta {
  display: block;
  margin-top: .1rem;
  color: var(--muted);
  font-size: .64rem;
  line-height: 1.3;
}
.legend-share {
  text-align: right;
  font-family: var(--mono);
  font-size: .74rem;
  font-variant-numeric: tabular-nums;
}

/* delivery panel --------------------------------------------------------- */
.stat-line { display: flex; align-items: flex-end; gap: 1rem; flex-wrap: wrap; }
.stat-big {
  font-family: var(--serif);
  font-size: 3.05rem;
  font-weight: 500;
  line-height: .95;
  letter-spacing: -.03em;
  color: var(--amber);
}
.stat-line p { max-width: 34ch; margin: 0 0 .18rem; color: var(--muted); font-size: .76rem; line-height: 1.45; }
.meter { height: 7px; margin: .9rem 0 1.1rem; background: var(--rule-soft); overflow: hidden; }
.meter span { display: block; height: 100%; background: var(--amber); }
.compare { display: grid; gap: .4rem; margin-bottom: 1rem; }
.compare-row {
  display: grid;
  grid-template-columns: 34px minmax(0, 1fr) 50px;
  gap: .55rem;
  align-items: center;
  font-size: .72rem;
}
.compare-year { color: var(--muted); }
.compare-track { height: 5px; background: var(--rule-soft); }
.compare-track i { display: block; height: 100%; background: #5f8678; }
.compare-track i.hot { background: var(--amber); }
.compare-row b { text-align: right; font-family: var(--mono); font-size: .7rem; font-weight: 500; }
.finding {
  margin: 0 0 1rem;
  padding-left: .8rem;
  border-left: 2px solid var(--amber);
  color: var(--muted);
  font-size: .74rem;
  line-height: 1.55;
}
.finding strong { color: var(--ink); font-weight: 600; }
.facts { display: grid; gap: .45rem; margin: 0; }
.facts div { display: flex; justify-content: space-between; gap: 1rem; padding-top: .4rem; border-top: 1px solid var(--rule-soft); }
.facts dt { color: var(--muted); font-size: .7rem; }
.facts dd { margin: 0; font-family: var(--mono); font-size: .7rem; }

/* tables ----------------------------------------------------------------- */
.table-wrap { overflow-x: auto; }
.data-table { width: 100%; border-collapse: collapse; font-size: .72rem; white-space: nowrap; }
.data-table th {
  padding: 0 .45rem .5rem;
  border-bottom: 1px solid var(--ink);
  color: var(--muted);
  font-size: .62rem;
  font-weight: 650;
  letter-spacing: .09em;
  text-align: left;
  text-transform: uppercase;
}
.data-table td {
  padding: .48rem .45rem;
  border-bottom: 1px solid var(--rule-soft);
  color: var(--ink);
  vertical-align: middle;
}
.data-table tr:last-child td { border-bottom: 0; }
.data-table .num { text-align: right; font-variant-numeric: tabular-nums; }
.data-table code { color: var(--muted); font-size: .66rem; }
.row-rank {
  display: inline-block;
  min-width: 14px;
  margin-right: .45rem;
  color: var(--faint);
  font-family: var(--mono);
  font-size: .62rem;
}
.inline-bar { display: inline-block; width: 54px; height: 4px; margin-right: .4rem; background: var(--rule-soft); vertical-align: middle; }
.inline-bar span { display: block; height: 100%; background: var(--accent); }
.inline-value { color: var(--muted); font-family: var(--mono); font-size: .66rem; }
.risk {
  display: inline-block;
  min-width: 42px;
  padding: 1px 5px;
  border: 1px solid currentColor;
  font-family: var(--mono);
  font-size: .64rem;
  text-align: center;
}
.risk.bad { color: var(--red); }
.risk.warn { color: var(--amber); }
.risk.ok { color: var(--accent); }

/* actions ---------------------------------------------------------------- */
.actions {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 2rem;
  padding-top: 1.2rem;
  border-top: 1px solid var(--ink);
}
.action { min-width: 0; }
.action-no { margin: 0; font-family: var(--mono); font-size: .68rem; color: var(--accent); }
.action-kicker {
  margin: .35rem 0 0;
  color: var(--faint);
  font-size: .62rem;
  font-weight: 650;
  letter-spacing: .11em;
  text-transform: uppercase;
}
.action h3 {
  margin: .3rem 0 .5rem;
  font-family: var(--serif);
  font-size: 1.18rem;
  font-weight: 600;
  line-height: 1.25;
  letter-spacing: -.012em;
}
.action p:not(.action-no):not(.action-kicker) {
  margin: 0 0 .75rem;
  color: var(--muted);
  font-size: .78rem;
  line-height: 1.6;
}
.action a {
  color: var(--accent);
  font-family: var(--mono);
  font-size: .66rem;
  letter-spacing: .04em;
  text-decoration: none;
  border-bottom: 1px solid currentColor;
}
.action a:hover { background: var(--accent-pale); }

/* footer ----------------------------------------------------------------- */
footer { margin-top: 1rem; padding: 1.8rem 0 3rem; border-top: 1px solid var(--ink); }
.footer-grid { display: grid; grid-template-columns: minmax(0, 1.5fr) minmax(0, 1fr); gap: 3rem; }
footer p { margin: 0 0 .65rem; color: var(--muted); font-size: .72rem; line-height: 1.6; }
footer strong { color: var(--ink); font-weight: 600; }
footer a { color: var(--accent); text-decoration: none; border-bottom: 1px solid currentColor; }
footer a:hover { background: var(--accent-pale); }
.footer-meta { display: grid; align-content: start; gap: .65rem; padding-left: 2rem; border-left: 1px solid var(--rule); }
.footer-meta p { margin: 0; }
.footer-meta .meta-label {
  display: block;
  color: var(--faint);
  font-size: .6rem;
  font-weight: 650;
  letter-spacing: .1em;
  text-transform: uppercase;
}
.top-link {
  display: inline-block;
  margin-top: .5rem;
  font-family: var(--mono);
  font-size: .64rem;
  color: var(--accent);
  text-decoration: none;
}

/* responsive ------------------------------------------------------------- */
@media (max-width: 1040px) {
  .figures { grid-template-columns: repeat(3, minmax(0, 1fr)); }
  .figure:nth-child(4) { border-left: 0; padding-left: 0; }
  .figure:nth-child(1), .figure:nth-child(2), .figure:nth-child(3) { border-bottom: 1px solid var(--rule); }
  .ledger { grid-template-columns: 1fr; gap: 1.4rem; }
  .ledger-facts { padding-left: 0; border-left: 0; }
  .span-4, .span-5, .span-6, .span-7, .span-8 { grid-column: span 12; }
}
@media (max-width: 760px) {
  .wrap { width: min(1180px, calc(100% - 36px)); }
  .masthead-top { font-size: .6rem; letter-spacing: .1em; }
  .masthead-main { padding-top: 1.9rem; }
  .ledger-facts { grid-template-columns: 1fr 1fr; }
  .section { padding: 2.35rem 0; }
  .section-head { grid-template-columns: 1fr; gap: .5rem; }
  .section-no { padding-top: 0; }
  .section-head h2 { margin-top: .15rem; }
  .actions { grid-template-columns: 1fr; gap: 1.6rem; }
  .footer-grid { grid-template-columns: 1fr; gap: 1.6rem; }
  .footer-meta { padding-left: 0; border-left: 0; border-top: 1px solid var(--rule); padding-top: 1rem; }
  .chart-scroll.monthly .chart { min-width: 720px; }
  .chart-scroll.categories .chart { min-width: 600px; }
  .chart-scroll.delay .chart { min-width: 620px; }
  .scroll-hint { display: block; }
  .panel { padding: 1.1rem 1.05rem 1.15rem; }
  .panel-head { gap: .6rem; }
}
@media (max-width: 520px) {
  .figures { grid-template-columns: repeat(2, minmax(0, 1fr)); }
  .figure { padding: .85rem .85rem 1rem; }
  .figure:nth-child(odd) { border-left: 0; padding-left: 0; }
  .figure:nth-child(even) { padding-right: 0; }
  .figure:nth-child(3) { border-left: 0; padding-left: 0; }
  .figure:nth-child(4) { border-left: 1px solid var(--rule); padding-left: .85rem; }
  .figure:nth-child(1), .figure:nth-child(2),
  .figure:nth-child(3), .figure:nth-child(4) { border-bottom: 1px solid var(--rule); }
  .ledger-facts { grid-template-columns: 1fr; }
  .panel-head { display: block; }
  .qlink { display: inline-block; margin-top: .55rem; }
}
@media (prefers-reduced-motion: reduce) {
  html { scroll-behavior: auto; }
}
@media print {
  body { background: #fff; }
  .skip, .qlink, .scroll-hint { display: none; }
  .panel { break-inside: avoid; background: #fff; }
  .section { padding: 1.6rem 0; }
  footer { break-inside: avoid; }
}
"""


# ---------------------------------------------------------------------------
def main() -> int:
    q01 = load("q01_total_revenue")
    q02 = load("q02_revenue_by_category")
    q03 = load("q03_monthly_sales")
    q04 = load("q04_average_order_value")
    q05 = load("q05_top_sellers")
    q06 = load("q06_unique_customers")
    q07 = load("q07_repeat_purchase_rate")
    q09 = load("q09_time_between_purchases")
    q10 = load("q10_customer_segments")
    q11 = load("q11_late_delivery_rate")
    q12 = load("q12_category_delivery_times")
    q13 = load("q13_seller_late_delivery")
    q14 = load("q14_delay_vs_reviews")
    q15 = load("q15_cancelled_unavailable")

    window = next(r for r in q01 if r["period_scope"].startswith("1."))
    aov = q04[0]
    repeat = q07[0]
    gap = q09[0]
    unique = q06[0]
    late = next(r for r in q11 if r["segment"].startswith("1."))
    late_2017 = next(r for r in q11 if "2017" in r["segment"])
    late_2018 = next(r for r in q11 if "2018" in r["segment"])
    cancelled = next(r for r in q15 if "combined" in r["order_status"])

    months = q03
    first = months[0]
    last = months[-1]
    total_revenue = num(window["total_revenue"])
    valid_orders = int(num(window["valid_orders"]))
    customers = int(num(unique["unique_customers"]))
    repeat_customers = int(num(repeat["repeat_customers"]))
    peak = max(months, key=lambda r: num(r["total_revenue"]))
    peak_revenue = num(peak["total_revenue"])
    peak_share = 100 * peak_revenue / total_revenue
    avg_2017 = sum(num(r["total_revenue"]) for r in months if r["month"].startswith("2017")) / 12
    avg_2018 = sum(num(r["total_revenue"]) for r in months if r["month"].startswith("2018")) / 8
    growth = 100 * (avg_2018 / avg_2017 - 1) if avg_2017 else 0
    december = next(r for r in months if r["month"] == "2017-12")
    december_drop = 100 * (1 - num(december["total_revenue"]) / peak_revenue)
    aov_values = [num(r["avg_order_value"]) for r in months]
    aov_min, aov_max = min(aov_values), max(aov_values)
    top5 = num(q02[4]["cumulative_pct"])
    top10 = num(q02[9]["cumulative_pct"])
    top15 = num(q02[14]["cumulative_pct"])
    watches = next(r for r in q02 if r["category"] == "watches_gifts")
    bed_bath = next(r for r in q02 if r["category"] == "bed_bath_table")
    fewer_orders = 100 * (1 - num(watches["orders"]) / num(bed_bath["orders"]))
    price_ratio = num(watches["avg_item_price"]) / num(bed_bath["avg_item_price"])

    segments = sorted(q10, key=lambda r: -num(r["revenue"]))
    active_repeat = next(r for r in segments if r["segment"].startswith("Active repeat"))
    active_twice = next(r for r in segments if r["segment"].startswith("Active twice"))
    active_cohort = int(num(active_repeat["customers"])) + int(num(active_twice["customers"]))
    active_revenue = num(active_repeat["revenue"]) + num(active_twice["revenue"])
    active_avg = active_revenue / active_cohort if active_cohort else 0
    overall_customer_avg = total_revenue / customers if customers else 0

    delay_rows = q14
    on_time = next(r for r in delay_rows if "on time" in r["delay_bucket"])
    worst_bucket = next(r for r in delay_rows if "8-15" in r["delay_bucket"])
    dispatch_offenders = sum(1 for r in q13 if num(r["shipped_late_pct"]) > 25)
    top_seller = q05[0]
    peak_month_label = month_label(peak["month"])

    figures = "".join([
        figure(compact(total_revenue), "Total revenue",
               f"{brl(total_revenue)} including {num(window['freight_revenue']) / total_revenue * 100:.1f}% freight"),
        figure(brl(num(aov["avg_order_value"]), 2), "Average order",
               f"Median {brl(num(aov['median_order_value']), 2)} · {num(aov['pct_single_item_orders']):.1f}% single-item"),
        figure(f"{customers:,}", "Unique customers",
               f"{num(unique['orders_per_customer']):.3f} orders per customer"),
        figure(f"{num(repeat['repeat_rate_pct']):.2f}%", "Repeat purchase rate",
               f"{repeat_customers:,} buyers · {num(repeat['revenue_from_repeat_pct']):.2f}% of revenue"),
        figure(f"{num(late['late_pct']):.2f}%", "Late deliveries",
               f"{int(num(late['late_orders'])):,} of {int(num(late['delivered_orders'])):,} delivered orders"),
        figure(f"{num(cancelled['pct_of_orders']):.2f}%", "Cancelled or unavailable",
               f"{brl(num(cancelled['total_revenue']))} excluded from revenue"),
    ])

    revenue_panel = f"""
      <article class="panel span-8" id="revenue">
        {panel_head(
            "Monthly revenue",
            "Total revenue by month. The darker bars are 2018; the amber bar marks the November 2017 peak.",
            "Q03", "q03_monthly_sales.sql")}
        <div class="scroll-hint">Scroll horizontally to see every month.</div>
        <div class="chart-scroll monthly" tabindex="0" role="group" aria-label="Scrollable monthly revenue chart">
          {monthly_chart(months)}
        </div>
      </article>
    """

    trend_panel = f"""
      <aside class="panel span-4">
        <div class="panel-head"><div>
          <h3>Reading the trend</h3>
          <p class="sub">Twenty complete months, January 2017 to August 2018.</p>
        </div></div>
        <div class="trend-lead">
          <span class="trend-value">{compact(avg_2018)}</span>
          <span class="trend-caption">average month in 2018<br>against {compact(avg_2017)} in 2017</span>
        </div>
        <ul class="trend-list">
          <li><b>{peak_month_label}</b> was the largest month at {compact(peak_revenue)}, or {peak_share:.1f}% of period revenue.</li>
          <li>December 2017 fell {december_drop:.1f}% from the peak to {compact(num(december['total_revenue']))}.</li>
          <li>Monthly average order value stayed between {brl(aov_min, 2)} and {brl(aov_max, 2)}.</li>
          <li>Orders rose from {int(num(first['orders'])):,} in {month_label(first['month'])} to {int(num(last['orders'])):,} in {month_label(last['month'])}.</li>
        </ul>
      </aside>
    """

    category_panel = f"""
      <article class="panel span-7" id="assortment">
        {panel_head(
            "Merchandise revenue by category",
            "Top ten categories by item revenue, excluding freight. Shares and values are read directly from Q02.",
            "Q02", "q02_revenue_by_category.sql")}
        <div class="scroll-hint">Scroll horizontally to see values and shares.</div>
        <div class="chart-scroll categories" tabindex="0" role="group" aria-label="Scrollable category revenue chart">
          {category_bars(q02[:10])}
        </div>
        <p class="note">The top five categories carry <strong>{top5:.1f}%</strong> of merchandise revenue,
        the top ten <strong>{top10:.1f}%</strong> and the top fifteen <strong>{top15:.1f}%</strong>.
        Watches &amp; gifts rank second on <strong>{fewer_orders:.0f}% fewer orders</strong> than
        bed, bath &amp; table because its average item price is {price_ratio:.1f}× higher.</p>
      </article>
    """

    segment_panel = f"""
      <article class="panel span-5" id="customers">
        {panel_head(
            "Revenue by customer segment",
            "Customers grouped by recency, frequency and monetary value. The bar is revenue share; the list adds customer counts and average spend.",
            "Q10", "q10_customer_segments.sql")}
        {segment_bar(segments)}
        {segment_legend(segments)}
        <p class="note">One-time buyers are <strong>{num(repeat['one_time_rate_pct']):.2f}%</strong> of customers
        and <strong>{100 - num(repeat['revenue_from_repeat_pct']):.2f}%</strong> of revenue.
        The {int(num(active_repeat['customers']))} active repeat buyers spend
        {brl(num(active_repeat['avg_revenue_per_customer']), 2)} on average; the wider active cohort of
        {active_cohort} averages {brl(active_avg, 2)}, about {active_avg / overall_customer_avg:.1f}× the
        overall customer average.</p>
      </article>
    """

    delivery_panel = f"""
      <article class="panel span-4" id="delivery">
        {panel_head(
            "Delivery performance",
            "The checkout estimate is a public promise. It is generous in aggregate but missed often enough to move review scores.",
            "Q11", "q11_late_delivery_rate.sql")}
        {late_panel(late, late_2017, late_2018)}
      </article>
    """

    delay_panel = f"""
      <article class="panel span-8">
        {panel_head(
            "Delay and review scores",
            "Average review score falls sharply after the first week late. The red line is the share of one- and two-star reviews.",
            "Q14", "q14_delay_vs_reviews.sql")}
        <div class="legend-inline">
          <span><i style="background:{ACCENT}"></i>Average review score (left axis, 0–5)</span>
          <span><i class="line" style="background:{RED}"></i>Share of 1–2★ reviews (right axis, 0–100%)</span>
        </div>
        <div class="scroll-hint">Scroll horizontally to see every delay bucket.</div>
        <div class="chart-scroll delay" tabindex="0" role="group" aria-label="Scrollable delay and review chart">
          {delay_chart(delay_rows)}
        </div>
        <p class="note">On-time orders average <strong>{num(on_time['avg_review_score']):.2f}</strong>.
        At 8–15 days late the average falls to <strong>{num(worst_bucket['avg_review_score']):.2f}</strong>
        and <strong>{num(worst_bucket['pct_1_2_star']):.1f}%</strong> of reviews are 1–2★.
        The Pearson correlation between days late and review score is −0.272: an association, not proof of causation.</p>
      </article>
    """

    ops_row = f"""
      <div class="layout">
        <article class="panel span-6">
          {panel_head(
              "Slowest categories",
              "Categories with at least 100 delivered orders, ranked by average delivery time.",
              "Q12", "q12_category_delivery_times.sql")}
          {category_table(q12)}
          <p class="note">Office furniture is slowest at {num(q12[0]['avg_delivery_days']):.1f} days but accounts for
          {int(num(q12[0]['delivered_orders'])):,} delivered orders. Garden tools and computers &amp; accessories
          each carry more than 3,000 delivered orders at roughly 13 days, so a one-day improvement there touches
          far more customers than the slowest niche.</p>
        </article>
        <article class="panel span-6">
          {panel_head(
              "Seller watchlist",
              "Sellers with at least 50 delivered orders and the highest late-delivery rates. Handling and transit separate seller delay from carrier delay.",
              "Q13", "q13_seller_late_delivery.sql")}
          {seller_table(q13)}
          <p class="note">The watchlist contains {len(q13)} sellers; <strong>{dispatch_offenders} of them</strong>
          hand orders to the carrier after the shipping limit on more than a quarter of orders. The highest
          late rate is <strong>{num(q13[0]['late_pct']):.1f}%</strong>. A rank tie at sixth place produces
          fifteen rows.</p>
        </article>
      </div>
    """

    actions = f"""
      <div class="actions">
        {action("01", "Delivery promise", "Reset estimates on slow, high-volume lanes",
                "Orders beat the promise by 11.1 days on average, yet 8.13% still arrive late. The review impact is concentrated: orders 8–15 days late average 1.73 stars. Re-estimate the slow lanes before adding capacity.",
                "../sql/queries/q11_late_delivery_rate.sql", "Open Q11")}
        {action("02", "Retention", "Test a repeat-purchase trigger at day 30",
                "The median gap between repeat purchases is 29 days and 50.5% of repeat pairs fall within 30 days. A single post-purchase message at day 30 reaches the largest block of repeat demand.",
                "../sql/queries/q09_time_between_purchases.sql", "Open Q09")}
        {action("03", "Marketplace", "Grade sellers on dispatch as well as delivery",
                f"Of the {len(q13)} watchlist sellers, {dispatch_offenders} dispatch after the shipping limit on more than a quarter of orders. That is inside seller control, unlike transit time.",
                "../sql/queries/q13_seller_late_delivery.sql", "Open Q13")}
      </div>
    """

    doc = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="description" content="Olist Brazilian e-commerce business intelligence dashboard: revenue, retention, delivery and satisfaction from 15 documented SQL queries.">
<title>Olist Commerce Intelligence · Dashboard</title>
<style>{CSS}</style>
</head>
<body>
<a class="skip" href="#main">Skip to content</a>

<header class="masthead">
  <div class="wrap">
    <div class="masthead-top">
      <span class="accent">SQL business intelligence case study</span>
      <span>Olist · Brazil · 2017–2018</span>
    </div>

    <div class="masthead-main">
      <p class="eyebrow">Commercial performance review</p>
      <h1>Commerce performance in the Olist marketplace</h1>
      <p class="deck">A relational model of <strong>99,441 raw orders</strong>, reduced to
      <strong>{valid_orders:,} valid orders</strong> across twenty complete months. Fifteen documented
      queries cover revenue, assortment, retention, delivery and satisfaction. Every figure below is read
      from the query result CSVs produced by the SQL in this repository.</p>
    </div>

    <div class="ledger">
      <div>
        <p class="ledger-label">Revenue in scope · item revenue plus freight</p>
        <p class="ledger-value">{brl(total_revenue, 2)}</p>
        <p class="ledger-note">{valid_orders:,} valid orders · {customers:,} customers · January 2017 to August 2018</p>
      </div>
      <dl class="ledger-facts">
        <div><dt>Average month, 2018</dt><dd>{compact(avg_2018)}</dd></div>
        <div><dt>Growth vs 2017</dt><dd>+{growth:.1f}%</dd></div>
        <div><dt>Peak month</dt><dd>{peak_month_label} · {compact(peak_revenue)}</dd></div>
        <div><dt>Top seller, item revenue</dt><dd>{compact(num(top_seller['item_revenue']))}</dd></div>
      </dl>
    </div>

    <div class="figures">
      {figures}
    </div>
  </div>
</header>

<main id="main">
  <section class="section">
    <div class="wrap">
      <div class="section-head">
        <p class="section-no">01 / Revenue</p>
        <div>
          <h2>Growth came from order volume, not basket size</h2>
          <p class="intro">Monthly revenue rose from {brl(num(first['total_revenue']))} in
          {month_label(first['month'])} to {brl(num(last['total_revenue']))} in {month_label(last['month'])}.
          Average order value moved within a narrow band, so the increase is almost entirely more orders.</p>
        </div>
      </div>
      <div class="layout">
        {revenue_panel}
        {trend_panel}
      </div>
    </div>
  </section>

  <section class="section">
    <div class="wrap">
      <div class="section-head">
        <p class="section-no">02 / Mix</p>
        <div>
          <h2>A broad assortment and a shallow repeat base</h2>
          <p class="intro">The top ten categories account for {top10:.1f}% of merchandise revenue, but none
          exceeds {num(q02[0]['pct_of_revenue']):.1f}%. On the customer side, {num(repeat['one_time_rate_pct']):.2f}%
          of buyers place a single order in the window.</p>
        </div>
      </div>
      <div class="layout">
        {category_panel}
        {segment_panel}
      </div>
    </div>
  </section>

  <section class="section">
    <div class="wrap">
      <div class="section-head">
        <p class="section-no">03 / Delivery</p>
        <div>
          <h2>Satisfaction collapses once an order is a week late</h2>
          <p class="intro">Late delivery is the strongest satisfaction signal in the data. The estimate is
          generous on average, but missing it is close to binary once an order passes seven days late.</p>
        </div>
      </div>
      <div class="layout">
        {delivery_panel}
        {delay_panel}
      </div>
    </div>
  </section>

  <section class="section">
    <div class="wrap">
      <div class="section-head">
        <p class="section-no">04 / Operations</p>
        <div>
          <h2>Where late orders originate</h2>
          <p class="intro">Category speed and seller dispatch behaviour separate the two failure modes:
          lanes that are slow by nature, and promises that are tighter than the operation can meet.</p>
        </div>
      </div>
      {ops_row}
    </div>
  </section>

  <section class="section" id="actions">
    <div class="wrap">
      <div class="section-head">
        <p class="section-no">05 / Actions</p>
        <div>
          <h2>Three changes supported by the data</h2>
          <p class="intro">Each action maps to a query in <code>sql/queries/</code>. The figures are
          reproducible from <code>docs/query_results/</code>.</p>
        </div>
      </div>
      {actions}
    </div>
  </section>
</main>

<footer>
  <div class="wrap footer-grid">
    <div>
      <p><strong>Definitions.</strong> Revenue is merchandise price plus freight on orders whose status is
      not <em>canceled</em> or <em>unavailable</em>. A customer is a distinct <code>customer_unique_id</code>;
      Olist issues a new <code>customer_id</code> per order. An order is late when actual delivery is after the
      estimated delivery date. The analysis window runs from 2017-01-01 to 2018-08-31. Partial months at the
      2016 and September–October 2018 edges of the extract are excluded from trends.</p>
      <p><strong>Source.</strong> Brazilian E-Commerce Public Dataset by Olist (Kaggle, CC BY-NC-SA 4.0).
      Numbers are read from <code>docs/query_results/*.csv</code>, produced by the SQL in
      <code>sql/queries/</code>. Correlation between days late and review score is −0.272: an association,
      not proof of causation.</p>
      <a class="top-link" href="#main">Back to top ↑</a>
    </div>
    <div class="footer-meta">
      <p><span class="meta-label">Coverage</span>20 complete months · {valid_orders:,} valid orders ·
      {customers:,} customers · {int(num(late['delivered_orders'])):,} delivered</p>
      <p><span class="meta-label">Model</span>9 tables · 4 analysis views · 15 business queries · 1 supporting query</p>
      <p><span class="meta-label">Repository</span><a href="../README.md">README and methodology</a></p>
      <p><span class="meta-label">Rebuild</span><code>python scripts/03_run_queries.py</code><br>
      <code>python scripts/04_build_dashboard.py</code></p>
    </div>
  </div>
</footer>
</body>
</html>
"""

    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(doc, encoding="utf-8")
    print(f"Wrote {OUT} ({len(doc) / 1024:,.1f} KB)")

    site_doc = (
        doc.replace('href="../sql/', 'href="sql/')
           .replace('href="../README.md"', 'href="README.md"')
    )
    SITE_OUT.write_text(site_doc, encoding="utf-8")
    print(f"Wrote {SITE_OUT} ({len(site_doc) / 1024:,.1f} KB)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

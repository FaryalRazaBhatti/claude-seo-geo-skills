#!/usr/bin/env python3
"""AI Click Gap: compare Search Console's Generative AI report with the main
Performance report and write a findings report.

Usage:
  python3 ai_click_gap.py --ai AI_EXPORT --all ALL_EXPORT [--market "United Kingdom"] [--out DIR]

Each export can be the .zip Search Console downloads (Export > Download CSV),
or a folder of the CSVs inside it. Standard library only.
By Faryal Raza Bhatti (faryalrazabhatti.co.uk). MIT licence.
"""
import argparse, csv, io, json, re, sys, zipfile
from pathlib import Path
from datetime import date, timedelta

# ---------- loading ----------

def read_tables(path):
    """Return {lowercased file stem: list of row dicts} from a zip or folder."""
    p = Path(path)
    out = {}
    if p.is_file() and p.suffix.lower() == ".zip":
        with zipfile.ZipFile(p) as z:
            for n in z.namelist():
                if n.lower().endswith(".csv"):
                    out[Path(n).stem.lower()] = parse_csv(z.read(n).decode("utf-8-sig"))
    elif p.is_dir():
        for f in p.glob("*.csv"):
            out[f.stem.lower()] = parse_csv(f.read_text(encoding="utf-8-sig"))
    elif p.is_file() and p.suffix.lower() == ".csv":
        out[p.stem.lower()] = parse_csv(p.read_text(encoding="utf-8-sig"))
    else:
        sys.exit(f"Can't read {path}: give the Search Console .zip, a folder of CSVs or a CSV file.")
    return out

def parse_csv(text):
    return list(csv.DictReader(io.StringIO(text)))

def num(v):
    if v is None:
        return 0.0
    v = str(v).strip().replace(",", "").replace("%", "")
    try:
        return float(v)
    except ValueError:
        return 0.0  # "~" and "-" export as unknown; treated as 0 and flagged

def find_table(tables, kind):
    """kind: pages, countries, devices, chart"""
    names = {"pages": ["pages"], "countries": ["countries"], "devices": ["devices"], "chart": ["chart", "dates"]}[kind]
    for n in names:
        if n in tables:
            return tables[n]
    # fall back to header sniffing
    for rows in tables.values():
        if not rows:
            continue
        h = " ".join(rows[0].keys()).lower()
        if kind == "pages" and ("page" in h or "url" in h):
            return rows
        if kind == "countries" and "country" in h:
            return rows
        if kind == "devices" and "device" in h:
            return rows
        if kind == "chart" and "date" in h:
            return rows
    return []

def key_col(rows, words):
    if not rows:
        return None
    for c in rows[0].keys():
        if any(w in c.lower() for w in words):
            return c
    return list(rows[0].keys())[0]

def metric_col(rows, word):
    for c in rows[0].keys():
        if c.strip().lower() == word or c.strip().lower().startswith(word):
            return c
    return None

def norm_url(u):
    u = u.strip()
    u = re.sub(r"#.*$", "", u)
    return u.rstrip("/").lower() if u.count("/") > 2 else u.lower()

def to_map(rows, kind):
    if not rows:
        return {}
    k = key_col(rows, {"pages": ["page", "url"], "countries": ["country"], "devices": ["device"], "chart": ["date"]}[kind])
    c, i = metric_col(rows, "clicks"), metric_col(rows, "impressions")
    m = {}
    for r in rows:
        key = r[k].strip()
        if kind == "pages":
            key = norm_url(key)
        clk, imp = num(r.get(c)) if c else 0.0, num(r.get(i)) if i else 0.0
        a = m.setdefault(key, {"label": r[k].strip(), "clicks": 0.0, "impr": 0.0})
        a["clicks"] += clk
        a["impr"] += imp
    return m

# ---------- analysis ----------

def ctr(c, i):
    return c / i if i else 0.0

def pct(x, d=1):
    return f"{x*100:.{d}f}%"

def fmt(n):
    return f"{int(round(n)):,}"

def analyse(ai_t, all_t, market=None):
    ai_pages, all_pages = to_map(find_table(ai_t, "pages"), "pages"), to_map(find_table(all_t, "pages"), "pages")
    if not ai_pages:
        sys.exit("No Pages table found in the Generative AI export.")
    ai_ch, all_ch = to_map(find_table(ai_t, "chart"), "chart"), to_map(find_table(all_t, "chart"), "chart")

    def totals(chart, pages):
        src = chart if chart else pages
        return sum(v["clicks"] for v in src.values()), sum(v["impr"] for v in src.values())

    ai_c, ai_i = totals(ai_ch, ai_pages)
    all_c, all_i = totals(all_ch, all_pages)
    R = {"ai_clicks": ai_c, "ai_impr": ai_i, "ai_ctr": ctr(ai_c, ai_i),
         "all_clicks": all_c, "all_impr": all_i, "all_ctr": ctr(all_c, all_i),
         "click_share": ctr(ai_c, all_c), "impr_share": ctr(ai_i, all_i),
         "totals_from_chart": bool(ai_ch and all_ch)}
    R["ctr_gap_pp"] = (R["ai_ctr"] - R["all_ctr"]) * 100
    site_ai_ctr = R["ai_ctr"]

    # page table
    rows = []
    for k in set(ai_pages) | set(all_pages):
        a, w = ai_pages.get(k, {}), all_pages.get(k, {})
        ac, ai_, wc, wi = a.get("clicks", 0), a.get("impr", 0), w.get("clicks", 0), w.get("impr", 0)
        rows.append({"page": (a or w)["label"], "ai_clicks": ac, "ai_impr": ai_, "ai_ctr": ctr(ac, ai_),
                     "all_clicks": wc, "all_impr": wi, "all_ctr": ctr(wc, wi),
                     "ai_click_share": ctr(ac, wc) if wc else (1.0 if ac else 0.0),
                     "ai_impr_share": ctr(ai_, wi) if wi else (1.0 if ai_ else 0.0)})
    for r in rows:
        r["ctr_gap_pp"] = (r["ai_ctr"] - r["all_ctr"]) * 100 if r["ai_impr"] else None

    ai_rows = sorted([r for r in rows if r["ai_impr"] > 0], key=lambda r: -r["ai_impr"])
    median = ai_rows[len(ai_rows) // 2]["ai_impr"] if ai_rows else 0
    imp_floor = max(50, median)

    seg = {
        "magnets": sorted([r for r in ai_rows if r["ai_clicks"] >= 3 and r["ai_ctr"] >= site_ai_ctr * 1.5],
                          key=lambda r: -r["ai_clicks"]),
        "cited_not_clicked": sorted([r for r in ai_rows if r["ai_impr"] >= imp_floor and r["ai_ctr"] < site_ai_ctr * 0.5],
                                    key=lambda r: -r["ai_impr"]),
        "ai_dependent": sorted([r for r in rows if r["all_clicks"] >= 5 and r["ai_click_share"] >= 0.5],
                               key=lambda r: -r["ai_clicks"]),
        "missing_from_ai": [r for r in sorted(rows, key=lambda r: -r["all_clicks"])[:25] if r["ai_impr"] == 0 and r["all_clicks"] > 0][:10],
    }

    # concentration
    by_clicks = sorted(ai_rows, key=lambda r: -r["ai_clicks"])
    tot = sum(r["ai_clicks"] for r in by_clicks) or 1
    run, n80 = 0, 0
    for r in by_clicks:
        if run / tot >= 0.8:
            break
        run += r["ai_clicks"]; n80 += 1
    R["concentration"] = {"top_page": by_clicks[0]["page"] if by_clicks else None,
                          "top_share": (by_clicks[0]["ai_clicks"] / tot) if by_clicks else 0,
                          "pages_for_80pct": n80, "pages_in_ai": len(ai_rows),
                          "pages_with_ai_clicks": sum(1 for r in ai_rows if r["ai_clicks"] > 0)}

    # countries and devices
    def dim(kind):
        a, w = to_map(find_table(ai_t, kind), kind), to_map(find_table(all_t, kind), kind)
        out = []
        for k in a:
            ac, ai_ = a[k]["clicks"], a[k]["impr"]
            wc, wi = w.get(k, {}).get("clicks", 0), w.get(k, {}).get("impr", 0)
            out.append({"name": a[k]["label"], "ai_clicks": ac, "ai_impr": ai_, "ai_ctr": ctr(ac, ai_),
                        "all_clicks": wc, "all_ctr": ctr(wc, wi), "ai_click_share": ctr(ac, wc)})
        return sorted(out, key=lambda r: -r["ai_impr"])
    R["countries"], R["devices"] = dim("countries"), dim("devices")
    R["market"] = None
    if market:
        R["market"] = next((c for c in R["countries"] if c["name"].lower() == market.lower()), {"name": market, "missing": True})

    # weekly trend
    trend = []
    if ai_ch and all_ch:
        weeks = {}
        for d, v in all_ch.items():
            try:
                dt = date.fromisoformat(v["label"][:10])
            except ValueError:
                continue
            wk = (dt - timedelta(days=dt.weekday())).isoformat()
            w = weeks.setdefault(wk, [0, 0, 0, 0])
            w[2] += v["clicks"]; w[3] += v["impr"]
            if d in ai_ch:
                w[0] += ai_ch[d]["clicks"]; w[1] += ai_ch[d]["impr"]
        for wk in sorted(weeks):
            ac, ai_, wc, wi = weeks[wk]
            trend.append({"week": wk, "ai_clicks": ac, "ai_impr": ai_, "click_share": ctr(ac, wc), "impr_share": ctr(ai_, wi), "ai_ctr": ctr(ac, ai_)})
    R["trend"] = trend
    R["pages"] = sorted(rows, key=lambda r: (-r["ai_clicks"], -r["ai_impr"]))
    R["segments"] = seg
    return R

# ---------- report ----------

def trend_line(trend):
    if len(trend) < 4:
        return None
    h = len(trend) // 2
    a = sum(t["ai_impr"] for t in trend[:h]); b = sum(t["ai_impr"] for t in trend[h:])
    ac = sum(t["ai_clicks"] for t in trend[:h]); bc = sum(t["ai_clicks"] for t in trend[h:])
    def ch(x, y):
        return "new" if x == 0 and y > 0 else ("flat" if x == 0 else f"{(y-x)/x*100:+.0f}%")
    return f"Second half of the period vs first half: AI impressions {ch(a, b)}, AI clicks {ch(ac, bc)}."

def report(R, market=None):
    L = []
    L.append("# AI Click Gap report\n")
    L.append("Generative AI report (AI Overviews and AI Mode) compared with the Search Console Performance report.\n")
    L.append("## Headline\n")
    L.append(f"- **AI features:** {fmt(R['ai_clicks'])} clicks from {fmt(R['ai_impr'])} impressions, CTR {pct(R['ai_ctr'])}")
    L.append(f"- **All web search:** {fmt(R['all_clicks'])} clicks from {fmt(R['all_impr'])} impressions, CTR {pct(R['all_ctr'])}")
    L.append(f"- **AI share:** {pct(R['click_share'])} of clicks and {pct(R['impr_share'])} of impressions")
    gap = R["ctr_gap_pp"]
    verdict = "higher than" if gap > 0.2 else ("lower than" if gap < -0.2 else "about the same as")
    L.append(f"- **AI click gap:** AI CTR is {abs(gap):.1f} points {verdict} your overall CTR\n")
    if not R["totals_from_chart"]:
        L.append("_Totals come from the Pages tables because a Chart/Dates table wasn't found, so they may be lower than the report's headline figures._\n")

    c = R["concentration"]
    L.append("## How concentrated your AI traffic is\n")
    if c["top_page"]:
        L.append(f"- {c['pages_in_ai']} pages appeared in AI features; {c['pages_with_ai_clicks']} got at least one AI click.")
        L.append(f"- The top page took {pct(c['top_share'],0)} of AI clicks: {c['top_page']}")
        L.append(f"- {c['pages_for_80pct']} page(s) delivered 80% of AI clicks.\n")

    names = {"magnets": ("AI click magnets", "Pages with AI CTR well above your average. Work out what they offer that an AI answer can't (a download, tool, template, original data) and do more of it."),
             "cited_not_clicked": ("Cited, not clicked", "High AI impressions, low AI CTR. AI is using these pages without sending the visit. Add something worth clicking for: first-hand evidence, a tool, a checklist, a clearer next step."),
             "ai_dependent": ("AI-dependent pages", "Half or more of these pages' clicks come from AI features. Watch them closely: changes to AI Overviews or AI Mode will hit them first."),
             "missing_from_ai": ("Strong in search, missing from AI", "Top organic pages with no AI impressions. Check they are indexed, snippet-eligible and genuinely useful; don't rewrite them 'for AI'.")}
    for k, (title, why) in names.items():
        rows = R["segments"][k][:8]
        L.append(f"## {title}\n")
        L.append(why + "\n")
        if not rows:
            L.append("_None found in this data._\n"); continue
        L.append("| Page | AI impr. | AI clicks | AI CTR | All clicks | AI share of clicks |")
        L.append("|---|---|---|---|---|---|")
        for r in rows:
            L.append(f"| {r['page']} | {fmt(r['ai_impr'])} | {fmt(r['ai_clicks'])} | {pct(r['ai_ctr'])} | {fmt(r['all_clicks'])} | {pct(r['ai_click_share'],0)} |")
        L.append("")

    if R["countries"]:
        L.append("## Countries\n")
        L.append("| Country | AI impr. | AI clicks | AI CTR | Overall CTR |")
        L.append("|---|---|---|---|---|")
        for r in R["countries"][:10]:
            L.append(f"| {r['name']} | {fmt(r['ai_impr'])} | {fmt(r['ai_clicks'])} | {pct(r['ai_ctr'])} | {pct(r['all_ctr'])} |")
        L.append("")
        m = R.get("market")
        if m:
            if m.get("missing"):
                L.append(f"**Target market ({m['name']}):** no AI impressions found for this country.\n")
            else:
                rel = "below" if m["ai_ctr"] < R["ai_ctr"] else "above"
                L.append(f"**Target market ({m['name']}):** AI CTR {pct(m['ai_ctr'])}, {rel} your site-wide AI CTR of {pct(R['ai_ctr'])}.\n")

    if R["devices"]:
        L.append("## Devices\n")
        for r in R["devices"]:
            L.append(f"- **{r['name']}:** AI CTR {pct(r['ai_ctr'])} vs overall {pct(r['all_ctr'])}; AI is {pct(r['ai_click_share'])} of clicks")
        L.append("")

    if R["trend"]:
        L.append("## Trend\n")
        t = trend_line(R["trend"])
        if t:
            L.append(t + "\n")
        L.append("| Week starting | AI impr. | AI clicks | AI CTR | AI share of impressions |")
        L.append("|---|---|---|---|---|")
        for w in R["trend"][-8:]:
            L.append(f"| {w['week']} | {fmt(w['ai_impr'])} | {fmt(w['ai_clicks'])} | {pct(w['ai_ctr'])} | {pct(w['impr_share'])} |")
        L.append("")

    L.append("## Limits\n")
    L.append("- AI Overviews and AI Mode are combined; Search Console doesn't split them.")
    L.append("- AI clicks are already included in the main Performance totals, so shares are a rough split.")
    L.append("- No query-level AI data. Exports cap tables at 1,000 rows, and '~' or '-' values export as zero.")
    L.append("\n---\nMade with AI Click Gap by [Faryal Raza Bhatti](https://www.faryalrazabhatti.co.uk).")
    return "\n".join(L)

def write_csv(R, path):
    cols = ["page", "ai_impr", "ai_clicks", "ai_ctr", "all_impr", "all_clicks", "all_ctr", "ai_impr_share", "ai_click_share", "ctr_gap_pp"]
    with open(path, "w", newline="") as f:
        w = csv.writer(f); w.writerow(cols)
        for r in R["pages"]:
            w.writerow([r[c] if not isinstance(r[c], float) else round(r[c], 4) for c in cols])

def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--ai", required=True, help="Generative AI report export (.zip, folder or Pages CSV)")
    ap.add_argument("--all", required=True, help="Performance report export (.zip, folder or Pages CSV)")
    ap.add_argument("--market", help="Target country name as Search Console shows it, e.g. 'United Kingdom'")
    ap.add_argument("--out", default=".", help="Folder to write ai-click-gap-report.md, ai-click-gap-pages.csv and .json")
    a = ap.parse_args()
    R = analyse(read_tables(a.ai), read_tables(a.all), a.market)
    out = Path(a.out); out.mkdir(parents=True, exist_ok=True)
    (out / "ai-click-gap-report.md").write_text(report(R, a.market))
    write_csv(R, out / "ai-click-gap-pages.csv")
    (out / "ai-click-gap.json").write_text(json.dumps({k: v for k, v in R.items() if k != "pages"}, indent=1, default=str))
    print(f"AI CTR {pct(R['ai_ctr'])} vs overall {pct(R['all_ctr'])}; AI share of clicks {pct(R['click_share'])}.")
    print(f"Wrote {out/'ai-click-gap-report.md'} and {out/'ai-click-gap-pages.csv'}")

if __name__ == "__main__":
    main()

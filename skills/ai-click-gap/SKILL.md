---
name: ai-click-gap
description: Compare Search Console's Generative AI report (AI Overviews and AI Mode clicks, impressions and CTR) with the main Performance report to find the AI click gap, pages AI cites but nobody clicks, pages that win AI clicks, AI-dependent pages, top pages missing from AI, and country, device and trend differences. Use when someone shares both Search Console exports or asks how much traffic AI Overviews and AI Mode send them.
---

# AI Click Gap

Since 1 December 2026, Search Console's Generative AI report shows clicks and CTR from AI Overviews and AI Mode, not just impressions. This skill puts that report next to the main Performance report and answers the questions the two reports can't answer on their own: how much of your Google traffic comes from AI answers, which pages AI uses without sending the visit, and what the pages that do get clicked have in common.

## Files this skill uses

This skill works on its own, or as part of the full set (see `seo-geo-system`).

- **Site profile:** `seo-workspace/site-profile.md` in the user's project or working folder. If it's missing, ask only for the site URL and target country, and offer to save the answers there so other skills can reuse them.
- **Google guidance:** `references/google-guidance.md`, bundled with this skill. Follow it. If anything here conflicts with it, the guidance file wins.
- **Script:** `scripts/ai_click_gap.py`. Standard library Python only. It reads the .zip files Search Console downloads, or the CSVs inside them.
- **Outputs:** save to `seo-workspace/ai-click-gap/`. Before starting, check `seo-workspace/` for outputs from other skills (especially `search-console-analysis`) and use them where they help.
- **Other skills:** where this skill suggests passing work to another skill that isn't installed, tell the user the next step in plain words instead.

## What this skill can and can't do

- **Can:** compare the two exports page by page, by country, by device and by week, sort pages into clear groups, and turn that into a short list of actions.
- **Can't:** see which queries triggered an AI answer, split AI Overviews from AI Mode, or pull data through the Search Console API. Google doesn't provide any of these yet. It also can't log in to Search Console unless a connector or browser access is available.

## Before you start

Ask the user for two exports, for the **same date range** and search type (Web; the last 3 months is a good default):

1. **Generative AI report:** Search Console > Performance > Generative AI > Export > Download CSV.
2. **Performance report:** Search Console > Performance > Search results > Export > Download CSV.

Each download is a .zip. Don't unzip it; the script reads it directly. Also ask for their **target country** as Search Console names it (for example "United Kingdom").

If they can only share screenshots, read the numbers from the images, say which tables were visible, and run only the parts those numbers support.

## Step 1: Run the comparison

```
python3 scripts/ai_click_gap.py --ai AI_EXPORT.zip --all PERFORMANCE_EXPORT.zip --market "United Kingdom" --out seo-workspace/ai-click-gap
```

It writes:

- `ai-click-gap-report.md`: headline, concentration, page groups, countries, devices and trend
- `ai-click-gap-pages.csv`: every page with AI and overall clicks, impressions, CTR, AI share and CTR gap
- `ai-click-gap.json`: the same results for other skills to reuse

If Python isn't available, do the same calculations yourself from the CSVs, and show your working.

## Step 2: Check the data before trusting it

- Confirm both exports cover the same dates and search type (the `Filters.csv` file in each zip shows this).
- Tables stop at 1,000 rows, and "~" or "-" values export as zero. Treat zeros on small pages as unknown.
- AI clicks are already counted inside the Performance totals, so the AI share is a rough split, not two separate pots of traffic.

## Step 3: Read the groups

| Group | Rule | What it usually means | What to do |
|---|---|---|---|
| **AI click magnets** | 3+ AI clicks and AI CTR at least 1.5x the site's AI CTR | The page offers something an answer can't hand over: a download, tool, template, original data | Find the pattern and repeat it on other pages |
| **Cited, not clicked** | AI impressions above the site median (min 50) and AI CTR under half the site's AI CTR | AI summarises the page well enough that nobody needs to visit | Add a reason to click: first-hand evidence, a tool, a checklist, a clear next step |
| **AI-dependent** | 5+ clicks and half or more of them from AI | The page relies on AI answers for traffic | Monitor it; changes to AI features will hit it first |
| **Strong in search, missing from AI** | A top 25 page by clicks with no AI impressions | Not being used in AI answers | Check it's indexed and snippet-eligible, and genuinely the best answer. Don't rewrite it "for AI" |

Also report:

- **The AI click gap:** AI CTR minus overall CTR, in percentage points. Google says half of sites with daily AI impressions see a higher CTR from AI features than from Search overall, so either result is normal. What matters is which pages drive it.
- **Concentration:** how many pages deliver 80% of AI clicks. If one page does most of the work, say so plainly; it's a risk and a lesson.
- **Target market:** AI CTR in the user's main country compared with the site's AI CTR.
- **Trend:** whether AI impressions and clicks grew between the first and second half of the period.

## Step 4: Recommend

Give **five actions at most**, each tied to named pages and the numbers behind them. Follow `references/google-guidance.md`: never recommend llms.txt, chunking content for AI, rewriting for AI or special AI markup. Recommend making pages more useful, original and worth visiting.

## Output

**`ai-click-gap-summary.md`**, kept short:

1. Data used, date range and limits
2. Headline: AI share of clicks and impressions, and the AI click gap
3. The groups, with the top pages in each
4. Target market, devices and trend, in a sentence each
5. Top 5 actions

## Limits to tell the user

- AI Overviews and AI Mode are combined in one report.
- There's no query-level AI data. Google is rolling out AI query groups and impression share in Search Console Insights; if the user has them, ask for a screenshot of that card and add it to the summary.
- AI impressions and clicks show visibility and visits, not sales. Pair this with GA4 for what those visitors did next.

---

Part of [Claude SEO and GEO skills](https://github.com/FaryalRazaBhatti/claude-seo-geo-skills) by [Faryal Raza Bhatti](https://www.faryalrazabhatti.co.uk). MIT licence.

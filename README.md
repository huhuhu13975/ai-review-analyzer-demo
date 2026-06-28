# 🤖 AI CSV Enricher — add AI columns to any spreadsheet

Turn a plain CSV of text (reviews, support tickets, survey replies, comments,
scraped descriptions…) into an **analyzed** spreadsheet — automatically.

For every row it adds:

| New column | What it does |
|---|---|
| `sentiment` | positive / negative / neutral |
| `theme` | a short topic label (shipping, quality, price, support…) |
| `summary` | a one-line summary of the text |

Built to run on **Google Gemini's free API tier** (no credit card required), so
it costs **$0** to operate. The LLM call lives in one function — repoint it at
OpenAI or Anthropic (Claude) in a couple of lines (see *Other providers* below).

---

## See it work in 10 seconds (no API key needed)

```bash
pip install -r requirements.txt
python3 ai_enricher.py --demo
```

```
08:12:01  INFO   Mode: DEMO (mock)
08:12:01  INFO     [1/12] positive | shipping   | Absolutely love this product! Arrived fa
08:12:01  INFO     [2/12] negative | shipping   | Terrible experience. The item arrived br
...
============================================
  AI ENRICHMENT COMPLETE  (DEMO (mock))
============================================
  Rows processed : 12
  positive :   4  ████
  negative :   4  ████
  neutral  :   4  ████
  New columns    : sentiment, theme, summary
============================================
```

> `--demo` uses a small offline rule-based stand-in so the **whole pipeline runs
> with zero setup**. For real AI quality, add a free key and drop `--demo` ⬇️

## Run with real AI (free)

1. Get a free key at **Google AI Studio** → *Get API key* (no card needed)
2. Run:

```bash
export GEMINI_API_KEY="your_free_key"
python3 ai_enricher.py --input sample_reviews.csv --text-column review
```

Outputs `sample_reviews_enriched.csv` **and** a styled `.xlsx` (sentiment cells
colour-coded green/red/amber).

### Use it on your own data
```bash
python3 ai_enricher.py --input tickets.csv --text-column message
```

---

## Why this is client-ready

- ✅ **Free to run** — Gemini free tier, no infrastructure
- ✅ **Robust** — retries on API errors, gracefully falls back per-row, tolerates messy/unquoted client CSVs
- ✅ **Structured output** — asks the model for strict JSON and validates it
- ✅ **Two export formats** — CSV + colour-coded Excel
- ✅ **Provider-agnostic** — one function to swap Gemini ↔ OpenAI ↔ Claude
- ✅ **Configurable** — input file, text column, model, rate-limit delay

## Other providers
The `enrich_with_gemini()` function is the only provider-specific part. To use
**Anthropic Claude** (e.g. `claude-haiku-4-5` for cheap/fast, `claude-sonnet-4-6`
for higher quality) or **OpenAI**, swap that one HTTP call — the rest of the
pipeline is unchanged.

---

## 🛠️ Want this for *your* data?

I build custom AI data tools:

- Analyze thousands of reviews / tickets / comments → sentiment, topics, trends
- **Scrape + enrich**: pull data from any website *and* run AI on it in one pipeline
- Custom AI columns: categorize, translate, extract fields, score, tag, redact
- Auto-reply drafting, summarization, classification at scale
- Delivered as a one-command tool + a clear guide

**Message me your spreadsheet + what you want the AI to figure out — most jobs
delivered in 1–3 days.**

*Note: the bundled `*_enriched.*` sample was generated in `--demo` (offline mock)
mode to keep the repo key-free; real runs use the live model.*

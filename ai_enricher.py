"""
AI CSV Enricher — add AI-generated columns to any spreadsheet.

Give it a CSV with a text column (product reviews, support tickets, comments,
survey answers, scraped descriptions...) and it uses an LLM to add new columns:

    sentiment  →  positive / negative / neutral
    theme      →  a short topic label
    summary    →  a one-line summary

Works with Google Gemini's **free** API tier (no credit card needed). The same
code is trivially repointed at OpenAI or Anthropic (see README).

Two modes
---------
  --demo         Run fully offline with a deterministic mock "AI" — proves the
                 whole pipeline end to end without any API key.
  (real)         Set GEMINI_API_KEY and drop --demo to use the real model.

Usage
-----
    python3 ai_enricher.py --demo
    GEMINI_API_KEY=xxx python3 ai_enricher.py --input reviews.csv --text-column review
"""

from __future__ import annotations

import argparse
import csv
import json
import logging
import os
import time
from dataclasses import dataclass, fields
from pathlib import Path
from typing import Optional

import requests

DEFAULT_MODEL = "gemini-2.0-flash"
GEMINI_URL = "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"

logging.basicConfig(level=logging.INFO, format="%(asctime)s  %(levelname)-7s %(message)s", datefmt="%H:%M:%S")
log = logging.getLogger("enricher")


@dataclass
class Enrichment:
    sentiment: str
    theme: str
    summary: str


# -----------------------------------------------------------------------------
# Real AI path (Google Gemini — free tier)
# -----------------------------------------------------------------------------

PROMPT = """You analyze a single piece of customer text.
Return ONLY a JSON object with exactly these keys:
  "sentiment": one of "positive", "negative", "neutral"
  "theme": a 1-3 word topic label (e.g. "shipping", "product quality", "price")
  "summary": a single concise sentence (max 15 words)

Text:
\"\"\"{text}\"\"\""""


def enrich_with_gemini(text: str, api_key: str, model: str, retries: int = 3) -> Enrichment:
    """Call Gemini once and parse its JSON answer into an Enrichment."""
    url = GEMINI_URL.format(model=model)
    body = {
        "contents": [{"parts": [{"text": PROMPT.format(text=text)}]}],
        "generationConfig": {"temperature": 0.2, "response_mime_type": "application/json"},
    }
    for attempt in range(1, retries + 1):
        try:
            resp = requests.post(url, params={"key": api_key}, json=body, timeout=30)
            resp.raise_for_status()
            raw = resp.json()["candidates"][0]["content"]["parts"][0]["text"]
            data = json.loads(raw)
            return Enrichment(
                sentiment=str(data.get("sentiment", "")).lower().strip() or "neutral",
                theme=str(data.get("theme", "")).strip() or "general",
                summary=str(data.get("summary", "")).strip(),
            )
        except (requests.RequestException, KeyError, json.JSONDecodeError) as exc:
            if attempt == retries:
                log.warning("Gemini failed after %d tries (%s) — falling back to mock for this row", retries, exc)
                return enrich_mock(text)
            time.sleep(1.5 ** attempt)
    return enrich_mock(text)


# -----------------------------------------------------------------------------
# Offline mock path (--demo): deterministic, no network, proves the pipeline
# -----------------------------------------------------------------------------

POSITIVE = {"great", "love", "excellent", "perfect", "good", "amazing", "fast", "recommend", "happy", "best"}
NEGATIVE = {"bad", "terrible", "broke", "broken", "poor", "slow", "hate", "worst", "refund", "disappointed", "late", "cheap"}
THEMES = {
    "shipping": {"ship", "delivery", "arrived", "late", "fast", "package"},
    "quality": {"quality", "broke", "broken", "material", "durable", "flimsy"},
    "price": {"price", "cheap", "expensive", "value", "worth", "money"},
    "support": {"support", "service", "refund", "help", "response", "rude"},
}


def enrich_mock(text: str) -> Enrichment:
    """A rule-based stand-in so `--demo` runs with zero dependencies."""
    words = {w.strip(".,!?\"'").lower() for w in text.split()}
    pos, neg = len(words & POSITIVE), len(words & NEGATIVE)
    sentiment = "positive" if pos > neg else "negative" if neg > pos else "neutral"
    theme = next((name for name, kw in THEMES.items() if words & kw), "general")
    summary = " ".join(text.split()[:12]) + ("…" if len(text.split()) > 12 else "")
    return Enrichment(sentiment=sentiment, theme=theme, summary=summary)


# -----------------------------------------------------------------------------
# Pipeline
# -----------------------------------------------------------------------------

def read_rows(path: Path) -> list[dict]:
    with path.open(encoding="utf-8-sig") as fh:
        rows = []
        for row in csv.DictReader(fh):
            row.pop(None, None)  # defensively drop overflow from messy/unquoted source CSVs
            rows.append(row)
        return rows


def write_csv(rows: list[dict], path: Path) -> None:
    if not rows:
        return
    with path.open("w", newline="", encoding="utf-8-sig") as fh:
        writer = csv.DictWriter(fh, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)
    log.info("Wrote %d rows -> %s", len(rows), path)


def write_xlsx(rows: list[dict], path: Path) -> None:
    from openpyxl import Workbook
    from openpyxl.styles import Font, PatternFill

    colors = {"positive": "C6EFCE", "negative": "FFC7CE", "neutral": "FFEB9C"}
    wb = Workbook()
    ws = wb.active
    ws.title = "Enriched"
    headers = list(rows[0].keys())
    ws.append(headers)
    for cell in ws[1]:
        cell.font = Font(bold=True)
    sent_col = headers.index("sentiment") + 1 if "sentiment" in headers else None
    for r in rows:
        ws.append([r.get(h, "") for h in headers])
        if sent_col:
            cell = ws.cell(row=ws.max_row, column=sent_col)
            fill = colors.get(str(cell.value).lower())
            if fill:
                cell.fill = PatternFill("solid", fgColor=fill)
    for i, h in enumerate(headers, 1):
        width = max([len(h)] + [len(str(r.get(h, ""))) for r in rows[:200]])
        ws.column_dimensions[ws.cell(row=1, column=i).column_letter].width = min(width + 2, 60)
    ws.freeze_panes = "A2"
    wb.save(path)
    log.info("Wrote %d rows -> %s", len(rows), path)


def main(argv: Optional[list[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Add AI-generated columns to a CSV.")
    parser.add_argument("--input", type=Path, default=Path(__file__).parent / "sample_reviews.csv")
    parser.add_argument("--text-column", default="review", help="Column holding the text to analyze.")
    parser.add_argument("--output-dir", type=Path, default=Path(__file__).parent)
    parser.add_argument("--model", default=DEFAULT_MODEL)
    parser.add_argument("--delay", type=float, default=0.4, help="Seconds between API calls (rate-limit friendly).")
    parser.add_argument("--demo", action="store_true", help="Offline mock mode — no API key needed.")
    args = parser.parse_args(argv)

    api_key = os.environ.get("GEMINI_API_KEY")
    use_real = not args.demo and bool(api_key)
    if not args.demo and not api_key:
        log.warning("No GEMINI_API_KEY set — running in DEMO (mock) mode. Add a free key for real AI.")
    mode = "REAL (Gemini %s)" % args.model if use_real else "DEMO (mock)"
    log.info("Mode: %s", mode)

    rows = read_rows(args.input)
    if not rows or args.text_column not in rows[0]:
        log.error("Input has no '%s' column. Columns: %s", args.text_column, list(rows[0].keys()) if rows else [])
        return 1

    new_fields = [f.name for f in fields(Enrichment)]
    for i, row in enumerate(rows, 1):
        text = row[args.text_column]
        e = enrich_with_gemini(text, api_key, args.model) if use_real else enrich_mock(text)
        row.update({"sentiment": e.sentiment, "theme": e.theme, "summary": e.summary})
        log.info("  [%d/%d] %-8s | %-10s | %s", i, len(rows), e.sentiment, e.theme, text[:40])
        if use_real and i < len(rows):
            time.sleep(args.delay)

    args.output_dir.mkdir(parents=True, exist_ok=True)
    stem = args.input.stem + "_enriched"
    write_csv(rows, args.output_dir / f"{stem}.csv")
    write_xlsx(rows, args.output_dir / f"{stem}.xlsx")

    counts = {s: sum(1 for r in rows if r["sentiment"] == s) for s in ("positive", "negative", "neutral")}
    print("\n" + "=" * 44)
    print(f"  AI ENRICHMENT COMPLETE  ({mode})")
    print("=" * 44)
    print(f"  Rows processed : {len(rows)}")
    for s, n in counts.items():
        print(f"  {s:<9}: {n:>3}  {'█' * n}")
    print(f"  New columns    : {', '.join(new_fields)}")
    print("=" * 44 + "\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

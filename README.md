#  Financial News Dashboard

A locally-run financial news aggregator that consolidates, filters, and summarizes top financial news using RSS feeds and a local NLP model.

---

## Overview

This dashboard fetches financial news from multiple verified RSS sources, applies strict keyword-based filtering and scoring to surface the most relevant articles, deduplicates similar stories, and uses a local transformer model to generate concise summaries — all displayed in a clean card-based UI built with Streamlit.

## Features

- **Multi-source aggregation** — MarketWatch, CNBC, Seeking Alpha, Hacker News
- **Strict finance filtering** — tiered keyword system (Tier 1: hard finance terms, Tier 2: broader terms)
- **Article scoring** — ranks by source credibility, keyword density, recency, and content length
- **Title-based deduplication** — removes similar stories across sources using sequence matching
- **Local NLP summarization** — `sshleifer/distilbart-cnn-12-6` runs entirely on your machine
- **No paid APIs** — fully free stack, zero external API costs

---

## Tech Stack

| Layer | Technology |
|---|---|
| UI | Streamlit |
| RSS parsing | feedparser |
| Article extraction | newspaper3k |
| Summarization | HuggingFace Transformers (distilbart) |
| MCP server | FastMCP |
| Deduplication | difflib SequenceMatcher |

---

## Installation

**1. Clone the repository**
```bash
git clone https://github.com/YOUR_USERNAME/Finance_News.git
cd Finance_News
```

**2. Create and activate a virtual environment**
```bash
python -m venv .venv

# Windows
.venv\Scripts\activate

# Mac/Linux
source .venv/bin/activate
```

**3. Install dependencies**
```bash
pip install -r requirements.txt
```

---

## Usage

```bash
streamlit run dashboard.py
```

Then open `http://localhost:8501` in your browser and click **Fetch and Summarize News**.


---

## Project Structure

```
Finance_News/
├── dashboard.py          # Streamlit UI
├── news_feed_server.py   # RSS fetcher, scorer, MCP tool
├── requirements.txt      # Dependencies
├── .gitignore
└── README.md
```

---

import json
import logging
import urllib.request
import feedparser
from html.parser import HTMLParser
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from newspaper import Article
from mcp.server.fastmcp import FastMCP

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

mcp = FastMCP("FinanceNewsServer")

FEEDS = {
    "MarketWatch": "https://www.marketwatch.com/rss/topstories",
    "CNBC": "https://www.cnbc.com/id/10000664/device/rss/rss.html",
    "Seeking Alpha": "https://seekingalpha.com/feed.xml",
    "Hacker News": "https://news.ycombinator.com/rss",
}

# Higher weight = more credible financial source
SOURCE_WEIGHTS = {
    "CNBC": 3,
    "MarketWatch": 3,
    "Seeking Alpha": 2,
    "Hacker News": 1,
}

# Tiered keywords — higher tier = more strictly financial
TIER_1_KEYWORDS = [
    # hard market/macro terms — unambiguous finance
    'fed', 'federal reserve', 'interest rate', 'inflation', 'gdp',
    'recession', 'treasury', 'yield', 'monetary policy', 'fomc',
    'earnings', 'revenue', 'ipo', 'acquisition', 'merger',
    'dividend', 'buyback', 'nasdaq', 's&p', 'dow', 'nyse',
    'etf', 'hedge fund', 'sec', 'bonds', 'equity market',
    'crypto', 'bitcoin', 'blockchain',
]

TIER_2_KEYWORDS = [
    # broader finance — can appear in non-finance articles too
    'stock', 'shares', 'market', 'trading', 'bank', 'fund',
    'invest', 'economy', 'profit', 'debt', 'capital', 'asset',
    'valuation', 'fintech', 'portfolio', 'forecast', 'guidance',
    'quarterly', 'rally', 'selloff', 'bull', 'bear',
]


class HTMLStripper(HTMLParser):
    def __init__(self):
        super().__init__()
        self.text = []

    def handle_data(self, data):
        self.text.append(data)

    def get_text(self):
        return ''.join(self.text).strip()


def strip_html(text: str) -> str:
    stripper = HTMLStripper()
    stripper.feed(text)
    return stripper.get_text()


def parse_feed(url: str):
    try:
        request = urllib.request.Request(
            url,
            headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"}
        )
        response = urllib.request.urlopen(request, timeout=10)
        return feedparser.parse(response)
    except Exception as e:
        logger.error(f"Failed to open feed {url}: {e}")
        return feedparser.FeedParserDict(entries=[])


def parse_published(published: str) -> datetime:
    """Parse RSS published date string to UTC datetime."""
    try:
        return parsedate_to_datetime(published).astimezone(timezone.utc)
    except Exception:
        return datetime.min.replace(tzinfo=timezone.utc)


def score_article(item: dict) -> float:
    """
    Score an article based on:
    - Source credibility weight (0-3)
    - Tier 1 keyword matches in title (2 pts each)
    - Tier 2 keyword matches in title (1 pt each)
    - Recency (decays over 24 hours)
    - Content length (bonus for substantial articles)
    """
    title_lower = item["title"].lower()

    # Source weight
    source_score = SOURCE_WEIGHTS.get(item["source"], 1)

    # Keyword score — tier 1 worth more than tier 2
    tier1_matches = sum(1 for kw in TIER_1_KEYWORDS if kw in title_lower)
    tier2_matches = sum(1 for kw in TIER_2_KEYWORDS if kw in title_lower)
    keyword_score = (tier1_matches * 2) + (tier2_matches * 1)

    # Recency score — full score if published within last 6 hours,
    # decays linearly to 0 over 24 hours
    now = datetime.now(timezone.utc)
    age_hours = (now - parse_published(item["published"])).total_seconds() / 3600
    recency_score = max(0.0, 1.0 - (age_hours / 24))

    # Content length bonus — reward articles with real text
    text_len = len(item.get("full_text", item.get("summary", "")))
    content_score = min(text_len / 1000, 2.0)  # caps at 2 points

    total = source_score + keyword_score + (recency_score * 2) + content_score
    logger.info(
        f"Score {total:.2f} | src={source_score} kw={keyword_score} "
        f"rec={recency_score:.2f} content={content_score:.2f} | {item['title'][:50]}"
    )
    return total


def fetch_full_article(url: str) -> dict:
    try:
        article = Article(url)
        article.download()
        article.parse()

        text = article.text
        image = article.top_image or "https://images.unsplash.com/photo-1611974789855-9c2a0a7236a3?auto=format&fit=crop&w=800&q=80"

        paywall_signals = [
            "sign in to read", "subscribe to continue", "please log in",
            "registration required", "subscription required",
            "create an account", "to unlock this article"
        ]
        if any(signal in text.lower() for signal in paywall_signals):
            logger.info(f"Paywall detected, skipping: {url}")
            return {"text": "", "image": ""}

        return {"text": text, "image": image}

    except Exception as e:
        logger.error(f"Failed to fetch article {url}: {e}")
        return {"text": "", "image": ""}


def fetch_financial_news() -> str:
    """
    Fetches strictly financial news from RSS feeds, scores and ranks
    each article, and returns the top 8 as a JSON string.
    """
    candidates = []
    seen_urls = set()

    for source, feed_url in FEEDS.items():
        logger.info(f"Fetching RSS feed: {source}")
        try:
            feed = parse_feed(feed_url)
            count = 0

            for entry in feed.entries:
                url = entry.get("link", "")
                title = entry.get("title", "").strip()

                if not url or not title or url in seen_urls:
                    continue

                title_lower = title.lower()

                # Must match at least one Tier 1 keyword
                # OR at least two Tier 2 keywords to pass
                tier1_hit = any(kw in title_lower for kw in TIER_1_KEYWORDS)
                tier2_hits = sum(1 for kw in TIER_2_KEYWORDS if kw in title_lower)

                if not tier1_hit and tier2_hits < 2:
                    continue

                seen_urls.add(url)
                candidates.append({
                    "source": source,
                    "title": title,
                    "url": url,
                    "published": entry.get("published", ""),
                    "summary": strip_html(entry.get("summary", "")),
                })
                count += 1
                if count >= 15:
                    break

        except Exception as e:
            logger.error(f"Failed to process {source} feed: {e}")

    # Fetch full article text for all candidates before scoring
    valid_candidates = []
    for item in candidates:
        logger.info(f"Fetching full text: {item['title'][:50]}...")
        content = fetch_full_article(item["url"])

        if len(content["text"]) > 200:
            item["full_text"] = content["text"]
            item["image_url"] = content["image"]
            valid_candidates.append(item)
        elif item["summary"]:
            item["full_text"] = item["summary"]
            item["image_url"] = "https://images.unsplash.com/photo-1611974789855-9c2a0a7236a3?auto=format&fit=crop&w=800&q=80"
            valid_candidates.append(item)

    # Score and rank all valid candidates
    valid_candidates.sort(key=score_article, reverse=True)

    # Return top 8
    top_news = valid_candidates[:8]
    return json.dumps(top_news)


@mcp.tool()
def get_financial_news() -> str:
    """MCP-registered tool that exposes fetch_financial_news to LLM agents."""
    return fetch_financial_news()


if __name__ == "__main__":
    mcp.run(transport='stdio')
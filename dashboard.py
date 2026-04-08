import streamlit as st
import json
from news_feed_server import get_financial_news
from transformers import AutoTokenizer, AutoModelForSeq2SeqLM

st.set_page_config(page_title="Financial News Dashboard", layout="wide")

st.markdown("""
<style>
    .card-grid {
        display: grid;
        grid-template-columns: repeat(auto-fit, minmax(320px, 1fr));
        gap: 28px;
        margin-top: 25px;
        padding-bottom: 50px;
    }
    .article-card {
        background: #ffffff;
        border-radius: 14px;
        overflow: hidden;
        box-shadow: 0 4px 15px rgba(0, 0, 0, 0.05);
        transition: transform 0.3s ease, box-shadow 0.3s ease;
        display: flex;
        flex-direction: column;
        border: 1px solid #e5e7eb;
    }
    .article-card:hover {
        transform: translateY(-6px);
        box-shadow: 0 12px 25px rgba(0, 0, 0, 0.1);
        border: 1px solid #d1d5db;
    }
    .card-content {
        padding: 24px;
        display: flex;
        flex-direction: column;
        flex-grow: 1;
    }
    .card-source {
        color: #ef4444;
        font-size: 0.85rem;
        font-weight: 700;
        text-transform: uppercase;
        margin-bottom: 10px;
        letter-spacing: 0.5px;
    }
    .card-title {
        color: #111827;
        font-size: 1.35rem;
        font-weight: 700;
        margin-bottom: 14px;
        line-height: 1.35;
        font-family: 'Inter', sans-serif;
    }
    .card-summary {
        color: #4b5563;
        font-size: 1rem;
        line-height: 1.6;
        margin-bottom: 24px;
        flex-grow: 1;
    }
    .card-button {
        display: inline-block;
        background: transparent;
        color: #2563eb;
        border: 1.5px solid #2563eb;
        border-radius: 8px;
        padding: 10px 20px;
        text-align: center;
        text-decoration: none;
        font-weight: 600;
        font-size: 0.95rem;
        transition: all 0.2s ease;
        align-self: flex-start;
        margin-top: auto;
    }
    .card-button:hover {
        background: #eff6ff;
        color: #1d4ed8;
        text-decoration: none;
    }
</style>
""", unsafe_allow_html=True)

st.title("💸 Financial News Dashboard")
st.subheader("Automated consolidation and summarization of the top financial news")


@st.cache_resource(show_spinner="Loading NLP summarization model (first run may take a minute)...")
def load_summarizer():
    model_name = "sshleifer/distilbart-cnn-12-6"
    tokenizer = AutoTokenizer.from_pretrained(model_name)
    model = AutoModelForSeq2SeqLM.from_pretrained(model_name)

    def summarize(text: str) -> str:
        inputs = tokenizer(
            text,
            max_length=1024,
            truncation=True,
            return_tensors="pt"
        )
        summary_ids = model.generate(
            inputs["input_ids"],
            num_beams=4,
            max_length=180,
            min_length=60,
            early_stopping=True
        )
        return tokenizer.decode(
            summary_ids[0],
            skip_special_tokens=True,
            clean_up_tokenization_spaces=False
        )

    return summarize


if st.button("Fetch and Summarize News", type="primary"):
    summarizer = load_summarizer()

    with st.spinner("Fetching news via RSS feeds..."):
        try:
            news_data = json.loads(get_financial_news())
        except Exception as e:
            st.error(f"Failed to fetch news: {str(e)}")
            st.stop()

    if not news_data:
        st.warning("No articles fetched. Some feeds may be temporarily unavailable.")
        st.stop()

    sources = list({item["source"] for item in news_data})
    st.success(f"Fetched {len(news_data)} articles from: {', '.join(sources)}")

    st.markdown("### 📰 Consolidated Briefing")

    failed = []
    for idx, item in enumerate(news_data):
        text = item.get("full_text", "")
        with st.spinner(f"Summarizing {idx + 1}/{len(news_data)}: {item['title'][:50]}..."):
            try:
                if len(text) > 200:
                    item["summary_text"] = summarizer(text)
                else:
                    item["summary_text"] = text or "No content available."
            except Exception as e:
                item["summary_text"] = "Summarization failed for this article."
                failed.append(item["title"])

    if failed:
        st.warning(f"Summarization failed for {len(failed)} article(s).")

    grid_html = "<div class='card-grid'>"
    for item in news_data:
        safe_source = str(item["source"]).replace("<", "&lt;").replace(">", "&gt;")
        safe_title = str(item["title"]).replace("<", "&lt;").replace(">", "&gt;")
        safe_summary = str(item["summary_text"]).replace("<", "&lt;").replace(">", "&gt;")

        grid_html += f"""<div class="article-card">
<div class="card-content">
<div class="card-source">{safe_source}</div>
<div class="card-title">{safe_title}</div>
<div class="card-summary">{safe_summary}</div>
<a href="{item['url']}" target="_blank" class="card-button">Read Original Article</a>
</div>
</div>"""
    grid_html += "</div>"

    st.markdown(grid_html, unsafe_allow_html=True)

    st.markdown("""
        <div style="text-align: center; margin-top: 60px; margin-bottom: 20px; padding-top: 25px;
                    border-top: 1px solid #e5e7eb; color: #9ca3af; font-size: 0.95rem;
                    font-family: 'Inter', sans-serif;">
            Personal Financial Dashboard curated & developed for <strong>Sravani Meka</strong>
        </div>
    """, unsafe_allow_html=True)
from __future__ import annotations

from collections import Counter
from dataclasses import dataclass
import re
from typing import List, Tuple

import requests
from bs4 import BeautifulSoup
from flask import Flask, request, render_template_string

app = Flask(__name__)

POSITIVE_WORDS = {
    "good", "great", "excellent", "amazing", "awesome", "solid", "fast", "smooth",
    "love", "loved", "like", "liked", "best", "perfect", "value", "useful", "reliable",
    "easy", "clean", "bright", "comfortable", "impressive", "powerful", "stable", "responsive",
    "premium", "fantastic", "nice", "decent", "quiet", "beautiful", "recommend"
}

NEGATIVE_WORDS = {
    "bad", "poor", "terrible", "awful", "hate", "hated", "slow", "lag", "buggy",
    "worse", "worst", "cheap", "issue", "issues", "problem", "problems", "broken",
    "weak", "noisy", "overpriced", "disappointing", "refund", "return", "crash", "crashes",
    "heating", "hot", "drain", "drains", "uncomfortable", "glitch", "glitches", "waste"
}

STOPWORDS = {
    "the", "a", "an", "and", "or", "to", "of", "it", "is", "was", "were", "are", "for",
    "in", "on", "this", "that", "with", "as", "but", "my", "i", "me", "we", "they", "them",
    "you", "your", "our", "very", "really", "just", "have", "has", "had", "be", "been", "at",
    "by", "from", "so", "if", "not", "too", "can", "will", "would", "could", "should"
}

COMMON_REVIEW_SELECTORS = [
    '[data-hook="review-body"]',
    '[data-hook="review-collapsed"]',
    ".review-text",
    ".review-body",
    ".ugc-review-body",
    ".review-content",
    ".bv-content-summary-body-text",
    ".K8v8mL",
    ".z6XoBf",
    "article p",
]

BASE_TEMPLATE = """
<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Review Radar</title>
  <style>
    :root {
      --bg: #0a0a0a;
      --panel: #121212;
      --panel-2: #181818;
      --line: rgba(255,255,255,0.1);
      --text: #f5f5f5;
      --muted: #b9b9b9;
      --accent: #f1f1f1;
      --good: #8de1a5;
      --warn: #f3d37a;
      --bad: #ef8d8d;
    }
    * { box-sizing: border-box; }
    body {
      margin: 0;
      font-family: Inter, system-ui, sans-serif;
      background: radial-gradient(circle at top left, rgba(255,255,255,0.06), transparent 20%), linear-gradient(180deg, #040404, #0a0a0a 55%, #111);
      color: var(--text);
    }
    .wrap {
      max-width: 1100px;
      margin: 0 auto;
      padding: 32px 16px 64px;
    }
    .hero { padding: 24px 0 16px; }
    .eyebrow {
      color: var(--muted);
      text-transform: uppercase;
      letter-spacing: .18em;
      font-size: 12px;
      margin-bottom: 10px;
    }
    h1, h2, h3, p { margin-top: 0; }
    h1 {
      font-size: clamp(2.4rem, 7vw, 4.8rem);
      line-height: .94;
      letter-spacing: -0.05em;
      max-width: 10ch;
      margin-bottom: 14px;
    }
    .sub {
      color: var(--muted);
      max-width: 60ch;
      font-size: 1.05rem;
    }
    .grid {
      display: grid;
      grid-template-columns: 1.1fr .9fr;
      gap: 18px;
      margin-top: 26px;
    }
    .panel {
      background: linear-gradient(180deg, rgba(255,255,255,0.04), rgba(255,255,255,0.02));
      border: 1px solid var(--line);
      border-radius: 24px;
      padding: 18px;
    }
    label {
      display: block;
      font-weight: 700;
      margin-bottom: 8px;
    }
    input, textarea, button {
      width: 100%;
      border-radius: 16px;
      border: 1px solid var(--line);
      background: var(--panel-2);
      color: var(--text);
      padding: 14px 16px;
      font: inherit;
    }
    textarea { min-height: 220px; resize: vertical; }
    .field { margin-bottom: 14px; }
    button {
      background: var(--accent);
      color: #050505;
      font-weight: 800;
      cursor: pointer;
    }
    .muted { color: var(--muted); }
    .metrics {
      display: grid;
      grid-template-columns: repeat(3, 1fr);
      gap: 12px;
      margin-top: 14px;
    }
    .metric {
      background: var(--panel-2);
      border: 1px solid var(--line);
      border-radius: 18px;
      padding: 14px;
    }
    .metric strong {
      display: block;
      font-size: 1.6rem;
      margin-bottom: 4px;
    }
    .lists {
      display: grid;
      grid-template-columns: 1fr 1fr;
      gap: 18px;
      margin-top: 18px;
    }
    ul { padding-left: 18px; }
    li { margin-bottom: 8px; color: var(--muted); }
    .score.good { color: var(--good); }
    .score.mixed { color: var(--warn); }
    .score.bad { color: var(--bad); }
    .themes { margin-top: 18px; }
    .chips { display: flex; flex-wrap: wrap; gap: 8px; }
    .chip {
      border: 1px solid var(--line);
      border-radius: 999px;
      padding: 8px 12px;
      color: var(--muted);
      background: var(--panel-2);
      font-size: 14px;
    }
    .warning {
      margin-top: 12px;
      color: var(--warn);
      font-size: 0.94rem;
    }
    @media (max-width: 900px) {
      .grid, .lists, .metrics { grid-template-columns: 1fr; }
    }
  </style>
</head>
<body>
  <div class="wrap">
    <section class="hero">
      <div class="eyebrow">Review Radar</div>
      <h1>Know what buyers actually think.</h1>
      <p class="sub">Paste product reviews or try a product page URL. The app extracts review text, scores sentiment, and summarizes top pros, cons, and common themes.</p>
    </section>

    <div class="grid">
      <section class="panel">
        <form method="post">
          <div class="field">
            <label for="product_url">Product URL (optional)</label>
            <input id="product_url" name="product_url" placeholder="https://example.com/product" value="{{ product_url }}">
          </div>
          <div class="field">
            <label for="reviews_text">Paste review text (recommended for MVP)</label>
            <textarea id="reviews_text" name="reviews_text" placeholder="Paste multiple reviews here... One per line works best.">{{ reviews_text }}</textarea>
          </div>
          <button type="submit">Analyze Reviews</button>
          <p class="warning">Manual review text is the reliable MVP path. Generic scraping is included as a fallback, not a promise that every store will work.</p>
        </form>
      </section>

      <section class="panel">
        {% if result %}
          <p class="eyebrow">Analysis</p>
          <h2>{{ result.title }}</h2>
          <p class="sub">{{ result.summary }}</p>

          <div class="metrics">
            <div class="metric">
              <strong class="score {{ result.label_class }}">{{ result.label }}</strong>
              <span class="muted">Overall sentiment</span>
            </div>
            <div class="metric">
              <strong>{{ result.review_count }}</strong>
              <span class="muted">Review chunks analyzed</span>
            </div>
            <div class="metric">
              <strong>{{ result.score }}</strong>
              <span class="muted">Sentiment score</span>
            </div>
          </div>

          <div class="lists">
            <div>
              <h3>Top Pros</h3>
              <ul>
                {% for item in result.pros %}<li>{{ item }}</li>{% endfor %}
              </ul>
            </div>
            <div>
              <h3>Top Cons</h3>
              <ul>
                {% for item in result.cons %}<li>{{ item }}</li>{% endfor %}
              </ul>
            </div>
          </div>

          <div class="themes">
            <h3>Common Themes</h3>
            <div class="chips">
              {% for item in result.keywords %}<span class="chip">{{ item }}</span>{% endfor %}
            </div>
          </div>
        {% else %}
          <p class="eyebrow">What this shows</p>
          <h2>Good project. Real use case.</h2>
          <p class="sub">This MVP demonstrates scraping, text cleaning, sentiment scoring, pros/cons extraction, and front-end presentation without pretending to support every site perfectly.</p>
        {% endif %}
      </section>
    </div>
  </div>
</body>
</html>
"""

@dataclass
class AnalysisResult:
    title: str
    summary: str
    review_count: int
    score: float
    label: str
    label_class: str
    pros: List[str]
    cons: List[str]
    keywords: List[str]

def split_reviews(raw_text: str) -> List[str]:
    chunks = [chunk.strip() for chunk in re.split(r"\n+|(?<=[.!?])\s{2,}", raw_text) if chunk.strip()]
    return [c for c in chunks if len(c.split()) >= 4]

def clean_text(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()

def fetch_url_reviews(url: str) -> Tuple[str, List[str], str]:
    headers = {
        "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0 Safari/537.36"
    }
    response = requests.get(url, headers=headers, timeout=12)
    response.raise_for_status()

    soup = BeautifulSoup(response.text, "html.parser")
    title = clean_text(soup.title.get_text(" ")) if soup.title else "Product Review Analysis"

    texts: List[str] = []
    for selector in COMMON_REVIEW_SELECTORS:
        for node in soup.select(selector):
            value = clean_text(node.get_text(" "))
            if 25 <= len(value) <= 700:
                texts.append(value)

    deduped = list(dict.fromkeys(texts))[:80]
    warning = "Scraping is generic fallback logic. It will not work reliably on every store."
    return title, deduped, warning

def score_sentence(sentence: str) -> int:
    words = re.findall(r"[a-zA-Z']+", sentence.lower())
    pos = sum(1 for w in words if w in POSITIVE_WORDS)
    neg = sum(1 for w in words if w in NEGATIVE_WORDS)
    return pos - neg

def extract_keywords(reviews: List[str], limit: int = 8) -> List[str]:
    tokens = []
    for review in reviews:
        for word in re.findall(r"[a-zA-Z']+", review.lower()):
            if len(word) > 3 and word not in STOPWORDS:
                tokens.append(word)
    counts = Counter(tokens)
    return [word for word, _ in counts.most_common(limit)]

def analyze_reviews(title: str, reviews: List[str]) -> AnalysisResult:
    if not reviews:
        raise ValueError("No usable reviews found.")

    sentence_scores = [(review, score_sentence(review)) for review in reviews]
    total = sum(score for _, score in sentence_scores)
    normalized = total / max(len(reviews), 1)
    score = round(normalized, 2)

    if score >= 0.6:
        label, label_class = "Positive", "good"
    elif score <= -0.35:
        label, label_class = "Negative", "bad"
    else:
        label, label_class = "Mixed", "mixed"

    pros = [text for text, s in sorted(sentence_scores, key=lambda x: x[1], reverse=True) if s > 0][:3]
    cons = [text for text, s in sorted(sentence_scores, key=lambda x: x[1]) if s < 0][:3]

    if not pros:
        pros = ["No strongly positive themes detected. Reviews are either neutral or too vague."]
    if not cons:
        cons = ["No strongly negative themes detected. Complaints appear limited or weakly expressed."]

    keywords = extract_keywords(reviews)

    if label == "Positive":
        summary = "Most buyers seem to like this overall. Positive language outweighs complaints, though you should still inspect the top cons before buying."
    elif label == "Negative":
        summary = "The review trend leans negative. Complaints appear stronger than praise, so this product likely has meaningful weak spots."
    else:
        summary = "The reaction is mixed. Some buyers like specific aspects, but recurring complaints stop it from feeling like an easy recommendation."

    return AnalysisResult(
        title=title,
        summary=summary,
        review_count=len(reviews),
        score=score,
        label=label,
        label_class=label_class,
        pros=pros,
        cons=cons,
        keywords=keywords,
    )

@app.route("/", methods=["GET", "POST"])
def index():
    result = None
    product_url = ""
    reviews_text = ""

    if request.method == "POST":
        product_url = request.form.get("product_url", "").strip()
        reviews_text = request.form.get("reviews_text", "").strip()
        title = "Product Review Analysis"
        reviews: List[str] = []

        if reviews_text:
            reviews = split_reviews(reviews_text)

        if not reviews and product_url:
            try:
                title, reviews, _warning = fetch_url_reviews(product_url)
            except Exception:
                reviews = []

        if reviews:
            result = analyze_reviews(title, reviews)
        else:
            result = AnalysisResult(
                title="No usable review text found.",
                summary="Paste reviews manually for a reliable MVP. Generic scraping is fallback logic, not universal support.",
                review_count=0,
                score=0.0,
                label="No Data",
                label_class="mixed",
                pros=["Paste multiple customer reviews into the text box to test the full analysis flow."],
                cons=["Universal product-page scraping is fragile and site-dependent."],
                keywords=["manual input", "mvp", "scraping limits"],
            )

    return render_template_string(
        BASE_TEMPLATE,
        result=result,
        product_url=product_url,
        reviews_text=reviews_text,
    )

if __name__ == "__main__":
    app.run(debug=True)

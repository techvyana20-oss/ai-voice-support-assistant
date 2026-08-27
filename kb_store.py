"""
Lightweight local knowledge-base store.

Uses TF-IDF (scikit-learn) instead of a downloaded neural embedding model,
so it works fully offline with no external model downloads. This is a
placeholder for "real" semantic search — swap in sentence-transformers
or an API embedding model (e.g. OpenAI/Anthropic embeddings) later for
better matching, and/or move the vectors into Postgres + pgvector once
you're ready to run this in production.
"""
import json
import os
import pickle
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

_HERE = os.path.dirname(os.path.abspath(__file__))


def _find_data_path(filename):
    """Looks for `filename` next to this script first (flat folder setup),
    then falls back to a sibling `data/` folder (the original app/ + data/
    layout), so this works either way you've arranged the files."""
    flat = os.path.join(_HERE, filename)
    nested = os.path.join(_HERE, "..", "data", filename)
    return flat if os.path.exists(flat) else nested


DATA_PATH = _find_data_path("kb_articles.json")
INDEX_PATH = os.path.join(os.path.dirname(DATA_PATH), "kb_index.pkl")


def load_articles():
    with open(DATA_PATH, "r") as f:
        return json.load(f)


def build_index():
    """Builds and saves the TF-IDF index from kb_articles.json.
    Run this once, and again any time the KB content changes."""
    articles = load_articles()
    texts = [f"{a['title']}. {a['content']}" for a in articles]

    vectorizer = TfidfVectorizer(stop_words="english")
    matrix = vectorizer.fit_transform(texts)

    with open(INDEX_PATH, "wb") as f:
        pickle.dump({"vectorizer": vectorizer, "matrix": matrix, "articles": articles}, f)

    print(f"Indexed {len(articles)} KB articles -> {INDEX_PATH}")


def search_kb(query: str, top_k: int = 2):
    """Returns the top_k most relevant KB articles for a query."""
    if not os.path.exists(INDEX_PATH):
        build_index()

    with open(INDEX_PATH, "rb") as f:
        data = pickle.load(f)

    vectorizer = data["vectorizer"]
    matrix = data["matrix"]
    articles = data["articles"]

    query_vec = vectorizer.transform([query])
    scores = cosine_similarity(query_vec, matrix).flatten()

    ranked = sorted(range(len(articles)), key=lambda i: scores[i], reverse=True)[:top_k]

    return [
        {
            "id": articles[i]["id"],
            "title": articles[i]["title"],
            "content": articles[i]["content"],
            "score": round(float(scores[i]), 3),
        }
        for i in ranked
    ]


if __name__ == "__main__":
    build_index()

    test_queries = [
        "I forgot my password, what do I do?",
        "when can I call you guys",
        "I want my money back for an order",
    ]
    for q in test_queries:
        print(f"\nQuery: {q}")
        for m in search_kb(q, top_k=2):
            print(f"  [{m['score']}] {m['title']}")

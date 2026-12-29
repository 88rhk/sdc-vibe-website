from __future__ import annotations

from collections import Counter
from typing import Any

import numpy as np
import pandas as pd
from sklearn.cluster import KMeans
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics import silhouette_score


def cluster_feedback_themes(df: pd.DataFrame) -> tuple[list[dict[str, Any]], dict[str, int], dict[str, Any]]:
    """Cluster open-ended improvement/combined feedback via TF-IDF + KMeans selecting k by silhouette score."""
    if df.empty:
        return [], {}, {"silhouette_score": None, "chosen_k": 0, "clustered_docs": 0}

    # Prefer improvement comments for actionable theme discovery; fallback to combined text
    text_series = df["text_improvement"].fillna("").str.strip()
    non_empty_mask = text_series.str.len() >= 12
    if int(non_empty_mask.sum()) < 8:
        text_series = df["text_combined"].fillna("").str.strip()
        non_empty_mask = text_series.str.len() >= 12

    sub = df.loc[non_empty_mask].copy()
    sub["_cluster_text"] = text_series.loc[non_empty_mask].values

    n_docs = len(sub)
    if n_docs < 8:
        return [], {}, {
            "silhouette_score": None,
            "chosen_k": 0,
            "clustered_docs": int(n_docs),
            "note": "Need at least 8 substantive text comments for theme clustering.",
        }

    vectorizer = TfidfVectorizer(
        max_features=350,
        ngram_range=(1, 2),
        stop_words="english",
        min_df=2,
        max_df=0.85,
    )
    try:
        X = vectorizer.fit_transform(sub["_cluster_text"].tolist())
    except ValueError:
        return [], {}, {
            "silhouette_score": None,
            "chosen_k": 0,
            "clustered_docs": int(n_docs),
            "note": "Insufficient shared vocabulary across comments for clustering.",
        }

    if X.shape[1] < 4:
        return [], {}, {
            "silhouette_score": None,
            "chosen_k": 0,
            "clustered_docs": int(n_docs),
            "note": "Vocabulary too small for multi-cluster discovery.",
        }

    max_k = min(5, max(2, n_docs // 6))
    best_k = 2
    best_sil = -1.0
    best_model = None
    scores_by_k: dict[int, float] = {}

    for k in range(2, max_k + 1):
        km = KMeans(n_clusters=k, random_state=42, n_init=10)
        labels = km.fit_predict(X)
        if len(set(labels)) < 2:
            continue
        sil = float(silhouette_score(X, labels))
        scores_by_k[k] = round(sil, 3)
        if sil > best_sil:
            best_sil = sil
            best_k = k
            best_model = km

    if best_model is None:
        return [], {}, {"silhouette_score": None, "chosen_k": 0, "clustered_docs": int(n_docs)}

    labels = best_model.labels_
    feature_names = np.array(vectorizer.get_feature_names_out())
    sub["_cluster_id"] = labels

    response_to_cluster: dict[str, int] = {
        str(rid): int(cid) for rid, cid in zip(sub["response_id"].tolist(), labels.tolist())
    }

    clusters: list[dict[str, Any]] = []
    for cid in range(best_k):
        mask = labels == cid
        c_df = sub.loc[mask]
        if c_df.empty:
            continue
        centroid = best_model.cluster_centers_[cid]
        top_idx = centroid.argsort()[::-1][:6]
        keywords = [str(feature_names[i]) for i in top_idx if centroid[i] > 0]

        # Dominant topic from rule/lexicon tags
        all_topics: list[str] = []
        for tlist in c_df.get("topics", []):
            if isinstance(tlist, list):
                all_topics.extend(tlist)
        dominant_topic = Counter(all_topics).most_common(1)[0][0] if all_topics else "General"

        # Dominant track
        track_counts = c_df["track_selected"].value_counts().to_dict()
        dominant_track = next(iter(track_counts)) if track_counts else "Both"

        avg_sent = float(c_df["sentiment_score"].mean()) if "sentiment_score" in c_df else 0.0
        avg_rating = float(c_df["rating_overall"].mean()) if c_df["rating_overall"].notna().any() else None

        # Choose up to 3 concise representative quotes closest to centroid
        c_indices = np.where(mask)[0]
        c_texts = sub["_cluster_text"].iloc[c_indices].tolist()
        quotes = [t[:220] + ("..." if len(t) > 220 else "") for t in c_texts[:3]]

        label_title = f"{dominant_topic} — {', '.join(keywords[:2])}" if keywords else dominant_topic

        clusters.append({
            "cluster_id": int(cid),
            "label": label_title,
            "dominant_topic": dominant_topic,
            "dominant_track": str(dominant_track),
            "size": int(len(c_df)),
            "share_pct": round(float(len(c_df) / n_docs * 100.0), 1),
            "keywords": keywords,
            "avg_sentiment": round(avg_sent, 3),
            "avg_rating": round(avg_rating, 2) if avg_rating is not None else None,
            "track_breakdown": {str(k): int(v) for k, v in track_counts.items()},
            "sample_quotes": quotes,
        })

    # Sort clusters so lowest average sentiment / largest pain points appear first
    clusters.sort(key=lambda c: (c["avg_sentiment"], -c["size"]))

    meta = {
        "chosen_k": int(best_k),
        "silhouette_score": round(best_sil, 3),
        "scores_by_k": scores_by_k,
        "clustered_docs": int(n_docs),
    }
    return clusters, response_to_cluster, meta

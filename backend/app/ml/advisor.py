from __future__ import annotations

from typing import Any

import pandas as pd

CATEGORY_ACTION_PLAYBOOK: dict[str, tuple[str, str]] = {
    "Tools & Setup": (
        "Add a pre-bootcamp environment & API key checklist",
        "Send a tested 10-minute setup guide (with starter repo, fallback browser sandbox, and API key instructions) 48 hours before kickoff, and reserve the first 15 minutes of Day 1 for a live setup check.",
    ),
    "Pacing": (
        "Rebalance session pacing with guided checkpoints",
        "Break dense live demos into 15-minute sprints followed by short catch-up checkpoints and share a copy-paste reference sheet so participants never fall behind.",
    ),
    "Hands-on Labs": (
        "Expand practical, step-by-step lab time",
        "Shift 20% of slide lecture time into guided hands-on exercises with clear starter/solution branches and tiered bonus challenges for faster learners.",
    ),
    "Instructor Clarity": (
        "Standardize live demo storytelling & recap pauses",
        "Introduce quick 2-minute recap slides after each complex concept, pause for anonymous questions before transitioning modules, and publish annotated demo walkthroughs.",
    ),
    "Content Depth": (
        "Offer dual-track depth notes (Foundations vs. Deep Dive)",
        "Keep the core live flow focused on practical workflows while attaching optional deep-dive exercises and real-world case studies for experienced learners.",
    ),
    "Schedule & Time": (
        "Add structured micro-breaks and recording timestamps",
        "Insert 10-minute breaks every 60–75 minutes, trim overrun Q&A into optional office hours, and share chapter-marked recordings shortly after each session.",
    ),
    "Support & Community": (
        "Strengthen live mentor triage during labs",
        "Assign dedicated roving mentors per breakout group or chat thread and maintain a pinned FAQ of the top recurring lab blockers during each cohort.",
    ),
}


def generate_admin_insights(
    df: pd.DataFrame,
    drivers: list[dict[str, Any]],
    clusters: list[dict[str, Any]],
    anomalies: list[dict[str, Any]],
    is_preliminary: bool,
) -> list[dict[str, Any]]:
    """Turn ML signals into prioritized, evidence-backed admin advice and suggestions."""
    if df.empty:
        return []

    n_total = len(df)
    base_conf = min(0.95, 0.42 + (n_total / 160.0))
    if is_preliminary:
        base_conf = min(base_conf, 0.58)

    insights: list[dict[str, Any]] = []
    seen_fingerprints: set[str] = set()

    def _add(item: dict[str, Any]):
        fp = item["fingerprint"]
        if fp not in seen_fingerprints:
            seen_fingerprints.add(fp)
            insights.append(item)

    # 1. High-impact low-scoring drivers (or cold-start weak categories)
    for d in drivers:
        avg = d.get("avg_score")
        label = d.get("label", "General")
        if avg is None:
            continue
        if avg <= 3.75 or (d.get("impact_gap", 0) >= 0.28 and avg <= 4.1):
            # Find supporting quotes matching this topic
            topic_rows = df[
                df["topics"].apply(lambda ts: isinstance(ts, list) and label in ts)
                & (df["text_improvement"].fillna("").str.len() > 8)
            ]
            quotes = [
                (t[:200] + ("..." if len(t) > 200 else ""))
                for t in topic_rows["text_improvement"].tolist()[:3]
            ]
            # Check which track scores lower on this feature
            worst_track = "All"
            track_scores: dict[str, float] = {}
            feat_col = d["feature"]
            if feat_col in df.columns:
                for tr, grp in df.groupby("track_selected"):
                    if len(grp) >= 4 and grp[feat_col].notna().any():
                        track_scores[str(tr)] = round(float(grp[feat_col].mean()), 2)
                if track_scores:
                    min_tr = min(track_scores, key=track_scores.get)
                    if avg - track_scores[min_tr] >= 0.25:
                        worst_track = min_tr

            default_title, default_action = CATEGORY_ACTION_PLAYBOOK.get(
                label,
                (f"Improve {label}", f"Review recent participant comments about {label} and adjust the next cohort plan."),
            )
            priority = "high" if (avg <= 3.3 or d.get("impact_gap", 0) >= 0.38) else "medium"
            _add({
                "fingerprint": f"driver:{label}:{worst_track}",
                "category": label,
                "track": worst_track,
                "priority": priority,
                "source": "driver" if not is_preliminary else "rule",
                "title": default_title,
                "suggestion": (
                    f"{default_action} Currently '{label}' averages {avg:.2f}/5 "
                    f"(importance {d.get('importance', 0):.2f}) across {n_total} responses"
                    + (f", dipping to {track_scores[worst_track]:.2f}/5 in {worst_track}." if worst_track != "All" else ".")
                ),
                "evidence": {
                    "metric_label": "Category Avg",
                    "metric_value": f"{avg:.2f} / 5.0",
                    "importance": d.get("importance", 0),
                    "affected_count": int(len(topic_rows)) if len(topic_rows) else int(df[feat_col].le(3).sum() if feat_col in df else 0),
                    "track_scores": track_scores,
                    "sample_quotes": quotes,
                },
                "confidence": round(min(0.96, base_conf + 0.08 * (1 if not is_preliminary else 0)), 2),
                "is_preliminary": is_preliminary,
            })

    # 2. Negative / high-volume theme clusters
    for cl in clusters:
        if cl["avg_sentiment"] <= 0.05 or cl["size"] >= max(6, int(0.18 * n_total)):
            topic = cl.get("dominant_topic", "General")
            track = cl.get("dominant_track", "All")
            keywords = ", ".join(cl.get("keywords", [])[:4])
            default_title, default_action = CATEGORY_ACTION_PLAYBOOK.get(
                topic,
                (f"Address recurring feedback theme: {topic}", "Review the clustered comments and prioritize a targeted fix before the next cohort."),
            )
            priority = "high" if cl["avg_sentiment"] <= -0.2 else "medium"
            _add({
                "fingerprint": f"cluster:{topic}:{cl['cluster_id']}",
                "category": topic,
                "track": track,
                "priority": priority,
                "source": "cluster",
                "title": f"Recurring Theme: {default_title}",
                "suggestion": (
                    f"{default_action} ML clustering grouped {cl['size']} comments ({cl['share_pct']}% of analyzed text) "
                    f"around keywords: {keywords or topic}. Average sentiment in this theme is {cl['avg_sentiment']:+.2f}."
                ),
                "evidence": {
                    "metric_label": "Cluster Share",
                    "metric_value": f"{cl['size']} comments ({cl['share_pct']}%)",
                    "avg_sentiment": cl["avg_sentiment"],
                    "avg_rating": cl.get("avg_rating"),
                    "keywords": cl.get("keywords", []),
                    "track_breakdown": cl.get("track_breakdown", {}),
                    "sample_quotes": cl.get("sample_quotes", []),
                },
                "confidence": round(min(0.94, base_conf), 2),
                "is_preliminary": is_preliminary,
            })

    # 3. Anomaly / drop alerts
    for an in anomalies:
        _add({
            "fingerprint": f"anomaly:{an['type']}:{an['scope']}",
            "category": "Performance Trend",
            "track": an["scope"] if an["type"] == "track_gap" else "All",
            "priority": an["severity"],
            "source": "anomaly",
            "title": f"Rating Drop Detected: {an['scope']}",
            "suggestion": (
                f"{an['message']} Audit the specific exercises, setup steps, or pacing changes in this slice "
                "and compare with your highest-rated sessions to replicate what worked."
            ),
            "evidence": {
                "metric_label": "Rating Delta",
                "metric_value": f"{an['delta']:+.2f} stars",
                "affected_count": an["sample_size"],
                "avg_rating": an["avg_rating"],
                "baseline_rating": an["baseline_rating"],
                "sample_quotes": [],
            },
            "confidence": round(min(0.92, base_conf), 2),
            "is_preliminary": is_preliminary,
        })

    # 4. Rating-sentiment mismatches
    if "mismatch_flag" in df.columns:
        mm = df[df["mismatch_flag"] == True]
        if len(mm) >= 2:
            quotes = [
                (t[:200] + ("..." if len(t) > 200 else ""))
                for t in mm["text_improvement"].fillna(mm["text_combined"]).tolist()[:3]
                if t
            ]
            _add({
                "fingerprint": "mismatch:rating_vs_text",
                "category": "Hidden Friction",
                "track": "All",
                "priority": "medium" if len(mm) < 6 else "high",
                "source": "mismatch",
                "title": "Hidden Friction: High Scores with Critical Comments",
                "suggestion": (
                    f"{len(mm)} participants gave polite high ratings yet wrote critical feedback in their text comments. "
                    "Don't rely solely on star averages — address the specific friction points cited below before they erode NPS."
                ),
                "evidence": {
                    "metric_label": "Mismatches Found",
                    "metric_value": f"{len(mm)} responses",
                    "affected_count": int(len(mm)),
                    "sample_quotes": quotes,
                },
                "confidence": round(min(0.9, base_conf), 2),
                "is_preliminary": is_preliminary,
            })

    # 5. Celebrate top strength (low priority actionable recommendation)
    strong = [d for d in drivers if d.get("avg_score") is not None and d["avg_score"] >= 4.2]
    if strong:
        best = max(strong, key=lambda x: x["avg_score"])
        pos_quotes = [
            (t[:190] + ("..." if len(t) > 190 else ""))
            for t in df[
                df["topics"].apply(lambda ts: isinstance(ts, list) and best["label"] in ts)
                & (df["text_positive"].fillna("").str.len() > 8)
            ]["text_positive"].tolist()[:2]
        ]
        _add({
            "fingerprint": f"strength:{best['label']}",
            "category": best["label"],
            "track": "All",
            "priority": "low",
            "source": "strength",
            "title": f"Double Down on Top Strength: {best['label']}",
            "suggestion": (
                f"'{best['label']}' is your highest-rated strength at {best['avg_score']:.2f}/5. "
                "Feature this prominently in Cohort 4 marketing, capture short clips for onboarding, and use its format as a blueprint for weaker modules."
            ),
            "evidence": {
                "metric_label": "Top Category",
                "metric_value": f"{best['avg_score']:.2f} / 5.0",
                "importance": best.get("importance", 0),
                "sample_quotes": pos_quotes,
            },
            "confidence": round(min(0.95, base_conf), 2),
            "is_preliminary": is_preliminary,
        })

    # Order: high -> medium -> low, then confidence desc
    order = {"high": 0, "medium": 1, "low": 2}
    insights.sort(key=lambda x: (order.get(x["priority"], 3), -x["confidence"]))
    return insights[:10]

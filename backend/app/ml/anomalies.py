from __future__ import annotations

from typing import Any

import pandas as pd


def detect_anomalies(df: pd.DataFrame) -> list[dict[str, Any]]:
    """Detect notable rating drops or negative sentiment spikes across tracks, sessions, and time windows."""
    if df.empty or len(df) < 10:
        return []

    anomalies: list[dict[str, Any]] = []
    overall_mean = float(df["rating_overall"].mean()) if df["rating_overall"].notna().any() else None
    overall_neg_rate = float((df["sentiment_label"] == "negative").mean()) if "sentiment_label" in df else 0.0

    # 1. Track-level rating or negative-sentiment deviation
    if overall_mean is not None:
        for track, grp in df.groupby("track_selected"):
            if len(grp) < 6 or not grp["rating_overall"].notna().any():
                continue
            t_mean = float(grp["rating_overall"].mean())
            delta = t_mean - overall_mean
            t_neg = float((grp["sentiment_label"] == "negative").mean())
            if delta <= -0.45 or (t_neg - overall_neg_rate) >= 0.15:
                anomalies.append({
                    "type": "track_gap",
                    "scope": str(track),
                    "severity": "high" if delta <= -0.7 or t_neg >= 0.35 else "medium",
                    "avg_rating": round(t_mean, 2),
                    "baseline_rating": round(overall_mean, 2),
                    "delta": round(delta, 2),
                    "negative_rate_pct": round(t_neg * 100.0, 1),
                    "sample_size": int(len(grp)),
                    "message": (
                        f"{track} track averages {t_mean:.2f}/5 ({delta:+.2f} vs overall {overall_mean:.2f}) "
                        f"with {t_neg * 100:.0f}% negative comments."
                    ),
                })

    # 2. Session-level drops
    if overall_mean is not None and "session_label" in df.columns:
        for sess, grp in df.groupby("session_label"):
            if sess == "General" or len(grp) < 5 or not grp["rating_overall"].notna().any():
                continue
            s_mean = float(grp["rating_overall"].mean())
            delta = s_mean - overall_mean
            if delta <= -0.55:
                anomalies.append({
                    "type": "session_drop",
                    "scope": str(sess),
                    "severity": "high" if delta <= -0.85 else "medium",
                    "avg_rating": round(s_mean, 2),
                    "baseline_rating": round(overall_mean, 2),
                    "delta": round(delta, 2),
                    "sample_size": int(len(grp)),
                    "message": (
                        f"Session '{sess}' dropped to {s_mean:.2f}/5 "
                        f"({delta:+.2f} vs overall {overall_mean:.2f}, n={len(grp)})."
                    ),
                })

    # 3. Recent time-window dip (last 25% of chronological responses vs earlier 75%)
    if overall_mean is not None and df["submitted_at"].dt.date.nunique() >= 3 and len(df) >= 20:
        ordered = df.sort_values("submitted_at")
        cut = int(len(ordered) * 0.75)
        early = ordered.iloc[:cut]
        recent = ordered.iloc[cut:]
        if early["rating_overall"].notna().sum() >= 5 and recent["rating_overall"].notna().sum() >= 4:
            e_mean = float(early["rating_overall"].mean())
            r_mean = float(recent["rating_overall"].mean())
            delta = r_mean - e_mean
            if delta <= -0.4:
                anomalies.append({
                    "type": "recent_dip",
                    "scope": "Recent Responses",
                    "severity": "high" if delta <= -0.7 else "medium",
                    "avg_rating": round(r_mean, 2),
                    "baseline_rating": round(e_mean, 2),
                    "delta": round(delta, 2),
                    "sample_size": int(len(recent)),
                    "message": (
                        f"Recent feedback (latest {len(recent)} submissions) averaged {r_mean:.2f}/5 "
                        f"compared to {e_mean:.2f}/5 earlier ({delta:+.2f})."
                    ),
                })

    return anomalies

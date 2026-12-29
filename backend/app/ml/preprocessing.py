from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd

CATEGORY_TO_COL = {
    "overall": "rating_overall",
    "instructor clarity": "rating_instructor",
    "instructor": "rating_instructor",
    "hands-on labs": "rating_labs",
    "labs": "rating_labs",
    "pacing": "rating_pacing",
    "tools & setup": "rating_tools",
    "tools": "rating_tools",
    "setup": "rating_tools",
    "content depth": "rating_content",
    "content": "rating_content",
}

NUMERIC_DRIVER_COLS = [
    "rating_instructor",
    "rating_labs",
    "rating_pacing",
    "rating_tools",
    "rating_content",
]

DRIVER_LABELS = {
    "rating_instructor": "Instructor Clarity",
    "rating_labs": "Hands-on Labs",
    "rating_pacing": "Pacing",
    "rating_tools": "Tools & Setup",
    "rating_content": "Content Depth",
}


def build_response_dataframe(responses: list[Any]) -> tuple[pd.DataFrame, dict[str, Any]]:
    """Build an analysis DataFrame from ORM Response objects and compute data quality stats."""
    rows: list[dict[str, Any]] = []
    invalid_values = 0

    for resp in responses:
        row: dict[str, Any] = {
            "response_id": resp.id,
            "survey_id": resp.survey_id,
            "track_selected": resp.track_selected or "Both",
            "session_label": resp.session_label or "General",
            "submitted_at": pd.to_datetime(resp.submitted_at, utc=True),
            "rating_overall": np.nan,
            "rating_instructor": np.nan,
            "rating_labs": np.nan,
            "rating_pacing": np.nan,
            "rating_tools": np.nan,
            "rating_content": np.nan,
            "nps": np.nan,
            "confident_yes_no": np.nan,
            "text_positive": "",
            "text_improvement": "",
            "text_other": "",
        }

        pos_texts: list[str] = []
        imp_texts: list[str] = []
        other_texts: list[str] = []

        for ans in resp.answers:
            q = ans.question
            if q is None:
                continue
            cat = (q.category or "").strip().lower()
            if q.type == "rating" and ans.numeric_value is not None:
                val = float(ans.numeric_value)
                if 1.0 <= val <= 5.0:
                    col = CATEGORY_TO_COL.get(cat)
                    if col:
                        row[col] = val
                    elif np.isnan(row["rating_overall"]):
                        row["rating_overall"] = val
                else:
                    invalid_values += 1
            elif q.type == "nps" and ans.numeric_value is not None:
                val = float(ans.numeric_value)
                if 0.0 <= val <= 10.0:
                    row["nps"] = val
                else:
                    invalid_values += 1
            elif q.type == "yes_no" and ans.numeric_value is not None:
                row["confident_yes_no"] = 1.0 if float(ans.numeric_value) >= 0.5 else 0.0
            elif q.type in ("short_text", "long_text") and ans.text_value:
                txt = ans.text_value.strip()
                if not txt:
                    continue
                if "positive" in cat or "worked best" in (q.prompt or "").lower():
                    pos_texts.append(txt)
                elif "improvement" in cat or "improve" in (q.prompt or "").lower():
                    imp_texts.append(txt)
                else:
                    other_texts.append(txt)

        row["text_positive"] = " ".join(pos_texts)
        row["text_improvement"] = " ".join(imp_texts)
        row["text_other"] = " ".join(other_texts)
        combined = " ".join([t for t in [row["text_positive"], row["text_improvement"], row["text_other"]] if t])
        row["text_combined"] = combined
        row["has_text"] = 1 if combined else 0
        row["has_improvement_text"] = 1 if row["text_improvement"] else 0
        row["missing_rating_count"] = int(sum(pd.isna(row[c]) for c in NUMERIC_DRIVER_COLS))
        rows.append(row)

    df = pd.DataFrame(rows)
    if df.empty:
        return df, {
            "total_rows": 0,
            "invalid_numeric_values": 0,
            "missing_percentages": {},
            "rows_with_text": 0,
            "rows_with_overall_rating": 0,
            "rows_with_nps": 0,
            "split_strategy": "none",
        }

    # Add contextual missingness indicators for downstream modeling (do not drop partial rows)
    for col in NUMERIC_DRIVER_COLS:
        df[f"{col}_missing"] = df[col].isna().astype(int)

    # NPS category label
    def _nps_cat(v):
        if pd.isna(v):
            return None
        if v >= 9:
            return "promoter"
        if v >= 7:
            return "passive"
        return "detractor"

    df["nps_category"] = df["nps"].apply(_nps_cat)

    # Compute missingness audit
    audit_cols = ["rating_overall", "nps", *NUMERIC_DRIVER_COLS]
    missing_pct = {
        c: round(float(df[c].isna().mean() * 100.0), 1)
        for c in audit_cols
    }
    missing_pct["text_combined"] = round(float((df["has_text"] == 0).mean() * 100.0), 1)

    distinct_days = int(df["submitted_at"].dt.date.nunique())
    split_strategy = "chronological" if distinct_days >= 3 else "random"

    quality = {
        "total_rows": int(len(df)),
        "invalid_numeric_values": int(invalid_values),
        "missing_percentages": missing_pct,
        "rows_with_text": int((df["has_text"] == 1).sum()),
        "rows_with_overall_rating": int(df["rating_overall"].notna().sum()),
        "rows_with_nps": int(df["nps"].notna().sum()),
        "distinct_days": distinct_days,
        "split_strategy": split_strategy,
        "handling_notes": (
            "Partial submissions are preserved rather than dropped. "
            "Missing numeric drivers are imputed strictly on the training split using median values, "
            "with binary missingness indicators retained."
        ),
    }
    return df, quality


def leakage_safe_split(df: pd.DataFrame, test_size: float = 0.25, random_state: int = 42) -> tuple[pd.DataFrame, pd.DataFrame, str]:
    """Split DataFrame into train and test strictly before fitting any preprocessing pipelines."""
    if len(df) < 12:
        return df.copy(), df.iloc[0:0].copy(), "insufficient_for_split"

    distinct_days = int(df["submitted_at"].dt.date.nunique())
    if distinct_days >= 3:
        ordered = df.sort_values("submitted_at").reset_index(drop=True)
        split_idx = max(1, int(len(ordered) * (1.0 - test_size)))
        return ordered.iloc[:split_idx].copy(), ordered.iloc[split_idx:].copy(), "chronological"

    shuffled = df.sample(frac=1.0, random_state=random_state).reset_index(drop=True)
    split_idx = max(1, int(len(shuffled) * (1.0 - test_size)))
    return shuffled.iloc[:split_idx].copy(), shuffled.iloc[split_idx:].copy(), "random"

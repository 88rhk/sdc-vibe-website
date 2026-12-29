from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.dummy import DummyClassifier, DummyRegressor
from sklearn.ensemble import RandomForestRegressor
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression, Ridge
from sklearn.metrics import (
    average_precision_score,
    f1_score,
    mean_absolute_error,
    root_mean_squared_error,
)
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

from app.ml.preprocessing import DRIVER_LABELS, NUMERIC_DRIVER_COLS, leakage_safe_split


def _make_preprocessor(num_cols: list[str], cat_cols: list[str]) -> ColumnTransformer:
    return ColumnTransformer(
        transformers=[
            (
                "num",
                Pipeline([
                    ("imputer", SimpleImputer(strategy="median")),
                    ("scaler", StandardScaler()),
                ]),
                num_cols,
            ),
            (
                "cat",
                Pipeline([
                    ("imputer", SimpleImputer(strategy="most_frequent")),
                    ("onehot", OneHotEncoder(handle_unknown="ignore")),
                ]),
                cat_cols,
            ),
        ]
    )


def analyze_key_drivers(df: pd.DataFrame) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """
    Train baseline and candidate supervised models (strictly fitting preprocessing after split)
    to identify the strongest rating drivers and perform track-level slice error analysis.
    """
    available_num = [c for c in NUMERIC_DRIVER_COLS if c in df.columns and df[c].notna().sum() >= 5]
    missing_flags = [f"{c}_missing" for c in available_num if f"{c}_missing" in df.columns]

    # Always compute simple correlation + category averages (useful even in cold start)
    drivers_fallback: list[dict[str, Any]] = []
    valid_target = df[df["rating_overall"].notna()].copy() if "rating_overall" in df.columns else pd.DataFrame()

    for col in available_num:
        avg_score = float(df[col].mean()) if df[col].notna().any() else None
        corr = None
        if len(valid_target) >= 6 and valid_target[col].notna().sum() >= 5:
            s_x = valid_target[col]
            s_y = valid_target["rating_overall"]
            mask = s_x.notna() & s_y.notna()
            if mask.sum() >= 5 and s_x[mask].std() > 0 and s_y[mask].std() > 0:
                corr = float(s_x[mask].corr(s_y[mask]))
        drivers_fallback.append({
            "feature": col,
            "label": DRIVER_LABELS.get(col, col),
            "avg_score": round(avg_score, 2) if avg_score is not None else None,
            "correlation": round(corr, 3) if corr is not None else None,
            "importance": round(abs(corr), 3) if corr is not None else 0.0,
            "direction": "positive" if (corr is None or corr >= 0) else "negative",
            "impact_gap": round(max(0.0, (5.0 - avg_score) * abs(corr or 0.3)), 3) if avg_score is not None else 0.0,
            "missing_pct": round(float(df[col].isna().mean() * 100.0), 1),
        })
    drivers_fallback.sort(key=lambda d: d["impact_gap"], reverse=True)

    if len(valid_target) < 25 or len(available_num) < 2:
        return drivers_fallback, {
            "status": "cold_start",
            "reason": "Need at least 25 rated responses across 2+ categories for full supervised model training.",
            "sample_size": int(len(valid_target)),
        }

    # Strictly split before fitting any preprocessing pipeline
    train_df, test_df, split_strategy = leakage_safe_split(valid_target, test_size=0.25, random_state=42)
    if len(train_df) < 12 or len(test_df) < 5:
        return drivers_fallback, {
            "status": "cold_start",
            "reason": "Not enough samples for hold-out evaluation split.",
            "sample_size": int(len(valid_target)),
        }

    num_cols = available_num + missing_flags
    cat_cols = ["track_selected"]
    X_train = train_df[num_cols + cat_cols]
    y_train = train_df["rating_overall"].astype(float)
    X_test = test_df[num_cols + cat_cols]
    y_test = test_df["rating_overall"].astype(float)

    # 1. Regression comparison: Dummy baseline vs. Ridge vs. RandomForest
    dummy_reg = Pipeline([("pre", _make_preprocessor(num_cols, cat_cols)), ("model", DummyRegressor(strategy="mean"))])
    ridge_reg = Pipeline([("pre", _make_preprocessor(num_cols, cat_cols)), ("model", Ridge(alpha=1.5))])
    rf_reg = Pipeline([
        ("pre", _make_preprocessor(num_cols, cat_cols)),
        ("model", RandomForestRegressor(n_estimators=120, max_depth=5, random_state=42)),
    ])

    reg_results: dict[str, dict[str, float]] = {}
    preds: dict[str, np.ndarray] = {}
    for name, pipe in [("naive_mean_baseline", dummy_reg), ("ridge_regression", ridge_reg), ("random_forest", rf_reg)]:
        pipe.fit(X_train, y_train)
        p = pipe.predict(X_test)
        preds[name] = p
        reg_results[name] = {
            "mae": round(float(mean_absolute_error(y_test, p)), 3),
            "rmse": round(float(root_mean_squared_error(y_test, p)), 3),
        }

    # Select best regression model by MAE
    candidate_names = ["ridge_regression", "random_forest"]
    selected_name = min(candidate_names, key=lambda n: reg_results[n]["mae"])
    selected_pipe = ridge_reg if selected_name == "ridge_regression" else rf_reg
    selected_preds = preds[selected_name]

    # Slice-based error analysis across tracks
    slice_errors: list[dict[str, Any]] = []
    for track_val in sorted(test_df["track_selected"].dropna().unique().tolist()):
        t_mask = (test_df["track_selected"] == track_val).values
        if int(t_mask.sum()) >= 2:
            slice_errors.append({
                "track": str(track_val),
                "test_count": int(t_mask.sum()),
                "mae": round(float(mean_absolute_error(y_test.values[t_mask], selected_preds[t_mask])), 3),
                "rmse": round(float(root_mean_squared_error(y_test.values[t_mask], selected_preds[t_mask])), 3),
            })

    # Extract driver importances from fitted selected model
    pre = selected_pipe.named_steps["pre"]
    model = selected_pipe.named_steps["model"]
    if selected_name == "ridge_regression":
        raw_imp = np.abs(model.coef_[: len(available_num)])
    else:
        raw_imp = model.feature_importances_[: len(available_num)]

    total_imp = float(raw_imp.sum()) or 1.0
    drivers: list[dict[str, Any]] = []
    for idx, col in enumerate(available_num):
        norm_imp = float(raw_imp[idx] / total_imp)
        avg_score = float(df[col].mean()) if df[col].notna().any() else None
        corr = None
        mask = valid_target[col].notna() & valid_target["rating_overall"].notna()
        if mask.sum() >= 5 and valid_target[col][mask].std() > 0:
            corr = float(valid_target[col][mask].corr(valid_target["rating_overall"][mask]))
        # Impact gap highlights low-scoring high-importance areas most needing admin action
        gap = max(0.0, (5.0 - avg_score) * norm_imp) if avg_score is not None else 0.0
        drivers.append({
            "feature": col,
            "label": DRIVER_LABELS.get(col, col),
            "avg_score": round(avg_score, 2) if avg_score is not None else None,
            "correlation": round(corr, 3) if corr is not None else None,
            "importance": round(norm_imp, 3),
            "direction": "positive" if (corr is None or corr >= 0) else "negative",
            "impact_gap": round(gap, 3),
            "missing_pct": round(float(df[col].isna().mean() * 100.0), 1),
        })

    drivers.sort(key=lambda d: d["importance"], reverse=True)

    # 2. Optional NPS Promoter classification (binary: promoter >= 9 vs non-promoter)
    clf_metrics: dict[str, Any] = {}
    nps_valid = df[df["nps"].notna()].copy()
    if len(nps_valid) >= 25 and nps_valid["nps"].ge(9).nunique() == 2:
        tr_c, te_c, _ = leakage_safe_split(nps_valid, test_size=0.25, random_state=42)
        if len(tr_c) >= 12 and len(te_c) >= 5 and tr_c["nps"].ge(9).nunique() == 2 and te_c["nps"].ge(9).nunique() == 2:
            y_tr_c = tr_c["nps"].ge(9).astype(int)
            y_te_c = te_c["nps"].ge(9).astype(int)
            dummy_clf = Pipeline([("pre", _make_preprocessor(num_cols, cat_cols)), ("model", DummyClassifier(strategy="most_frequent"))])
            log_clf = Pipeline([("pre", _make_preprocessor(num_cols, cat_cols)), ("model", LogisticRegression(max_iter=500, random_state=42))])

            for cname, cpipe in [("majority_baseline", dummy_clf), ("logistic_regression", log_clf)]:
                cpipe.fit(tr_c[num_cols + cat_cols], y_tr_c)
                cp = cpipe.predict(te_c[num_cols + cat_cols])
                entry: dict[str, float | None] = {
                    "f1_macro": round(float(f1_score(y_te_c, cp, average="macro", zero_division=0)), 3),
                }
                if hasattr(cpipe, "predict_proba"):
                    probs = cpipe.predict_proba(te_c[num_cols + cat_cols])[:, 1]
                    entry["pr_auc"] = round(float(average_precision_score(y_te_c, probs)), 3)
                clf_metrics[cname] = entry

    metrics = {
        "status": "full",
        "split_strategy": split_strategy,
        "train_size": int(len(train_df)),
        "test_size": int(len(test_df)),
        "selected_regression_model": selected_name,
        "regression_comparison": reg_results,
        "classification_promoter": clf_metrics,
        "slice_error_by_track": slice_errors,
    }
    return drivers, metrics

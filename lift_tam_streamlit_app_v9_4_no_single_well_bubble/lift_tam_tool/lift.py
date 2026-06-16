from __future__ import annotations

import numpy as np
import pandas as pd


def stage_from_bopd(rate: pd.Series, stage_thresholds: pd.DataFrame) -> pd.Series:
    thresholds = stage_thresholds.copy().sort_values("stage_order" if "stage_order" in stage_thresholds.columns else "min_bopd")
    r = pd.to_numeric(rate, errors="coerce").fillna(0)
    out = pd.Series("End-of-Life", index=r.index, dtype=object)

    # Assign first matching range only. This fixes the old overwrite bug that made every row End-of-Life.
    for _, row in thresholds.iterrows():
        min_b = float(row.get("min_bopd", 0))
        max_b = float(row.get("max_bopd", 999999))
        mask = (r >= min_b) & (r < max_b)
        out.loc[mask] = str(row["stage"])
    return out


def stage_transition_info(stage: str, stage_thresholds: pd.DataFrame) -> tuple[str, float]:
    if stage is None or str(stage) == "":
        return "", np.nan
    table = stage_thresholds.copy()
    match = table[table["stage"].astype(str).str.upper() == str(stage).upper()]
    if match.empty:
        return "", np.nan
    row = match.iloc[0]
    return str(row.get("next_stage", "")), float(row.get("transition_bopd", np.nan))


def recommend_lift(rate: float, glr: float, oil_price: float, operating_cost: float, required_margin: float, lift_rules: pd.DataFrame):
    margin = oil_price - operating_cost
    rules = lift_rules.sort_values("priority_rank")
    for _, rule in rules.iterrows():
        if (
            rate >= float(rule.get("min_bopd", 0))
            and rate <= float(rule.get("max_bopd", 999999))
            and glr >= float(rule.get("min_glr", 0))
            and glr <= float(rule.get("max_glr", 999999))
            and margin >= float(rule.get("min_margin_per_bbl", 0))
        ):
            return str(rule.get("recommended_lift", "Engineering Review")), str(rule.get("equipment_product", "Engineering Review")), int(rule.get("priority_rank", 99))
    return "Engineering Review", "Engineering Review", 99


def recommend_lift_vectorized(df: pd.DataFrame, settings: dict, lift_rules: pd.DataFrame) -> pd.DataFrame:
    """Vectorized lift recommendation. Much faster than row-by-row apply."""
    out = df.copy()
    rate = pd.to_numeric(out.get("current_bopd", 0), errors="coerce").fillna(0)
    glr = pd.to_numeric(out.get("current_glr", 0), errors="coerce").fillna(0)
    margin = float(settings.get("oil_price", 0) or 0) - float(settings.get("operating_cost_per_bbl", 0) or 0)

    out["recommended_lift"] = "Engineering Review"
    out["equipment_product"] = "Engineering Review"
    out["lift_priority_rank"] = 99

    assigned = pd.Series(False, index=out.index)
    for _, rule in lift_rules.sort_values("priority_rank").iterrows():
        mask = (
            (~assigned)
            & rate.ge(float(rule.get("min_bopd", 0)))
            & rate.le(float(rule.get("max_bopd", 999999)))
            & glr.ge(float(rule.get("min_glr", 0)))
            & glr.le(float(rule.get("max_glr", 999999)))
            & (margin >= float(rule.get("min_margin_per_bbl", 0)))
        )
        if mask.any():
            out.loc[mask, "recommended_lift"] = str(rule.get("recommended_lift", "Engineering Review"))
            out.loc[mask, "equipment_product"] = str(rule.get("equipment_product", "Engineering Review"))
            out.loc[mask, "lift_priority_rank"] = int(rule.get("priority_rank", 99))
            assigned = assigned | mask
    return out


def forecast_lift_method_from_rate(rate: float, current_glr: float, settings: dict, lift_rules: pd.DataFrame) -> tuple[str, str]:
    """Lift recommendation for a forecasted future rate using the same editable lift rules."""
    method, product, _rank = recommend_lift(
        float(rate or 0.0),
        float(current_glr or 0.0),
        float(settings.get("oil_price", 0.0) or 0.0),
        float(settings.get("operating_cost_per_bbl", 0.0) or 0.0),
        float(settings.get("required_margin_per_bbl", 0.0) or 0.0),
        lift_rules,
    )
    return method, product

from __future__ import annotations

import numpy as np
import pandas as pd


def compute_bbl_bopd_confidence(df: pd.DataFrame, weights: pd.DataFrame, settings: dict) -> pd.DataFrame:
    out = df.copy()
    w = {str(r["factor"]): float(r["weight"]) for _, r in weights.iterrows()}
    wsum = sum(w.values()) or 1.0

    months = pd.to_numeric(out.get("months_producing", 0), errors="coerce").fillna(0)
    score_months = np.select([months >= 12, months >= 9, months >= 6, months >= 3, months > 0], [1.0, 0.90, 0.78, 0.60, 0.35], default=0.0)

    f3 = pd.to_numeric(out.get("f3_oil", 0), errors="coerce").fillna(0)
    f6 = pd.to_numeric(out.get("f6_oil", 0), errors="coerce").fillna(0)
    f9 = pd.to_numeric(out.get("f9_oil", 0), errors="coerce").fillna(0)
    f12 = pd.to_numeric(out.get("f12_oil", 0), errors="coerce").fillna(0)

    valid_periods = (f3 > 0).astype(int) + (f6 > 0).astype(int) + (f9 > 0).astype(int) + (f12 > 0).astype(int)
    score_avail = np.select([valid_periods >= 4, valid_periods == 3, valid_periods == 2, valid_periods == 1], [1.0, 0.88, 0.72, 0.52], default=0.0)

    checks = ((f3 > 0) & (f6 > 0)).astype(int) + ((f6 > 0) & (f9 > 0)).astype(int) + ((f9 > 0) & (f12 > 0)).astype(int)
    bad = ((f3 > 0) & (f6 > 0) & (f6 <= f3)).astype(int) + ((f6 > 0) & (f9 > 0) & (f9 <= f6)).astype(int) + ((f9 > 0) & (f12 > 0) & (f12 <= f9)).astype(int)
    checks_safe = pd.Series(checks).replace(0, np.nan)
    score_cons = pd.Series(np.where(checks == 0, 0.70, 1 - (bad / checks_safe) * 0.65), index=out.index).fillna(0.70).clip(0, 1)

    bestp = pd.to_numeric(out.get("best_period_months", 0), errors="coerce").fillna(0)
    score_method = np.select([bestp >= 12, bestp >= 9, bestp >= 6, bestp >= 3], [1.0, 0.90, 0.75, 0.55], default=0.45)

    dpm = float(settings.get("days_per_month", 30.44) or 30.44)
    best_rate = np.select(
        [((months >= 12) & (f12 > 0)), ((months >= 9) & (f9 > 0)), ((months >= 6) & (f6 > 0)), (f3 > 0)],
        [f12 / (12 * dpm), f9 / (9 * dpm), f6 / (6 * dpm), f3 / (3 * dpm)],
        default=np.nan,
    )
    bopd = pd.to_numeric(out.get("current_bopd", 0), errors="coerce").fillna(0)
    ratio = bopd / pd.Series(best_rate, index=out.index).replace(0, np.nan)
    score_plaus = pd.Series(np.select(
        [(bopd <= 0), ratio.between(0.45, 1.25), ratio.between(0.25, 1.75), ratio.between(0.10, 2.50)],
        [0.0, 1.0, 0.80, 0.55],
        default=0.25,
    ), index=out.index).fillna(0.45)

    basin_items = (
        (pd.to_numeric(out.get("Avg Qi BOPD", 0), errors="coerce").fillna(0) > 0).astype(int)
        + (pd.to_numeric(out.get("Di Annual", 0), errors="coerce").fillna(0) > 0).astype(int)
        + (pd.to_numeric(out.get("b exponent", 0), errors="coerce").fillna(0) > 0).astype(int)
    )
    score_basin = basin_items / 3.0

    conf = (
        w.get("Months producing", 0.15) * score_months
        + w.get("Cumulative period availability", 0.20) * score_avail
        + w.get("Cumulative consistency", 0.15) * score_cons
        + w.get("Qi method / best period", 0.15) * score_method
        + w.get("BOPD plausibility", 0.25) * score_plaus
        + w.get("Basin input completeness", 0.10) * score_basin
    ) / wsum

    conf = pd.Series(conf, index=out.index).clip(float(settings.get("confidence_floor", 0.05)), float(settings.get("confidence_cap", 0.95)))
    variance = float(settings.get("min_variance", 0.05)) + (1 - conf) * float(settings.get("variance_scale", 0.90))
    variance = variance.clip(float(settings.get("min_variance", 0.05)), float(settings.get("max_variance", 0.95)))

    out["bbl_bopd_confidence"] = conf
    out["bbl_bopd_variance"] = variance
    out["confidence_grade"] = pd.cut(conf, bins=[-0.01, 0.40, 0.55, 0.70, 0.85, 1.01], labels=["Very Low", "Low", "Moderate", "Moderate-High", "High"]).astype(str)

    notes = []
    for i in out.index:
        row_notes = []
        if months.loc[i] >= 6 and f6.loc[i] <= 0:
            row_notes.append("F6 missing for >=6 months")
        if months.loc[i] >= 9 and f9.loc[i] <= 0:
            row_notes.append("F9 missing for >=9 months")
        if months.loc[i] >= 12 and f12.loc[i] <= 0:
            row_notes.append("F12 missing for >=12 months")
        if bopd.loc[i] <= 0:
            row_notes.append("Current BOPD missing/zero")
        if bad.loc[i] > 0:
            row_notes.append("Cumulative oil not increasing cleanly")
        if not row_notes:
            row_notes.append("BBL/BOPD data looks internally consistent")
        notes.append("; ".join(row_notes))
    out["bbl_bopd_confidence_notes"] = notes
    return out

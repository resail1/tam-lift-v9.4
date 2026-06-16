from __future__ import annotations

import numpy as np
import pandas as pd
from .decline import months_to_threshold, solve_di_to_target, arps_rate
from .lift import stage_from_bopd, recommend_lift_vectorized, stage_transition_info, forecast_lift_method_from_rate


def operator_match_key(value) -> str:
    """Normalize operator names so contact matching is less brittle."""
    import re
    s = str(value or '').upper()
    s = re.sub(r'[^A-Z0-9 ]+', ' ', s)
    remove_words = {'LLC', 'L L C', 'INC', 'INCORPORATED', 'CORP', 'CORPORATION', 'CO', 'COMPANY', 'LP', 'L P', 'LTD', 'LIMITED'}
    parts = [p for p in s.split() if p not in remove_words]
    return ''.join(parts)


def apply_tail_fit(df: pd.DataFrame, settings: dict) -> pd.DataFrame:
    out = df.copy()
    basin = out.get("basin_lookup_key", out.get("basin", "OTHER")).astype(str)
    q = pd.to_numeric(out["current_bopd"], errors="coerce").fillna(0)

    tail_start = float(settings.get("tail_fit_start_bopd", 300.0))
    tail_end = float(settings.get("tail_fit_end_bopd", 50.0))
    min_count = int(settings.get("tail_fit_min_count", 5))
    fallback = float(settings.get("tail_fit_fallback_bopd", 125.0))

    tail_mask = (q <= tail_start) & (q >= tail_end)
    ref = pd.DataFrame({"basin": basin, "q": q, "tail": tail_mask})
    grouped = ref[ref["tail"]].groupby("basin")["q"].agg(["median", "count"]).rename(columns={"median": "tail_reference_bopd", "count": "tail_support_count"})

    out = out.join(grouped, on=basin)
    out["tail_reference_bopd"] = pd.to_numeric(out["tail_reference_bopd"], errors="coerce").fillna(fallback)
    out["tail_support_count"] = pd.to_numeric(out["tail_support_count"], errors="coerce").fillna(0)

    b = pd.to_numeric(out.get("b exponent", settings.get("default_b_factor", 0.9)), errors="coerce").fillna(settings.get("default_b_factor", 0.9))
    tail_di = solve_di_to_target(q, out["tail_reference_bopd"], float(settings.get("tail_fit_target_months", 60.0)), b)

    # If the tail solve is invalid, do NOT allow NaN to wipe out the forecast.
    # This was the cause of blank Single Well DCA charts for some early-life wells.
    basin_di_fallback = pd.to_numeric(out.get("Di Annual", settings.get("default_annual_decline", 0.65)), errors="coerce").fillna(settings.get("default_annual_decline", 0.65))
    tail_di = tail_di.fillna(basin_di_fallback)

    out["tail_fit_di_annual"] = tail_di.clip(float(settings.get("min_annual_decline", 0.05)), float(settings.get("max_annual_decline", 0.95)))
    count_score = (out["tail_support_count"] / max(min_count, 1)).clip(0, 1)
    out["tail_fit_score"] = np.where(out["tail_support_count"] >= min_count, 0.65 + 0.25 * count_score, 0.35 + 0.25 * count_score)
    out["tail_fit_score"] = pd.Series(out["tail_fit_score"], index=out.index).clip(0.05, 0.90)
    return out


def apply_forecast_and_transitions(df: pd.DataFrame, settings: dict, stage_thresholds: pd.DataFrame, lift_rules: pd.DataFrame) -> pd.DataFrame:
    out = df.copy()
    out["current_stage_model_raw"] = stage_from_bopd(out["current_bopd"], stage_thresholds)
    out["current_stage"] = out["current_stage_model_raw"]

    def _stage_order(stage_series: pd.Series) -> pd.Series:
        if "stage_order" in stage_thresholds.columns:
            stage_order_map = dict(zip(stage_thresholds["stage"].astype(str), stage_thresholds["stage_order"]))
            return stage_series.map(stage_order_map).fillna(99).astype(float)
        return pd.Series(99.0, index=stage_series.index)

    out["current_stage_order"] = _stage_order(out["current_stage"])

    method = settings.get("forecast_method", "Modified Arps")
    forecast_months = int(settings.get("forecast_months", 240))
    terminal = float(settings.get("terminal_annual_decline", 0.10))

    basin_di = pd.to_numeric(out.get("Di Annual", settings.get("default_annual_decline", 0.65)), errors="coerce").fillna(settings.get("default_annual_decline", 0.65))
    basin_b = pd.to_numeric(out.get("b exponent", settings.get("default_b_factor", 0.90)), errors="coerce").fillna(settings.get("default_b_factor", 0.90))
    out["basin_di_annual"] = basin_di
    out["b_factor_used"] = basin_b.clip(float(settings.get("min_b_factor", 0.0)), float(settings.get("max_b_factor", 1.5)))

    out = apply_tail_fit(out, settings)

    if bool(settings.get("tail_fit_enabled", True)):
        w = float(settings.get("tail_fit_weight", 0.35))
        out["di_annual_used"] = ((1 - w) * basin_di + w * out["tail_fit_di_annual"]).clip(float(settings.get("min_annual_decline", 0.05)), float(settings.get("max_annual_decline", 0.95)))
    else:
        out["di_annual_used"] = basin_di.clip(float(settings.get("min_annual_decline", 0.05)), float(settings.get("max_annual_decline", 0.95)))

    if str(method).lower() == "tail fit adjusted":
        out["di_annual_used"] = out["tail_fit_di_annual"].fillna(out["di_annual_used"])

    out["di_annual_used"] = pd.to_numeric(out["di_annual_used"], errors="coerce").fillna(basin_di).fillna(settings.get("default_annual_decline", 0.65))
    out["b_factor_used"] = pd.to_numeric(out["b_factor_used"], errors="coerce").fillna(settings.get("default_b_factor", 0.90))

    analysis_date = pd.to_datetime(settings["analysis_date"])
    dpm = float(settings.get("days_per_month", 30.44))
    lead_days = float(settings.get("lead_time_months", 4)) * dpm

    for _, tr in stage_thresholds[stage_thresholds["transition_bopd"] > 0].copy().sort_values("transition_bopd", ascending=False).iterrows():
        threshold = float(tr["transition_bopd"])
        months = months_to_threshold(out["current_bopd"], threshold, out["di_annual_used"], out["b_factor_used"], method, terminal, forecast_months)
        cross_date = analysis_date + pd.to_timedelta(months * dpm, unit="D")
        col_prefix = str(int(threshold))
        out[f"months_to_{col_prefix}_bopd"] = months
        out[f"cross_date_{col_prefix}_bopd"] = cross_date

    out["rolled_forward_stages"] = 0
    out["rolled_from_stage"] = ""
    out["rolled_from_transition_date"] = pd.NaT

    stage_table = stage_thresholds.copy()
    stage_table["_stage_key"] = stage_table["stage"].astype(str).str.upper()
    next_stage_map = dict(zip(stage_table["_stage_key"], stage_table.get("next_stage", pd.Series("", index=stage_table.index)).astype(str)))
    threshold_map = dict(zip(stage_table["_stage_key"], pd.to_numeric(stage_table.get("transition_bopd", np.nan), errors="coerce")))

    def _assign_next_transition():
        stage_key = out["current_stage"].astype(str).str.upper()
        out["next_stage"] = stage_key.map(next_stage_map).fillna("")
        out["next_transition_threshold_bopd"] = pd.to_numeric(stage_key.map(threshold_map), errors="coerce")
        out["months_to_next_transition"] = np.nan
        out["next_transition_date"] = pd.NaT

        valid_thresholds = sorted(out["next_transition_threshold_bopd"].dropna().unique())
        for th in valid_thresholds:
            if th > 0:
                col = f"months_to_{int(th)}_bopd"
                date_col = f"cross_date_{int(th)}_bopd"
                mask = out["next_transition_threshold_bopd"].eq(th)
                if col in out.columns:
                    out.loc[mask, "months_to_next_transition"] = out.loc[mask, col]
                if date_col in out.columns:
                    out.loc[mask, "next_transition_date"] = out.loc[mask, date_col]
        out["lead_alert_date"] = out["next_transition_date"] - pd.to_timedelta(lead_days, unit="D")
        out["days_to_alert"] = (out["lead_alert_date"] - analysis_date).dt.days
        out["days_to_transition"] = (out["next_transition_date"] - analysis_date).dt.days


    grace_days = float(settings.get("past_due_roll_forward_grace_days", 0))
    for _ in range(4):
        _assign_next_transition()
        roll_mask = (
            out["next_transition_date"].notna()
            & out["next_stage"].astype(str).str.len().gt(0)
            & pd.to_numeric(out["days_to_alert"], errors="coerce").lt(-grace_days)
        )
        if not roll_mask.any():
            break
        first_roll = roll_mask & out["rolled_forward_stages"].eq(0)
        out.loc[first_roll, "rolled_from_stage"] = out.loc[first_roll, "current_stage"]
        out.loc[first_roll, "rolled_from_transition_date"] = out.loc[first_roll, "next_transition_date"]
        out.loc[roll_mask, "current_stage"] = out.loc[roll_mask, "next_stage"]
        out.loc[roll_mask, "rolled_forward_stages"] = out.loc[roll_mask, "rolled_forward_stages"] + 1
        out["current_stage_order"] = _stage_order(out["current_stage"])

    _assign_next_transition()
    out["sales_stage_adjusted"] = out["rolled_forward_stages"].gt(0)
    out["stage_adjustment_note"] = np.where(
        out["sales_stage_adjusted"],
        "Prior outreach window was already past; sales stage rolled forward to the next lifecycle bucket and the next future transition is used for alerts.",
        "Current production stage used."
    )

    immediate_days = float(settings.get("immediate_transition_days", 60))
    out["alert_status"] = np.select(
        [
            out["next_transition_date"].isna(),
            pd.to_numeric(out["days_to_transition"], errors="coerce").between(0, immediate_days, inclusive="both"),
            pd.to_numeric(out["days_to_alert"], errors="coerce").between(0, 30, inclusive="both"),
            pd.to_numeric(out["days_to_alert"], errors="coerce").between(31, 90, inclusive="both"),
            out["days_to_alert"].notna(),
        ],
        ["No future transition", "Immediate transition due", "Due within 30 days", "Due within 90 days", "Future"],
        default="No future transition",
    )

    out = recommend_lift_vectorized(out, settings, lift_rules)

    future_rate = pd.to_numeric(out["next_transition_threshold_bopd"], errors="coerce").fillna(0).sub(1).clip(lower=0)
    future_df = pd.DataFrame({
        "current_bopd": future_rate,
        "current_glr": pd.to_numeric(out.get("current_glr", pd.Series(0, index=out.index)), errors="coerce").fillna(0),
    }, index=out.index)
    future_df = recommend_lift_vectorized(future_df, settings, lift_rules)
    out["next_stage_recommended_lift"] = future_df["recommended_lift"].where(future_rate.gt(0), "")
    out["next_stage_equipment_product"] = future_df["equipment_product"].where(future_rate.gt(0), "")
    return out


def apply_economics(df: pd.DataFrame, product_econ: pd.DataFrame, settings: dict, contacts: pd.DataFrame | None = None) -> pd.DataFrame:
    out = df.copy()
    econ = product_econ.copy()
    econ["equipment_product_key"] = econ["equipment_product"].astype(str).str.upper()
    out["equipment_product_key"] = out["equipment_product"].astype(str).str.upper()
    out = out.merge(econ.drop(columns=["lift_method"], errors="ignore"), on="equipment_product_key", how="left", suffixes=("", "_econ"))

    for col in ["monthly_revenue_per_unit", "monthly_unit_cost", "gross_margin_pct", "one_time_unit_cost", "sales_cycle_days"]:
        out[col] = pd.to_numeric(out.get(col, 0), errors="coerce").fillna(0)

    calc_gm = np.where(out["monthly_revenue_per_unit"] > 0, (out["monthly_revenue_per_unit"] - out["monthly_unit_cost"]) / out["monthly_revenue_per_unit"], 0)
    out["gross_margin_pct_used"] = np.where(out["gross_margin_pct"] > 0, out["gross_margin_pct"], calc_gm)
    out["gross_margin_pct_used"] = pd.Series(out["gross_margin_pct_used"], index=out.index).clip(0, 1)

    out["monthly_gross_margin_per_unit"] = (out["monthly_revenue_per_unit"] - out["monthly_unit_cost"]).where(out["monthly_unit_cost"] > 0, out["monthly_revenue_per_unit"] * out["gross_margin_pct_used"])
    out["annual_revenue_per_unit"] = out["monthly_revenue_per_unit"] * 12
    out["annual_gross_margin_per_unit"] = out["monthly_gross_margin_per_unit"] * 12

    out["contact_date"] = out["lead_alert_date"] - pd.to_timedelta(out["sales_cycle_days"].fillna(0), unit="D")
    analysis_date = pd.to_datetime(settings["analysis_date"])
    out["days_to_contact"] = (out["contact_date"] - analysis_date).dt.days

    econ_conf = np.where((out["monthly_revenue_per_unit"] > 0) & (out["gross_margin_pct_used"] > 0), 0.90, np.where(out["monthly_revenue_per_unit"] > 0, 0.60, 0.20))
    forecast_conf = (0.55 * out["tail_fit_score"].fillna(0.35) + 0.45 * (1 - (out["months_to_next_transition"].fillna(999) / max(settings.get("forecast_months", 240), 1)).clip(0, 1))).clip(0.05, 0.95)

    wb = float(settings.get("total_weight_bbl_bopd", 0.50))
    wf = float(settings.get("total_weight_forecast", 0.30))
    we = float(settings.get("total_weight_economics", 0.20))
    wsum = max(wb + wf + we, 1e-9)

    out["forecast_confidence"] = forecast_conf
    out["forecast_confidence_notes"] = np.where(
        out["tail_support_count"].fillna(0) >= float(settings.get("tail_fit_min_count", 5)),
        "Higher forecast confidence: same-basin tail support exists and transition is inside the forecast window.",
        "Lower forecast confidence: limited same-basin tail support and/or transition depends on longer extrapolation. This is a relative score, not certainty."
    )
    out["economics_confidence"] = econ_conf
    out["total_confidence"] = (wb * out["bbl_bopd_confidence"] + wf * forecast_conf + we * econ_conf) / wsum
    out["total_confidence"] = out["total_confidence"].clip(settings.get("confidence_floor", 0.05), settings.get("confidence_cap", 0.95))

    out["total_variance"] = (0.60 * out["bbl_bopd_variance"] + 0.25 * (1 - forecast_conf) + 0.15 * (1 - pd.Series(econ_conf, index=out.index))).clip(settings.get("min_variance", 0.05), settings.get("max_variance", 0.95))

    out["risk_confidence_used"] = pd.to_numeric(out["bbl_bopd_confidence"], errors="coerce").fillna(0)
    out["risk_variance_used"] = pd.to_numeric(out["bbl_bopd_variance"], errors="coerce").fillna(1)

    out["risk_adjusted_annual_gm"] = out["annual_gross_margin_per_unit"] * out["risk_confidence_used"] * (1 - out["risk_variance_used"])
    out["low_gm_case"] = out["annual_gross_margin_per_unit"] * (1 - out["risk_variance_used"])
    out["high_gm_case"] = out["annual_gross_margin_per_unit"] * (1 + out["risk_variance_used"])

    days_contact = pd.to_numeric(out.get("days_to_contact", np.nan), errors="coerce")
    days_alert = pd.to_numeric(out.get("days_to_alert", np.nan), errors="coerce")
    days_transition = pd.to_numeric(out.get("days_to_transition", np.nan), errors="coerce")
    immediate_days = float(settings.get("immediate_transition_days", 60))
    max_alert_days = float(settings.get("max_alert_lookahead_days", 180))

    # Sales alert rule:
    # - 0 or negative days_to_contact means the outreach window is already stale, so it is not an alert by itself.
    # - A stale contact date can still show up only if the actual lift transition is near-term.
    # - Far-future wells stay in the Well Tracker / Operator Account view instead of flooding Alerts.
    positive_contact_window = days_contact.between(1, max_alert_days, inclusive="both")
    immediate_transition_window = days_transition.between(1, immediate_days, inclusive="both")
    min_eol_bopd = float(settings.get("min_end_of_life_bopd_for_alert", 3.0))
    low_eol = out["current_stage"].astype(str).eq("End-of-Life") & pd.to_numeric(out.get("current_bopd", 0), errors="coerce").fillna(0).le(min_eol_bopd)
    out["is_actionable_alert"] = out["next_transition_date"].notna() & (positive_contact_window | immediate_transition_window) & (~low_eol)

    out["alert_sort_days"] = np.where(
        positive_contact_window,
        days_contact,
        np.where(immediate_transition_window, days_transition, np.nan),
    )
    out["alert_timing_reason"] = np.select(
        [
            positive_contact_window,
            immediate_transition_window,
            low_eol,
            days_contact.le(0) & ~immediate_transition_window,
            days_contact.gt(max_alert_days),
        ],
        [
            "future contact window",
            "near-term transition despite stale contact date",
            "low-rate End-of-Life well below alert cutoff",
            "stale contact window; held out of Alerts unless transition is close",
            "future opportunity; outside alert lookahead",
        ],
        default="no future transition",
    )

    urgency = pd.Series(np.select(
        [
            immediate_transition_window,
            days_contact.between(1, 30, inclusive="both"),
            days_contact.between(31, settings.get("urgency_days_high", 90), inclusive="both"),
            days_contact.between(settings.get("urgency_days_high", 90) + 1, settings.get("urgency_days_medium", 180), inclusive="both"),
            days_contact.between(settings.get("urgency_days_medium", 180) + 1, settings.get("urgency_days_future", 365), inclusive="both"),
            days_contact.notna(),
        ],
        [1.00, 0.95, 0.85, 0.65, 0.35, 0.10],
        default=0.0,
    ), index=out.index)

    econ_rank = out["risk_adjusted_annual_gm"].rank(pct=True).fillna(0)
    stage_urgency = out["current_stage"].map({"Initial / Early": 0.4, "Upper Mid-Life": 0.7, "Core Mid-Life": 0.85, "Late-Life": 1.0, "End-of-Life": 0.0}).fillna(0.4)

    pu = float(settings.get("priority_weight_urgency", 0.40))
    pc = float(settings.get("priority_weight_confidence", 0.25))
    pe = float(settings.get("priority_weight_economics", 0.25))
    ps = float(settings.get("priority_weight_stage", 0.10))
    psum = max(pu + pc + pe + ps, 1e-9)

    out["urgency_score"] = urgency
    out["confidence_priority_score"] = out["risk_confidence_used"]
    out["economics_score"] = econ_rank
    out["stage_urgency_score"] = stage_urgency
    out["priority_score"] = 100 * ((pu * urgency + pc * out["risk_confidence_used"] + pe * econ_rank + ps * stage_urgency) / psum)
    out["priority_score"] = out["priority_score"].where(out["is_actionable_alert"], 0)

    out["priority_bucket"] = pd.cut(out["priority_score"], bins=[-1, 35, 55, 75, 101], labels=["Low", "Medium", "High", "Top Priority"]).astype(str)
    out.loc[~out["is_actionable_alert"], "priority_bucket"] = "Not actionable yet"

    def _priority_reason(row):
        if not bool(row.get("is_actionable_alert", False)):
            if row.get("alert_timing_reason") == "low-rate End-of-Life well below alert cutoff":
                return "Low-rate EOL; excluded."
            if row.get("alert_timing_reason") == "future opportunity; outside alert lookahead":
                return "Future; outside window."
            if row.get("alert_timing_reason") == "stale contact window; held out of Alerts unless transition is close":
                return "Stale contact date."
            return "Not actionable."
        parts = []
        dc = row.get("days_to_contact")
        dt = row.get("days_to_transition")
        try:
            dc_f = float(dc)
        except Exception:
            dc_f = np.nan
        try:
            dt_f = float(dt)
        except Exception:
            dt_f = np.nan
        if np.isfinite(dc_f) and dc_f > 0:
            parts.append(f"contact in {dc_f:.0f} days")
        elif np.isfinite(dt_f) and 0 < dt_f <= immediate_days:
            parts.append(f"transition in {dt_f:.0f} days")
        try:
            gm = float(row.get("risk_adjusted_annual_gm", 0) or 0)
            if gm > 0:
                parts.append(f"${gm:,.0f} risk-adj. GM")
        except Exception:
            pass
        try:
            conf = float(row.get("risk_confidence_used", 0) or 0)
            parts.append(f"{conf:.0%} BOPD confidence")
        except Exception:
            pass
        stg = str(row.get("current_stage", "") or "")
        nxt = str(row.get("next_stage", "") or "")
        if stg and nxt:
            parts.append(f"{stg} → {nxt}")
        return "; ".join(parts[:3]) + "."

    out["priority_reason"] = out.apply(_priority_reason, axis=1)
    return out


def build_alerts(df: pd.DataFrame, contacts: pd.DataFrame) -> pd.DataFrame:
    if df.empty:
        return pd.DataFrame()
    if "is_actionable_alert" in df.columns:
        alerts = df[df["is_actionable_alert"].fillna(False)].copy()
    else:
        alerts = df[df["next_transition_date"].notna()].copy()
    if alerts.empty:
        return alerts

    contacts2 = contacts.copy()
    op_col = None
    if not contacts2.empty:
        if "operator" in contacts2.columns:
            op_col = "operator"
        elif "ENVOperator" in contacts2.columns:
            op_col = "ENVOperator"
    contact_cols = ["contact_name", "first_name", "last_name", "title", "job_title", "email", "phone", "phone_number", "mobile_phone", "office_phone", "linkedin", "owner", "contact_owner", "brand", "create_date", "notes"]
    if op_col:
        contacts2["operator_key"] = contacts2[op_col].apply(operator_match_key)
        detail_score = pd.Series(0, index=contacts2.index, dtype="int64")
        for c in ["contact_name", "email", "phone", "mobile_phone", "office_phone"]:
            if c in contacts2.columns:
                detail_score += contacts2[c].astype(str).str.len().gt(0).astype(int)
        contacts2["_detail_score"] = detail_score
        contacts2 = contacts2.sort_values("_detail_score", ascending=False).drop_duplicates("operator_key", keep="first")
        alerts["operator_key"] = alerts["operator"].apply(operator_match_key)
        merge_cols = ["operator_key"] + [c for c in contact_cols if c in contacts2.columns]
        alerts = alerts.merge(contacts2[merge_cols], on="operator_key", how="left")
    else:
        for c in contact_cols:
            alerts[c] = ""

    # Primary sales sort: smallest actionable timing first. 0/negative contact days are not considered valid contact timing;
    # if the transition is immediate, alert_sort_days falls back to days_to_transition.
    alerts["_sort_alert_days"] = pd.to_numeric(alerts.get("alert_sort_days", np.nan), errors="coerce").replace(0, np.nan).fillna(999999)
    alerts["_sort_transition"] = pd.to_numeric(alerts.get("days_to_transition", np.nan), errors="coerce").fillna(999999)
    alerts["_sort_bopd"] = pd.to_numeric(alerts.get("current_bopd", 0), errors="coerce").fillna(0)
    alerts["_sort_priority"] = pd.to_numeric(alerts.get("priority_score", 0), errors="coerce").fillna(0)
    alerts = alerts.sort_values(["_sort_alert_days", "_sort_transition", "_sort_priority", "_sort_bopd"], ascending=[True, True, False, False]).drop(columns=["_sort_alert_days", "_sort_transition", "_sort_bopd", "_sort_priority"], errors="ignore")

    cols = [
        "priority_bucket", "priority_score", "alert_status",
        "contact_date", "lead_alert_date", "next_transition_date", "days_to_contact", "days_to_alert", "days_to_transition",
        "well_name", "api", "operator", "basin", "current_bopd", "current_stage_model_raw", "current_stage",
        "next_stage", "next_transition_threshold_bopd",
        "recommended_lift", "equipment_product", "next_stage_recommended_lift", "next_stage_equipment_product",
        "annual_revenue_per_unit", "annual_gross_margin_per_unit", "risk_adjusted_annual_gm", "risk_confidence_used", "risk_variance_used",
        "bbl_bopd_confidence", "bbl_bopd_variance", "forecast_confidence", "economics_confidence", "total_confidence", "total_variance",
        "urgency_score", "confidence_priority_score", "economics_score", "stage_urgency_score",
        "confidence_grade", "tail_support_count", "tail_reference_bopd", "tail_fit_score",
        "contact_name", "first_name", "last_name", "title", "job_title", "email", "phone", "phone_number", "mobile_phone", "office_phone", "linkedin", "owner", "contact_owner", "brand", "create_date", "notes",
        "priority_reason", "forecast_confidence_notes", "bbl_bopd_confidence_notes",
    ]
    return alerts[[c for c in cols if c in alerts.columns]]


def build_operator_tam(df: pd.DataFrame) -> pd.DataFrame:
    if df.empty:
        return pd.DataFrame()
    group = df.groupby("operator", dropna=False).agg(
        wells=("api", "count"),
        alert_wells=("next_transition_date", lambda x: x.notna().sum()),
        annual_revenue=("annual_revenue_per_unit", "sum"),
        annual_gm=("annual_gross_margin_per_unit", "sum"),
        risk_adjusted_annual_gm=("risk_adjusted_annual_gm", "sum"),
        avg_bopd_confidence_used=("risk_confidence_used", "mean"),
        avg_bopd_variance_used=("risk_variance_used", "mean"),
        avg_total_confidence_info=("total_confidence", "mean"),
        avg_current_bopd=("current_bopd", "mean"),
    ).reset_index()
    return group.sort_values("risk_adjusted_annual_gm", ascending=False)


def _safe_float(value, fallback):
    try:
        value = float(value)
        if np.isfinite(value):
            return value
    except Exception:
        pass
    return float(fallback)


def forecast_for_single_well(row, settings, method=None, di=None, b=None, terminal=None, forecast_months=None):
    months = np.arange(0, int(forecast_months or settings.get("forecast_months", 240)) + 1)

    q0 = _safe_float(row.get("current_bopd", np.nan), 0.0)
    di_used = _safe_float(di if di is not None else row.get("di_annual_used", np.nan), settings.get("default_annual_decline", 0.65))
    b_used = _safe_float(b if b is not None else row.get("b_factor_used", np.nan), settings.get("default_b_factor", 0.90))
    terminal_used = _safe_float(terminal if terminal is not None else settings.get("terminal_annual_decline", 0.10), 0.10)

    q = arps_rate(
        q0,
        months,
        di_used,
        b_used,
        method or settings.get("forecast_method", "Modified Arps"),
        terminal_used,
        bool(settings.get("allow_growth_forecast", False)),
    )
    q = np.nan_to_num(q, nan=0.0, posinf=0.0, neginf=0.0)

    dpm = float(settings.get("days_per_month", 30.44))
    dates = pd.to_datetime(settings["analysis_date"]) + pd.to_timedelta(months * dpm, unit="D")

    current_glr = _safe_float(row.get("current_glr", np.nan), settings.get("default_initial_glr", 1200.0))
    final_glr = _safe_float(settings.get("default_final_glr", 300.0), 300.0)
    glr = np.linspace(current_glr, final_glr, len(months))

    override_wc = row.get("chart_water_cut_override", np.nan)
    if pd.notna(override_wc):
        wc = _safe_float(override_wc, settings.get("missing_water_cut_assumption", 0.20))
    else:
        wc = _safe_float(row.get("current_water_cut", np.nan), 0.0)
        water_available = bool(row.get("water_data_available", False))
        if (not water_available) and wc <= 0:
            wc = _safe_float(settings.get("missing_water_cut_assumption", 0.20), 0.20)
    wc = min(max(wc, 0.0), 0.95)
    water_bwpd = np.where(wc < 0.95, q * wc / max(1 - wc, 1e-6), 0.0)
    liquid_blpd = q + water_bwpd
    gas_mcfd = q * glr / 1000.0

    oil_revenue_day = q * float(settings.get("oil_price", 0.0))
    gas_revenue_day = gas_mcfd * float(settings.get("gas_price", 0.0))
    operating_cost_day = liquid_blpd * float(settings.get("operating_cost_per_bbl", 0.0))
    net_revenue_day = oil_revenue_day + gas_revenue_day - operating_cost_day

    lift_methods = []
    equipment_products = []
    for rate, future_glr in zip(q, glr):
        lift_method, product = forecast_lift_method_from_rate(rate, future_glr, settings, settings.get("_lift_rules_for_single_well", pd.DataFrame()))
        lift_methods.append(lift_method)
        equipment_products.append(product)

    return pd.DataFrame({
        "month": months,
        "date": dates,
        "forecast_bopd": q,
        "forecast_gas_mcfd": gas_mcfd,
        "forecast_water_bwpd": water_bwpd,
        "forecast_liquid_blpd": liquid_blpd,
        "forecast_glr_scf_bbl": glr,
        "oil_revenue_per_day": oil_revenue_day,
        "gas_revenue_per_day": gas_revenue_day,
        "operating_cost_per_day": operating_cost_day,
        "net_revenue_per_day": net_revenue_day,
        "forecast_cum_oil_bbl": np.nancumsum(q * dpm),
        "forecast_cum_gas_mcf": np.nancumsum(gas_mcfd * dpm),
        "forecast_cum_water_bbl": np.nancumsum(water_bwpd * dpm),
        "lift_method": lift_methods,
        "equipment_product": equipment_products,
    })

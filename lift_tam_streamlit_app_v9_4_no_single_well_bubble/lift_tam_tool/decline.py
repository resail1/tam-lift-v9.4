from __future__ import annotations

import numpy as np
import pandas as pd


def arps_rate(current_q, delta_months, di_annual, b_factor, method="Modified Arps", terminal_annual_decline=0.10, allow_growth=False):
    q0 = np.asarray(current_q, dtype=float)
    t_years = np.asarray(delta_months, dtype=float) / 12.0
    di = np.asarray(di_annual, dtype=float)
    b = np.asarray(b_factor, dtype=float)
    terminal = np.asarray(terminal_annual_decline, dtype=float)

    di = np.clip(di, -0.99 if allow_growth else 0.0, 0.99)
    terminal = np.clip(terminal, 0.0, 0.99)

    m = (method or "Modified Arps").lower()
    if m in ["auto arps", "tail fit adjusted"]:
        m = "modified arps"
    if m == "fallback decline":
        m = "exponential"

    if m == "exponential":
        q = q0 * np.exp(-di * t_years)
    elif m == "harmonic":
        denom = 1 + di * t_years
        q = np.where(denom > 0, q0 / denom, np.nan)
    elif m == "hyperbolic":
        denom = 1 + b * di * t_years
        q = np.where((denom > 0) & (b > 0), q0 / np.power(denom, 1 / np.maximum(b, 1e-9)), q0 * np.exp(-di * t_years))
    elif m == "modified arps":
        q = modified_arps_rate(q0, t_years, di, b, terminal)
    else:
        q = q0 * np.exp(-di * t_years)

    if not allow_growth:
        q = np.where(t_years > 0, np.minimum(q, q0), q)
    return np.where((q > 0) & np.isfinite(q), q, np.nan)


def modified_arps_rate(q0, t_years, di, b, terminal):
    b_safe = np.maximum(b, 1e-9)
    exp_q = q0 * np.exp(-di * t_years)

    terminal_valid = (terminal > 0) & (terminal < di) & (b > 1e-6)
    t_switch = np.where(terminal_valid, (di / terminal - 1.0) / (b_safe * di), np.inf)

    denom = 1 + b_safe * di * t_years
    hyper_q = np.where(denom > 0, q0 / np.power(denom, 1 / b_safe), np.nan)

    denom_switch = 1 + b_safe * di * t_switch
    q_switch = np.where(denom_switch > 0, q0 / np.power(denom_switch, 1 / b_safe), np.nan)
    terminal_q = q_switch * np.exp(-terminal * (t_years - t_switch))

    return np.where(b <= 1e-6, exp_q, np.where(t_years <= t_switch, hyper_q, terminal_q))


def solve_di_to_target(current_q, target_q, target_months, b_factor, method="Modified Arps"):
    q0 = pd.to_numeric(pd.Series(current_q), errors="coerce")
    qt = pd.to_numeric(pd.Series(target_q), errors="coerce").reindex(q0.index)
    b = pd.to_numeric(pd.Series(b_factor), errors="coerce").reindex(q0.index).fillna(0.0)
    t_years = max(float(target_months) / 12.0, 1e-6)

    out = pd.Series(np.nan, index=q0.index, dtype=float)
    valid = (q0 > qt) & (qt > 0) & (q0 > 0)
    b_safe = b.clip(lower=1e-9)

    exp_di = np.log(q0 / qt) / t_years
    hyp_di = (((q0 / qt) ** b_safe) - 1.0) / (b_safe * t_years)
    out.loc[valid] = np.where(b.loc[valid] <= 1e-6, exp_di.loc[valid], hyp_di.loc[valid])
    return out.replace([np.inf, -np.inf], np.nan)


def months_to_threshold(current_q, threshold_q, di_annual, b_factor, method, terminal_annual_decline=0.10, forecast_months=240):
    q0 = pd.to_numeric(pd.Series(current_q), errors="coerce")
    di = pd.to_numeric(pd.Series(di_annual), errors="coerce").reindex(q0.index)
    b = pd.to_numeric(pd.Series(b_factor), errors="coerce").reindex(q0.index)
    term = pd.to_numeric(pd.Series(terminal_annual_decline), errors="coerce").reindex(q0.index)

    out = pd.Series(np.nan, index=q0.index, dtype=float)
    valid = (q0 > threshold_q) & (threshold_q > 0) & (di > 0)

    m = (method or "Modified Arps").lower()
    if m in ["auto arps", "modified arps", "tail fit adjusted"]:
        b_safe = b.clip(lower=1e-9)
        terminal_valid = (term > 0) & (term < di) & (b > 1e-6)
        t_switch_years = pd.Series(np.inf, index=q0.index)
        t_switch_years.loc[terminal_valid] = ((di / term - 1.0) / (b_safe * di)).loc[terminal_valid]
        q_switch = q0 / ((1 + b_safe * di * t_switch_years) ** (1 / b_safe))
        q_switch = q_switch.replace([np.inf, -np.inf], np.nan)

        before_switch = valid & ((q_switch.isna()) | (threshold_q >= q_switch))
        out.loc[before_switch] = (((q0 / threshold_q) ** b_safe - 1) / (b_safe * di) * 12).loc[before_switch]

        after_switch = valid & (~before_switch) & terminal_valid
        out.loc[after_switch] = ((t_switch_years + np.log(q_switch / threshold_q) / term) * 12).loc[after_switch]
    elif m == "hyperbolic":
        b_safe = b.clip(lower=1e-9)
        out.loc[valid] = (((q0 / threshold_q) ** b_safe - 1) / (b_safe * di) * 12).loc[valid]
    elif m == "harmonic":
        out.loc[valid] = ((q0 / threshold_q - 1) / di * 12).loc[valid]
    else:
        out.loc[valid] = (np.log(q0 / threshold_q) / di * 12).loc[valid]

    return out.where((out >= 0) & (out <= forecast_months), np.nan)


def cumulative_from_rate(rate, days_per_month=30.44):
    return np.nancumsum(np.nan_to_num(rate, nan=0.0) * days_per_month)


def estimate_current_bopd_from_cum(cum_oil, period_months, months_producing, di_annual, b_factor, days_per_month=30.44):
    if cum_oil is None or cum_oil <= 0 or period_months <= 0 or days_per_month <= 0:
        return np.nan, np.nan
    avg_rate = cum_oil / (period_months * days_per_month)
    di_monthly = max(float(di_annual), 0) / 12.0
    midpoint = period_months / 2.0
    b = max(float(b_factor), 0.0)
    if b <= 1e-9:
        qi = avg_rate * np.exp(di_monthly * midpoint)
        q_now = qi * np.exp(-di_monthly * months_producing)
    else:
        qi = avg_rate * ((1 + b * di_monthly * midpoint) ** (1 / b))
        q_now = qi / ((1 + b * di_monthly * months_producing) ** (1 / b))
    return qi, q_now

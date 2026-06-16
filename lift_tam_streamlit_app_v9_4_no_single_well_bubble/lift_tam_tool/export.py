from __future__ import annotations
from io import BytesIO
import re
import numpy as np
import pandas as pd

from .decline import months_to_threshold


def export_workbook(well_tracker, alerts, operator_tam, settings, basin_reference, stage_thresholds, lift_rules, product_economics, contacts) -> bytes:
    output = BytesIO()
    with pd.ExcelWriter(output, engine="xlsxwriter", datetime_format="m/d/yyyy") as writer:
        settings_vertical = pd.DataFrame({"Assumption": list(settings.keys()), "Value": list(settings.values())})
        sheets = {
            "Well_Tracker": well_tracker,
            "Alerts": alerts,
            "Operator_TAM": operator_tam,
            "Settings": settings_vertical,
            "Basin_Reference": basin_reference,
            "Stage_Thresholds": stage_thresholds,
            "Lift_Rules": lift_rules,
            "Product_Economics": product_economics,
            "Contacts": contacts,
        }
        for name, df in sheets.items():
            df.to_excel(writer, sheet_name=name, index=False)

        workbook = writer.book
        header_fmt = workbook.add_format({"bold": True, "bg_color": "#1F4E79", "font_color": "white", "border": 1})
        pct_fmt = workbook.add_format({"num_format": "0.00%"})
        money_fmt = workbook.add_format({"num_format": "$#,##0"})
        date_fmt = workbook.add_format({"num_format": "m/d/yyyy"})
        for sheet_name, df in sheets.items():
            ws = writer.sheets[sheet_name]
            ws.freeze_panes(1, 0)
            ws.autofilter(0, 0, max(len(df), 1), max(len(df.columns) - 1, 0))
            for col_num, value in enumerate(df.columns):
                ws.write(0, col_num, value, header_fmt)
                width = min(max(len(str(value)) + 2, 12), 36)
                low = str(value).lower()
                fmt = None
                if "date" in low:
                    fmt = date_fmt
                elif "confidence" in low or "variance" in low or "pct" in low:
                    fmt = pct_fmt
                elif "gm" in low or "revenue" in low or "cost" in low or "tam" in low:
                    fmt = money_fmt
                ws.set_column(col_num, col_num, width, fmt)
    return output.getvalue()


def _operator_key(value) -> str:
    s = str(value or '').upper()
    s = re.sub(r'[^A-Z0-9 ]+', ' ', s)
    remove_words = {'LLC', 'L L C', 'INC', 'INCORPORATED', 'CORP', 'CORPORATION', 'CO', 'COMPANY', 'LP', 'L P', 'LTD', 'LIMITED'}
    parts = [p for p in s.split() if p not in remove_words]
    return ''.join(parts)


def _sort_sales_table(df: pd.DataFrame) -> pd.DataFrame:
    if df is None or df.empty:
        return pd.DataFrame()
    out = df.copy()
    out["_sort_transition"] = pd.to_numeric(out.get("days_to_transition", np.nan), errors="coerce").replace(0, np.nan).fillna(999999)
    out["_sort_contact"] = pd.to_numeric(out.get("alert_sort_days", out.get("days_to_contact", np.nan)), errors="coerce").replace(0, np.nan).fillna(999999)
    out["_sort_bopd"] = pd.to_numeric(out.get("current_bopd", 0), errors="coerce").fillna(0)
    out["_sort_gm"] = pd.to_numeric(out.get("risk_adjusted_annual_gm", 0), errors="coerce").fillna(0)
    return out.sort_values(["_sort_transition", "_sort_contact", "_sort_bopd", "_sort_gm"], ascending=[True, True, False, False]).drop(columns=["_sort_transition", "_sort_contact", "_sort_bopd", "_sort_gm"], errors="ignore")


def _forecast_comparison_table(wt: pd.DataFrame, settings: dict, max_rows: int = 40) -> pd.DataFrame:
    if wt is None or wt.empty:
        return pd.DataFrame()
    top = _sort_sales_table(wt).head(max_rows).copy()
    if top.empty:
        return pd.DataFrame()

    q = pd.to_numeric(top.get("current_bopd", 0), errors="coerce").fillna(0)
    th = pd.to_numeric(top.get("next_transition_threshold_bopd", np.nan), errors="coerce")
    di = pd.to_numeric(top.get("di_annual_used", settings.get("default_annual_decline", 0.65)), errors="coerce").fillna(settings.get("default_annual_decline", 0.65))
    b = pd.to_numeric(top.get("b_factor_used", settings.get("default_b_factor", 0.9)), errors="coerce").fillna(settings.get("default_b_factor", 0.9))
    terminal = float(settings.get("terminal_annual_decline", 0.10))
    horizon = int(settings.get("forecast_months", 240))

    exp_m = months_to_threshold(q, th, di, 0.0, "Exponential", terminal, horizon)
    harm_m = months_to_threshold(q, th, di, 1.0, "Harmonic", terminal, horizon)
    mod_m = months_to_threshold(q, th, di, b, "Modified Arps", terminal, horizon)

    return pd.DataFrame({
        "basin": top.get("basin", ""),
        "well_name": top.get("well_name", ""),
        "api": top.get("api", ""),
        "current_bopd": q,
        "current_stage": top.get("current_stage", ""),
        "next_stage": top.get("next_stage", ""),
        "current_equipment": top.get("equipment_product", ""),
        "next_equipment": top.get("next_stage_equipment_product", ""),
        "model_days_to_transition": pd.to_numeric(top.get("days_to_transition", np.nan), errors="coerce"),
        "model_months_to_transition": pd.to_numeric(top.get("months_to_next_transition", np.nan), errors="coerce"),
        "exponential_months_to_change": exp_m,
        "harmonic_months_to_change": harm_m,
        "modified_arps_months_to_change": mod_m,
        "average_model_months_to_change": pd.concat([pd.Series(exp_m), pd.Series(harm_m), pd.Series(mod_m)], axis=1).mean(axis=1),
        "bopd_confidence": top.get("bbl_bopd_confidence", np.nan),
        "risk_adjusted_annual_gm": top.get("risk_adjusted_annual_gm", np.nan),
    })


def export_sales_package_for_operator(well_tracker, alerts, contacts, operator, settings) -> bytes:
    output = BytesIO()
    operator = str(operator or "").strip()
    op_key = _operator_key(operator)

    wt = well_tracker.copy() if isinstance(well_tracker, pd.DataFrame) else pd.DataFrame()
    al = alerts.copy() if isinstance(alerts, pd.DataFrame) else pd.DataFrame()
    ct = contacts.copy() if isinstance(contacts, pd.DataFrame) else pd.DataFrame()

    if not wt.empty and "operator" in wt.columns:
        wt_keys = wt["operator"].apply(_operator_key)
        if (wt_keys == op_key).any():
            wt = wt[wt_keys == op_key].copy()
    if not al.empty and "operator" in al.columns:
        al_keys = al["operator"].apply(_operator_key)
        if (al_keys == op_key).any():
            al = al[al_keys == op_key].copy()
    if not ct.empty:
        op_col = "operator" if "operator" in ct.columns else ("company_name" if "company_name" in ct.columns else None)
        if op_col:
            ct = ct[ct[op_col].apply(_operator_key) == op_key].copy()

    if not wt.empty and "current_stage" in wt.columns and "current_bopd" in wt.columns:
        wt = wt[~((wt["current_stage"].astype(str) == "End-of-Life") & (pd.to_numeric(wt["current_bopd"], errors="coerce").fillna(0) <= float(settings.get("min_end_of_life_bopd_for_alert", 3.0))))].copy()

    wt = _sort_sales_table(wt)
    al = _sort_sales_table(al)

    top_cols = [
        "basin", "well_name", "api", "current_bopd", "current_glr", "current_water_cut",
        "current_stage", "next_stage", "days_to_transition", "next_transition_date",
        "contact_date", "alert_sort_days", "recommended_lift", "equipment_product",
        "next_stage_recommended_lift", "next_stage_equipment_product",
        "risk_adjusted_annual_gm", "annual_gross_margin_per_unit",
        "bbl_bopd_confidence", "forecast_confidence", "priority_bucket",
        "county", "state", "latitude", "longitude", "priority_reason",
    ]
    alert_cols = [c for c in top_cols + ["contact_name", "email", "phone", "owner", "contact_owner", "notes"] if c in al.columns]
    top_cols = [c for c in top_cols if c in wt.columns]
    contact_cols = [c for c in ["operator", "company_name", "contact_name", "job_title", "title", "email", "phone", "mobile_phone", "office_phone", "owner", "contact_owner", "brand", "linkedin", "notes"] if c in ct.columns]
    forecast_df = _forecast_comparison_table(wt, settings, max_rows=40)
    assumptions_vertical = pd.DataFrame({"Assumption": list(settings.keys()), "Value": list(settings.values())})

    summary = pd.DataFrame([
        {"Metric": "Operator", "Value": operator if operator else "Selected operator"},
        {"Metric": "Modeled wells", "Value": len(wt)},
        {"Metric": "Actionable alert wells", "Value": len(al)},
        {"Metric": "Wells within 90 days of lift transition", "Value": int(pd.to_numeric(wt.get("days_to_transition", pd.Series(dtype=float)), errors="coerce").between(1, 90).sum()) if not wt.empty else 0},
        {"Metric": "Risk-adjusted annual GM", "Value": float(pd.to_numeric(wt.get("risk_adjusted_annual_gm", pd.Series(dtype=float)), errors="coerce").fillna(0).sum()) if not wt.empty else 0},
        {"Metric": "Average current BOPD", "Value": float(pd.to_numeric(wt.get("current_bopd", pd.Series(dtype=float)), errors="coerce").mean()) if not wt.empty else 0},
        {"Metric": "Average BOPD confidence", "Value": float(pd.to_numeric(wt.get("bbl_bopd_confidence", pd.Series(dtype=float)), errors="coerce").mean()) if not wt.empty else 0},
        {"Metric": "Oil price used", "Value": settings.get("oil_price", "") if isinstance(settings, dict) else ""},
        {"Metric": "Gas price used", "Value": settings.get("gas_price", "") if isinstance(settings, dict) else ""},
    ])

    with pd.ExcelWriter(output, engine="xlsxwriter", datetime_format="m/d/yyyy") as writer:
        summary.to_excel(writer, sheet_name="Summary", index=False, startrow=4)
        wt[top_cols].head(200).to_excel(writer, sheet_name="Top_Wells", index=False)
        al[alert_cols].head(150).to_excel(writer, sheet_name="Top_Alerts", index=False)
        forecast_df.to_excel(writer, sheet_name="Forecast_Comparison", index=False)
        if contact_cols:
            ct[contact_cols].to_excel(writer, sheet_name="Contacts", index=False)
        assumptions_vertical.to_excel(writer, sheet_name="Assumptions", index=False)

        workbook = writer.book
        header_fmt = workbook.add_format({"bold": True, "bg_color": "#0b3a75", "font_color": "white", "border": 1})
        money_fmt = workbook.add_format({"num_format": "$#,##0"})
        pct_fmt = workbook.add_format({"num_format": "0.00%"})
        date_fmt = workbook.add_format({"num_format": "m/d/yyyy"})
        int_fmt = workbook.add_format({"num_format": "#,##0"})
        title_fmt = workbook.add_format({"bold": True, "font_size": 16, "font_color": "#0b3a75"})

        sheet_map = {
            "Summary": summary,
            "Top_Wells": wt[top_cols].head(200),
            "Top_Alerts": al[alert_cols].head(150),
            "Forecast_Comparison": forecast_df,
            "Contacts": ct[contact_cols] if contact_cols else pd.DataFrame(),
            "Assumptions": assumptions_vertical,
        }

        if "Summary" in writer.sheets:
            ws = writer.sheets["Summary"]
            ws.write("A1", f"{operator} Sales Summary", title_fmt)
            ws.write("A2", "Start with closest transition dates, then highest BOPD and risk-adjusted GM.")
            ws.write("A4", "Account Metrics", title_fmt)
            ws.set_column(0, 0, 34)
            ws.set_column(1, 1, 30)

        for sheet_name, df in sheet_map.items():
            if sheet_name not in writer.sheets:
                continue
            ws = writer.sheets[sheet_name]
            header_row = 4 if sheet_name == "Summary" else 0
            ws.freeze_panes(header_row + 1, 0)
            ws.autofilter(header_row, 0, header_row + max(len(df), 1), max(len(df.columns) - 1, 0))
            for col_num, value in enumerate(df.columns):
                ws.write(header_row, col_num, value, header_fmt)
                width = min(max(len(str(value)) + 4, 12), 36)
                low = str(value).lower()
                fmt = None
                if "date" in low:
                    fmt = date_fmt
                elif "confidence" in low or "variance" in low or "cut" in low:
                    fmt = pct_fmt
                elif "gm" in low or "revenue" in low or "cost" in low or "price" in low:
                    fmt = money_fmt
                elif "days" in low or "months" in low or "bopd" in low:
                    fmt = int_fmt
                ws.set_column(col_num, col_num, width, fmt)

        if not forecast_df.empty and "Forecast_Comparison" in writer.sheets:
            ws = writer.sheets["Forecast_Comparison"]
            chart = workbook.add_chart({"type": "line"})
            headers = list(forecast_df.columns)
            cat_col = headers.index("well_name") if "well_name" in headers else 1
            for col_name in ["model_months_to_transition", "exponential_months_to_change", "harmonic_months_to_change", "modified_arps_months_to_change", "average_model_months_to_change"]:
                if col_name in headers:
                    c = headers.index(col_name)
                    chart.add_series({
                        "name": ["Forecast_Comparison", 0, c],
                        "categories": ["Forecast_Comparison", 1, cat_col, min(len(forecast_df), 20), cat_col],
                        "values": ["Forecast_Comparison", 1, c, min(len(forecast_df), 20), c],
                    })
            chart.set_title({"name": "Top wells: estimated months to artificial-lift change"})
            chart.set_y_axis({"name": "Months"})
            chart.set_x_axis({"name": "Well"})
            chart.set_legend({"position": "bottom"})
            ws.insert_chart("R2", chart, {"x_scale": 1.4, "y_scale": 1.2})

    return output.getvalue()

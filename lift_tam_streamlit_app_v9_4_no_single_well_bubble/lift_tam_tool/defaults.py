from __future__ import annotations

from datetime import date
import pandas as pd


def default_settings() -> dict:
    return {
        "analysis_date": date.today(),
        "days_per_month": 30.44,
        "forecast_months": 240,
        "lead_time_months": 4.0,
        "forecast_method": "Hyperbolic",
        "allow_growth_forecast": False,

        # Default DCA values are fallbacks only. Basin_Reference overrides these by basin.
        "default_annual_decline": 0.65,
        "min_annual_decline": 0.05,
        "max_annual_decline": 0.95,
        "default_b_factor": 0.70,
        "min_b_factor": 0.00,
        "max_b_factor": 1.50,
        "terminal_annual_decline": 0.10,
        "abandonment_rate_bopd": 50.0,

        # Tail fit
        "tail_fit_enabled": False,
        "tail_fit_weight": 0.35,
        "tail_fit_target_months": 60.0,
        "tail_fit_start_bopd": 300.0,
        "tail_fit_end_bopd": 50.0,
        "tail_fit_min_count": 5,
        "tail_fit_fallback_bopd": 125.0,

        # Pricing / economics
        "oil_price": 85.0,
        "gas_price": 2.50,
        "operating_cost_per_bbl": 6.00,
        "required_margin_per_bbl": 20.00,
        "use_live_prices_on_start": True,
        "scenario_case": "Base",
        "missing_water_cut_assumption": 0.20,

        # Alert handling
        "past_due_roll_forward_grace_days": 0,
        "immediate_transition_days": 60,
        "max_alert_lookahead_days": 180,
        "min_end_of_life_bopd_for_alert": 3.0,

        # Confidence and variance
        "confidence_cap": 0.95,
        "confidence_floor": 0.05,
        "min_variance": 0.05,
        "max_variance": 0.95,
        "variance_scale": 0.90,
        "backtest_min_actual_bopd": 50.0,
        "backtest_cap_percent_error": 3.0,

        # Total confidence weights
        "total_weight_bbl_bopd": 0.45,
        "total_weight_forecast": 0.25,
        "total_weight_economics": 0.20,

        # Priority
        "urgency_days_high": 90,
        "urgency_days_medium": 180,
        "urgency_days_future": 365,
        "priority_weight_urgency": 0.40,
        "priority_weight_confidence": 0.25,
        "priority_weight_economics": 0.25,
        "priority_weight_stage": 0.10,

        # GLR profile
        "glr_profile_mode": "Linear from current to final",
        "default_initial_glr": 1200.0,
        "default_final_glr": 300.0,
    }


def default_stage_thresholds() -> pd.DataFrame:
    # min_bopd = current stage rule.
    # transition_bopd = next downward threshold.
    # current stage should move Initial/Early -> Upper -> Core -> Late -> End, never backwards.
    return pd.DataFrame(
        [
            {"stage_order": 1, "stage": "Initial / Early", "min_bopd": 1500.0, "max_bopd": 999999.0, "next_stage": "Upper Mid-Life", "transition_bopd": 1500.0},
            {"stage_order": 2, "stage": "Upper Mid-Life", "min_bopd": 1000.0, "max_bopd": 1500.0, "next_stage": "Core Mid-Life", "transition_bopd": 1000.0},
            {"stage_order": 3, "stage": "Core Mid-Life", "min_bopd": 300.0, "max_bopd": 1000.0, "next_stage": "Late-Life", "transition_bopd": 300.0},
            {"stage_order": 4, "stage": "Late-Life", "min_bopd": 50.0, "max_bopd": 300.0, "next_stage": "End-of-Life", "transition_bopd": 50.0},
            {"stage_order": 5, "stage": "End-of-Life", "min_bopd": 0.0, "max_bopd": 50.0, "next_stage": "", "transition_bopd": 0.0},
        ]
    )


def default_lift_rules() -> pd.DataFrame:
    # Lift rules are intentionally aligned close to the stage thresholds.
    # The BOPD range decides the lifecycle bucket, while GLR and margin refine the equipment recommendation.
    return pd.DataFrame(
        [
            {"rule_name": "ESP", "min_bopd": 1500.0, "max_bopd": 999999.0, "min_glr": 0.0, "max_glr": 1500.0, "min_margin_per_bbl": 25.0, "recommended_lift": "ESP", "equipment_product": "ESP System", "priority_rank": 1},
            {"rule_name": "ESP or HPGL", "min_bopd": 1500.0, "max_bopd": 999999.0, "min_glr": 1500.0, "max_glr": 999999.0, "min_margin_per_bbl": 20.0, "recommended_lift": "ESP or HPGL", "equipment_product": "HPGL Booster", "priority_rank": 2},
            {"rule_name": "HPGL", "min_bopd": 1000.0, "max_bopd": 1500.0, "min_glr": 600.0, "max_glr": 999999.0, "min_margin_per_bbl": 20.0, "recommended_lift": "HPGL", "equipment_product": "HPGL Booster", "priority_rank": 3},
            {"rule_name": "Conventional Gas Lift", "min_bopd": 500.0, "max_bopd": 1000.0, "min_glr": 400.0, "max_glr": 999999.0, "min_margin_per_bbl": 12.0, "recommended_lift": "Conventional Gas Lift", "equipment_product": "Gas Lift System", "priority_rank": 4},
            {"rule_name": "Gas Lift or HPGL", "min_bopd": 300.0, "max_bopd": 500.0, "min_glr": 400.0, "max_glr": 999999.0, "min_margin_per_bbl": 12.0, "recommended_lift": "Gas Lift or HPGL", "equipment_product": "Gas Lift System", "priority_rank": 5},
            {"rule_name": "Plunger Lift", "min_bopd": 0.0, "max_bopd": 300.0, "min_glr": 0.0, "max_glr": 999999.0, "min_margin_per_bbl": 5.0, "recommended_lift": "Plunger Lift", "equipment_product": "Plunger Lift", "priority_rank": 6},
        ]
    )


def default_basin_reference() -> pd.DataFrame:
    return pd.DataFrame(
        [
            {"Basin": "BLACK WARRIOR", "Region": "Eastern US", "Avg Qi BOPD": 500.0, "Di Annual": 0.45, "b exponent": 0.80, "Typical Qi Range": "100-900", "Primary Play Type": "Conventional Oil / CBM", "Source / Notes": "Editable default"},
            {"Basin": "GULF COAST OTHER", "Region": "Gulf Coast", "Avg Qi BOPD": 1200.0, "Di Annual": 0.55, "b exponent": 1.00, "Typical Qi Range": "400-3,500", "Primary Play Type": "Mixed / Conventional", "Source / Notes": "Editable default"},
            {"Basin": "ARK-LA-TX", "Region": "Gulf Coast", "Avg Qi BOPD": 800.0, "Di Annual": 0.50, "b exponent": 0.85, "Typical Qi Range": "200-2,500", "Primary Play Type": "Cotton Valley / Haynesville Oil", "Source / Notes": "Editable default"},
            {"Basin": "PERMIAN", "Region": "Permian Basin", "Avg Qi BOPD": 2800.0, "Di Annual": 0.70, "b exponent": 1.20, "Typical Qi Range": "800-8,000", "Primary Play Type": "Wolfcamp / Bone Spring", "Source / Notes": "Midland/Delaware aliases map here"},
            {"Basin": "EAGLE FORD", "Region": "Gulf Coast", "Avg Qi BOPD": 3500.0, "Di Annual": 0.75, "b exponent": 1.30, "Typical Qi Range": "1,000-12,000", "Primary Play Type": "Volatile Oil / Condensate", "Source / Notes": "Editable default"},
            {"Basin": "BAKKEN", "Region": "Williston Basin", "Avg Qi BOPD": 2200.0, "Di Annual": 0.65, "b exponent": 1.10, "Typical Qi Range": "600-6,000", "Primary Play Type": "Middle Bakken / Three Forks", "Source / Notes": "Editable default"},
            {"Basin": "DJ BASIN", "Region": "Rockies", "Avg Qi BOPD": 1800.0, "Di Annual": 0.62, "b exponent": 1.05, "Typical Qi Range": "400-5,000", "Primary Play Type": "Niobrara / Codell", "Source / Notes": "Editable default"},
            {"Basin": "ANADARKO", "Region": "Mid-Continent", "Avg Qi BOPD": 1500.0, "Di Annual": 0.60, "b exponent": 1.00, "Typical Qi Range": "300-4,000", "Primary Play Type": "Woodford / Springer", "Source / Notes": "Editable default"},
            {"Basin": "APPALACHIAN", "Region": "Eastern US", "Avg Qi BOPD": 900.0, "Di Annual": 0.55, "b exponent": 0.90, "Typical Qi Range": "200-2,500", "Primary Play Type": "Utica Oil Window", "Source / Notes": "Editable default"},
            {"Basin": "SCOOP/STACK", "Region": "Mid-Continent", "Avg Qi BOPD": 2000.0, "Di Annual": 0.68, "b exponent": 1.15, "Typical Qi Range": "500-6,000", "Primary Play Type": "Meramec / Woodford", "Source / Notes": "Editable default"},
            {"Basin": "POWDER RIVER", "Region": "Rockies", "Avg Qi BOPD": 1400.0, "Di Annual": 0.58, "b exponent": 0.95, "Typical Qi Range": "300-3,500", "Primary Play Type": "Turner / Parkman", "Source / Notes": "Editable default"},
            {"Basin": "OTHER", "Region": "Default / Various", "Avg Qi BOPD": 1000.0, "Di Annual": 0.52, "b exponent": 0.90, "Typical Qi Range": "200-3,000", "Primary Play Type": "Mixed", "Source / Notes": "Fallback when basin is not listed"},
        ]
    )


def default_product_economics() -> pd.DataFrame:
    # Values are editable starting assumptions, not claims. Replace with your sales/pricing packet when available.
    return pd.DataFrame(
        [
            {"equipment_product": "ESP System", "lift_method": "ESP", "monthly_revenue_per_unit": 25000.0, "monthly_unit_cost": 10000.0, "gross_margin_pct": 0.55, "one_time_unit_cost": 60000.0, "sales_cycle_days": 60, "notes": "Editable estimate"},
            {"equipment_product": "HPGL Booster", "lift_method": "HPGL", "monthly_revenue_per_unit": 15202.68, "monthly_unit_cost": 3290.0, "gross_margin_pct": 0.7836, "one_time_unit_cost": 45000.0, "sales_cycle_days": 45, "notes": "Editable estimate"},
            {"equipment_product": "Gas Lift System", "lift_method": "Conventional Gas Lift", "monthly_revenue_per_unit": 8000.0, "monthly_unit_cost": 3200.0, "gross_margin_pct": 0.60, "one_time_unit_cost": 25000.0, "sales_cycle_days": 45, "notes": "Editable estimate"},
            {"equipment_product": "Plunger Lift", "lift_method": "Plunger Lift", "monthly_revenue_per_unit": 3000.0, "monthly_unit_cost": 1050.0, "gross_margin_pct": 0.65, "one_time_unit_cost": 8000.0, "sales_cycle_days": 30, "notes": "Editable estimate"},
            {"equipment_product": "Engineering Review", "lift_method": "Engineering Review", "monthly_revenue_per_unit": 0.0, "monthly_unit_cost": 0.0, "gross_margin_pct": 0.0, "one_time_unit_cost": 0.0, "sales_cycle_days": 60, "notes": "Manual review"},
        ]
    )


def default_contacts() -> pd.DataFrame:
    # Columns match common contact exports while still feeding the Alerts tab.
    return pd.DataFrame(
        [
            {
                "operator": "",
                "company_name": "",
                "contact_name": "",
                "first_name": "",
                "last_name": "",
                "job_title": "",
                "title": "",
                "email": "",
                "phone_number": "",
                "phone": "",
                "mobile_phone": "",
                "office_phone": "",
                "contact_owner": "",
                "owner": "",
                "brand": "",
                "create_date": "",
                "linkedin": "",
                "notes": "Upload contacts or type them here.",
            },
        ]
    )


def default_confidence_weights() -> pd.DataFrame:
    return pd.DataFrame(
        [
            {"factor": "Months producing", "weight": 0.15, "description": "More producing months means more stable BBL/BOPD estimate."},
            {"factor": "Cumulative period availability", "weight": 0.20, "description": "F3/F6/F9/F12 availability."},
            {"factor": "Cumulative consistency", "weight": 0.15, "description": "Cumulative oil should increase cleanly."},
            {"factor": "Qi method / best period", "weight": 0.15, "description": "Longer best period gives stronger estimate."},
            {"factor": "BOPD plausibility", "weight": 0.25, "description": "Current BOPD compared with cumulative rates."},
            {"factor": "Basin input completeness", "weight": 0.10, "description": "Basin Qi, Di, b present."},
        ]
    )

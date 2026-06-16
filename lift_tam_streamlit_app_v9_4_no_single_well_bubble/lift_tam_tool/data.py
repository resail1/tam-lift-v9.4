from __future__ import annotations

import io
import numpy as np
import pandas as pd
from .decline import estimate_current_bopd_from_cum


FIELD_ALIASES = {
    "api": ["API_UWI", "API", "API/UWI", "APIUWI"],
    "well_name": ["WellName", "Well Name", "ENVWellName"],
    "operator": ["ENVOperator", "Operator", "CurrentOperator"],
    "basin": ["ENVBasin", "Basin", "ENV Basin"],
    "region": ["ENVRegion", "Region"],
    "county": ["County", "ENVCounty"],
    "state": ["StateProvince", "State", "Province"],
    "completion_date": ["CompletionDate", "ENVCompletionDate", "Comp Date", "Date", "FirstProdDate"],
    "months_producing": ["MonthsProducing", "Months Producing", "Months Prod"],
    "f3_oil": ["First3MonthOil_BBL", "F3 Oil (BBL)", "F3 Oil", "First3MonthOil"],
    "f6_oil": ["First6MonthOil_BBL", "F6 Oil (BBL)", "F6 Oil", "First6MonthOil"],
    "f9_oil": ["First9MonthOil_BBL", "F9 Oil (BBL)", "F9 Oil", "First9MonthOil"],
    "f12_oil": ["First12MonthOil_BBL", "F12 Oil (BBL)", "F12 Oil", "First12MonthOil"],
    "f36_oil": ["First36MonthOil_BBL", "F36 Oil (BBL)", "F36 Oil", "First36MonthOil"],
    "f3_gas": ["First3MonthGas_MCF", "F3 Gas (MCF)", "F3 Gas", "First3MonthGas"],
    "f6_gas": ["First6MonthGas_MCF", "F6 Gas (MCF)", "F6 Gas", "First6MonthGas"],
    "f9_gas": ["First9MonthGas_MCF", "F9 Gas (MCF)", "F9 Gas", "First9MonthGas"],
    "f12_gas": ["First12MonthGas_MCF", "F12 Gas (MCF)", "F12 Gas", "First12MonthGas"],
    "f36_gas": ["First36MonthGas_MCF", "F36 Gas (MCF)", "F36 Gas", "First36MonthGas"],
    "f3_water": ["First3MonthWater_BBL", "F3 Water (BBL)", "F3 Water", "First3MonthWater"],
    "f6_water": ["First6MonthWater_BBL", "F6 Water (BBL)", "F6 Water", "First6MonthWater"],
    "f9_water": ["First9MonthWater_BBL", "F9 Water (BBL)", "F9 Water", "First9MonthWater"],
    "f12_water": ["First12MonthWater_BBL", "F12 Water (BBL)", "F12 Water", "First12MonthWater"],
    "current_bopd": ["Est. Current BOPD", "Est Current BOPD", "Current BOPD", "BOPD", "current_bopd"],
    # Do not use generic X/Y because many production exports use those for non-geographic values.
    "latitude": ["Latitude", "Lat", "Surface Latitude", "SurfaceLat", "Bottom Hole Latitude", "BH Latitude", "BHL Latitude"],
    "longitude": ["Longitude", "Long", "Lon", "Lng", "Surface Longitude", "SurfaceLong", "Bottom Hole Longitude", "BH Longitude", "BHL Longitude"],
}


def normalize_col(s: str) -> str:
    return "".join(ch for ch in str(s).upper() if ch.isalnum())


def _clean_usecols(usecols):
    if not usecols:
        return None
    cleaned = []
    seen = set()
    for col in usecols:
        if col is None:
            continue
        col = str(col)
        if col and col not in seen:
            cleaned.append(col)
            seen.add(col)
    return cleaned or None


def _uploaded_bytes(uploaded_file) -> bytes:
    if hasattr(uploaded_file, "getvalue"):
        return uploaded_file.getvalue()
    if hasattr(uploaded_file, "read"):
        pos = None
        try:
            pos = uploaded_file.tell()
        except Exception:
            pos = None
        raw = uploaded_file.read()
        try:
            if pos is not None:
                uploaded_file.seek(pos)
        except Exception:
            pass
        return raw
    raise ValueError("Unsupported uploaded file object.")


def read_uploaded_file(uploaded_file, usecols=None, nrows=None) -> pd.DataFrame:
    """Read CSV/XLSX uploads robustly.

    Performance notes:
    - usecols lets the app load only mapped/model columns instead of every source column.
    - nrows lets the app load just headers/previews without loading the full file.
    - CSV encodings retry UTF-8, UTF-8-SIG, CP1252, and Latin-1 for Excel/Windows exports.
    """
    name = str(uploaded_file.name).lower()
    usecols = _clean_usecols(usecols)

    if name.endswith(".csv"):
        raw = _uploaded_bytes(uploaded_file)
        last_error = None
        for enc in ["utf-8", "utf-8-sig", "cp1252", "latin1"]:
            try:
                return pd.read_csv(
                    io.BytesIO(raw),
                    encoding=enc,
                    usecols=usecols,
                    nrows=nrows,
                    low_memory=False,
                )
            except UnicodeDecodeError as exc:
                last_error = exc
            except ValueError:
                raise
            except Exception as exc:
                last_error = exc

        try:
            return pd.read_csv(
                io.BytesIO(raw),
                encoding="latin1",
                usecols=usecols,
                nrows=nrows,
                low_memory=False,
            )
        except Exception as exc:
            raise ValueError(f"Could not read CSV upload. Last error: {last_error or exc}") from exc

    if name.endswith((".xlsx", ".xlsm")):
        return pd.read_excel(uploaded_file, usecols=usecols, nrows=nrows)

    raise ValueError("Unsupported file type. Upload CSV, XLSX, or XLSM.")


def read_uploaded_columns(uploaded_file) -> list[str]:
    """Fast header-only read for upload/mapping."""
    return list(read_uploaded_file(uploaded_file, nrows=0).columns)


def read_uploaded_preview(uploaded_file, columns=None, nrows: int = 25) -> pd.DataFrame:
    """Small on-demand preview that does not load the full file into memory."""
    return read_uploaded_file(uploaded_file, usecols=columns, nrows=nrows)


def estimate_csv_rows_from_bytes(raw: bytes) -> int | None:
    """Quick approximate CSV row count without parsing the whole file."""
    try:
        if not raw:
            return None
        return max(raw.count(b"\n") - 1, 0)
    except Exception:
        return None


def numeric_series(out: pd.DataFrame, col: str, default: float = 0.0) -> pd.Series:
    """Return a numeric Series even when the requested column is missing."""
    if col in out.columns:
        return pd.to_numeric(out[col], errors="coerce").fillna(default)
    return pd.Series(default, index=out.index, dtype="float64")


def infer_column_map(columns) -> dict:
    normalized = {normalize_col(c): c for c in columns}
    mapping = {}
    for field, aliases in FIELD_ALIASES.items():
        mapping[field] = None
        for alias in aliases:
            key = normalize_col(alias)
            if key in normalized:
                mapping[field] = normalized[key]
                break
    return mapping


def standardize_production_data(df: pd.DataFrame, column_map: dict, analysis_date, days_per_month: float) -> pd.DataFrame:
    out = pd.DataFrame(index=df.index)
    for field in FIELD_ALIASES:
        col = column_map.get(field)
        out[field] = df[col] if col and col in df.columns else np.nan

    numeric_cols = [c for c in out.columns if c.startswith("f") and c.endswith(("oil", "gas", "water"))] + ["months_producing", "current_bopd", "latitude", "longitude"]
    for col in numeric_cols:
        out[col] = pd.to_numeric(out[col], errors="coerce").fillna(0)

    out["completion_date"] = pd.to_datetime(out["completion_date"], errors="coerce")
    analysis_ts = pd.to_datetime(analysis_date)
    estimated_months = ((analysis_ts - out["completion_date"]).dt.days / days_per_month).clip(lower=0)
    out["months_producing"] = np.where(out["months_producing"] > 0, out["months_producing"], estimated_months)
    out["months_producing"] = pd.to_numeric(out["months_producing"], errors="coerce").fillna(0)

    for p in [3, 6, 9, 12, 36]:
        # Use numeric_series so missing optional columns like f36_water do not return a scalar 0.
        oil = numeric_series(out, f"f{p}_oil", 0.0)
        gas = numeric_series(out, f"f{p}_gas", 0.0)
        water = numeric_series(out, f"f{p}_water", 0.0)

        oil_nonzero = oil.replace(0, np.nan)
        total_liquid = (water + oil).replace(0, np.nan)

        out[f"bopd_{p}m"] = oil / (p * days_per_month)
        out[f"glr_{p}m"] = (gas * 1000 / oil_nonzero).replace([np.inf, -np.inf], np.nan)
        out[f"water_cut_{p}m"] = (water / total_liquid).replace([np.inf, -np.inf], np.nan).fillna(0)

    out["current_glr"] = out[["glr_12m", "glr_9m", "glr_6m", "glr_3m"]].bfill(axis=1).iloc[:, 0].fillna(0)

    water_cols = ["f3_water", "f6_water", "f9_water", "f12_water", "f36_water"]
    out["water_data_available"] = (out[[c for c in water_cols if c in out.columns]].sum(axis=1) > 0)
    out["current_water_cut"] = out[["water_cut_12m", "water_cut_9m", "water_cut_6m", "water_cut_3m"]].bfill(axis=1).iloc[:, 0].fillna(0)
    out["water_cut_source"] = np.where(out["water_data_available"], "Reported water production", "Missing water data - using assumption in DCA charts")
    return out


def basin_reference_col(basin_ref: pd.DataFrame) -> str:
    if "Basin" in basin_ref.columns:
        return "Basin"
    if "ENVBasin" in basin_ref.columns:
        return "ENVBasin"
    return basin_ref.columns[0] if len(basin_ref.columns) else "Basin"


def basin_lookup_key(basin: str, basin_ref: pd.DataFrame) -> str:
    if basin is None or str(basin).strip() == "" or str(basin).lower() == "nan":
        return "OTHER"
    raw = str(basin).upper()
    bcol = basin_reference_col(basin_ref)
    keys = set(basin_ref[bcol].astype(str).str.upper())
    if raw in keys:
        return raw
    if "MIDLAND" in raw or "DELAWARE" in raw or "PERMIAN" in raw:
        return "PERMIAN"
    if "EAGLE" in raw:
        return "EAGLE FORD"
    if "BAKKEN" in raw:
        return "BAKKEN"
    if "POWDER" in raw:
        return "POWDER RIVER"
    if "ANADARKO" in raw:
        return "ANADARKO"
    if "DJ" in raw:
        return "DJ BASIN"
    if any(x in raw for x in ["APPALACH", "MARCELLUS", "UTICA"]):
        return "APPALACHIAN"
    if "SCOOP" in raw or "STACK" in raw:
        return "SCOOP/STACK"
    return "OTHER"


def attach_basin_reference(df: pd.DataFrame, basin_ref: pd.DataFrame) -> pd.DataFrame:
    """Attach basin reference assumptions with vectorized basin cleanup."""
    ref = basin_ref.copy()
    bcol = basin_reference_col(ref)
    ref["basin_lookup_key"] = ref[bcol].astype(str).str.upper()
    out = df.copy()

    raw = out["basin"].fillna("OTHER").astype(str).str.upper()
    known = set(ref["basin_lookup_key"].astype(str))
    lookup = raw.where(raw.isin(known), "OTHER")

    lookup = lookup.mask(raw.str.contains("MIDLAND|DELAWARE|PERMIAN", regex=True, na=False), "PERMIAN")
    lookup = lookup.mask(raw.str.contains("EAGLE", regex=True, na=False), "EAGLE FORD")
    lookup = lookup.mask(raw.str.contains("BAKKEN", regex=True, na=False), "BAKKEN")
    lookup = lookup.mask(raw.str.contains("POWDER", regex=True, na=False), "POWDER RIVER")
    lookup = lookup.mask(raw.str.contains("ANADARKO", regex=True, na=False), "ANADARKO")
    lookup = lookup.mask(raw.str.contains("DJ", regex=True, na=False), "DJ BASIN")
    lookup = lookup.mask(raw.str.contains("APPALACH|MARCELLUS|UTICA", regex=True, na=False), "APPALACHIAN")
    lookup = lookup.mask(raw.str.contains("SCOOP|STACK", regex=True, na=False), "SCOOP/STACK")

    out["basin_lookup_key"] = lookup
    return out.merge(ref.drop(columns=[bcol, "ENVBasin", "Basin"], errors="ignore"), on="basin_lookup_key", how="left")


def choose_best_cumulative_period(row) -> tuple[float, float, str]:
    months = row.get("months_producing", 0)
    choices = [(12, row.get("f12_oil", 0)), (9, row.get("f9_oil", 0)), (6, row.get("f6_oil", 0)), (3, row.get("f3_oil", 0))]
    for period, value in choices:
        if value and value > 0 and months >= min(period, 3):
            return float(value), float(period), f"{period}-Mo Cum"
    return 0.0, 0.0, "No Cum Data"


def build_well_tracker(df_std: pd.DataFrame, basin_ref: pd.DataFrame, settings: dict) -> pd.DataFrame:
    """Attach basin assumptions and estimate current BOPD.

    Vectorized because this is the main build-speed bottleneck for 60k+ wells.
    """
    out = attach_basin_reference(df_std, basin_ref)

    months = pd.to_numeric(out.get("months_producing", 0), errors="coerce").fillna(0)
    f12 = pd.to_numeric(out.get("f12_oil", 0), errors="coerce").fillna(0)
    f9 = pd.to_numeric(out.get("f9_oil", 0), errors="coerce").fillna(0)
    f6 = pd.to_numeric(out.get("f6_oil", 0), errors="coerce").fillna(0)
    f3 = pd.to_numeric(out.get("f3_oil", 0), errors="coerce").fillna(0)

    eligible = months.ge(3)
    conds = [eligible & f12.gt(0), eligible & f9.gt(0), eligible & f6.gt(0), eligible & f3.gt(0)]
    best_period = pd.Series(np.select(conds, [12.0, 9.0, 6.0, 3.0], default=0.0), index=out.index)
    best_cum = pd.Series(np.select(conds, [f12.to_numpy(), f9.to_numpy(), f6.to_numpy(), f3.to_numpy()], default=0.0), index=out.index)
    methods = pd.Series(np.select(conds, ["12-Mo Cum", "9-Mo Cum", "6-Mo Cum", "3-Mo Cum"], default="No Cum Data"), index=out.index)

    out["best_cum_oil_bbl"] = pd.to_numeric(best_cum, errors="coerce").fillna(0)
    out["best_period_months"] = pd.to_numeric(best_period, errors="coerce").fillna(0)
    out["qi_calc_method"] = methods

    dpm = float(settings.get("days_per_month", 30.44))
    valid = (out["best_cum_oil_bbl"] > 0) & (out["best_period_months"] > 0) & (dpm > 0)

    avg_rate = pd.Series(np.nan, index=out.index, dtype=float)
    avg_rate.loc[valid] = out.loc[valid, "best_cum_oil_bbl"] / (out.loc[valid, "best_period_months"] * dpm)

    di_annual = pd.to_numeric(out.get("Di Annual", settings.get("default_annual_decline", 0.65)), errors="coerce").fillna(settings.get("default_annual_decline", 0.65)).clip(lower=0)
    di_monthly = di_annual / 12.0
    b = pd.to_numeric(out.get("b exponent", settings.get("default_b_factor", 0.90)), errors="coerce").fillna(settings.get("default_b_factor", 0.90)).clip(lower=0)
    midpoint = out["best_period_months"] / 2.0

    qi = pd.Series(np.nan, index=out.index, dtype=float)
    qnow = pd.Series(np.nan, index=out.index, dtype=float)

    exp_mask = valid & b.le(1e-9)
    hyp_mask = valid & ~exp_mask

    qi.loc[exp_mask] = avg_rate.loc[exp_mask] * np.exp(di_monthly.loc[exp_mask] * midpoint.loc[exp_mask])
    qnow.loc[exp_mask] = qi.loc[exp_mask] * np.exp(-di_monthly.loc[exp_mask] * months.loc[exp_mask])

    denom_mid = 1 + b.loc[hyp_mask] * di_monthly.loc[hyp_mask] * midpoint.loc[hyp_mask]
    denom_now = 1 + b.loc[hyp_mask] * di_monthly.loc[hyp_mask] * months.loc[hyp_mask]
    qi.loc[hyp_mask] = avg_rate.loc[hyp_mask] * np.power(denom_mid, 1 / b.loc[hyp_mask])
    qnow.loc[hyp_mask] = qi.loc[hyp_mask] / np.power(denom_now, 1 / b.loc[hyp_mask])

    out["est_qi_bopd"] = qi.replace([np.inf, -np.inf], np.nan)
    calculated_bopd = qnow.replace([np.inf, -np.inf], np.nan)
    out["current_bopd"] = np.where(out["current_bopd"] > 0, out["current_bopd"], calculated_bopd)
    out["current_bopd"] = pd.to_numeric(out["current_bopd"], errors="coerce").fillna(0)
    return out


CONTACT_COLUMNS = [
    "operator",
    "company_name",
    "contact_name",
    "first_name",
    "last_name",
    "job_title",
    "title",
    "email",
    "phone_number",
    "phone",
    "mobile_phone",
    "office_phone",
    "contact_owner",
    "owner",
    "brand",
    "create_date",
    "linkedin",
    "notes",
]


def normalize_contacts(df: pd.DataFrame) -> pd.DataFrame:
    """Normalize common contact-list layouts into the columns used by Alerts."""
    if df is None or df.empty:
        return pd.DataFrame(columns=CONTACT_COLUMNS)

    cols = {normalize_col(c): c for c in df.columns}

    def pick(*names):
        for n in names:
            key = normalize_col(n)
            if key in cols:
                return cols[key]
        return None

    op = pick(
        "operator", "Operator", "Company", "Company Name", "Account", "Account Name",
        "Customer", "Customer Name", "Organization", "Organization Name", "ENVOperator"
    )
    first = pick("first_name", "First Name", "FirstName", "Given Name")
    last = pick("last_name", "Last Name", "LastName", "Surname", "Family Name")
    name = pick("contact_name", "Contact Name", "Name", "Full Name", "FullName", "Contact")
    title = pick("title", "Title", "Job Title", "Role", "Position")
    email = pick("email", "Email", "E-mail", "E-mail Address", "Email Address", "Contact Email", "Primary Email")
    phone = pick("phone", "Phone", "Phone Number", "Primary Phone", "Direct Phone", "Business Phone")
    mobile = pick("mobile_phone", "Mobile Phone", "Mobile", "Cell", "Cell Phone", "Cellular")
    office = pick("office_phone", "Office Phone", "Business Phone", "Work Phone", "Main Phone")
    linkedin = pick("linkedin", "LinkedIn", "LinkedIn URL", "LinkedIn Profile")
    owner = pick("owner", "Owner", "Contact Owner", "Account Owner", "Sales Owner", "BD Owner")
    brand = pick("brand", "Brand", "Segment")
    create_date = pick("create_date", "Create Date", "Created Date", "CreatedAt", "Created At")
    notes = pick("notes", "Notes", "Note", "Comments", "Comment", "Description")

    out = pd.DataFrame(index=df.index)
    out["operator"] = df[op].astype(str).str.strip() if op else ""
    out["company_name"] = out["operator"]
    out["first_name"] = df[first].astype(str).str.strip() if first else ""
    out["last_name"] = df[last].astype(str).str.strip() if last else ""

    if name:
        out["contact_name"] = df[name].astype(str).str.strip()
    else:
        combined = (out["first_name"].fillna("") + " " + out["last_name"].fillna("")).str.strip()
        out["contact_name"] = combined.replace("nan", "", regex=False).replace("nan nan", "", regex=False)

    out["job_title"] = df[title].astype(str).str.strip() if title else ""
    out["title"] = out["job_title"]
    out["email"] = df[email].astype(str).str.strip() if email else ""
    out["phone_number"] = df[phone].astype(str).str.strip() if phone else ""
    out["phone"] = out["phone_number"]
    out["mobile_phone"] = df[mobile].astype(str).str.strip() if mobile else ""
    out["office_phone"] = df[office].astype(str).str.strip() if office else ""
    out["contact_owner"] = df[owner].astype(str).str.strip() if owner else ""
    out["owner"] = out["contact_owner"]
    out["brand"] = df[brand].astype(str).str.strip() if brand else ""
    out["create_date"] = df[create_date].astype(str).str.strip() if create_date else ""
    out["linkedin"] = df[linkedin].astype(str).str.strip() if linkedin else ""
    out["notes"] = df[notes].astype(str).str.strip() if notes else ""

    out["phone"] = out["phone"].where(out["phone"].astype(str).str.len() > 0, out["mobile_phone"])
    out["phone"] = out["phone"].where(out["phone"].astype(str).str.len() > 0, out["office_phone"])
    out["phone_number"] = out["phone"]

    # Build mask with explicit comparisons. This avoids:
    # ValueError: The truth value of a Series is ambiguous.
    def has_text(col_name: str) -> pd.Series:
        if col_name not in out.columns:
            return pd.Series(False, index=out.index)
        return out[col_name].fillna("").astype(str).str.strip().str.len().gt(0)

    keep = (
        has_text("operator")
        | has_text("company_name")
        | has_text("contact_name")
        | has_text("email")
        | has_text("phone")
        | has_text("phone_number")
    )

    for c in CONTACT_COLUMNS:
        if c not in out.columns:
            out[c] = ""

    out = out.loc[keep, CONTACT_COLUMNS].copy()
    return out.reset_index(drop=True)

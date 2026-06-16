import csv
import io
import requests

# ── Resource IDs (verified May 2026) ─────────────────────────────────────────
# mj5m-pzi6 listed in original spec is now a physician dataset — wrong.
# Correct IDs discovered by probing the CMS catalog:
PROVIDER_INFO_ID  = "4pq5-n9py"   # NH_ProviderInfo
CLAIMS_QM_ID      = "ijh5-nb2v"   # NH_QualityMsr_Claims
STATE_AVG_DATASET = "xcdc-v8bm"   # NH_StateUSAverages (CSV only, no datastore API)

BASE = "https://data.cms.gov/provider-data/api/1/datastore/query"


def _query(resource_id, conditions):
    params = {"limit": 10}
    for i, c in enumerate(conditions):
        params[f"conditions[{i}][property]"] = c["property"]
        params[f"conditions[{i}][value]"]    = c["value"]
        params[f"conditions[{i}][operator]"] = c["operator"]
    try:
        r = requests.get(f"{BASE}/{resource_id}/0", params=params, timeout=15)
        r.raise_for_status()
        return r.json().get("results", [])
    except requests.exceptions.Timeout:
        raise TimeoutError("CMS API unavailable. Please try again in a moment.")
    except requests.exceptions.RequestException as e:
        raise RuntimeError(f"CMS API error: {e}")


def _safe(value):
    """Return value or 'N/A' for None, empty, or suppressed footnote values."""
    if value is None:
        return "N/A"
    s = str(value).strip()
    if s == "" or s.startswith("*") or s.startswith("^"):
        return "N/A"
    return s


_LOWER_WORDS = {"and", "or", "the", "of", "in", "at", "by", "for", "a", "an", "to", "nor"}

def _title_case(s):
    """Smart title case that keeps conjunctions/articles lowercase (e.g. 'and', 'of')."""
    if not s or s == "N/A":
        return s
    words = s.lower().split()
    return " ".join(
        w if (i > 0 and w in _LOWER_WORDS) else w.capitalize()
        for i, w in enumerate(words)
    )


def _format_location(row):
    """Build 'Street, City, ST' from individual API fields — avoids the raw
    location field which has no spaces after commas and includes a zip code."""
    addr  = (row.get("provider_address") or "").strip()
    city  = (row.get("citytown") or "").strip().title()
    state = (row.get("state") or "").strip().upper()
    if addr and city and state:
        return f"{addr}, {city}, {state}"
    return _safe(row.get("location"))


# ── Call 1 ───────────────────────────────────────────────────────────────────

def fetch_provider(ccn):
    """NH_ProviderInfo. Returns dict of provider fields."""
    rows = _query(PROVIDER_INFO_ID, [
        {"property": "cms_certification_number_ccn", "value": ccn, "operator": "="}
    ])
    if not rows:
        raise ValueError(f"No facility found for CCN {ccn}. Please check and try again.")
    row = rows[0]
    return {
        "provider_name":    _title_case(_safe(row.get("provider_name"))),
        "location":         _format_location(row),
        "state":            _safe(row.get("state")),
        "census_capacity":  _safe(row.get("number_of_certified_beds")),
        "overall_rating":   _safe(row.get("overall_rating")),
        "health_inspection":_safe(row.get("health_inspection_rating")),
        "staffing":         _safe(row.get("staffing_rating")),
        "qm_rating":        _safe(row.get("qm_rating")),
    }


# ── Call 2 ───────────────────────────────────────────────────────────────────

def fetch_claims_qm(ccn):
    """NH_QualityMsr_Claims. Returns dict of 4 adjusted scores.
    adjusted_score is already in display units: % for STR, per-1000 for LT.
    """
    rows = _query(CLAIMS_QM_ID, [
        {"property": "cms_certification_number_ccn", "value": ccn, "operator": "="}
    ])

    result = {
        "str_hospitalization": "N/A",
        "str_ed_visit":        "N/A",
        "lt_hospitalization":  "N/A",
        "lt_ed_visit":         "N/A",
    }

    for row in rows:
        res_type = (row.get("resident_type") or "").strip()
        desc     = (row.get("measure_description") or "").lower()
        score    = _safe(row.get("adjusted_score"))

        if res_type == "Short Stay":
            if "rehospitalized" in desc:
                result["str_hospitalization"] = (
                    f"{float(score):.1f}%" if score != "N/A" else "N/A"
                )
            elif "emergency department" in desc:
                result["str_ed_visit"] = (
                    f"{float(score):.1f}%" if score != "N/A" else "N/A"
                )
        elif res_type == "Long Stay":
            if "hospitalizations per 1000" in desc:
                result["lt_hospitalization"] = (
                    f"{float(score):.2f}" if score != "N/A" else "N/A"
                )
            elif "emergency department visits per 1000" in desc:
                result["lt_ed_visit"] = (
                    f"{float(score):.2f}" if score != "N/A" else "N/A"
                )

    return result


# ── Call 3 ───────────────────────────────────────────────────────────────────

def fetch_state_averages(state):
    """NH_StateUSAverages. Downloads CSV via catalog (no datastore API available).
    STR columns are decimal fractions → ×100 for %. LT columns are per-1000 as-is.
    """
    COL_STR_HOSP = "Percentage of short stay residents who were rehospitalized after a nursing home admission"
    COL_STR_ED   = "Percentage of short stay residents who had an outpatient emergency department visit"
    COL_LT_HOSP  = "Number of hospitalizations per 1000 long-stay resident days"
    COL_LT_ED    = "Number of outpatient emergency department visits per 1000 long-stay resident days"

    # Step 1: get current CSV download URL from catalog
    try:
        meta = requests.get(
            f"https://data.cms.gov/provider-data/api/1/metastore/schemas/dataset/items/{STATE_AVG_DATASET}",
            timeout=15,
        )
        meta.raise_for_status()
        download_url = meta.json()["distribution"][0]["downloadURL"]
    except requests.exceptions.Timeout:
        raise TimeoutError("CMS API unavailable. Please try again in a moment.")
    except (requests.exceptions.RequestException, KeyError, IndexError) as e:
        raise RuntimeError(f"Could not locate State Averages dataset: {e}")

    # Step 2: download CSV
    try:
        csv_r = requests.get(download_url, timeout=30)
        csv_r.raise_for_status()
    except requests.exceptions.Timeout:
        raise TimeoutError("CMS API unavailable. Please try again in a moment.")
    except requests.exceptions.RequestException as e:
        raise RuntimeError(f"Could not download State Averages CSV: {e}")

    # Step 3: parse — find NATION row and state row
    reader = csv.DictReader(io.StringIO(csv_r.text))
    nation_row, state_row = {}, {}
    for row in reader:
        son = (row.get("State or Nation") or "").strip()
        if son == "NATION":
            nation_row = row
        elif son == state:
            state_row = row
        if nation_row and state_row:
            break

    def _pct(row, col):
        # CSV column names say "Percentage" — values are already in % form (e.g. 23.876 = 23.9%)
        # CLAUDE.md spec claiming decimal storage (0.215) does not match actual CMS CSV data.
        v = _safe(row.get(col))
        if v == "N/A":
            return "N/A"
        try:
            return f"{float(v):.1f}%"
        except ValueError:
            return "N/A"

    def _num(row, col):
        v = _safe(row.get(col))
        if v == "N/A":
            return "N/A"
        try:
            return f"{float(v):.2f}"
        except ValueError:
            return "N/A"

    return {
        "str_hosp_national": _pct(nation_row, COL_STR_HOSP),
        "str_hosp_state":    _pct(state_row,  COL_STR_HOSP),
        "str_ed_national":   _pct(nation_row, COL_STR_ED),
        "str_ed_state":      _pct(state_row,  COL_STR_ED),
        "lt_hosp_national":  _num(nation_row, COL_LT_HOSP),
        "lt_hosp_state":     _num(state_row,  COL_LT_HOSP),
        "lt_ed_national":    _num(nation_row, COL_LT_ED),
        "lt_ed_state":       _num(state_row,  COL_LT_ED),
    }

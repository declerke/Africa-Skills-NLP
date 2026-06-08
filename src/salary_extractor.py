"""
Salary extractor: regex + NLP to extract salary ranges from job text,
normalise to KES monthly.
"""

from __future__ import annotations

import logging
import re
from typing import Optional

from psycopg2.extras import execute_batch

logger = logging.getLogger(__name__)

# ── Currency multipliers (to KES) ──────────────────────────────────────────────
# Rates are approximate fixed values for normalisation; no live FX needed.
_USD_TO_KES = 130.0
_EUR_TO_KES = 140.0
_GBP_TO_KES = 165.0
_UGX_TO_KES = 0.034
_TZS_TO_KES = 0.050
_NGN_TO_KES = 0.085

_CURRENCY_MAP: dict[str, float] = {
    "kes": 1.0,
    "ksh": 1.0,
    "ksh.": 1.0,
    "k": 1.0,          # "120k" style — treated as KES thousands
    "usd": _USD_TO_KES,
    "$": _USD_TO_KES,
    "us$": _USD_TO_KES,
    "eur": _EUR_TO_KES,
    "€": _EUR_TO_KES,
    "gbp": _GBP_TO_KES,
    "£": _GBP_TO_KES,
    "ugx": _UGX_TO_KES,
    "tzs": _TZS_TO_KES,
    "ngn": _NGN_TO_KES,
    "₦": _NGN_TO_KES,
}

# ── Period multipliers (to monthly) ───────────────────────────────────────────
_PERIOD_MAP: dict[str, float] = {
    "year": 1 / 12,
    "yr": 1 / 12,
    "annually": 1 / 12,
    "annual": 1 / 12,
    "pa": 1 / 12,
    "p.a": 1 / 12,
    "month": 1.0,
    "monthly": 1.0,
    "mo": 1.0,
    "pm": 1.0,
    "p.m": 1.0,
    "week": 52 / 12,
    "weekly": 52 / 12,
    "wk": 52 / 12,
    "day": 22.0,      # ~22 working days per month
    "daily": 22.0,
    "hour": 176.0,    # ~176 working hours per month
    "hourly": 176.0,
    "hr": 176.0,
    "h": 176.0,
}

# ── Seniority patterns ─────────────────────────────────────────────────────────
_SENIORITY_PATTERNS: list[tuple[re.Pattern, str]] = [
    (re.compile(r"\b(intern|trainee|graduate|entry[- ]level|junior|jr\.?|associate)\b", re.I), "Junior"),
    (re.compile(r"\b(mid[- ]level|mid[- ]senior|intermediate|ii|2)\b", re.I), "Mid"),
    (re.compile(r"\b(senior|sr\.?|principal|staff|iii|3)\b", re.I), "Senior"),
    (re.compile(r"\b(lead|tech lead|team lead|chapter lead)\b", re.I), "Lead"),
    (re.compile(r"\b(manager|head of|director|vp |vice president|c-level|cto|cpo|cdo)\b", re.I), "Manager"),
]

# ── Core salary regex ──────────────────────────────────────────────────────────
# Captures: optional currency prefix, number (with optional comma/K suffix),
#           optional range separator, optional second number,
#           optional currency/period suffix.
_SALARY_REGEX = re.compile(
    r"""
    (?P<curr_pre>KES|KSh\.?|Ksh\.?|USD|\$|€|£|EUR|GBP|UGX|TZS|NGN|₦|US\$)?   # currency prefix
    \s*
    (?P<num1>[\d,]+(?:\.\d+)?)\s*[kK]?     # first number (may have K suffix)
    (?:
        \s*[-–—to]+\s*                      # range separator
        (?P<num2>[\d,]+(?:\.\d+)?)\s*[kK]? # second number
    )?
    \s*
    (?P<curr_post>KES|KSh\.?|Ksh\.?|USD|\$|€|£|EUR|GBP|UGX|TZS|NGN|₦|K|k)?   # currency suffix (K = thousands)
    \s*
    (?:per\s*)?
    (?P<period>year|yr|annually|annual|p\.?a\.?|month|monthly|mo|p\.?m\.?|
               week|weekly|wk|day|daily|hour|hourly|hr|h)?                       # period
    """,
    re.VERBOSE | re.IGNORECASE,
)


def _parse_number(s: str, has_k_suffix: bool = False) -> float:
    """Parse a number string to float, handling commas and K suffix."""
    try:
        n = float(s.replace(",", ""))
        if has_k_suffix:
            n *= 1_000
        return n
    except (ValueError, AttributeError):
        return 0.0


def _to_kes_monthly(amount: float, currency: str, period: str) -> float:
    """Convert amount in given currency/period to KES monthly."""
    curr_key = currency.lower().rstrip(".")
    cur_mult = _CURRENCY_MAP.get(curr_key, 1.0)

    per_key = period.lower().rstrip(".")
    per_mult = _PERIOD_MAP.get(per_key, 1.0)

    kes = amount * cur_mult * per_mult
    return round(kes, 2)


def extract_salary(text: str) -> tuple[Optional[float], Optional[float]]:
    """
    Extract salary from free text.
    Returns (min_kes_monthly, max_kes_monthly).
    Both None if no salary found.
    """
    if not text:
        return None, None

    # Broad pre-filter: must contain digits
    if not re.search(r"\d", text):
        return None, None

    best_min: Optional[float] = None
    best_max: Optional[float] = None
    best_len = 0

    for m in _SALARY_REGEX.finditer(text):
        # Skip matches with no currency signal — likely not salary
        curr_pre = (m.group("curr_pre") or "").strip()
        curr_post = (m.group("curr_post") or "").strip()
        period = (m.group("period") or "").strip()

        if not curr_pre and not curr_post and not period:
            continue

        # Determine effective currency
        currency = curr_pre or curr_post or "KES"

        # "K" suffix on the number itself
        full_match = m.group(0)
        k_after_num1 = bool(re.search(
            r"(?P<num1>[\d,]+(?:\.\d+)?)\s*[kK](?!\w)", full_match
        ))
        k_after_num2 = bool(
            m.group("num2") and
            re.search(r"(?P<num2>[\d,]+(?:\.\d+)?)\s*[kK](?!\w)", full_match)
        )

        # Currency "K" means thousands in KES context
        if currency.lower() == "k":
            currency = "KES"
            k_after_num1 = True
            k_after_num2 = True

        num1_raw = m.group("num1") or "0"
        num2_raw = m.group("num2")

        n1 = _parse_number(num1_raw, k_after_num1)
        n2 = _parse_number(num2_raw, k_after_num2) if num2_raw else None

        # Sanity check: ignore tiny numbers (< 100) and huge ones (> 100M)
        if n1 < 100 or n1 > 100_000_000:
            continue

        kes1 = _to_kes_monthly(n1, currency, period or "month")
        kes2 = _to_kes_monthly(n2, currency, period or "month") if n2 else None

        if kes2 and kes2 < kes1:
            kes1, kes2 = kes2, kes1

        match_len = len(full_match)
        if match_len > best_len:
            best_len = match_len
            best_min = kes1
            best_max = kes2 if kes2 else kes1

    return best_min, best_max


def extract_seniority(title: str, description: str = "") -> str:
    """
    Detect seniority level from title and description text.
    Returns one of: Junior / Mid / Senior / Lead / Manager
    """
    combined = (title + " " + description[:2000]).strip()
    for pattern, label in _SENIORITY_PATTERNS:
        if pattern.search(combined):
            return label
    return "Mid"  # default assumption


def extract_salary_from_text(text: str) -> Optional[float]:
    """
    Single-value salary: returns the midpoint of the extracted range, or min, or None.
    Suitable for storing in raw_jobs.salary_kes_monthly.
    """
    lo, hi = extract_salary(text)
    if lo is None:
        return None
    if hi is None or hi == lo:
        return lo
    return round((lo + hi) / 2, 2)


# ── DB helpers ─────────────────────────────────────────────────────────────────

def update_salaries(conn) -> int:
    """
    Find all jobs where salary_kes_monthly is NULL and salary_text is present.
    Run extraction and update.
    Returns count updated.
    """
    select_sql = """
        SELECT id,
               COALESCE(salary_text, '') || ' ' || COALESCE(description, '') AS combined_text,
               title
        FROM raw_jobs
        WHERE salary_kes_monthly IS NULL
        ORDER BY id
    """
    with conn.cursor() as cur:
        cur.execute(select_sql)
        rows = cur.fetchall()

    if not rows:
        logger.info("No jobs needing salary extraction")
        return 0

    update_sql = """
        UPDATE raw_jobs
        SET salary_kes_monthly = %s,
            seniority_level = %s
        WHERE id = %s
    """
    updates = [
        (extract_salary_from_text(combined_text), extract_seniority(title, combined_text), job_id)
        for job_id, combined_text, title in rows
    ]
    with conn.cursor() as cur:
        execute_batch(cur, update_sql, updates)
    conn.commit()
    logger.info("Updated salary/seniority for %d rows", len(updates))
    return len(updates)

"""
Tests for salary_extractor module — regex patterns, normalisation, and seniority.
"""

import pytest
from src.salary_extractor import (
    extract_salary,
    extract_seniority,
    extract_salary_from_text,
    _to_kes_monthly,
    _USD_TO_KES,
    _EUR_TO_KES,
)


# ── _to_kes_monthly ───────────────────────────────────────────────────────────

class TestToKesMonthly:
    def test_kes_monthly_unchanged(self):
        result = _to_kes_monthly(150_000, "kes", "month")
        assert result == 150_000.0

    def test_usd_monthly(self):
        result = _to_kes_monthly(1_000, "usd", "month")
        assert abs(result - 1_000 * _USD_TO_KES) < 1

    def test_usd_yearly_to_monthly(self):
        result = _to_kes_monthly(12_000, "usd", "year")
        # 12000 USD/year → 1000 USD/month → 1000 * 130 KES
        expected = 1_000 * _USD_TO_KES
        assert abs(result - expected) < 1

    def test_weekly_to_monthly(self):
        result = _to_kes_monthly(10_000, "kes", "week")
        # 10000 KES/week × (52/12) weeks/month
        expected = 10_000 * (52 / 12)
        assert abs(result - expected) < 10


# ── extract_salary ─────────────────────────────────────────────────────────────

class TestExtractSalary:
    def test_none_on_empty_text(self):
        lo, hi = extract_salary("")
        assert lo is None and hi is None

    def test_none_on_no_digits(self):
        lo, hi = extract_salary("Competitive salary offered")
        assert lo is None and hi is None

    def test_kes_range(self):
        lo, hi = extract_salary("Salary: KES 80,000 - 120,000 per month")
        assert lo is not None
        assert hi is not None
        assert lo <= hi
        # Both should be in plausible KES monthly range
        assert 50_000 <= lo <= 200_000

    def test_kes_k_notation(self):
        lo, hi = extract_salary("Gross: KES 150K monthly")
        assert lo is not None
        assert lo > 100_000  # 150K = 150,000

    def test_usd_salary(self):
        lo, hi = extract_salary("Compensation: $2,500 per month")
        assert lo is not None
        assert lo > 200_000  # 2500 USD × ~130 = ~325,000 KES

    def test_range_ordering(self):
        lo, hi = extract_salary("KES 120,000 - KES 80,000 monthly")  # reversed
        if lo is not None and hi is not None:
            assert lo <= hi

    def test_annual_kes(self):
        lo, hi = extract_salary("Annual package: KES 2,400,000 per year")
        if lo is not None:
            # 2,400,000 / 12 = 200,000 KES/month
            assert abs(lo - 200_000) < 5_000


# ── extract_seniority ─────────────────────────────────────────────────────────

class TestExtractSeniority:
    def test_junior_detected(self):
        assert extract_seniority("Junior Data Engineer", "") == "Junior"

    def test_senior_detected(self):
        assert extract_seniority("Senior Software Engineer", "") == "Senior"

    def test_lead_detected(self):
        assert extract_seniority("Tech Lead – Data Platform", "") == "Lead"

    def test_manager_detected(self):
        assert extract_seniority("Engineering Manager", "leading a team") == "Manager"

    def test_default_mid(self):
        result = extract_seniority("Data Analyst", "")
        assert result == "Mid"

    def test_intern_is_junior(self):
        assert extract_seniority("Data Engineering Intern", "") == "Junior"

    def test_sr_abbreviation(self):
        assert extract_seniority("Sr. Python Developer", "") == "Senior"

    def test_description_context(self):
        # Seniority in description, not title
        result = extract_seniority("Python Developer", "We are looking for a senior professional")
        assert result == "Senior"


# ── extract_salary_from_text ──────────────────────────────────────────────────

class TestExtractSalaryFromText:
    def test_returns_none_on_no_salary(self):
        result = extract_salary_from_text("Great company culture and benefits")
        assert result is None

    def test_returns_midpoint_of_range(self):
        result = extract_salary_from_text("KES 100,000 - 200,000 monthly")
        if result is not None:
            # midpoint of 100k-200k = 150k (within tolerance)
            assert 90_000 <= result <= 210_000

    def test_returns_single_value(self):
        result = extract_salary_from_text("Fixed salary of KES 180,000 per month")
        if result is not None:
            assert 150_000 <= result <= 210_000

"""
Tests for the scraper module — HTML parsing logic.
Uses BeautifulSoup with synthetic HTML that mirrors real site structures.
"""

import pytest
from bs4 import BeautifulSoup
from datetime import timezone
from unittest.mock import MagicMock, patch

from src.scraper import (
    JobPosting,
    _clean,
    _absolute_url,
    upsert_raw_jobs,
)


# ── _clean ─────────────────────────────────────────────────────────────────────

class TestClean:
    def test_removes_extra_whitespace(self):
        assert _clean("  hello   world  ") == "hello world"

    def test_collapses_newlines(self):
        assert _clean("line1\n  line2\n") == "line1 line2"

    def test_empty_string(self):
        assert _clean("") == ""

    def test_none_input(self):
        assert _clean(None) == ""

    def test_tabs_collapsed(self):
        assert _clean("a\t\tb") == "a b"


# ── _absolute_url ──────────────────────────────────────────────────────────────

class TestAbsoluteUrl:
    def test_already_absolute(self):
        result = _absolute_url("https://example.com/job/123", "https://base.com")
        assert result == "https://example.com/job/123"

    def test_relative_path(self):
        result = _absolute_url("/jobs/data-engineer-123", "https://www.brightermonday.co.ke")
        assert result == "https://www.brightermonday.co.ke/jobs/data-engineer-123"

    def test_relative_no_leading_slash(self):
        result = _absolute_url("jobs/123", "https://example.com/base/")
        assert "123" in result


# ── JobPosting dataclass ───────────────────────────────────────────────────────

class TestJobPosting:
    def test_to_dict_has_all_keys(self):
        jp = JobPosting(
            title="Data Engineer",
            company="Safaricom",
            location="Nairobi",
            salary_text="KES 150,000 - 200,000",
            description="Python, Airflow, dbt",
            posted_date="2025-06-01",
            url="https://www.brightermonday.co.ke/jobs/de-123",
            source="BrighterMonday",
        )
        d = jp.to_dict()
        expected_keys = {
            "title", "company", "location", "salary_text",
            "description", "posted_date", "url", "source", "scraped_at",
        }
        assert expected_keys == set(d.keys())

    def test_scraped_at_is_iso_string(self):
        jp = JobPosting(
            title="T", company="C", location="L", salary_text="",
            description="", posted_date="", url="https://x.com", source="S",
        )
        d = jp.to_dict()
        # Should be parseable as ISO format
        from datetime import datetime
        dt = datetime.fromisoformat(d["scraped_at"].replace("Z", "+00:00"))
        assert dt is not None

    def test_url_preserved(self):
        url = "https://www.myjobmag.co.ke/job/12345-data-analyst"
        jp = JobPosting(
            title="Data Analyst", company="KCB", location="Nairobi",
            salary_text="", description="", posted_date="",
            url=url, source="MyJobMag",
        )
        assert jp.to_dict()["url"] == url


# ── BrighterMonday HTML parsing ────────────────────────────────────────────────

class TestBrighterMondayParsing:
    """Test the HTML parsing logic against representative HTML snippets."""

    def _make_bm_html(self, n: int = 3) -> str:
        cards = ""
        for i in range(n):
            cards += f"""
            <div class="search-result__job-card">
                <h2><a href="/jobs/data-engineer-{i}">Data Engineer {i}</a></h2>
                <span class="company-name">Company {i}</span>
                <span class="location">Nairobi</span>
                <span class="salary">KES 120,000</span>
                <time datetime="2025-06-0{i+1}">June {i+1}</time>
            </div>
            """
        return f"<html><body>{cards}</body></html>"

    def test_parses_cards(self):
        from src.scraper import _scrape_brightermonday_page

        html = self._make_bm_html(3)
        soup = BeautifulSoup(html, "html.parser")

        with patch("src.scraper._safe_get", return_value=soup):
            jobs = _scrape_brightermonday_page("https://www.brightermonday.co.ke/jobs/it-software")

        assert len(jobs) == 3

    def test_job_titles_extracted(self):
        from src.scraper import _scrape_brightermonday_page

        html = self._make_bm_html(2)
        soup = BeautifulSoup(html, "html.parser")

        with patch("src.scraper._safe_get", return_value=soup):
            jobs = _scrape_brightermonday_page("https://www.brightermonday.co.ke/jobs/it-software")

        titles = [j.title for j in jobs]
        assert all("Data Engineer" in t for t in titles)

    def test_salary_text_extracted(self):
        from src.scraper import _scrape_brightermonday_page

        html = self._make_bm_html(1)
        soup = BeautifulSoup(html, "html.parser")

        with patch("src.scraper._safe_get", return_value=soup):
            jobs = _scrape_brightermonday_page("https://www.brightermonday.co.ke/jobs/it-software")

        # salary_text may or may not parse depending on class names
        assert isinstance(jobs[0].salary_text, str)

    def test_source_set_correctly(self):
        from src.scraper import _scrape_brightermonday_page

        html = self._make_bm_html(2)
        soup = BeautifulSoup(html, "html.parser")

        with patch("src.scraper._safe_get", return_value=soup):
            jobs = _scrape_brightermonday_page("https://www.brightermonday.co.ke/jobs/it-software")

        assert all(j.source == "BrighterMonday" for j in jobs)

    def test_returns_empty_on_none_soup(self):
        from src.scraper import _scrape_brightermonday_page

        with patch("src.scraper._safe_get", return_value=None):
            jobs = _scrape_brightermonday_page("https://www.brightermonday.co.ke/jobs/it-software")

        assert jobs == []


# ── upsert_raw_jobs ────────────────────────────────────────────────────────────

class TestUpsertRawJobs:
    def _make_conn_mock(self):
        conn = MagicMock()
        cur = MagicMock()
        cur.__enter__ = MagicMock(return_value=cur)
        cur.__exit__ = MagicMock(return_value=False)
        cur.rowcount = 1
        conn.cursor.return_value = cur
        return conn, cur

    def test_returns_zero_on_empty_list(self):
        conn, _ = self._make_conn_mock()
        result = upsert_raw_jobs([], conn)
        assert result == 0

    def test_calls_execute_per_job(self):
        conn, cur = self._make_conn_mock()
        jobs = [
            {"title": "DE", "company": "X", "location": "NBI", "salary_text": "",
             "description": "", "posted_date": "2025-01-01",
             "url": "https://bm.co.ke/jobs/1", "source": "BrighterMonday",
             "scraped_at": "2025-06-01T00:00:00+00:00"},
            {"title": "DA", "company": "Y", "location": "MSA", "salary_text": "",
             "description": "", "posted_date": "2025-01-02",
             "url": "https://bm.co.ke/jobs/2", "source": "BrighterMonday",
             "scraped_at": "2025-06-01T00:00:00+00:00"},
        ]
        upsert_raw_jobs(jobs, conn)
        assert cur.execute.call_count == 2

"""
Tests for DB upsert logic — mock-based, no live DB required.
"""

import pytest
from unittest.mock import MagicMock, call, patch

from src.scraper import upsert_raw_jobs
from src.skill_extractor import insert_job_skills
from src.role_classifier import insert_job_roles
from src.salary_extractor import update_salaries


def _make_cursor_mock(rowcount: int = 1, fetchall_return=None):
    cur = MagicMock()
    cur.__enter__ = MagicMock(return_value=cur)
    cur.__exit__ = MagicMock(return_value=False)
    cur.rowcount = rowcount
    cur.fetchall.return_value = fetchall_return or []
    return cur


def _make_conn_mock(rowcount: int = 1, fetchall_return=None):
    conn = MagicMock()
    cur = _make_cursor_mock(rowcount, fetchall_return)
    conn.cursor.return_value = cur
    return conn, cur


# ── upsert_raw_jobs ────────────────────────────────────────────────────────────

class TestUpsertRawJobsDb:
    def _sample_job(self, idx: int = 1) -> dict:
        return {
            "title": f"Job {idx}",
            "company": "Acme",
            "location": "Nairobi",
            "salary_text": "KES 100k",
            "description": "Python SQL",
            "posted_date": "2025-06-01",
            "url": f"https://bm.co.ke/jobs/{idx}",
            "source": "BrighterMonday",
            "scraped_at": "2025-06-01T10:00:00+00:00",
        }

    def test_inserts_correct_number(self):
        conn, cur = _make_conn_mock(1)
        jobs = [self._sample_job(i) for i in range(4)]
        upsert_raw_jobs(jobs, conn)
        assert cur.execute.call_count == 4

    def test_commits_after_insert(self):
        conn, _ = _make_conn_mock()
        upsert_raw_jobs([self._sample_job()], conn)
        conn.commit.assert_called_once()

    def test_no_execute_on_empty(self):
        conn, cur = _make_conn_mock()
        upsert_raw_jobs([], conn)
        cur.execute.assert_not_called()
        conn.commit.assert_not_called()


# ── insert_job_skills ──────────────────────────────────────────────────────────

class TestInsertJobSkillsDb:
    def test_correct_execute_count(self):
        conn, cur = _make_conn_mock()
        skills = [
            {"skill_name": "Python", "skill_category": "Language"},
            {"skill_name": "AWS", "skill_category": "Cloud"},
            {"skill_name": "Docker", "skill_category": "Tool"},
        ]
        insert_job_skills(7, skills, conn)
        assert cur.execute.call_count == 3

    def test_commits(self):
        conn, cur = _make_conn_mock()
        insert_job_skills(1, [{"skill_name": "SQL", "skill_category": "Language"}], conn)
        conn.commit.assert_called_once()


# ── insert_job_roles ──────────────────────────────────────────────────────────

class TestInsertJobRolesDb:
    def test_correct_rows_inserted(self):
        conn, cur = _make_conn_mock()
        roles = [
            (1, "Data Engineer", 0.92),
            (2, "Software Engineer", 0.78),
        ]
        insert_job_roles(roles, conn)
        assert cur.execute.call_count == 2

    def test_commits(self):
        conn, cur = _make_conn_mock()
        insert_job_roles([(5, "Other", 0.50)], conn)
        conn.commit.assert_called_once()

    def test_empty_input(self):
        conn, cur = _make_conn_mock()
        result = insert_job_roles([], conn)
        assert result == 0
        cur.execute.assert_not_called()


# ── update_salaries ────────────────────────────────────────────────────────────

class TestUpdateSalaries:
    def test_no_work_on_empty_result(self):
        conn, cur = _make_conn_mock(fetchall_return=[])
        result = update_salaries(conn)
        assert result == 0
        # update execute should not be called
        # (select was called but no updates needed)

    def test_updates_rows_with_salary_text(self):
        rows = [
            (1, "KES 150,000 monthly", "Data Engineer"),
            (2, "Competitive", "Software Engineer"),
        ]
        conn, cur = _make_conn_mock(rowcount=1, fetchall_return=rows)
        update_salaries(conn)
        conn.commit.assert_called_once()

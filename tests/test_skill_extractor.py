"""
Tests for skill_extractor module — pattern matching and DB helpers.
"""

import pytest
from unittest.mock import MagicMock, patch

from src.skill_patterns import SKILL_PATTERNS, SKILL_CATEGORY_MAP, CANONICAL_SKILL


# ── Pattern list integrity ─────────────────────────────────────────────────────

class TestSkillPatterns:
    def test_minimum_80_patterns(self):
        assert len(SKILL_PATTERNS) >= 80, f"Only {len(SKILL_PATTERNS)} patterns defined"

    def test_all_patterns_have_label(self):
        for p in SKILL_PATTERNS:
            assert p["label"] == "SKILL", f"Bad label in pattern: {p}"

    def test_all_patterns_have_pattern_key(self):
        for p in SKILL_PATTERNS:
            assert "pattern" in p and p["pattern"], f"Missing pattern text: {p}"

    def test_all_categories_valid(self):
        valid = {"Language", "Framework", "Cloud", "Database", "Tool", "Soft"}
        for p in SKILL_PATTERNS:
            assert p["id"] in valid, f"Invalid category '{p['id']}' in pattern {p}"

    def test_category_map_populated(self):
        assert len(SKILL_CATEGORY_MAP) >= 80

    def test_canonical_map_populated(self):
        assert len(CANONICAL_SKILL) >= 80

    def test_python_is_language(self):
        assert SKILL_CATEGORY_MAP.get("Python") == "Language"

    def test_docker_is_tool(self):
        assert SKILL_CATEGORY_MAP.get("Docker") == "Tool"

    def test_aws_is_cloud(self):
        assert SKILL_CATEGORY_MAP.get("AWS") == "Cloud"

    def test_postgresql_is_database(self):
        assert SKILL_CATEGORY_MAP.get("PostgreSQL") == "Database"

    def test_react_is_framework(self):
        assert SKILL_CATEGORY_MAP.get("React") == "Framework"

    def test_git_is_soft(self):
        assert SKILL_CATEGORY_MAP.get("Git") == "Soft"


# ── extract_skills function ────────────────────────────────────────────────────

class TestExtractSkills:
    def test_empty_text_returns_empty(self):
        from src.skill_extractor import extract_skills
        assert extract_skills("") == []

    def test_none_handled(self):
        from src.skill_extractor import extract_skills
        assert extract_skills(None) == []

    def test_detects_python(self):
        from src.skill_extractor import extract_skills
        results = extract_skills("We need a Python developer with 3 years experience.")
        skill_names_lower = [r["skill_name"].lower() for r in results]
        assert "python" in skill_names_lower

    def test_detects_multiple_skills(self):
        from src.skill_extractor import extract_skills
        text = "Required: Python, SQL, Docker, AWS, dbt, Airflow"
        results = extract_skills(text)
        skill_names = {r["skill_name"] for r in results}
        # At least 3 of these should be found
        expected = {"Python", "SQL", "Docker", "AWS"}
        assert len(skill_names & expected) >= 3

    def test_no_duplicate_skills(self):
        from src.skill_extractor import extract_skills
        text = "Python developer. Python experience required. Python is a must."
        results = extract_skills(text)
        skill_names = [r["skill_name"] for r in results]
        assert len(skill_names) == len(set(skill_names)), "Duplicate skills returned"

    def test_returns_category(self):
        from src.skill_extractor import extract_skills
        results = extract_skills("We use PostgreSQL and Docker")
        categories = {r["skill_category"] for r in results}
        assert categories  # non-empty
        assert categories.issubset({"Language", "Framework", "Cloud", "Database", "Tool", "Soft"})


# ── insert_job_skills DB helper ────────────────────────────────────────────────

class TestInsertJobSkills:
    def _make_conn(self):
        conn = MagicMock()
        cur = MagicMock()
        cur.__enter__ = MagicMock(return_value=cur)
        cur.__exit__ = MagicMock(return_value=False)
        cur.rowcount = 1
        conn.cursor.return_value = cur
        return conn, cur

    def test_empty_skills_returns_zero(self):
        from src.skill_extractor import insert_job_skills
        conn, _ = self._make_conn()
        assert insert_job_skills(1, [], conn) == 0

    def test_inserts_each_skill(self):
        from src.skill_extractor import insert_job_skills
        conn, cur = self._make_conn()
        skills = [
            {"skill_name": "Python", "skill_category": "Language"},
            {"skill_name": "Docker", "skill_category": "Tool"},
        ]
        result = insert_job_skills(99, skills, conn)
        assert cur.execute.call_count == 2

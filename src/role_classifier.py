"""
Zero-shot job role classifier using facebook/bart-large-mnli (local, no API cost).
Classifies job titles + descriptions into one of the defined role categories.
"""

from __future__ import annotations

import logging
import os
from typing import Optional

from psycopg2.extras import execute_values

logger = logging.getLogger(__name__)

# Role taxonomy — must match dbt accepted_values tests
ROLE_LABELS = [
    "Data Engineer",
    "Data Scientist",
    "Software Engineer",
    "DevOps Engineer",
    "Data Analyst",
    "ML Engineer",
    "Backend Developer",
    "Frontend Developer",
    "Full Stack Developer",
    "Other",
]

_CLASSIFIER = None


def _load_classifier():
    global _CLASSIFIER
    if _CLASSIFIER is not None:
        return _CLASSIFIER

    # Respect memory-limited environments: allow disabling the heavy model
    if os.environ.get("SKIP_ZERO_SHOT", "").lower() in ("1", "true", "yes"):
        logger.warning("SKIP_ZERO_SHOT is set — role classifier disabled, using rule-based fallback")
        return None

    try:
        from transformers import pipeline as hf_pipeline
        logger.info("Loading facebook/bart-large-mnli for zero-shot classification...")
        _CLASSIFIER = hf_pipeline(
            "zero-shot-classification",
            model="facebook/bart-large-mnli",
            device=-1,  # CPU only — no GPU required
        )
        logger.info("Zero-shot classifier loaded successfully")
    except Exception as exc:
        logger.error("Failed to load zero-shot classifier: %s", exc)
        _CLASSIFIER = None

    return _CLASSIFIER


# ── Rule-based fallback ────────────────────────────────────────────────────────

_RULE_MAP: list[tuple[list[str], str]] = [
    (["data engineer", "pipeline", "etl", "elt", "airflow", "spark", "kafka", "dbt"], "Data Engineer"),
    (["data scientist", "machine learning", "ml", "statistical", "modelling", "predictive"], "Data Scientist"),
    (["ml engineer", "mlops", "mlflow", "model deployment", "ai engineer"], "ML Engineer"),
    (["data analyst", "business intelligence", "bi analyst", "reporting analyst", "tableau", "power bi"], "Data Analyst"),
    (["devops", "site reliability", "sre", "infrastructure", "kubernetes", "terraform", "ci/cd"], "DevOps Engineer"),
    (["frontend", "front-end", "ui developer", "react developer", "angular", "vue developer"], "Frontend Developer"),
    (["backend", "back-end", "api developer", "django developer", "fastapi", "spring"], "Backend Developer"),
    (["full stack", "fullstack", "full-stack"], "Full Stack Developer"),
    (["software engineer", "software developer", "programmer", "software architect"], "Software Engineer"),
]


def _rule_based_classify(title: str, description: str = "") -> tuple[str, float]:
    """Simple keyword-based fallback classifier."""
    combined = (title + " " + description).lower()
    for keywords, label in _RULE_MAP:
        if any(kw in combined for kw in keywords):
            return label, 0.70
    return "Other", 0.50


def classify_role(title: str, description: str = "") -> tuple[str, float]:
    """
    Classify a single job into a role category.
    Returns (role_label, confidence_score).
    Uses zero-shot model if available, falls back to rule-based.
    """
    classifier = _load_classifier()

    if classifier is None:
        return _rule_based_classify(title, description)

    # Compose text: title carries most signal, add first 512 chars of description
    text = f"{title}. {description[:512]}"

    try:
        result = classifier(text, ROLE_LABELS, multi_label=False)
        top_label: str = result["labels"][0]
        top_score: float = float(result["scores"][0])
        return top_label, round(top_score, 4)
    except Exception as exc:
        logger.warning("Zero-shot classification failed: %s. Using rule-based fallback.", exc)
        return _rule_based_classify(title, description)


def classify_roles_batch(jobs: list[tuple[int, str, str]]) -> list[tuple[int, str, float]]:
    """
    Classify a batch of jobs.
    Input: list of (job_id, title, description)
    Output: list of (job_id, role_label, confidence)
    """
    results = []
    for job_id, title, description in jobs:
        label, score = classify_role(title, description)
        results.append((job_id, label, score))
    return results


# ── DB helpers ─────────────────────────────────────────────────────────────────

def insert_job_roles(roles: list[tuple[int, str, float]], conn) -> int:
    """Insert classified roles into raw_job_roles. Returns insert count."""
    if not roles:
        return 0

    sql = """
        INSERT INTO raw_job_roles (job_id, role_label, confidence_score)
        VALUES %s
        ON CONFLICT (job_id) DO UPDATE
            SET role_label = EXCLUDED.role_label,
                confidence_score = EXCLUDED.confidence_score
    """
    with conn.cursor() as cur:
        execute_values(cur, sql, roles)
    conn.commit()
    return len(roles)


def process_unclassified_jobs(conn) -> int:
    """Classify all jobs that don't yet have a role assignment."""
    select_sql = """
        SELECT j.id, j.title, COALESCE(j.description, '')
        FROM raw_jobs j
        WHERE NOT EXISTS (
            SELECT 1 FROM raw_job_roles r WHERE r.job_id = j.id
        )
        ORDER BY j.id
    """
    with conn.cursor() as cur:
        cur.execute(select_sql)
        rows = cur.fetchall()

    if not rows:
        logger.info("No unclassified jobs")
        return 0

    logger.info("Classifying %d jobs", len(rows))
    roles = classify_roles_batch([(r[0], r[1], r[2]) for r in rows])
    inserted = insert_job_roles(roles, conn)
    logger.info("Role classification complete. Inserted/updated %d rows", inserted)
    return inserted

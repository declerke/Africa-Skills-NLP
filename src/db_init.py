"""
Database initialisation: create PostgreSQL tables for the pipeline.
"""

from __future__ import annotations

import logging
import os

import psycopg2

logger = logging.getLogger(__name__)

CREATE_TABLES_SQL = """
-- Raw job postings
CREATE TABLE IF NOT EXISTS raw_jobs (
    id               SERIAL PRIMARY KEY,
    title            TEXT    NOT NULL,
    company          TEXT    NOT NULL DEFAULT 'N/A',
    location         TEXT    NOT NULL DEFAULT 'Kenya',
    salary_text      TEXT,
    salary_kes_monthly NUMERIC(12, 2),
    description      TEXT,
    posted_date      TEXT,
    url              TEXT    NOT NULL,
    source           TEXT    NOT NULL,
    seniority_level  TEXT    DEFAULT 'Mid',
    scraped_at       TIMESTAMPTZ DEFAULT NOW(),
    CONSTRAINT raw_jobs_url_unique UNIQUE (url)
);

-- Skills extracted from job descriptions
CREATE TABLE IF NOT EXISTS raw_job_skills (
    id             SERIAL PRIMARY KEY,
    job_id         INTEGER NOT NULL REFERENCES raw_jobs(id) ON DELETE CASCADE,
    skill_name     TEXT    NOT NULL,
    skill_category TEXT    NOT NULL DEFAULT 'Tool',
    CONSTRAINT raw_job_skills_unique UNIQUE (job_id, skill_name)
);

-- Classified job roles
CREATE TABLE IF NOT EXISTS raw_job_roles (
    id               SERIAL PRIMARY KEY,
    job_id           INTEGER NOT NULL REFERENCES raw_jobs(id) ON DELETE CASCADE,
    role_label       TEXT    NOT NULL,
    confidence_score NUMERIC(5, 4),
    CONSTRAINT raw_job_roles_job_unique UNIQUE (job_id)
);

-- Indexes for common query patterns
CREATE INDEX IF NOT EXISTS idx_raw_jobs_source        ON raw_jobs(source);
CREATE INDEX IF NOT EXISTS idx_raw_jobs_scraped_at    ON raw_jobs(scraped_at);
CREATE INDEX IF NOT EXISTS idx_raw_job_skills_job_id  ON raw_job_skills(job_id);
CREATE INDEX IF NOT EXISTS idx_raw_job_skills_name    ON raw_job_skills(skill_name);
CREATE INDEX IF NOT EXISTS idx_raw_job_roles_job_id   ON raw_job_roles(job_id);
CREATE INDEX IF NOT EXISTS idx_raw_job_roles_label    ON raw_job_roles(role_label);
"""


def get_connection(
    host: str | None = None,
    port: int | None = None,
    dbname: str | None = None,
    user: str | None = None,
    password: str | None = None,
):
    """Create and return a psycopg2 connection using env vars as defaults."""
    return psycopg2.connect(
        host=host or os.environ.get("DB_HOST", "localhost"),
        port=port or int(os.environ.get("DB_PORT", "5432")),
        dbname=dbname or os.environ.get("DB_NAME", "africa_skills"),
        user=user or os.environ.get("DB_USER", "africa_user"),
        password=password or os.environ.get("DB_PASSWORD", "africa_pass"),
    )


def init_database(conn=None, close_after: bool = True) -> None:
    """Create all tables and indexes. Safe to call repeatedly (IF NOT EXISTS)."""
    own_conn = conn is None
    if own_conn:
        conn = get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute(CREATE_TABLES_SQL)
        conn.commit()
        logger.info("Database tables initialised successfully")
    finally:
        if own_conn and close_after:
            conn.close()


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    init_database()

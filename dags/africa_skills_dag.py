"""
Airflow DAG: africa_skills_pipeline
Orchestrates the full Africa Skills Intelligence Pipeline.
"""

from __future__ import annotations

import logging
import os
import subprocess
import sys
from datetime import datetime, timedelta
from pathlib import Path

from airflow import DAG
from airflow.providers.standard.operators.python import PythonOperator

logger = logging.getLogger(__name__)

# ── DAG defaults ──────────────────────────────────────────────────────────────

default_args = {
    "owner": "africa_skills",
    "retries": 2,
    "retry_delay": timedelta(minutes=5),
    "email_on_failure": False,
    "email_on_retry": False,
}

# ── Shared DB connection helper (inside tasks) ────────────────────────────────

def _get_conn():
    """Return a psycopg2 connection using Airflow env vars."""
    import psycopg2
    return psycopg2.connect(
        host=os.environ.get("PIPELINE_DB_HOST", "postgres"),
        port=int(os.environ.get("PIPELINE_DB_PORT", "5432")),
        dbname=os.environ.get("PIPELINE_DB_NAME", "africa_skills"),
        user=os.environ.get("PIPELINE_DB_USER", "africa_user"),
        password=os.environ.get("PIPELINE_DB_PASSWORD", "africa_pass"),
    )


# ── Task functions ─────────────────────────────────────────────────────────────

def task_scrape_job_boards(**context):
    """Task 1: Scrape all three job boards and insert to raw_jobs."""
    sys.path.insert(0, "/opt/airflow")
    from src.db_init import init_database
    from src.scraper import scrape_all_sources, upsert_raw_jobs

    conn = _get_conn()
    try:
        init_database(conn, close_after=False)
        jobs = scrape_all_sources(max_pages_per_source=3)
        inserted = upsert_raw_jobs(jobs, conn)
        logger.info("Scrape complete: %d jobs scraped, %d new inserts", len(jobs), inserted)
        context["ti"].xcom_push(key="scraped_count", value=len(jobs))
        context["ti"].xcom_push(key="inserted_count", value=inserted)
    finally:
        conn.close()


def task_extract_skills(**context):
    """Task 2: Extract skills from all unprocessed jobs."""
    sys.path.insert(0, "/opt/airflow")
    from src.skill_extractor import process_unprocessed_jobs

    conn = _get_conn()
    try:
        total = process_unprocessed_jobs(conn)
        context["ti"].xcom_push(key="skills_inserted", value=total)
    finally:
        conn.close()


def task_classify_roles(**context):
    """Task 3: Zero-shot classify job roles for unclassified jobs."""
    sys.path.insert(0, "/opt/airflow")
    from src.role_classifier import process_unclassified_jobs

    conn = _get_conn()
    try:
        total = process_unclassified_jobs(conn)
        context["ti"].xcom_push(key="roles_classified", value=total)
    finally:
        conn.close()


def task_extract_salaries(**context):
    """Task 4: Extract salary figures from text for jobs missing salary_kes_monthly."""
    sys.path.insert(0, "/opt/airflow")
    from src.salary_extractor import update_salaries

    conn = _get_conn()
    try:
        total = update_salaries(conn)
        context["ti"].xcom_push(key="salaries_updated", value=total)
    finally:
        conn.close()


def task_run_dbt(**context):
    """Task 5: Run dbt deps then dbt models."""
    dbt_dir = Path("/opt/airflow/dbt")
    profiles_dir = dbt_dir

    env = os.environ.copy()
    env["DBT_PROFILES_DIR"] = str(profiles_dir)

    common = ["--project-dir", str(dbt_dir), "--profiles-dir", str(profiles_dir)]

    # Install packages first (dbt_utils etc.)
    deps = subprocess.run(
        ["dbt", "deps"] + common,
        capture_output=True, text=True, env=env, timeout=120,
    )
    logger.info("dbt deps stdout:\n%s", deps.stdout[-1000:])
    if deps.returncode != 0:
        raise RuntimeError(f"dbt deps failed:\n{deps.stderr[-1000:]}")

    cmd = ["dbt", "run"] + common + ["--select", "africa_skills", "--no-use-colors"]

    result = subprocess.run(
        cmd,
        capture_output=True,
        text=True,
        env=env,
        timeout=600,
    )

    logger.info("dbt run stdout:\n%s", result.stdout[-3000:])
    if result.returncode != 0:
        logger.error("dbt run stderr:\n%s", result.stderr[-2000:])
        raise RuntimeError(f"dbt run failed with exit code {result.returncode}")

    logger.info("dbt run completed successfully")


def task_refresh_cache(**context):
    """Task 6: Touch cache sentinel file so Streamlit knows to re-query."""
    cache_dir = Path("/opt/airflow/cache")
    cache_dir.mkdir(parents=True, exist_ok=True)
    sentinel = cache_dir / "last_refresh.txt"
    sentinel.write_text(datetime.utcnow().isoformat() + "\n")
    logger.info("Cache refreshed: %s", sentinel)


# ── DAG definition ────────────────────────────────────────────────────────────

with DAG(
    dag_id="africa_skills_pipeline",
    description="Africa Skills Intelligence: scrape → NLP → dbt → dashboard cache",
    schedule="@daily",
    start_date=datetime(2025, 1, 1),
    catchup=False,
    default_args=default_args,
    tags=["africa", "skills", "nlp", "data-engineering"],
    doc_md="""
## Africa Skills Intelligence Pipeline

Scrapes tech job boards (BrighterMonday, MyJobMag, Fuzu),
runs NLP skill extraction + role classification + salary parsing,
then transforms via dbt and refreshes dashboard cache.

**Schedule:** Daily
**Owner:** africa_skills
""",
) as dag:

    scrape = PythonOperator(
        task_id="scrape_job_boards",
        python_callable=task_scrape_job_boards,
        doc="Scrape BrighterMonday, MyJobMag, Fuzu → insert to raw_jobs",
    )

    extract_skills = PythonOperator(
        task_id="extract_skills",
        python_callable=task_extract_skills,
        doc="spaCy EntityRuler skill extraction → raw_job_skills",
    )

    classify_roles = PythonOperator(
        task_id="classify_roles",
        python_callable=task_classify_roles,
        doc="Zero-shot role classification → raw_job_roles",
    )

    extract_salaries = PythonOperator(
        task_id="extract_salaries",
        python_callable=task_extract_salaries,
        doc="Regex + NLP salary extraction → update raw_jobs.salary_kes_monthly",
    )

    run_dbt = PythonOperator(
        task_id="run_dbt_models",
        python_callable=task_run_dbt,
        doc="Run all dbt models for africa_skills project",
    )

    refresh_cache = PythonOperator(
        task_id="refresh_cache",
        python_callable=task_refresh_cache,
        doc="Touch cache sentinel to signal Streamlit dashboard to re-query",
    )

    # ── Task dependencies ─────────────────────────────────────────────────────
    scrape >> extract_skills >> classify_roles >> extract_salaries >> run_dbt >> refresh_cache

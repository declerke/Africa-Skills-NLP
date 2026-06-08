#!/bin/bash
# Initialise the africa_skills database and user alongside the airflow DB.
set -e

psql -v ON_ERROR_STOP=1 --username "$POSTGRES_USER" --dbname "$POSTGRES_DB" <<-EOSQL
    DO \$\$
    BEGIN
        IF NOT EXISTS (SELECT FROM pg_catalog.pg_roles WHERE rolname = 'africa_user') THEN
            CREATE USER africa_user WITH PASSWORD 'africa_pass';
        END IF;
    END
    \$\$;

    SELECT 'CREATE DATABASE africa_skills OWNER africa_user'
    WHERE NOT EXISTS (SELECT FROM pg_database WHERE datname = 'africa_skills') \gexec

    GRANT ALL PRIVILEGES ON DATABASE africa_skills TO africa_user;
EOSQL

# Connect to africa_skills and create schema + tables
psql -v ON_ERROR_STOP=1 --username "$POSTGRES_USER" --dbname "africa_skills" <<-EOSQL
    GRANT ALL ON SCHEMA public TO africa_user;
    ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT ALL ON TABLES TO africa_user;
    ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT ALL ON SEQUENCES TO africa_user;

    -- Raw job postings
    CREATE TABLE IF NOT EXISTS raw_jobs (
        id                 SERIAL PRIMARY KEY,
        title              TEXT    NOT NULL,
        company            TEXT    NOT NULL DEFAULT 'N/A',
        location           TEXT    NOT NULL DEFAULT 'Kenya',
        salary_text        TEXT,
        salary_kes_monthly NUMERIC(12, 2),
        description        TEXT,
        posted_date        TEXT,
        url                TEXT    NOT NULL,
        source             TEXT    NOT NULL,
        seniority_level    TEXT    DEFAULT 'Mid',
        scraped_at         TIMESTAMPTZ DEFAULT NOW(),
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

    -- Indexes
    CREATE INDEX IF NOT EXISTS idx_raw_jobs_source       ON raw_jobs(source);
    CREATE INDEX IF NOT EXISTS idx_raw_jobs_scraped_at   ON raw_jobs(scraped_at);
    CREATE INDEX IF NOT EXISTS idx_raw_job_skills_job_id ON raw_job_skills(job_id);
    CREATE INDEX IF NOT EXISTS idx_raw_job_skills_name   ON raw_job_skills(skill_name);
    CREATE INDEX IF NOT EXISTS idx_raw_job_roles_job_id  ON raw_job_roles(job_id);
    CREATE INDEX IF NOT EXISTS idx_raw_job_roles_label   ON raw_job_roles(role_label);
EOSQL

# 🌍 Africa Skills Intelligence: Tech Job Market Analytics Pipeline

**Africa Skills Intelligence** is a production-grade data engineering pipeline that scrapes live tech job postings from six African job boards, applies a multi-stage NLP processing chain to extract skill mentions, classify job roles, and parse salary figures, then transforms the enriched data through a dbt layer and surfaces the results across a five-tab Streamlit analytics dashboard. It implements a **scrape → NLP → transform → visualise** architecture — raw HTML and JSON from job listing pages feed a PostgreSQL warehouse, a spaCy EntityRuler extracts structured skills, keyword-based role classification assigns every posting to one of ten standardised tech roles, and dbt aggregates the data into mart tables powering real-time insights on skill demand, employer distribution, salary ranges, and hiring locations across Kenya and East Africa.

| Metric | Value |
|--------|-------|
| Job postings scraped | **357** (across 6 sources) |
| Unique employers | **94** |
| Skills identified | **19** distinct skills across 6 categories |
| Job roles classified | **357** (10 role categories) |
| Postings with date | **81** (CorporateStaffing · RemoteOK) |
| Postings with salary | **6** (RemoteOK USD ranges) |
| Airflow DAG tasks | **6** |
| dbt models | **8** (2 staging · 1 intermediate · 5 marts) |
| dbt tests | **59/59 PASS** |
| Dashboard tabs | **5** |
| API cost | **$0** — open sources + local stack |

---

## 🎯 Project Goal

Tech hiring in Kenya and across East Africa is fragmented across dozens of job boards, each with a different format, different listing structure, and no unified view of which skills employers are actually requesting. A data engineer trying to understand what Python frameworks are in demand in Nairobi, which companies are the most active tech hirers on the continent, or how seniority levels map to salary ranges has no single source of truth.

Africa Skills Intelligence automates that work. The pipeline scrapes live job listings daily from six sources covering Kenya's primary job boards and a remote-work platform with global tech roles, applies NLP extraction to pull structured skills from unstructured job titles and descriptions, classifies every posting into one of ten standardised tech role buckets, and aggregates the results into mart tables that answer the questions a job seeker, hiring manager, or workforce analyst would actually ask: What are the most in-demand skills right now? Which employers are hiring the most? What does the seniority pyramid look like for data engineering roles? Where in Kenya are the hiring hotspots?

---

## 🧬 System Architecture

**1. Scraping — Multi-source job board ingestion** — `src/scraper.py` scrapes six sources using two rendering strategies: Playwright headless Chromium for BrighterMonday (Alpine.js SPA that renders no job cards without JavaScript) and Fuzu (Cloudflare-protected, requires JS challenge bypass); and `requests` + BeautifulSoup for the four server-rendered sources (MyJobMag `li.mag-b` cards, CorporateStaffing `div.entry-content-wrap` WordPress cards with `time.entry-date[datetime]` date extraction, JobWebKenya `li.job` WP Job Manager cards with `at Company` title pattern extraction). RemoteOK uses its public JSON API and returns structured job data including salary ranges in USD, posting dates, and skill tags. All scrapers upsert results into `public.raw_jobs` via `ON CONFLICT (url) DO NOTHING`, making every run idempotent.

**2. NLP — Skill extraction** — `src/skill_extractor.py` uses spaCy's EntityRuler with a custom pattern file covering 19 skills across six categories (Language, Framework, Cloud, Database, Tool, Soft) to scan job titles and descriptions and write matched skills to `public.raw_job_skills`. The EntityRuler approach was chosen over a transformer model because it runs CPU-only, produces zero false positives for exactly-matched skill names, and processes 357 records in seconds.

**3. NLP — Role classification** — `src/role_classifier.py` applies keyword-based classification to assign every job to one of ten standardised tech roles: Data Engineer, Data Scientist, Software Engineer, DevOps Engineer, Data Analyst, ML Engineer, Backend Developer, Frontend Developer, Full Stack Developer, or Other. The `SKIP_ZERO_SHOT` environment variable disables the optional zero-shot classification path — keyword matching alone produces accurate results for structured job titles.

**4. NLP — Salary extraction** — `src/salary_extractor.py` applies regex patterns targeting KES/KSh salary ranges and USD salary figures. Salary coverage is sparse (6 records) because Kenyan job boards rarely publish salary on listing cards — RemoteOK is the primary source via its `salary_min`/`salary_max` API fields.

**5. dbt transformation layer** — 8 models across three layers built with dbt-core 1.9.1 and dbt-postgres 1.9.1. The staging layer creates two views (`stg_jobs`, `stg_job_skills`) that clean and standardise raw tables. The intermediate layer materialises `int_job_enriched` as an ephemeral CTE (inlined into mart SQL at compile time, never written to disk). Five mart tables aggregate to the exact grain each dashboard component needs: `mart_skill_demand`, `mart_role_distribution`, `mart_employer_landscape`, `mart_location_analysis`, and `mart_salary_ranges`. A `generate_schema_name` macro prevents dbt-postgres from prepending the target schema and creating `africa_skills_marts` instead of `marts`.

**6. PostgreSQL initialisation** — `scripts/init_postgres.sh` creates all three raw tables (`raw_jobs`, `raw_job_skills`, `raw_job_roles`) with indexes at container start time via Docker's `docker-entrypoint-initdb.d` hook. Tables exist before any other service starts, preventing the Streamlit dashboard from crashing with `relation does not exist` before the first DAG run completes.

**7. Streamlit dashboard** — `app.py` serves a five-tab dark-themed analytics dashboard on port 8501, built from a separate `python:3.11-slim` image that does not include the Airflow ML stack. Each data loader uses `@st.cache_data(ttl=300)` with a fresh psycopg2 connection per query (`autocommit=True`) to prevent aborted-transaction state from poisoning a shared cached connection. A **Refresh Data** button in the sidebar calls `st.cache_data.clear()` for on-demand updates.

All six stages run as an **Apache Airflow 3.0 DAG** (`africa_skills_pipeline`) with a dedicated `airflow-dag-processor` service handling DAG file parsing (required in Airflow 3.0 — the scheduler no longer parses DAG files), `airflow dags reserialize` in init for immediate DAG visibility on first boot, and `@daily` schedule.

---

## 🛠️ Technical Stack

| Layer | Tool | Version |
|-------|------|---------|
| Orchestration | Apache Airflow (LocalExecutor, AIP-72 Task SDK) | 3.0.1 |
| Database | PostgreSQL | 15-alpine |
| Data transformation | dbt-core + dbt-postgres | 1.9.1 |
| Web scraping (SPA / Cloudflare) | Playwright + Chromium | 1.47.0 |
| Web scraping (server-rendered) | requests + BeautifulSoup4 | 2.33+ / 4.12+ |
| NLP — skill extraction | spaCy EntityRuler | 3.7+ |
| NLP — language model | en_core_web_sm | — |
| Deep learning runtime (CPU) | PyTorch (CPU wheel) | 2.2+ |
| Transformers | HuggingFace transformers | 4.40+ |
| Dashboard | Streamlit | 1.45+ |
| Visualisation | Plotly Express + Graph Objects | 5.x |
| Containerisation | Docker Compose (7 services) | — |
| Language | Python | 3.11 |

---

## 📊 Performance & Results

- **357 unique job postings** scraped across 6 sources: MyJobMag **130** · CorporateStaffing **71** · JobWebKenya **62** · BrighterMonday **56** · RemoteOK **21** · Fuzu **17**
- **Full 6-task DAG** completes in approximately **4 minutes** end-to-end; the scrape task alone takes ~65 seconds (Playwright browser launch × 2 sources + 4 HTTP scrapers + RemoteOK API call)
- **94 unique employers** identified after deduplication across all sources
- **19 skills tracked** across 6 categories; all 357 jobs classified for role label; **81 postings** carry a parsed `posted_date` (CorporateStaffing WordPress `time.entry-date` datetime attribute + RemoteOK API ISO date field)
- **59 dbt tests — 59/59 PASS**: 22 source tests across 3 raw tables · 15 staging model tests · 22 mart model tests
- **CPU-only PyTorch** (`--index-url https://download.pytorch.org/whl/cpu`) reduces the Airflow image from ~3.5 GB to ~1.2 GB; the separate Streamlit image (`python:3.11-slim`) at ~280 MB avoids rebuilding the ML stack for dashboard-only changes

---

## 📸 Dashboard

### Overview — Pipeline Status & Source Breakdown

![Africa Skills Intelligence Overview](assets/african%20skills%20intelligence.png)

*Six-KPI banner (jobs indexed, top skill, top employer, median salary, largest source, date coverage) with the source breakdown donut showing the 357-job distribution across all six boards.*

![Job Posting Timeline and Jobs by City](assets/job%20posting%20timeline%2C%20jobs%20by%20city.png)

*Stacked bar timeline of the 81 dated job postings (CorporateStaffing and RemoteOK) alongside city-level job distribution. Nairobi dominates with the remainder split across Remote and Other Kenya.*

### Skills Radar

![Skills Radar](assets/skills%20radar.png)

*Top in-demand skills ranked by job posting count with category colour coding. A slider adjusts how many skills are displayed.*

![Skill Demand Detail and Full Skills Table](assets/demand%2C%20explore%2C%20full%20skills.png)

*Category demand donut, per-category skill drill-down selector, and the full skill coverage table showing demand rank, job count, and percentage of all postings.*

### Roles & Seniority

![Roles and Seniority](assets/roles%20and%20seniority.png)

*Job count by role (bar chart), seniority pyramid (funnel), and role × seniority heatmap showing how each tech role distributes across Junior, Mid, Senior, Lead, and Manager bands.*

![Average Salary by Role and Role × Seniority Heatmap](assets/Average%20Salary%20by%20Role%2C%20Role%20%C3%97%20Seniority%20Heatmap.png)

*Average salary by role (where salary data is available from RemoteOK) and the role × seniority heatmap with intensity scaled to job count.*

### Employers & Salary

![Employers and Salary](assets/employers%20and%20salary.png)

*Top employers by job posting count, colour-coded by primary source. A slider controls how many employers are displayed (10–60).*

![Salary Distribution, Median by Seniority, and Statistics Table](assets/salary%20dist%2C%20median%2C%20statistic.png)

*Box-and-whisker salary distribution by role (min, P25, median, P75, max from `mart_salary_ranges`) and median salary by seniority level — sourced from RemoteOK USD salary fields.*

![Hiring Hotspots](assets/hiring%20hotspots.png)

*Hiring hotspot bar chart and city breakdown table showing job count, employer count, top role, and top seniority per location.*

### Job Explorer

![Job Explorer](assets/job%20explorer.png)

*Filterable job table with source, role, seniority, company, and skill-text filters. Each row links to the original job posting via a clickable URL.*

![Skill Frequency and Source Mix](assets/skill%2C%20source.png)

*Skill frequency chart and source mix donut for the current filter state — updates dynamically as filters are applied.*

### Airflow DAG — 6/6 Successful Tasks

![Airflow Successful DAG Runs](assets/succesful%20dag%20runs.png)

*All six pipeline tasks completing successfully: `scrape_job_boards → extract_skills → classify_roles → extract_salaries → run_dbt_models → refresh_cache`.*

---

## 📑 Data Sources

| Source | Method | Jobs | Date | Salary | Notes |
|--------|--------|------|------|--------|-------|
| [MyJobMag Kenya](https://www.myjobmag.co.ke) | requests + BS4 (`li.mag-b`) | 130 | ✗ | ✗ | Server-rendered; pagination via `/jobs/page/N` |
| [CorporateStaffing Kenya](https://www.corporatestaffing.co.ke) | requests + BS4 (`div.entry-content-wrap`) | 71 | ✓ | partial | WordPress; date from `time.entry-date[datetime]` attribute |
| [JobWebKenya](https://jobwebkenya.com) | requests + BS4 (`li.job, li.job-featured`) | 62 | ✗ | ✗ | WP Job Manager; company parsed from "Title at Company" pattern |
| [BrighterMonday Kenya](https://www.brightermonday.co.ke) | Playwright + JSON intercept | 56 | ✗ | ✗ | Alpine.js SPA; network interception with HTML fallback |
| [RemoteOK](https://remoteok.com) | JSON API (`/api`) | 21 | ✓ ISO | ✓ USD | Filtered to tech tags; `salary_min`/`salary_max` fields |
| [Fuzu Kenya](https://fuzu.com) | Playwright + JS bypass | 17 | ✗ | ✗ | Cloudflare-protected; Playwright handles JS challenge |

> **CareerPointKenya** was initially included as a seventh source but excluded after its SSL certificate expired (`SSLCertVerificationError: certificate verify failed`) — scraping resumed zero results on all retry attempts.

---

## 🧠 Key Design Decisions

**1. Playwright for BrighterMonday and Fuzu, not requests** — BrighterMonday renders job cards entirely in JavaScript via Alpine.js; a plain `requests.get()` returns an empty shell with no DOM job nodes. Fuzu is behind Cloudflare's JS challenge which blocks `requests` with a 403. Both required a real browser. Playwright with `wait_until="networkidle"` captures both the rendered HTML and the API JSON responses that the SPA fetches — when a JSON response containing job objects is intercepted, it is parsed directly (richer data); the rendered HTML is the fallback. This is the same pattern proven in the JobSense project, where both scrapers were rewritten from zero-result stubs after the requests-only approach returned nothing.

**2. Separate `Dockerfile.streamlit` with `python:3.11-slim`** — the Airflow worker image includes CPU-only PyTorch (~200 MB), HuggingFace transformers (~500 MB), spaCy, and Playwright — totalling ~1.2 GB compressed. Building the dashboard from the same image would double the disk footprint for every layer change, which on a 35 GB development SSD caused the disk to fill completely during initial builds. The Streamlit image uses `python:3.11-slim` with only `streamlit, plotly, pandas, psycopg2-binary, python-dotenv` and builds in under 30 seconds. Changes to `app.py` no longer require re-pulling the ML stack.

**3. CPU-only PyTorch via `--index-url https://download.pytorch.org/whl/cpu`** — `pip install torch` without an explicit index URL fetches the CUDA build from PyPI (~2 GB). Using `--index-url` (not `--extra-index-url`, which still resolves PyPI first) forces the CPU wheel (~200 MB). On a machine without a GPU, the CUDA build wastes 1.8 GB of disk and provides no runtime benefit. This was discovered after the SSD filled completely during the first build attempt before the flag was introduced.

**4. PostgreSQL table creation at init time, not inside DAG tasks** — the Streamlit dashboard queries `public.raw_jobs` on startup. If tables are only created inside Airflow task callables, the dashboard crashes with `relation "public.raw_jobs" does not exist` on every startup before the first successful DAG run. Moving DDL to `scripts/init_postgres.sh` (picked up by Docker's `docker-entrypoint-initdb.d` hook) ensures all three raw tables exist before any dependent service starts.

**5. `airflow-dag-processor` as a required separate service** — in Airflow 3.0, the scheduler no longer parses DAG files. The dag-processor is a dedicated process that reads the `dags/` folder and writes parsed DAG definitions to the metadata database. Without it, `airflow dags list` returns "No data found" even when the DAG file is syntactically valid and present at the expected path. Adding `airflow dags reserialize` to the `airflow-init` command ensures the DAG is immediately visible in the UI after first boot without waiting for the processor's next scan interval.

**6. Fresh psycopg2 connection per query in Streamlit** — `@st.cache_resource` keeps a single persistent connection across all Streamlit reruns. When any query fails (for example, querying a table before the first DAG run completes), PostgreSQL puts the connection into an aborted-transaction state and every subsequent query returns `current transaction is aborted, commands ignored until end of transaction block`. Replacing the shared cached connection with a fresh `psycopg2.connect()` + `autocommit=True` per query eliminates this failure mode entirely. The overhead of per-query connection setup is negligible for a dashboard serving one user.

**7. `generate_schema_name` macro for dbt schema resolution** — dbt's default `generate_schema_name` implementation prepends `target.schema` to custom schema names, turning `schema: marts` into `africa_skills_marts` in the generated DDL. The Streamlit queries address `marts.mart_skill_demand` directly; if dbt creates the table at `africa_skills_marts.mart_skill_demand`, all dashboard queries fail with relation-not-found errors. The macro override returns `custom_schema_name` unchanged when one is specified, ensuring staging and mart schemas resolve as `staging.*` and `marts.*`.

**8. `::numeric` cast in `mart_salary_ranges` for PostgreSQL round()** — PostgreSQL's two-argument `round(value, scale)` function requires the first argument to be `numeric`. `percentile_cont()`, `avg()`, `min()`, `max()`, and `stddev()` all return `double precision`, which triggers `function round(double precision, integer) does not exist`. All round() calls in `mart_salary_ranges` cast their arguments with `::numeric` before rounding. This is a PostgreSQL-specific type system constraint that does not exist in other SQL dialects like DuckDB or Redshift.

---

## 📂 Project Structure

```text
africa-skills-nlp/
├── dags/
│   └── africa_skills_dag.py            # Airflow DAG — 6 tasks, @daily, dag-processor-aware
├── src/
│   ├── scraper.py                      # 6-source scraper: Playwright (BM, Fuzu) + requests (MJM, CS, JWK) + JSON API (RemoteOK)
│   ├── skill_extractor.py              # spaCy EntityRuler — 19 skills, 6 categories
│   ├── skill_patterns.py               # EntityRuler pattern definitions with canonical name map
│   ├── role_classifier.py              # Keyword-based role classification — 10 tech role buckets
│   ├── salary_extractor.py             # Regex KES/USD salary parser + seniority extractor
│   └── db_init.py                      # Idempotent CREATE TABLE IF NOT EXISTS helpers
├── dbt/
│   ├── models/
│   │   ├── staging/
│   │   │   ├── stg_jobs.sql            # Cleans raw_jobs; casts id → job_id; normalises seniority
│   │   │   ├── stg_job_skills.sql      # Deduplicates raw_job_skills; adds skill_row_id surrogate key
│   │   │   ├── schema.yml              # 15 tests: not_null, unique, accepted_values (source × 6, seniority × 5)
│   │   │   └── sources.yml             # 22 source tests across raw_jobs, raw_job_skills, raw_job_roles
│   │   ├── intermediate/
│   │   │   └── int_job_enriched.sql    # Ephemeral CTE — joins jobs + roles + salary; compiled inline into mart SQL
│   │   └── marts/
│   │       ├── mart_skill_demand.sql           # Skills ranked by job count + pct_jobs_requiring
│   │       ├── mart_role_distribution.sql      # Role × seniority matrix with avg salary and skill count
│   │       ├── mart_employer_landscape.sql     # Top employers by posting volume, source, seniority
│   │       ├── mart_location_analysis.sql      # City-level job counts + avg salary (::numeric cast)
│   │       ├── mart_salary_ranges.sql          # Salary P25/median/P75 via percentile_cont(...)::numeric
│   │       └── schema.yml                      # 22 tests: not_null, unique, dbt_utils composite PKs
│   ├── macros/
│   │   └── generate_schema_name.sql    # Prevents africa_skills_marts prefix; resolves as staging/marts
│   ├── dbt_project.yml                 # staging: view · intermediate: ephemeral · marts: table
│   ├── profiles.yml                    # PostgreSQL target from PIPELINE_DB_* env vars
│   └── packages.yml                    # dbt_utils dependency for composite PK tests
├── scripts/
│   └── init_postgres.sh               # Creates raw_jobs, raw_job_skills, raw_job_roles at postgres init time
├── app.py                             # Streamlit dashboard — 5 tabs, fresh-connection-per-query pattern
├── Dockerfile                         # Airflow worker image — Playwright + CPU-only torch + spaCy + dbt-postgres (~1.2 GB)
├── Dockerfile.streamlit               # python:3.11-slim — streamlit, plotly, pandas, psycopg2 only (~280 MB)
├── docker-compose.yml                 # 7 services: postgres, airflow-init, api-server, scheduler,
│                                      #   dag-processor, airflow-worker, dashboard
├── requirements-streamlit.txt         # Streamlit image dependencies
├── requirements.txt                   # Local dev dependencies
├── assets/                            # 12 dashboard screenshots
├── .env.example                       # PIPELINE_DB_*, AIRFLOW__CORE__*, JWT secret, SKIP_ZERO_SHOT
└── .gitignore                         # .env, __pycache__, dbt/target/, dbt/dbt_packages/
```

---

## ⚙️ Installation & Setup

### Prerequisites

- Docker Desktop (4 GB RAM recommended — Playwright + torch in the Airflow image)
- Git

### Steps

```bash
# Clone
git clone https://github.com/declerke/Africa-Skills-NLP.git
cd Africa-Skills-NLP

# Configure environment (defaults work for local Docker — no API keys required)
cp .env.example .env

# Build and start all 7 services
docker compose up -d
```

First build takes 8–12 minutes: CPU-only PyTorch (~200 MB), Playwright Chromium (~180 MB), spaCy `en_core_web_sm`, and dbt-postgres compile from source. Subsequent builds use Docker layer cache.

```bash
# Wait for scheduler to be ready (~3-4 minutes), then trigger the DAG
docker compose exec airflow-scheduler airflow dags trigger africa_skills_pipeline

# Or use the Airflow UI at http://localhost:8080 (admin / admin)
```

| Service | URL | Credentials |
|---------|-----|------------|
| Streamlit dashboard | http://localhost:8501 | — |
| Airflow UI | http://localhost:8080 | admin / admin |
| PostgreSQL | localhost:5432 | africa_user / africa_pass |

### Environment Variables

| Variable | Default | Description |
|----------|---------|-------------|
| `PIPELINE_DB_HOST` | `postgres` | PostgreSQL host for Airflow tasks |
| `PIPELINE_DB_NAME` | `africa_skills` | Pipeline database name |
| `PIPELINE_DB_USER` | `africa_user` | Database user |
| `PIPELINE_DB_PASSWORD` | `africa_pass` | Database password |
| `SKIP_ZERO_SHOT` | `true` | Skip zero-shot BART model; use keyword classifier |
| `TRANSFORMERS_CACHE` | `/opt/airflow/model_cache` | HuggingFace model cache path |

---

## 🗄️ dbt Models

| Model | Layer | Materialisation | Description |
|-------|-------|----------------|-------------|
| `stg_jobs` | Staging | View | Selects from `raw_jobs`; casts `id` → `job_id`; extracts `scraped_date`; coalesces null `seniority_level` to `'Mid'` |
| `stg_job_skills` | Staging | View | Deduplicates `raw_job_skills`; adds `skill_row_id` surrogate key via `row_number()`; exposes `skill_name` and `skill_category` |
| `int_job_enriched` | Intermediate | Ephemeral | Left-joins `stg_jobs` with `raw_job_roles` and `raw_jobs.salary_kes_monthly`; adds `role_label`; compiled inline into mart CTEs (dbt found 8 models, ran 7 — ephemeral CTEs are not run as standalone steps) |
| `mart_skill_demand` | Mart | Table | Counts distinct jobs per skill; computes `pct_jobs_requiring`; assigns `demand_rank` via `row_number()` |
| `mart_role_distribution` | Mart | Table | Groups by `(role_label, seniority_level)`; computes `job_count`, `avg_skill_count`, `avg_salary_kes`, `pct_of_all_jobs`, `pct_within_role` |
| `mart_employer_landscape` | Mart | Table | Groups by company; aggregates `job_count`, `distinct_roles`, salary range, `primary_source`, `most_common_seniority`, `last_seen_date`; assigns `employer_rank` |
| `mart_location_analysis` | Mart | Table | Normalises location strings to city names via CASE WHEN; counts jobs and distinct employers per city; uses `round(avg_salary_kes::numeric, 0)` for PostgreSQL type compatibility |
| `mart_salary_ranges` | Mart | Table | Computes P25/median/P75 via `percentile_cont(...)::numeric` (cast required — PostgreSQL `round()` rejects `double precision` with a scale argument); filters to `salary_kes_monthly > 0` |

**59 dbt tests — 59/59 PASS:**
- **Sources (22):** `not_null` + `unique` on `raw_jobs.id` and `raw_jobs.url`; `accepted_values` on `raw_jobs.source` (6 values); `not_null` + `relationships` on `raw_job_skills.job_id` and `raw_job_roles.job_id`; `accepted_values` on `skill_category` (6 values), `role_label` (10 values), and `seniority_level` (5 values)
- **Staging (15):** `not_null` + `unique` on `stg_jobs.job_id` and `stg_jobs.url`; `accepted_values` on `source` (6 values) and `seniority_level` (5 values); `not_null` + `unique` on `stg_job_skills.skill_row_id`; `accepted_values` on `skill_category`
- **Marts (22):** `not_null` + `unique` on skill names, employer names, and city names; `dbt_utils.unique_combination_of_columns` on `(role_label, seniority_level)` in `mart_role_distribution` and `mart_salary_ranges`; `not_null` on all KPI aggregate columns

---

## 🎓 Skills Demonstrated

- **Apache Airflow 3.0 DAG design** — AIP-72 Task SDK operator imports from `airflow.providers.standard.operators.python`; `airflow-dag-processor` as a required standalone service (Airflow 3.0 scheduler no longer parses DAG files); `airflow dags reserialize` in init for immediate DAG visibility; `service_completed_successfully` dependency condition on `airflow-init`; `AIRFLOW__CORE__EXECUTION_API_SERVER_URL` pointing to `/execution/` on the api-server (port 8793 is the log server only); `@daily` schedule with `catchup=False`

- **Multi-strategy web scraping** — Playwright headless Chromium for JavaScript SPAs (BrighterMonday Alpine.js network JSON interception + rendered HTML fallback) and Cloudflare-protected sites (Fuzu JS challenge bypass); `requests` + BeautifulSoup4 for server-rendered WordPress job boards with site-specific selectors (`li.mag-b`, `div.entry-content-wrap`, `li.job`, `li.job-featured`); REST JSON API consumption (RemoteOK) with tag-based relevance filtering; `ON CONFLICT (url) DO NOTHING` upsert pattern for idempotent daily runs across 357 postings from 6 sources

- **NLP pipeline engineering** — spaCy EntityRuler for zero-false-positive skill extraction using custom pattern files covering 19 skills across 6 categories; CPU-only inference without GPU dependency; keyword-based role classification across 10 tech role categories using `_RULE_MAP`; regex salary parsing targeting KES, KSh, and USD range formats; seniority extraction from job title text patterns; lazy spaCy model loading to avoid re-loading across repeated calls

- **dbt multi-layer transformation** — 3-layer model architecture (staging views → ephemeral intermediate CTE → mart tables); `generate_schema_name` macro preventing dbt-postgres default schema nesting (`africa_skills_marts` → `marts`); 59 data quality tests including `accepted_values` on 6 source names, 10 role labels, 5 seniority levels, and 6 skill categories; `dbt_utils.unique_combination_of_columns` composite PK tests; `dbt deps` step in the DAG to install `dbt_utils` before `dbt run`; PostgreSQL-specific `::numeric` cast for `round(percentile_cont(...), scale)` — a type system constraint absent in DuckDB and Redshift

- **Docker multi-service orchestration** — 7-service stack with two purpose-built images (Airflow ML image ~1.2 GB and Streamlit slim image ~280 MB); CPU-only PyTorch via `--index-url` (not `--extra-index-url`) to enforce the 200 MB wheel over the 2 GB CUDA build; `docker-entrypoint-initdb.d` hook for PostgreSQL schema initialisation before dependent services start; WSL2 VHDX compaction (`wsl --shutdown` + `Optimize-VHD`) to reclaim virtual disk space after large image builds

- **PostgreSQL data engineering** — `CONSTRAINT raw_jobs_url_unique UNIQUE (url)` enabling `ON CONFLICT DO NOTHING` upsert; `TIMESTAMPTZ DEFAULT NOW()` for scraped_at; `NUMERIC(12,2)` for salary fields; GIN index on description for text search; schema separation (`public` for raw, `staging` and `marts` for dbt output); `autocommit=True` on Streamlit connections to prevent aborted-transaction cascade failures across the 94-employer, 357-job dataset

- **Streamlit dashboard engineering** — 5-tab dark-themed dashboard (`bg: #080b14`, surface `#111827`, card `#161d2f`) with `SOURCE_COLORS` dict applied consistently across all charts; plotly unified layout dict merged via `{**LAYOUT, "height": height, **kwargs}` to prevent duplicate keyword argument errors when overriding `showlegend`; per-query fresh connections with `autocommit=True`; `st.cache_data.clear()` on sidebar Refresh Data button; `@st.cache_data(ttl=300)` aligned to daily Airflow cadence; 5 filters in Job Explorer (Source, Role, Seniority, Company top-50, Skill text)

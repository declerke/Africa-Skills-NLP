"""
Curated list of 80+ tech skill patterns for spaCy EntityRuler.
Each pattern maps a skill name to a category.
"""

SKILL_PATTERNS = [
    # ── Programming Languages ──────────────────────────────────────────────────
    {"label": "SKILL", "pattern": "Python",           "id": "Language"},
    {"label": "SKILL", "pattern": "python",           "id": "Language"},
    {"label": "SKILL", "pattern": "SQL",              "id": "Language"},
    {"label": "SKILL", "pattern": "R",                "id": "Language"},
    {"label": "SKILL", "pattern": "Java",             "id": "Language"},
    {"label": "SKILL", "pattern": "Scala",            "id": "Language"},
    {"label": "SKILL", "pattern": "Go",               "id": "Language"},
    {"label": "SKILL", "pattern": "Golang",           "id": "Language"},
    {"label": "SKILL", "pattern": "JavaScript",       "id": "Language"},
    {"label": "SKILL", "pattern": "TypeScript",       "id": "Language"},
    {"label": "SKILL", "pattern": "Bash",             "id": "Language"},
    {"label": "SKILL", "pattern": "Shell scripting",  "id": "Language"},
    {"label": "SKILL", "pattern": "C++",              "id": "Language"},
    {"label": "SKILL", "pattern": "Rust",             "id": "Language"},
    {"label": "SKILL", "pattern": "PHP",              "id": "Language"},
    {"label": "SKILL", "pattern": "Ruby",             "id": "Language"},
    {"label": "SKILL", "pattern": "Kotlin",           "id": "Language"},
    {"label": "SKILL", "pattern": "Swift",            "id": "Language"},

    # ── Frameworks & Libraries ─────────────────────────────────────────────────
    {"label": "SKILL", "pattern": "FastAPI",          "id": "Framework"},
    {"label": "SKILL", "pattern": "Django",           "id": "Framework"},
    {"label": "SKILL", "pattern": "Flask",            "id": "Framework"},
    {"label": "SKILL", "pattern": "React",            "id": "Framework"},
    {"label": "SKILL", "pattern": "React.js",         "id": "Framework"},
    {"label": "SKILL", "pattern": "Next.js",          "id": "Framework"},
    {"label": "SKILL", "pattern": "Vue.js",           "id": "Framework"},
    {"label": "SKILL", "pattern": "Angular",          "id": "Framework"},
    {"label": "SKILL", "pattern": "Node.js",          "id": "Framework"},
    {"label": "SKILL", "pattern": "Spring Boot",      "id": "Framework"},
    {"label": "SKILL", "pattern": "Express.js",       "id": "Framework"},
    {"label": "SKILL", "pattern": "Pandas",           "id": "Framework"},
    {"label": "SKILL", "pattern": "NumPy",            "id": "Framework"},
    {"label": "SKILL", "pattern": "Scikit-learn",     "id": "Framework"},
    {"label": "SKILL", "pattern": "sklearn",          "id": "Framework"},
    {"label": "SKILL", "pattern": "TensorFlow",       "id": "Framework"},
    {"label": "SKILL", "pattern": "PyTorch",          "id": "Framework"},
    {"label": "SKILL", "pattern": "Keras",            "id": "Framework"},
    {"label": "SKILL", "pattern": "Hugging Face",     "id": "Framework"},
    {"label": "SKILL", "pattern": "LangChain",        "id": "Framework"},
    {"label": "SKILL", "pattern": "Streamlit",        "id": "Framework"},
    {"label": "SKILL", "pattern": "Plotly",           "id": "Framework"},
    {"label": "SKILL", "pattern": "Matplotlib",       "id": "Framework"},
    {"label": "SKILL", "pattern": "Seaborn",          "id": "Framework"},
    {"label": "SKILL", "pattern": "dbt",              "id": "Framework"},
    {"label": "SKILL", "pattern": "DBT",              "id": "Framework"},

    # ── Cloud Platforms ────────────────────────────────────────────────────────
    {"label": "SKILL", "pattern": "AWS",              "id": "Cloud"},
    {"label": "SKILL", "pattern": "Amazon Web Services", "id": "Cloud"},
    {"label": "SKILL", "pattern": "GCP",              "id": "Cloud"},
    {"label": "SKILL", "pattern": "Google Cloud",     "id": "Cloud"},
    {"label": "SKILL", "pattern": "Azure",            "id": "Cloud"},
    {"label": "SKILL", "pattern": "Microsoft Azure",  "id": "Cloud"},
    {"label": "SKILL", "pattern": "BigQuery",         "id": "Cloud"},
    {"label": "SKILL", "pattern": "Snowflake",        "id": "Cloud"},
    {"label": "SKILL", "pattern": "Databricks",       "id": "Cloud"},
    {"label": "SKILL", "pattern": "Redshift",         "id": "Cloud"},
    {"label": "SKILL", "pattern": "S3",               "id": "Cloud"},
    {"label": "SKILL", "pattern": "Lambda",           "id": "Cloud"},
    {"label": "SKILL", "pattern": "Cloud Storage",    "id": "Cloud"},

    # ── Databases ──────────────────────────────────────────────────────────────
    {"label": "SKILL", "pattern": "PostgreSQL",       "id": "Database"},
    {"label": "SKILL", "pattern": "MySQL",            "id": "Database"},
    {"label": "SKILL", "pattern": "MongoDB",          "id": "Database"},
    {"label": "SKILL", "pattern": "Redis",            "id": "Database"},
    {"label": "SKILL", "pattern": "Elasticsearch",   "id": "Database"},
    {"label": "SKILL", "pattern": "DynamoDB",         "id": "Database"},
    {"label": "SKILL", "pattern": "Cassandra",        "id": "Database"},
    {"label": "SKILL", "pattern": "SQLite",           "id": "Database"},
    {"label": "SKILL", "pattern": "DuckDB",           "id": "Database"},
    {"label": "SKILL", "pattern": "ClickHouse",       "id": "Database"},
    {"label": "SKILL", "pattern": "Neo4j",            "id": "Database"},
    {"label": "SKILL", "pattern": "MariaDB",          "id": "Database"},

    # ── Data Engineering Tools ────────────────────────────────────────────────
    {"label": "SKILL", "pattern": "Apache Airflow",   "id": "Tool"},
    {"label": "SKILL", "pattern": "Airflow",          "id": "Tool"},
    {"label": "SKILL", "pattern": "Apache Kafka",     "id": "Tool"},
    {"label": "SKILL", "pattern": "Kafka",            "id": "Tool"},
    {"label": "SKILL", "pattern": "Apache Spark",     "id": "Tool"},
    {"label": "SKILL", "pattern": "Spark",            "id": "Tool"},
    {"label": "SKILL", "pattern": "PySpark",          "id": "Tool"},
    {"label": "SKILL", "pattern": "Flink",            "id": "Tool"},
    {"label": "SKILL", "pattern": "Hadoop",           "id": "Tool"},
    {"label": "SKILL", "pattern": "Hive",             "id": "Tool"},
    {"label": "SKILL", "pattern": "Presto",           "id": "Tool"},
    {"label": "SKILL", "pattern": "Trino",            "id": "Tool"},
    {"label": "SKILL", "pattern": "Luigi",            "id": "Tool"},
    {"label": "SKILL", "pattern": "Prefect",          "id": "Tool"},
    {"label": "SKILL", "pattern": "Dagster",          "id": "Tool"},
    {"label": "SKILL", "pattern": "dlt",              "id": "Tool"},
    {"label": "SKILL", "pattern": "Delta Lake",       "id": "Tool"},
    {"label": "SKILL", "pattern": "Apache Iceberg",   "id": "Tool"},
    {"label": "SKILL", "pattern": "Iceberg",          "id": "Tool"},

    # ── DevOps / Infrastructure ────────────────────────────────────────────────
    {"label": "SKILL", "pattern": "Docker",           "id": "Tool"},
    {"label": "SKILL", "pattern": "Kubernetes",       "id": "Tool"},
    {"label": "SKILL", "pattern": "k8s",              "id": "Tool"},
    {"label": "SKILL", "pattern": "Terraform",        "id": "Tool"},
    {"label": "SKILL", "pattern": "Ansible",          "id": "Tool"},
    {"label": "SKILL", "pattern": "Jenkins",          "id": "Tool"},
    {"label": "SKILL", "pattern": "GitHub Actions",   "id": "Tool"},
    {"label": "SKILL", "pattern": "CI/CD",            "id": "Tool"},
    {"label": "SKILL", "pattern": "Helm",             "id": "Tool"},
    {"label": "SKILL", "pattern": "Prometheus",       "id": "Tool"},
    {"label": "SKILL", "pattern": "Grafana",          "id": "Tool"},

    # ── BI & Visualization ─────────────────────────────────────────────────────
    {"label": "SKILL", "pattern": "Tableau",          "id": "Tool"},
    {"label": "SKILL", "pattern": "Power BI",         "id": "Tool"},
    {"label": "SKILL", "pattern": "Looker",           "id": "Tool"},
    {"label": "SKILL", "pattern": "Superset",         "id": "Tool"},
    {"label": "SKILL", "pattern": "Metabase",         "id": "Tool"},
    {"label": "SKILL", "pattern": "Qlik",             "id": "Tool"},
    {"label": "SKILL", "pattern": "Excel",            "id": "Tool"},

    # ── ML / AI ────────────────────────────────────────────────────────────────
    {"label": "SKILL", "pattern": "Machine Learning", "id": "Tool"},
    {"label": "SKILL", "pattern": "Deep Learning",    "id": "Tool"},
    {"label": "SKILL", "pattern": "NLP",              "id": "Tool"},
    {"label": "SKILL", "pattern": "MLOps",            "id": "Tool"},
    {"label": "SKILL", "pattern": "MLflow",           "id": "Tool"},
    {"label": "SKILL", "pattern": "XGBoost",          "id": "Tool"},
    {"label": "SKILL", "pattern": "LightGBM",         "id": "Tool"},
    {"label": "SKILL", "pattern": "BERT",             "id": "Tool"},
    {"label": "SKILL", "pattern": "GPT",              "id": "Tool"},
    {"label": "SKILL", "pattern": "LLM",              "id": "Tool"},
    {"label": "SKILL", "pattern": "computer vision",  "id": "Tool"},
    {"label": "SKILL", "pattern": "OpenCV",           "id": "Tool"},
    {"label": "SKILL", "pattern": "RAG",              "id": "Tool"},
    {"label": "SKILL", "pattern": "vector database",  "id": "Tool"},

    # ── Soft / Collaboration ───────────────────────────────────────────────────
    {"label": "SKILL", "pattern": "Git",              "id": "Soft"},
    {"label": "SKILL", "pattern": "GitHub",           "id": "Soft"},
    {"label": "SKILL", "pattern": "GitLab",           "id": "Soft"},
    {"label": "SKILL", "pattern": "Agile",            "id": "Soft"},
    {"label": "SKILL", "pattern": "Scrum",            "id": "Soft"},
    {"label": "SKILL", "pattern": "Jira",             "id": "Soft"},
    {"label": "SKILL", "pattern": "REST API",         "id": "Soft"},
    {"label": "SKILL", "pattern": "RESTful",          "id": "Soft"},
    {"label": "SKILL", "pattern": "GraphQL",          "id": "Soft"},
    {"label": "SKILL", "pattern": "microservices",    "id": "Soft"},
    {"label": "SKILL", "pattern": "API development",  "id": "Soft"},
    {"label": "SKILL", "pattern": "data modeling",    "id": "Soft"},
    {"label": "SKILL", "pattern": "data warehousing", "id": "Soft"},
    {"label": "SKILL", "pattern": "ETL",              "id": "Soft"},
    {"label": "SKILL", "pattern": "ELT",              "id": "Soft"},
    {"label": "SKILL", "pattern": "data pipelines",   "id": "Soft"},
    {"label": "SKILL", "pattern": "statistical analysis", "id": "Soft"},
]


SKILL_CATEGORY_MAP: dict[str, str] = {
    p["pattern"]: p["id"] for p in SKILL_PATTERNS
}

# Canonical display name: lower -> canonical
CANONICAL_SKILL: dict[str, str] = {
    p["pattern"].lower(): p["pattern"] for p in SKILL_PATTERNS
}

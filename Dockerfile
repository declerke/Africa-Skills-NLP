FROM apache/airflow:3.0.1-python3.11

USER root

RUN apt-get update && apt-get install -y --no-install-recommends \
    gcc g++ libpq-dev curl \
    # Playwright / Chromium system dependencies
    libnss3 libnspr4 libatk1.0-0 libatk-bridge2.0-0 libcups2 libdrm2 \
    libdbus-1-3 libatspi2.0-0 libx11-6 libxcomposite1 libxdamage1 \
    libxext6 libxfixes3 libxrandr2 libgbm1 libxcb1 libxkbcommon0 \
    libpango-1.0-0 libcairo2 libasound2 libx11-xcb1 libxcursor1 \
    libgtk-3-0 libglib2.0-0 fonts-liberation \
    && rm -rf /var/lib/apt/lists/*

USER airflow

# CPU-only torch — ~200 MB vs ~2 GB for the CUDA build
RUN pip install --no-cache-dir \
    torch>=2.2.0 --index-url https://download.pytorch.org/whl/cpu

RUN pip install --no-cache-dir \
    "dbt-core==1.9.1" \
    "dbt-postgres==1.9.1" \
    beautifulsoup4>=4.12.0 \
    requests>=2.33.0 \
    transformers>=4.40.0 \
    spacy>=3.7.0 \
    playwright==1.47.0 \
    psycopg2-binary>=2.9.9 \
    python-dotenv>=1.2.0 \
    pandas>=2.2.0

# Download spaCy model and Playwright Chromium browser
RUN python -m spacy download en_core_web_sm
RUN playwright install chromium

WORKDIR /opt/airflow

COPY --chown=airflow:root src/ /opt/airflow/src/
COPY --chown=airflow:root dbt/  /opt/airflow/dbt/

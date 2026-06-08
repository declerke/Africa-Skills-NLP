"""
spaCy EntityRuler-based skill extractor.
Loads the curated skill pattern list and extracts skills from job description text.
"""

from __future__ import annotations

import logging
from typing import Optional

import spacy
from spacy.language import Language
from spacy.pipeline import EntityRuler
from psycopg2.extras import execute_values

from src.skill_patterns import SKILL_PATTERNS, SKILL_CATEGORY_MAP, CANONICAL_SKILL

logger = logging.getLogger(__name__)

_NLP: Optional[Language] = None


def _build_nlp() -> Language:
    """Build and cache a spaCy pipeline with EntityRuler for skill extraction."""
    try:
        nlp = spacy.load("en_core_web_sm")
    except OSError:
        logger.warning("en_core_web_sm not found, using blank English model")
        nlp = spacy.blank("en")

    # Remove existing NER to avoid conflicts when adding custom entity ruler
    if "ner" in nlp.pipe_names:
        nlp.remove_pipe("ner")

    ruler: EntityRuler = nlp.add_pipe("entity_ruler", config={"overwrite_ents": True})

    # Build patterns for EntityRuler
    # Use lower-cased phrase patterns for case-insensitive matching
    patterns = []
    for skill in SKILL_PATTERNS:
        # Exact pattern (as written — mixed case)
        patterns.append({
            "label": "SKILL",
            "pattern": skill["pattern"],
            "id": skill["id"],
        })
        # Lower-cased variant to catch case variations
        lower = skill["pattern"].lower()
        if lower != skill["pattern"]:
            patterns.append({
                "label": "SKILL",
                "pattern": lower,
                "id": skill["id"],
            })

    ruler.add_patterns(patterns)
    return nlp


def get_nlp() -> Language:
    global _NLP
    if _NLP is None:
        _NLP = _build_nlp()
    return _NLP


def _ents_to_skills(doc) -> list[dict[str, str]]:
    seen: set[str] = set()
    results: list[dict[str, str]] = []
    for ent in doc.ents:
        if ent.label_ != "SKILL":
            continue
        raw = ent.text.strip()
        canonical = CANONICAL_SKILL.get(raw.lower(), raw)
        key = canonical.lower()
        if key in seen:
            continue
        seen.add(key)
        category = SKILL_CATEGORY_MAP.get(canonical) or SKILL_CATEGORY_MAP.get(raw) or "Tool"
        results.append({"skill_name": canonical, "skill_category": category})
    return results


def extract_skills(text: str) -> list[dict[str, str]]:
    """
    Extract skills from job description text using spaCy EntityRuler.

    Returns a list of dicts:
        {"skill_name": str, "skill_category": str}

    Deduplicates by canonical skill name.
    """
    if not text or not text.strip():
        return []
    nlp = get_nlp()
    doc = nlp(text[:100_000])
    return _ents_to_skills(doc)


def extract_skills_batch(texts: list[str]) -> list[list[dict[str, str]]]:
    """
    Batch extraction using nlp.pipe for efficiency.
    Returns a list (same length as texts) where each element is a skill list.
    """
    if not texts:
        return []

    nlp = get_nlp()
    truncated = [t[:100_000] for t in texts]
    results: list[list[dict[str, str]]] = []

    for doc in nlp.pipe(truncated, batch_size=32):
        results.append(_ents_to_skills(doc))

    return results


# ── DB helpers ─────────────────────────────────────────────────────────────────

def insert_job_skills(job_id: int, skills: list[dict[str, str]], conn) -> int:
    """Insert extracted skills into raw_job_skills. Returns insert count."""
    if not skills:
        return 0

    sql = """
        INSERT INTO raw_job_skills (job_id, skill_name, skill_category)
        VALUES %s
        ON CONFLICT (job_id, skill_name) DO NOTHING
    """
    values = [(job_id, s["skill_name"], s["skill_category"]) for s in skills]
    with conn.cursor() as cur:
        execute_values(cur, sql, values)
    conn.commit()
    return len(values)


def process_unprocessed_jobs(conn) -> int:
    """
    Find all jobs without skill extractions and run the extractor.
    Returns total skills inserted.
    """
    select_sql = """
        SELECT j.id, j.title || ' ' || COALESCE(j.description, '') AS text
        FROM raw_jobs j
        WHERE NOT EXISTS (
            SELECT 1 FROM raw_job_skills s WHERE s.job_id = j.id
        )
        ORDER BY j.id
    """
    with conn.cursor() as cur:
        cur.execute(select_sql)
        rows = cur.fetchall()

    if not rows:
        logger.info("No unprocessed jobs for skill extraction")
        return 0

    job_ids = [r[0] for r in rows]
    texts = [r[1] for r in rows]

    logger.info("Extracting skills from %d jobs", len(job_ids))
    batch_results = extract_skills_batch(texts)

    total_inserted = 0
    for job_id, skills in zip(job_ids, batch_results):
        total_inserted += insert_job_skills(job_id, skills, conn)

    logger.info("Skill extraction complete. Inserted %d skill rows", total_inserted)
    return total_inserted

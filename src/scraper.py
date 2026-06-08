"""
Multi-source job scraper: BrighterMonday, MyJobMag, Fuzu, CorporateStaffing,
JobWebKenya, CareerPointKenya, RemoteOK.

Rendering strategy:
  Playwright  — BrighterMonday (Alpine.js SPA), Fuzu (Cloudflare)
  requests+BS4 — MyJobMag, CorporateStaffing, JobWebKenya, CareerPointKenya
  JSON API    — RemoteOK
"""

from __future__ import annotations

import logging
import random
import re
import time
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Optional

import requests
from bs4 import BeautifulSoup
from psycopg2.extras import execute_values

logger = logging.getLogger(__name__)

USER_AGENTS = [
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/125.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
]


def _ua() -> str:
    return random.choice(USER_AGENTS)


def _clean(text: str) -> str:
    return re.sub(r"\s+", " ", text or "").strip()


def _parse_date(raw: str) -> str:
    """Try ISO / common formats; return empty string on failure."""
    if not raw:
        return ""
    raw = raw.strip()
    for fmt in ("%Y-%m-%dT%H:%M:%S%z", "%Y-%m-%dT%H:%M:%S", "%Y-%m-%d",
                "%B %d, %Y", "%b %d, %Y", "%d %B %Y", "%d %b %Y"):
        try:
            return datetime.strptime(raw.split("+")[0].split("Z")[0], fmt).strftime("%Y-%m-%d")
        except ValueError:
            continue
    # ISO with timezone offset suffix (e.g. 2025-06-01T10:00:00+03:00)
    try:
        return datetime.fromisoformat(raw.replace("Z", "+00:00")).strftime("%Y-%m-%d")
    except Exception:
        return ""


def _fetch(url: str, timeout: int = 20) -> Optional[BeautifulSoup]:
    headers = {"User-Agent": _ua(), "Accept-Language": "en-US,en;q=0.9"}
    try:
        resp = requests.get(url, headers=headers, timeout=timeout)
        resp.raise_for_status()
        return BeautifulSoup(resp.text, "html.parser")
    except requests.RequestException as e:
        logger.warning("[fetch] %s → %s", url, e)
        return None


# ── Data model ────────────────────────────────────────────────────────────────

@dataclass
class JobPosting:
    title: str
    company: str
    location: str
    salary_text: str
    description: str
    posted_date: str
    url: str
    source: str
    scraped_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())

    def to_dict(self) -> dict:
        return {
            "title": self.title, "company": self.company, "location": self.location,
            "salary_text": self.salary_text, "description": self.description,
            "posted_date": self.posted_date, "url": self.url, "source": self.source,
            "scraped_at": self.scraped_at,
        }


# ── BrighterMonday (Playwright) ───────────────────────────────────────────────

BM_BASE = "https://www.brightermonday.co.ke"
BM_QUERIES = [
    "data+engineer", "data+analyst", "software+engineer", "developer",
    "IT+officer", "systems+analyst", "business+intelligence",
]


def scrape_brightermonday(max_pages: int = 5) -> list[JobPosting]:
    from playwright.sync_api import sync_playwright

    jobs: list[JobPosting] = []
    seen_urls: set[str] = set()
    query_count = min(max_pages, len(BM_QUERIES))

    with sync_playwright() as p:
        browser = p.chromium.launch(
            headless=True,
            args=["--no-sandbox", "--disable-dev-shm-usage", "--disable-gpu"],
        )

        for query in BM_QUERIES[:query_count]:
            url = f"{BM_BASE}/jobs?q={query}"
            captured_json: list = []

            context = browser.new_context(
                user_agent=_ua(), viewport={"width": 1280, "height": 800}
            )
            page = context.new_page()

            def _on_response(resp, _c=captured_json):
                try:
                    if resp.status != 200:
                        return
                    if "json" not in resp.headers.get("content-type", ""):
                        return
                    if any(t in resp.url for t in ["/jobs", "/listings", "/search", "/api", "/v1", "/v2"]):
                        _c.append(resp.json())
                except Exception:
                    pass

            page.on("response", _on_response)
            html_content = None
            try:
                page.goto(url, wait_until="networkidle", timeout=30000)
                page.wait_for_timeout(1500)
                html_content = page.content()
            except Exception as e:
                logger.warning("[BrighterMonday] '%s' failed: %s", query, e)
            finally:
                context.close()

            json_jobs = _bm_parse_json(captured_json, seen_urls)
            if json_jobs:
                jobs.extend(json_jobs)
            elif html_content:
                jobs.extend(_bm_parse_html(html_content, seen_urls))

        browser.close()

    logger.info("BrighterMonday: collected %d job postings", len(jobs))
    return jobs


def _bm_parse_json(responses: list, seen_urls: set) -> list[JobPosting]:
    result = []
    for data in responses:
        items: list = []
        if isinstance(data, list):
            items = data
        elif isinstance(data, dict):
            for key in ("jobs", "results", "data", "listings", "items"):
                if data.get(key):
                    items = data[key]
                    break
        for item in items:
            if not isinstance(item, dict):
                continue
            title = item.get("title") or item.get("name") or item.get("job_title") or item.get("position")
            url = item.get("url") or item.get("link") or item.get("posting_url") or item.get("job_url")
            if not title or not url:
                continue
            if not url.startswith("http"):
                url = f"{BM_BASE}{url}"
            if url in seen_urls:
                continue
            seen_urls.add(url)

            raw_date = (item.get("posted_date") or item.get("date") or
                        item.get("created_at") or item.get("published_at") or "")
            raw_salary = (item.get("salary") or item.get("salary_text") or
                          item.get("salary_range") or "")
            raw_desc = item.get("description") or item.get("snippet") or item.get("summary") or ""

            result.append(JobPosting(
                title=_clean(title)[:255],
                company=_clean(item.get("company") or item.get("employer") or item.get("organisation") or "N/A")[:255],
                location=_clean(item.get("location") or item.get("city") or "Nairobi")[:255],
                salary_text=_clean(str(raw_salary))[:500],
                description=str(raw_desc)[:2000],
                posted_date=_parse_date(str(raw_date)),
                url=url,
                source="BrighterMonday",
            ))
    return result


def _bm_parse_html(html: str, seen_urls: set) -> list[JobPosting]:
    soup = BeautifulSoup(html, "html.parser")
    result = []
    for link in soup.select('a[href*="/listings/"]'):
        href = link.get("href", "")
        if not href:
            continue
        url = href if href.startswith("http") else f"{BM_BASE}{href}"
        if url in seen_urls:
            continue
        seen_urls.add(url)
        title = _clean(link.get_text())
        if not title or len(title) < 4:
            continue
        card = link.parent
        for _ in range(6):
            if card is None:
                break
            if card.name in ("article", "div", "li", "section"):
                if len(card.get_text(" ", strip=True)) > len(title) + 10:
                    break
            card = card.parent
        company, location = "N/A", "Nairobi"
        if card:
            co = card.select_one('a[href*="/company/"]')
            if co:
                company = _clean(co.get_text())[:255]
            lower = card.get_text(" ", strip=True).lower()
            for loc in ["nairobi", "mombasa", "kisumu", "eldoret", "nakuru", "remote"]:
                if loc in lower:
                    location = loc.title()
                    break
        result.append(JobPosting(
            title=title[:255], company=company, location=location,
            salary_text="", description="", posted_date="", url=url, source="BrighterMonday",
        ))
    return result


# ── MyJobMag (requests + BS4) ─────────────────────────────────────────────────

MJM_BASE = "https://www.myjobmag.co.ke"


def scrape_myjobmag(max_pages: int = 5) -> list[JobPosting]:
    jobs: list[JobPosting] = []
    headers = {"User-Agent": _ua(), "Accept-Language": "en-US,en;q=0.9"}

    for page_num in range(1, max_pages + 1):
        url = f"{MJM_BASE}/jobs/" if page_num == 1 else f"{MJM_BASE}/jobs/page/{page_num}"
        try:
            resp = requests.get(url, headers=headers, timeout=20)
            resp.raise_for_status()
        except requests.RequestException as e:
            logger.warning("[MyJobMag] Page %d failed: %s", page_num, e)
            break

        soup = BeautifulSoup(resp.text, "html.parser")
        cards = soup.select("li.mag-b")
        if not cards:
            logger.info("[MyJobMag] No cards on page %d, stopping.", page_num)
            break

        for card in cards:
            try:
                title_el = card.select_one("h2 a, h3 a")
                if not title_el:
                    continue
                title = _clean(title_el.get_text())
                href = title_el.get("href", "")
                job_url = href if href.startswith("http") else f"{MJM_BASE}{href}"

                comp_el = card.select_one(".company-name, [class*='company'], [class*='employer']")
                company = _clean(comp_el.get_text())[:255] if comp_el else "N/A"

                loc_el = card.select_one(".location, [class*='location']")
                location = _clean(loc_el.get_text())[:255] if loc_el else "Kenya"

                sal_el = card.select_one("[class*='salary']")
                salary_text = _clean(sal_el.get_text())[:500] if sal_el else ""

                date_el = card.select_one("time, [class*='date'], [class*='posted']")
                posted_date = ""
                if date_el:
                    dt = date_el.get("datetime") or date_el.get_text()
                    posted_date = _parse_date(dt)

                jobs.append(JobPosting(
                    title=title[:255], company=company, location=location,
                    salary_text=salary_text, description="", posted_date=posted_date,
                    url=job_url, source="MyJobMag",
                ))
            except Exception as e:
                logger.debug("[MyJobMag] Card parse error: %s", e)

        logger.info("[MyJobMag] Page %d: %d cards", page_num, len(cards))
        time.sleep(random.uniform(1.2, 2.0))

    logger.info("MyJobMag: collected %d job postings", len(jobs))
    return jobs


# ── Fuzu (Playwright) ─────────────────────────────────────────────────────────

FUZU_BASE = "https://fuzu.com"
FUZU_JOBS_URL = f"{FUZU_BASE}/kenya/jobs"


def scrape_fuzu(max_pages: int = 3) -> list[JobPosting]:
    from playwright.sync_api import sync_playwright

    jobs: list[JobPosting] = []
    seen_urls: set[str] = set()

    with sync_playwright() as p:
        browser = p.chromium.launch(
            headless=True,
            args=["--no-sandbox", "--disable-dev-shm-usage"],
        )
        context = browser.new_context(
            user_agent=_ua(), viewport={"width": 1280, "height": 800}
        )

        for page_num in range(1, max_pages + 1):
            url = f"{FUZU_JOBS_URL}?page={page_num}"
            captured_json: list = []
            page = context.new_page()

            def _on_response(resp, _c=captured_json):
                try:
                    if resp.status != 200:
                        return
                    if "json" not in resp.headers.get("content-type", ""):
                        return
                    if any(t in resp.url for t in ["/jobs", "/api", "/search"]):
                        _c.append(resp.json())
                except Exception:
                    pass

            page.on("response", _on_response)
            html_content = None
            try:
                page.goto(url, wait_until="networkidle", timeout=30000)
                page.wait_for_timeout(1500)
                html_content = page.content()
            except Exception as e:
                logger.warning("[Fuzu] Page %d failed: %s", page_num, e)
                page.close()
                break
            finally:
                try:
                    page.close()
                except Exception:
                    pass

            json_jobs = _fuzu_parse_json(captured_json, seen_urls)
            if json_jobs:
                jobs.extend(json_jobs)
            elif html_content:
                html_jobs = _fuzu_parse_html(html_content, seen_urls)
                jobs.extend(html_jobs)
                if not html_jobs:
                    break

        context.close()
        browser.close()

    logger.info("Fuzu: collected %d job postings", len(jobs))
    return jobs


def _fuzu_parse_json(responses: list, seen_urls: set) -> list[JobPosting]:
    result = []
    for data in responses:
        items: list = []
        if isinstance(data, list):
            items = data
        elif isinstance(data, dict):
            for key in ("jobs", "results", "data", "listings", "items"):
                if data.get(key):
                    items = data[key]
                    break
        for item in items:
            if not isinstance(item, dict):
                continue
            title = item.get("title") or item.get("name") or item.get("job_title")
            url = item.get("url") or item.get("link") or item.get("posting_url")
            if not title or not url:
                continue
            if not url.startswith("http"):
                url = f"{FUZU_BASE}{url}"
            if url in seen_urls:
                continue
            seen_urls.add(url)
            raw_date = item.get("posted_date") or item.get("date") or item.get("created_at") or ""
            result.append(JobPosting(
                title=_clean(title)[:255],
                company=_clean(item.get("company") or item.get("employer") or "N/A")[:255],
                location=_clean(item.get("location") or "Kenya")[:255],
                salary_text="",
                description=item.get("description") or "",
                posted_date=_parse_date(str(raw_date)),
                url=url,
                source="Fuzu",
            ))
    return result


def _fuzu_parse_html(html: str, seen_urls: set) -> list[JobPosting]:
    soup = BeautifulSoup(html, "html.parser")
    result = []
    for link in soup.select('a[href*="/kenya/jobs/"]'):
        href = link.get("href", "")
        if not href:
            continue
        url = href if href.startswith("http") else f"{FUZU_BASE}{href}"
        if url in seen_urls:
            continue
        seen_urls.add(url)
        title_el = link.select_one("h2, h3, [class*='title']")
        title = _clean((title_el or link).get_text())
        if not title or len(title) < 4:
            continue
        card = link.parent
        for _ in range(6):
            if card is None:
                break
            if card.name in ("article", "div", "li", "section"):
                if len(card.get_text(" ", strip=True)) > len(title) + 10:
                    break
            card = card.parent
        company, location = "N/A", "Kenya"
        if card:
            co = card.select_one('a[href*="/company/"], a[href*="/employer/"]')
            if co:
                company = _clean(co.get_text())[:255]
            lower = card.get_text(" ", strip=True).lower()
            for loc in ["nairobi", "mombasa", "kisumu", "eldoret", "nakuru", "remote"]:
                if loc in lower:
                    location = loc.title()
                    break
        result.append(JobPosting(
            title=title[:255], company=company, location=location,
            salary_text="", description="", posted_date="", url=url, source="Fuzu",
        ))
    return result


# ── CorporateStaffing (requests + BS4) ───────────────────────────────────────

CS_BASE = "https://www.corporatestaffing.co.ke"
CS_JOBS_URL = f"{CS_BASE}/jobs"


def scrape_corporatestaffing(max_pages: int = 5) -> list[JobPosting]:
    jobs: list[JobPosting] = []

    for page_num in range(1, max_pages + 1):
        url = f"{CS_JOBS_URL}/page/{page_num}/" if page_num > 1 else f"{CS_JOBS_URL}/"
        soup = _fetch(url)
        if not soup:
            break

        cards = soup.select("div.entry-content-wrap")
        if not cards:
            logger.info("[CorporateStaffing] No cards on page %d, stopping.", page_num)
            break

        for card in cards:
            try:
                title_el = card.select_one("h2.entry-title a, h2 a, h3 a")
                if not title_el:
                    continue
                title = _clean(title_el.get_text())
                href = title_el.get("href", "")
                job_url = href if href.startswith("http") else f"{CS_BASE}{href}"

                # Category links used as company proxy (WordPress)
                cat_el = card.select_one(".category-links a, .entry-taxonomies a")
                company = _clean(cat_el.get_text())[:255] if cat_el else "Corporate Staffing"

                # Extract location from title or card text
                card_text = card.get_text(" ", strip=True).lower()
                location = "Nairobi"
                for loc in ["nairobi", "mombasa", "kisumu", "eldoret", "nakuru", "remote", "kenya"]:
                    if loc in card_text:
                        location = loc.title()
                        break

                # Date from <time> element
                date_el = card.select_one("time.entry-date, time[datetime]")
                posted_date = ""
                if date_el:
                    raw = date_el.get("datetime") or date_el.get_text()
                    posted_date = _parse_date(raw)

                # Salary hint from card text
                salary_match = re.search(
                    r"(KES|KSh|Kshs?|salary)[^\n]{0,60}([\d,]+)", card_text, re.IGNORECASE
                )
                salary_text = _clean(salary_match.group(0))[:500] if salary_match else ""

                jobs.append(JobPosting(
                    title=title[:255], company=company, location=location,
                    salary_text=salary_text, description="", posted_date=posted_date,
                    url=job_url, source="CorporateStaffing",
                ))
            except Exception as e:
                logger.debug("[CorporateStaffing] Card parse error: %s", e)

        logger.info("[CorporateStaffing] Page %d: %d cards", page_num, len(cards))
        time.sleep(random.uniform(1.0, 1.8))

    logger.info("CorporateStaffing: collected %d job postings", len(jobs))
    return jobs


# ── JobWebKenya (requests + BS4) ──────────────────────────────────────────────

JWK_BASE = "https://jobwebkenya.com"


def scrape_jobwebkenya(max_pages: int = 5) -> list[JobPosting]:
    jobs: list[JobPosting] = []
    seen_urls: set[str] = set()

    for page_num in range(1, max_pages + 1):
        url = f"{JWK_BASE}/" if page_num == 1 else f"{JWK_BASE}/jobs/page/{page_num}/"
        soup = _fetch(url)
        if not soup:
            break

        cards = soup.select("li.job, li.job-featured, li.job-alt")
        if not cards:
            logger.info("[JobWebKenya] No cards on page %d, stopping.", page_num)
            break

        page_count = 0
        for card in cards:
            try:
                # Find job link — avoid social share buttons
                job_link = None
                for a in card.find_all("a", href=True):
                    href = a["href"]
                    if ("jobwebkenya.com/jobs/" in href and
                            not any(s in href for s in ["facebook", "twitter", "linkedin"])):
                        job_link = a
                        break
                if not job_link:
                    continue

                href = job_link["href"]
                if href in seen_urls:
                    continue
                seen_urls.add(href)

                title = _clean(job_link.get_text())
                if not title or len(title) < 5:
                    continue

                # Extract company from "Job Title at Company Name" pattern
                company = "N/A"
                at_match = re.search(r"\bat\b(.+)$", title, re.IGNORECASE)
                if at_match:
                    company = _clean(at_match.group(1))[:255]
                    title = _clean(title[: at_match.start()])[:255]
                else:
                    lista = card.select_one("div.lista")
                    if lista:
                        first = lista.get_text(" ", strip=True).split(".")[0].strip()
                        if first and len(first) < 100:
                            company = first[:255]

                # Location
                location = "Kenya"
                for div in card.find_all("div"):
                    txt = div.get_text(strip=True)
                    if txt.startswith("Location:"):
                        location = _clean(txt.replace("Location:", ""))[:255] or "Kenya"
                        break

                # Posted date
                date_el = card.select_one("time, [class*='date']")
                posted_date = ""
                if date_el:
                    raw = date_el.get("datetime") or date_el.get_text()
                    posted_date = _parse_date(raw)

                # Deadline as fallback date signal
                if not posted_date:
                    deadline_el = card.select_one("[class*='deadline'], [class*='closing']")
                    if deadline_el:
                        posted_date = _parse_date(deadline_el.get_text())

                jobs.append(JobPosting(
                    title=title[:255], company=company, location=location,
                    salary_text="", description="", posted_date=posted_date,
                    url=href, source="JobWebKenya",
                ))
                page_count += 1
            except Exception as e:
                logger.debug("[JobWebKenya] Card parse error: %s", e)

        logger.info("[JobWebKenya] Page %d: %d jobs from %d cards", page_num, page_count, len(cards))
        time.sleep(random.uniform(1.0, 1.8))

    logger.info("JobWebKenya: collected %d job postings", len(jobs))
    return jobs


# ── CareerPointKenya (requests + BS4) ────────────────────────────────────────

CPK_BASE = "https://careerpointkenya.co.ke"
CPK_JOBS_URL = f"{CPK_BASE}/jobs"


def scrape_careerpointkenya(max_pages: int = 5) -> list[JobPosting]:
    jobs: list[JobPosting] = []

    for page_num in range(1, max_pages + 1):
        url = f"{CPK_JOBS_URL}/page/{page_num}/" if page_num > 1 else CPK_JOBS_URL
        soup = _fetch(url)
        if not soup:
            break

        cards = soup.select(
            "article.post, div.job-list, div.vacancy-item, "
            "article[class*='job'], li[class*='job']"
        )
        if not cards:
            logger.info("[CareerPointKenya] No cards on page %d, stopping.", page_num)
            break

        for card in cards:
            try:
                title_el = card.select_one("h2 a, h3 a, h1 a, a.entry-title")
                if not title_el:
                    continue
                title = _clean(title_el.get_text())
                href = title_el.get("href", "")
                job_url = href if href.startswith("http") else f"{CPK_BASE}{href}"

                comp_el = card.select_one(".company, .employer, .organization")
                company = _clean(comp_el.get_text())[:255] if comp_el else "N/A"

                loc_el = card.select_one(".location, .job-location, span[class*='location']")
                location = _clean(loc_el.get_text())[:255] if loc_el else "Kenya"

                date_el = card.select_one("time, [class*='date'], [class*='posted']")
                posted_date = ""
                if date_el:
                    raw = date_el.get("datetime") or date_el.get_text()
                    posted_date = _parse_date(raw)

                jobs.append(JobPosting(
                    title=title[:255], company=company, location=location,
                    salary_text="", description="", posted_date=posted_date,
                    url=job_url, source="CareerPointKenya",
                ))
            except Exception as e:
                logger.debug("[CareerPointKenya] Card parse error: %s", e)

        logger.info("[CareerPointKenya] Page %d: %d cards", page_num, len(cards))
        time.sleep(random.uniform(1.0, 1.8))

    logger.info("CareerPointKenya: collected %d job postings", len(jobs))
    return jobs


# ── RemoteOK (JSON API) ───────────────────────────────────────────────────────

REMOTEOK_API = "https://remoteok.com/api"
REMOTEOK_TAGS = {
    "python", "data", "sql", "backend", "devops", "aws", "gcp", "azure",
    "kafka", "spark", "airflow", "postgres", "analytics", "machine-learning",
    "api", "engineering", "django", "fastapi", "nodejs", "golang", "typescript",
    "react", "cloud", "kubernetes", "docker", "terraform",
}


def scrape_remoteok() -> list[JobPosting]:
    headers = {"User-Agent": "Mozilla/5.0 (compatible; AfricaSkillsBot/1.0)"}
    try:
        resp = requests.get(REMOTEOK_API, headers=headers, timeout=20)
        resp.raise_for_status()
        data = resp.json()
    except Exception as e:
        logger.warning("[RemoteOK] API fetch failed: %s", e)
        return []

    if not isinstance(data, list):
        return []

    jobs: list[JobPosting] = []
    for item in data[1:]:  # first item is legal notice
        if not isinstance(item, dict):
            continue
        try:
            item_tags = {t.lower() for t in item.get("tags", [])}
            if not item_tags.intersection(REMOTEOK_TAGS):
                continue

            title = (item.get("position") or "").strip()
            if not title:
                continue

            url = item.get("url") or ""
            if not url:
                continue

            posted_date = _parse_date(item.get("date") or "")

            # Salary: RemoteOK often includes salary_min/salary_max in USD
            sal_min = item.get("salary_min")
            sal_max = item.get("salary_max")
            salary_text = ""
            if sal_min and sal_max:
                salary_text = f"${sal_min:,}–${sal_max:,} USD/yr"
            elif sal_min:
                salary_text = f"${sal_min:,}+ USD/yr"

            description = re.sub(r"<[^>]+>", " ", item.get("description") or "")[:2000]

            jobs.append(JobPosting(
                title=title[:255],
                company=_clean(item.get("company") or "N/A")[:255],
                location="Remote",
                salary_text=salary_text[:500],
                description=description,
                posted_date=posted_date,
                url=url,
                source="RemoteOK",
            ))
        except Exception as e:
            logger.debug("[RemoteOK] Item parse error: %s", e)

    logger.info("RemoteOK: collected %d relevant job postings", len(jobs))
    return jobs


# ── Master scraper ────────────────────────────────────────────────────────────

def scrape_all_sources(max_pages_per_source: int = 5) -> list[dict]:
    all_jobs: list[JobPosting] = []

    all_jobs.extend(scrape_brightermonday(max_pages_per_source))
    all_jobs.extend(scrape_myjobmag(max_pages_per_source))
    all_jobs.extend(scrape_fuzu(min(max_pages_per_source, 3)))
    all_jobs.extend(scrape_corporatestaffing(max_pages_per_source))
    all_jobs.extend(scrape_jobwebkenya(max_pages_per_source))
    all_jobs.extend(scrape_careerpointkenya(max_pages_per_source))
    all_jobs.extend(scrape_remoteok())

    seen_urls: set[str] = set()
    unique: list[dict] = []
    for job in all_jobs:
        if job.url not in seen_urls:
            seen_urls.add(job.url)
            unique.append(job.to_dict())

    logger.info("Total unique job postings scraped: %d", len(unique))
    return unique


# ── DB upsert ─────────────────────────────────────────────────────────────────

def upsert_raw_jobs(jobs: list[dict], conn) -> int:
    if not jobs:
        return 0
    sql = """
        INSERT INTO raw_jobs (
            title, company, location, salary_text, description,
            posted_date, url, source, scraped_at
        ) VALUES %s
        ON CONFLICT (url) DO NOTHING
    """
    values = [
        (j["title"], j["company"], j["location"], j["salary_text"], j["description"],
         j["posted_date"], j["url"], j["source"], j["scraped_at"])
        for j in jobs
    ]
    with conn.cursor() as cur:
        execute_values(cur, sql, values)
    conn.commit()
    logger.info("Upserted %d jobs into raw_jobs", len(jobs))
    return len(jobs)

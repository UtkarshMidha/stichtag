"""Download every dated consolidated version of the chosen EU acts, in German or English."""

import csv
import io
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import httpx

ACTS = {
    "2006R1907": "REACH",
    "2013R0575": "CRR",
    "2011R1169": "LMIV",
    "2017R0745": "MDR",
    "2016R0679": "DSGVO",
}
SPARQL = "https://publications.europa.eu/webapi/rdf/sparql"
CELLAR = "https://publications.europa.eu/resource/celex/"
QUERY = """PREFIX cdm: <http://publications.europa.eu/ontology/cdm#>
SELECT DISTINCT ?celex WHERE {
  ?w cdm:resource_legal_id_celex ?celex .
  FILTER(REGEX(STR(?celex), "^0(%s)-[0-9]{8}$"))
} ORDER BY ?celex"""


def list_versions(client: httpx.Client) -> list[str]:
    r = client.get(SPARQL, params={"query": QUERY % "|".join(ACTS)}, headers={"Accept": "text/csv"})
    r.raise_for_status()
    return [row["celex"] for row in csv.DictReader(io.StringIO(r.text))]


def download(client: httpx.Client, celex: str, raw: Path, language: str = "deu") -> str | None:
    """Return None on success, otherwise the reason. Finished files are not fetched again."""
    target = raw / f"{celex}.html"
    if target.exists():
        return None
    reason = ""
    for attempt in range(3):
        try:
            r = client.get(CELLAR + celex, headers={"Accept": "application/xhtml+xml, text/html;q=0.8", "Accept-Language": language})
            if r.status_code == 200:
                part = target.with_suffix(".part")
                part.write_bytes(r.content)
                part.replace(target)
                return None
            reason = f"HTTP {r.status_code}"
            if r.status_code in (404, 406):
                break
        except httpx.HTTPError as e:
            reason = repr(e)
        time.sleep(2**attempt)
    return reason


def fetch(raw: Path, language: str = "deu") -> dict[str, str]:
    """Download all versions and record the full list, so gaps stay visible later."""
    raw.mkdir(parents=True, exist_ok=True)
    with httpx.Client(timeout=60, follow_redirects=True) as client:
        versions = list_versions(client)
        (raw / "versions.txt").write_text("\n".join(versions), encoding="utf-8")
        with ThreadPoolExecutor(6) as pool:
            reasons = pool.map(lambda c: download(client, c, raw, language), versions)
            return {c: r for c, r in zip(versions, reasons) if r}

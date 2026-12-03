#!/usr/bin/env python3
"""Fetch recent bioinformatics + deep learning papers from Nature journals via PubMed
and update the standalone /papers/ interactive library JSON archive.
"""

from __future__ import annotations

import argparse
import datetime
import json
import os
import re
import time
import xml.etree.ElementTree as ET
from typing import Any

import requests

# ============== 可按个人研究方向修改的配置 ==============
SEEN_FILE = "data/seen_pmids.json"
ARCHIVE_JSON_FILE = "source/data/nature_papers.json"

JOURNALS = [
    "Nature",
    "Nat Methods",
    "Nat Biotechnol",
    "Nat Commun",
    "Nat Comput Sci",
    "Nat Mach Intell",
    "Nat Genet",
    "Nat Cell Biol",
    "Commun Biol",
]

DL_TERMS = [
    "deep learning",
    "neural network",
    "transformer",
    "diffusion model",
    "foundation model",
    "generative model",
    "flow matching",
    "graph neural",
    "autoencoder",
]

FOCUS_KEYWORDS = [
    "spatial transcriptomics",
    "spatial",
    "perturb",
    "counterfactual",
    "single-cell",
    "multi-omics",
    "scRNA-seq",
    "imputation",
]

DAYS_BACK = 4  # 每 3 天运行一次，回溯 4 天防止 PubMed 索引延迟，依靠 seen_pmids.json 去重
MAX_RESULTS = 100
# ========================================================

BJT = datetime.timezone(datetime.timedelta(hours=8))
EUTILS_BASE = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils"
HEADERS = {"User-Agent": "yhaokaf-blog-nature-tracker/1.0 (https://yhaokaf.github.io)"}


def request_with_retry(
    url: str,
    params: dict[str, Any],
    timeout: int = 30,
    retries: int = 3,
) -> requests.Response:
    merged_params = dict(params)
    merged_params.setdefault("tool", "yhaokaf_nature_tracker")
    api_key = os.getenv("NCBI_API_KEY", "").strip()
    if api_key:
        merged_params["api_key"] = api_key

    last_exc: Exception | None = None
    for attempt in range(1, retries + 1):
        try:
            resp = requests.get(
                url, params=merged_params, headers=HEADERS, timeout=timeout
            )
            if resp.status_code in (429, 500, 502, 503, 504) and attempt < retries:
                time.sleep(2 * attempt)
                continue
            resp.raise_for_status()
            return resp
        except requests.RequestException as exc:
            last_exc = exc
            if attempt < retries:
                time.sleep(2 * attempt)
    assert last_exc is not None
    raise last_exc


def load_seen_pmids(seen_file: str = SEEN_FILE) -> set[str]:
    if os.path.exists(seen_file):
        with open(seen_file, "r", encoding="utf-8") as f:
            data = json.load(f)
            if isinstance(data, list):
                return {str(x) for x in data}
    return set()


def save_seen_pmids(seen: set[str], seen_file: str = SEEN_FILE) -> None:
    parent = os.path.dirname(seen_file)
    if parent:
        os.makedirs(parent, exist_ok=True)
    with open(seen_file, "w", encoding="utf-8", newline="\n") as f:
        json.dump(sorted(seen), f, indent=2, ensure_ascii=False)
        f.write("\n")


def clean_plain_text(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()


def extract_pub_date(article: ET.Element) -> str:
    pub_date = article.find(".//Journal/JournalIssue/PubDate")
    if pub_date is None:
        return ""
    year = (pub_date.findtext("Year") or "").strip()
    month = (pub_date.findtext("Month") or "").strip()
    day = (pub_date.findtext("Day") or "").strip()
    if year:
        return " ".join(p for p in (year, month, day) if p)
    return (pub_date.findtext("MedlineDate") or "").strip()


def fetch_new_papers(
    seen_pmids: set[str], days_back: int = DAYS_BACK
) -> list[dict[str, Any]]:
    journal_q = " OR ".join(f'"{j}"[Journal]' for j in JOURNALS)
    dl_q = " OR ".join(f'"{t}"[Title/Abstract]' for t in DL_TERMS)
    query = f"({journal_q}) AND ({dl_q})"

    search_resp = request_with_retry(
        f"{EUTILS_BASE}/esearch.fcgi",
        params={
            "db": "pubmed",
            "term": query,
            "reldate": days_back,
            "datetype": "edat",
            "retmax": MAX_RESULTS,
            "retmode": "json",
        },
        timeout=25,
    )
    id_list = search_resp.json().get("esearchresult", {}).get("idlist", [])
    pmids = [str(p) for p in id_list if str(p) not in seen_pmids]

    if not pmids:
        return []

    papers: list[dict[str, Any]] = []
    chunk_size = 50
    for idx in range(0, len(pmids), chunk_size):
        chunk = pmids[idx : idx + chunk_size]
        fetch_resp = request_with_retry(
            f"{EUTILS_BASE}/efetch.fcgi",
            params={"db": "pubmed", "id": ",".join(chunk), "retmode": "xml"},
            timeout=35,
        )
        root = ET.fromstring(fetch_resp.content)

        for article in root.findall(".//PubmedArticle"):
            pmid = (article.findtext(".//PMID") or "").strip()
            title_el = article.find(".//ArticleTitle")
            title = (
                clean_plain_text("".join(title_el.itertext()))
                if title_el is not None
                else "Untitled"
            )

            journal = clean_plain_text(
                article.findtext(".//Journal/ISOAbbreviation")
                or article.findtext(".//Journal/Title")
                or "Unknown Journal"
            )
            pub_date = extract_pub_date(article)

            abstract_parts: list[str] = []
            for el in article.findall(".//Abstract/AbstractText"):
                segment = clean_plain_text("".join(el.itertext()))
                if not segment:
                    continue
                label = clean_plain_text(el.attrib.get("Label") or "")
                if label:
                    abstract_parts.append(f"{label}: {segment}")
                else:
                    abstract_parts.append(segment)

            abstract = (
                " ".join(abstract_parts)
                if abstract_parts
                else "No abstract available."
            )

            author_kws = [
                clean_plain_text("".join(kw.itertext()))
                for kw in article.findall(".//KeywordList/Keyword")
                if "".join(kw.itertext()).strip()
            ]
            mesh_kws = [
                clean_plain_text("".join(m.itertext()))
                for m in article.findall(".//MeshHeading/DescriptorName")
                if "".join(m.itertext()).strip()
            ]
            all_kws = list(dict.fromkeys(author_kws + mesh_kws))

            doi = ""
            for aid in article.findall(".//ArticleIdList/ArticleId"):
                if aid.attrib.get("IdType") == "doi" and aid.text:
                    doi = aid.text.strip()
                    break

            full_text = f"{title} {abstract} {' '.join(all_kws)}".lower()
            matched_tags = [k for k in FOCUS_KEYWORDS if k.lower() in full_text]

            papers.append(
                {
                    "pmid": pmid,
                    "title": title,
                    "journal": journal,
                    "pub_date": pub_date,
                    "url": (
                        f"https://doi.org/{doi}"
                        if doi
                        else f"https://pubmed.ncbi.nlm.nih.gov/{pmid}/"
                    ),
                    "abstract": abstract,
                    "keywords": all_kws,
                    "matched_tags": matched_tags,
                }
            )
        if idx + chunk_size < len(pmids):
            time.sleep(0.4)

    papers.sort(
        key=lambda x: (len(x["matched_tags"]), x["journal"] == "Nature"),
        reverse=True,
    )
    return papers


def update_archive_json(
    papers: list[dict[str, Any]],
    issue_date: str,
    updated_at: str,
    archive_file: str = ARCHIVE_JSON_FILE,
) -> int:
    existing_papers: list[dict[str, Any]] = []
    if os.path.exists(archive_file):
        with open(archive_file, "r", encoding="utf-8") as f:
            payload = json.load(f)
            if isinstance(payload, dict) and isinstance(payload.get("papers"), list):
                existing_papers = payload["papers"]

    existing_pmids = {str(p.get("pmid", "")) for p in existing_papers}
    new_entries = []
    for p in papers:
        if str(p["pmid"]) in existing_pmids:
            continue
        new_entries.append(
            {
                "pmid": p["pmid"],
                "issue_date": issue_date,
                "title": p["title"],
                "journal": p["journal"],
                "pub_date": p["pub_date"],
                "url": p["url"],
                "abstract": p["abstract"],
                "keywords": p["keywords"][:12],
                "matched_tags": p["matched_tags"],
            }
        )

    merged = new_entries + existing_papers
    parent = os.path.dirname(archive_file)
    if parent:
        os.makedirs(parent, exist_ok=True)
    with open(archive_file, "w", encoding="utf-8", newline="\n") as f:
        json.dump(
            {
                "updated_at": updated_at,
                "total": len(merged),
                "papers": merged,
            },
            f,
            indent=2,
            ensure_ascii=False,
        )
        f.write("\n")
    return len(new_entries)


def write_github_output(updated: bool, count: int) -> None:
    gh_output = os.getenv("GITHUB_OUTPUT")
    if not gh_output:
        return
    with open(gh_output, "a", encoding="utf-8") as f:
        f.write(f"updated={'true' if updated else 'false'}\n")
        f.write(f"count={count}\n")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Fetch Nature series DL + bioinfo papers from PubMed for /papers/ radar."
    )
    parser.add_argument(
        "--days",
        type=int,
        default=DAYS_BACK,
        help=f"Lookback window in days (default: {DAYS_BACK}).",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Fetch and print matched papers without writing files.",
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    seen = load_seen_pmids(SEEN_FILE)
    new_papers = fetch_new_papers(seen, days_back=args.days)

    if not new_papers:
        print(
            f"No new papers found in the past {args.days} day(s). Skipping radar update."
        )
        write_github_output(updated=False, count=0)
        return

    if args.dry_run:
        print(
            f"[DRY RUN] Found {len(new_papers)} new paper(s) in past {args.days} day(s):"
        )
        for i, p in enumerate(new_papers, 1):
            print(f"  {i}. [{p['journal']}] {p['title']} | tags={p['matched_tags']}")
        return

    now_bjt = datetime.datetime.now(BJT)
    today = now_bjt.date().isoformat()
    timestamp = now_bjt.strftime("%Y-%m-%d %H:%M:%S")

    added = update_archive_json(
        new_papers,
        issue_date=today,
        updated_at=timestamp,
        archive_file=ARCHIVE_JSON_FILE,
    )
    seen.update(p["pmid"] for p in new_papers if p["pmid"])
    save_seen_pmids(seen, SEEN_FILE)
    print(f"Updated {ARCHIVE_JSON_FILE} with {added} new paper(s).")
    write_github_output(updated=added > 0, count=added)


if __name__ == "__main__":
    main()

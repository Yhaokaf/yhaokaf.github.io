#!/usr/bin/env python3
"""Fetch recent bioinformatics + deep learning papers from Nature journals via PubMed
and generate a Hexo (Butterfly theme) Markdown post.
"""

from __future__ import annotations

import argparse
import datetime
import json
import os
import re
import time
import xml.etree.ElementTree as ET
from collections import Counter
from typing import Any

import requests

# ============== 可按个人研究方向与博客结构修改的配置 ==============
OUTPUT_DIR = "source/_posts"
SEEN_FILE = "data/seen_pmids.json"
POST_COVER = "/images/backgr.webp"
POST_CATEGORIES = ["paper reading", "Nature速递"]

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
# =====================================================================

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
    with open(seen_file, "w", encoding="utf-8") as f:
        json.dump(sorted(seen), f, indent=2, ensure_ascii=False)
        f.write("\n")


def sanitize_hexo_text(text: str) -> str:
    """Prevent Nunjucks/Swig template syntax errors and raw HTML breakage in Hexo."""
    cleaned = re.sub(r"\s+", " ", text).strip()
    cleaned = cleaned.replace("{{", "&#123;&#123;").replace("}}", "&#125;&#125;")
    cleaned = cleaned.replace("{%", "&#123;%").replace("%}", "%&#125;")
    cleaned = cleaned.replace("<", "&lt;").replace(">", "&gt;")
    return cleaned


def extract_pub_date(article: ET.Element) -> str:
    pub_date = article.find(".//Journal/JournalIssue/PubDate")
    if pub_date is None:
        return ""
    year = (pub_date.findtext("Year") or "").strip()
    month = (pub_date.findtext("Month") or "").strip()
    day = (pub_date.findtext("Day") or "").strip()
    if year:
        parts = [p for p in (year, month, day) if p]
        return " ".join(parts)
    medline = (pub_date.findtext("MedlineDate") or "").strip()
    return medline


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
            raw_title = (
                "".join(title_el.itertext()).strip()
                if title_el is not None
                else "Untitled"
            )
            title = sanitize_hexo_text(raw_title)

            journal = (
                article.findtext(".//Journal/ISOAbbreviation")
                or article.findtext(".//Journal/Title")
                or "Unknown Journal"
            ).strip()
            pub_date = extract_pub_date(article)

            abstract_parts: list[str] = []
            for el in article.findall(".//Abstract/AbstractText"):
                segment = sanitize_hexo_text("".join(el.itertext()))
                if not segment:
                    continue
                label = (el.attrib.get("Label") or "").strip()
                if label:
                    abstract_parts.append(f"**{sanitize_hexo_text(label)}**: {segment}")
                else:
                    abstract_parts.append(segment)
            abstract = (
                " ".join(abstract_parts)
                if abstract_parts
                else "No abstract available."
            )

            author_kws = [
                sanitize_hexo_text("".join(kw.itertext()))
                for kw in article.findall(".//KeywordList/Keyword")
                if "".join(kw.itertext()).strip()
            ]
            mesh_kws = [
                sanitize_hexo_text("".join(m.itertext()))
                for m in article.findall(".//MeshHeading/DescriptorName")
                if "".join(m.itertext()).strip()
            ]
            all_kws = list(dict.fromkeys(author_kws + mesh_kws))

            doi = ""
            for aid in article.findall(".//ArticleIdList/ArticleId"):
                if aid.attrib.get("IdType") == "doi" and aid.text:
                    doi = aid.text.strip()
                    break

            full_text = f"{raw_title} {abstract} {' '.join(all_kws)}".lower()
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

    papers.sort(key=lambda x: (len(x["matched_tags"]), x["journal"] == "Nature"), reverse=True)
    return papers


def resolve_post_path(output_dir: str, today: str) -> tuple[str, str]:
    base_name = f"{today}-nature-dl-bioinfo"
    candidate = os.path.join(output_dir, f"{base_name}.md")
    if not os.path.exists(candidate):
        return candidate, ""

    suffix = 2
    while True:
        candidate = os.path.join(output_dir, f"{base_name}-{suffix}.md")
        if not os.path.exists(candidate):
            return candidate, f" (#{suffix})"
        suffix += 1


def yaml_quote(value: str) -> str:
    escaped = value.replace("\\", "\\\\").replace('"', '\\"')
    return f'"{escaped}"'


def write_post(
    papers: list[dict[str, Any]],
    output_dir: str = OUTPUT_DIR,
    days_back: int = DAYS_BACK,
) -> str:
    now_bjt = datetime.datetime.now(BJT)
    today = now_bjt.date().isoformat()
    timestamp = now_bjt.strftime("%Y-%m-%d %H:%M:%S")

    os.makedirs(output_dir, exist_ok=True)
    filepath, title_suffix = resolve_post_path(output_dir, today)

    matched_unique = sorted({t for p in papers for t in p["matched_tags"]})
    post_tags = ["Nature速递", "Deep Learning", "Bioinformatics"] + [
        t for t in matched_unique if t not in ("Nature速递", "Deep Learning", "Bioinformatics")
    ]
    tags_yaml = ", ".join(yaml_quote(t) for t in post_tags)
    categories_yaml = ", ".join(yaml_quote(c) for c in POST_CATEGORIES)

    journal_counts = Counter(p["journal"] for p in papers)
    journal_summary = "、".join(
        f"{j} ({c})" for j, c in journal_counts.most_common()
    )
    focus_counts = Counter(t for p in papers for t in p["matched_tags"])
    focus_summary = (
        "、".join(f"`{k}` ({c})" for k, c in focus_counts.most_common())
        if focus_counts
        else "无重点关键词命中（均为通用深度学习相关文献）"
    )

    lines = [
        "---",
        f"title: {yaml_quote(f'Nature 系列生信×深度学习速递 ({today}){title_suffix}')}",
        f"date: {timestamp}",
        f"updated: {timestamp}",
        f"categories: [{categories_yaml}]",
        f"tags: [{tags_yaml}]",
        f"cover: {POST_COVER}",
        "---",
        "",
        f"本期自动检索 PubMed 过去 **{days_back}** 天内新增（并自动去重）的 **{len(papers)}** 篇 Nature 系列深度学习生物信息学文献，按个人关注方向命中度降序排列。",
        "",
        f"- **期刊分布**：{journal_summary}",
        f"- **命中重点方向**：{focus_summary}",
        "",
        "---",
        "",
    ]

    for i, p in enumerate(papers, 1):
        matched_str = (
            " ".join(f"`{t}`" for t in p["matched_tags"])
            if p["matched_tags"]
            else "`General DL`"
        )
        kws_str = ", ".join(p["keywords"][:12]) if p["keywords"] else "None"
        pub_info = f" ({p['pub_date']})" if p["pub_date"] else ""
        # Escape brackets in link title so Markdown links never break
        safe_link_title = p["title"].replace("[", "\\[").replace("]", "\\]")

        lines.extend(
            [
                f"### {i}. [{safe_link_title}]({p['url']})",
                "",
                f"- **期刊**：{p['journal']}{pub_info} | **命中方向**：{matched_str}",
                f"- **原文关键词 / MeSH**：{kws_str}",
                f"- **摘要**：{p['abstract']}",
                "",
            ]
        )

    with open(filepath, "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(lines))

    return filepath


def write_github_output(updated: bool, count: int, post_path: str = "") -> None:
    gh_output = os.getenv("GITHUB_OUTPUT")
    if not gh_output:
        return
    with open(gh_output, "a", encoding="utf-8") as f:
        f.write(f"updated={'true' if updated else 'false'}\n")
        f.write(f"count={count}\n")
        f.write(f"post_path={post_path}\n")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Fetch Nature series DL + bioinfo papers from PubMed for Hexo blog."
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
        help="Fetch and print matched papers without writing post or updating seen_pmids.json.",
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    seen = load_seen_pmids(SEEN_FILE)
    new_papers = fetch_new_papers(seen, days_back=args.days)

    if not new_papers:
        print(f"No new papers found in the past {args.days} day(s). Skipping post generation.")
        write_github_output(updated=False, count=0)
        return

    if args.dry_run:
        print(f"[DRY RUN] Found {len(new_papers)} new paper(s) in past {args.days} day(s):")
        for i, p in enumerate(new_papers, 1):
            print(f"  {i}. [{p['journal']}] {p['title']} | tags={p['matched_tags']}")
        return

    post_path = write_post(new_papers, output_dir=OUTPUT_DIR, days_back=args.days)
    seen.update(p["pmid"] for p in new_papers if p["pmid"])
    save_seen_pmids(seen, SEEN_FILE)
    print(f"Generated post with {len(new_papers)} paper(s): {post_path}")
    write_github_output(updated=True, count=len(new_papers), post_path=post_path)


if __name__ == "__main__":
    main()

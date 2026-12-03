#!/usr/bin/env python3
"""Fetch recent bioinformatics + deep learning papers from Nature journals via PubMed,
generate a Butterfly-styled interactive Hexo post, and update the cumulative paper archive JSON.
"""

from __future__ import annotations

import argparse
import datetime
import html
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
ARCHIVE_JSON_FILE = "source/data/nature_papers.json"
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


def clean_plain_text(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()


def escape_hexo_html(text: str) -> str:
    """Escape HTML and prevent Hexo Nunjucks/Swig template syntax errors."""
    escaped = html.escape(clean_plain_text(text), quote=True)
    escaped = escaped.replace("{{", "&#123;&#123;").replace("}}", "&#125;&#125;")
    escaped = escaped.replace("{%", "&#123;%").replace("%}", "%&#125;")
    return escaped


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

            abstract_plain_parts: list[str] = []
            abstract_html_parts: list[str] = []
            for el in article.findall(".//Abstract/AbstractText"):
                segment = clean_plain_text("".join(el.itertext()))
                if not segment:
                    continue
                label = clean_plain_text(el.attrib.get("Label") or "")
                if label:
                    abstract_plain_parts.append(f"{label}: {segment}")
                    abstract_html_parts.append(
                        f"<strong>{escape_hexo_html(label)}:</strong> {escape_hexo_html(segment)}"
                    )
                else:
                    abstract_plain_parts.append(segment)
                    abstract_html_parts.append(escape_hexo_html(segment))

            abstract_plain = (
                " ".join(abstract_plain_parts)
                if abstract_plain_parts
                else "No abstract available."
            )
            abstract_html = (
                "<br>".join(abstract_html_parts)
                if abstract_html_parts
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

            full_text = f"{title} {abstract_plain} {' '.join(all_kws)}".lower()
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
                    "abstract": abstract_plain,
                    "abstract_html": abstract_html,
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


def update_archive_json(
    papers: list[dict[str, Any]],
    issue_date: str,
    updated_at: str,
    archive_file: str = ARCHIVE_JSON_FILE,
) -> None:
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


def render_post_html(
    papers: list[dict[str, Any]],
    today: str,
    days_back: int,
) -> str:
    journal_counts = Counter(p["journal"] for p in papers)
    focus_counts = Counter(t for p in papers for t in p["matched_tags"])
    matched_paper_count = sum(1 for p in papers if p["matched_tags"])

    journal_badges = "".join(
        f'<span class="nd-journal" data-journal="{escape_hexo_html(j)}">{escape_hexo_html(j)} · {c}</span>'
        for j, c in journal_counts.most_common()
    )

    if focus_counts:
        focus_badges = "".join(
            f'<span class="nd-focus-tag">{escape_hexo_html(k)} · {c}</span>'
            for k, c in focus_counts.most_common()
        )
    else:
        focus_badges = '<span class="nd-focus-tag nd-focus-tag--general">本期均为通用 DL 相关文献</span>'

    journal_options = "".join(
        f'<option value="{escape_hexo_html(j)}">{escape_hexo_html(j)} ({c})</option>'
        for j, c in journal_counts.most_common()
    )

    tag_chips = '<button type="button" class="nd-chip is-active" data-tag="all">全部方向</button>' + "".join(
        f'<button type="button" class="nd-chip" data-tag="{escape_hexo_html(k)}">{escape_hexo_html(k)} ({c})</button>'
        for k, c in focus_counts.most_common()
    )

    card_blocks: list[str] = []
    for i, p in enumerate(papers, 1):
        matched = p["matched_tags"]
        kws = p["keywords"][:10]
        num = f"{i:02d}"
        card_cls = "nd-card nd-card--matched" if matched else "nd-card"

        if matched:
            focus_html = "".join(
                f'<span class="nd-focus-tag">{escape_hexo_html(t)}</span>'
                for t in matched
            )
        else:
            focus_html = '<span class="nd-focus-tag nd-focus-tag--general">General DL</span>'

        kw_html = "".join(
            f'<span class="nd-kw">{escape_hexo_html(k)}</span>' for k in kws
        )
        date_html = (
            f'<span class="nd-date">{escape_hexo_html(p["pub_date"])}</span>'
            if p["pub_date"]
            else ""
        )
        search_blob = escape_hexo_html(
            f"{p['title']} {p['journal']} {p['abstract']} {' '.join(matched)} {' '.join(kws)}"
        )

        card_blocks.append(
            f'<article class="{card_cls}" data-journal="{escape_hexo_html(p["journal"])}" '
            f'data-tags="{escape_hexo_html("|".join(matched))}" '
            f'data-matched="{"1" if matched else "0"}" '
            f'data-search="{search_blob}">'
            f'<div class="nd-card-head">'
            f'<span class="nd-index">#{num}</span>'
            f'<span class="nd-journal" data-journal="{escape_hexo_html(p["journal"])}">{escape_hexo_html(p["journal"])}</span>'
            f'{date_html}'
            f'<div class="nd-focus-tags">{focus_html}</div>'
            f'</div>'
            f'<h3 class="nd-card-title" id="paper-{i}"><a href="{escape_hexo_html(p["url"])}" target="_blank" rel="noopener noreferrer">{escape_hexo_html(p["title"])}</a></h3>'
            f'<div class="nd-abstract-box"><p>{p["abstract_html"]}</p></div>'
            f'<div class="nd-card-foot">'
            f'<div class="nd-keywords">{kw_html}</div>'
            f'<div class="nd-card-actions">'
            f'<button type="button" class="nd-btn nd-card-toggle">收起摘要</button>'
            f'<a class="nd-action-link" href="{escape_hexo_html(p["url"])}" target="_blank" rel="noopener noreferrer">阅读原文 <i class="fas fa-external-link-alt"></i></a>'
            f'</div>'
            f'</div>'
            f'</article>'
        )

    cards_joined = "\n".join(card_blocks)
    return (
        '<div class="nd-app" data-mode="post">\n'
        '  <div class="nd-summary">\n'
        '    <div class="nd-summary-top">\n'
        f'      <div class="nd-summary-title"><i class="fas fa-microscope"></i> Nature 生信 × 深度学习速递 · {today}</div>\n'
        '      <div class="nd-stats-row">\n'
        f'        <span class="nd-stat-pill">本期新增 <strong>{len(papers)}</strong> 篇</span>\n'
        f'        <span class="nd-stat-pill">重点命中 <strong>{matched_paper_count}</strong> 篇</span>\n'
        f'        <span class="nd-stat-pill">检索窗口 <strong>近 {days_back} 天</strong></span>\n'
        '        <a class="nd-btn" href="/papers/"><i class="fas fa-database"></i> 全部文献库</a>\n'
        '      </div>\n'
        '    </div>\n'
        '    <div class="nd-meta-lines">\n'
        f'      <div class="nd-meta-line"><span class="nd-meta-label">期刊分布：</span>{journal_badges}</div>\n'
        f'      <div class="nd-meta-line"><span class="nd-meta-label">重点方向：</span>{focus_badges}</div>\n'
        '    </div>\n'
        '  </div>\n'
        '  <div class="nd-toolbar">\n'
        '    <div class="nd-toolbar-row">\n'
        '      <div class="nd-search-wrap"><i class="fas fa-search"></i><input type="search" class="nd-search-input" placeholder="页内筛选标题、摘要、关键词..."></div>\n'
        f'      <select class="nd-select nd-journal-select"><option value="all">全部期刊 ({len(papers)})</option>{journal_options}</select>\n'
        '      <button type="button" class="nd-btn nd-only-focus-btn"><i class="fas fa-bullseye"></i> 仅看重点方向</button>\n'
        '      <button type="button" class="nd-btn nd-toggle-all-btn"><i class="fas fa-align-left"></i> <span>收起摘要预览</span></button>\n'
        '    </div>\n'
        '    <div class="nd-toolbar-row">\n'
        f'      <div class="nd-chips">{tag_chips}</div>\n'
        f'      <div class="nd-toolbar-status">显示 <strong class="nd-visible-count">{len(papers)}</strong> / {len(papers)} 篇</div>\n'
        '    </div>\n'
        '  </div>\n'
        '  <div class="nd-list">\n'
        f'{cards_joined}\n'
        '  </div>\n'
        '  <div class="nd-empty" style="display:none;">没有符合当前筛选条件的文献，试试清空关键词或切换筛选标签。</div>\n'
        '</div>\n'
    )


def write_post(
    papers: list[dict[str, Any]],
    output_dir: str = OUTPUT_DIR,
    days_back: int = DAYS_BACK,
) -> tuple[str, str, str]:
    now_bjt = datetime.datetime.now(BJT)
    today = now_bjt.date().isoformat()
    timestamp = now_bjt.strftime("%Y-%m-%d %H:%M:%S")

    os.makedirs(output_dir, exist_ok=True)
    filepath, title_suffix = resolve_post_path(output_dir, today)

    matched_unique = sorted({t for p in papers for t in p["matched_tags"]})
    post_tags = ["Nature速递", "Deep Learning", "Bioinformatics"] + [
        t
        for t in matched_unique
        if t not in ("Nature速递", "Deep Learning", "Bioinformatics")
    ]
    tags_yaml = ", ".join(yaml_quote(t) for t in post_tags)
    categories_yaml = ", ".join(yaml_quote(c) for c in POST_CATEGORIES)

    journal_counts = Counter(p["journal"] for p in papers)
    journal_summary = "、".join(
        f"{j} ({c})" for j, c in journal_counts.most_common()
    )
    focus_str = "、".join(matched_unique) if matched_unique else "通用深度学习"
    description = (
        f"本期收录近 {days_back} 天 {len(papers)} 篇 Nature 系列生信×深度学习文献"
        f"（{journal_summary}），重点方向：{focus_str}。"
    )

    body_html = render_post_html(papers, today=today, days_back=days_back)

    front_matter = "\n".join(
        [
            "---",
            f"title: {yaml_quote(f'Nature 系列生信×深度学习速递 ({today}){title_suffix}')}",
            f"date: {timestamp}",
            f"updated: {timestamp}",
            f"categories: [{categories_yaml}]",
            f"tags: [{tags_yaml}]",
            f"description: {yaml_quote(description)}",
            f"cover: {POST_COVER}",
            "---",
            "",
        ]
    )

    with open(filepath, "w", encoding="utf-8", newline="\n") as f:
        f.write(front_matter)
        f.write(body_html)

    return filepath, today, timestamp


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
        print(
            f"No new papers found in the past {args.days} day(s). Skipping post generation."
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

    post_path, today, timestamp = write_post(
        new_papers, output_dir=OUTPUT_DIR, days_back=args.days
    )
    update_archive_json(
        new_papers,
        issue_date=today,
        updated_at=timestamp,
        archive_file=ARCHIVE_JSON_FILE,
    )
    seen.update(p["pmid"] for p in new_papers if p["pmid"])
    save_seen_pmids(seen, SEEN_FILE)
    print(f"Generated post with {len(new_papers)} paper(s): {post_path}")
    write_github_output(updated=True, count=len(new_papers), post_path=post_path)


if __name__ == "__main__":
    main()

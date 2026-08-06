#!/usr/bin/env python3
"""One-time enrichment: match ICML 2026 papers to their Hugging Face paper pages
and pull linked artifacts (github repo, models, datasets, spaces) into the JSON.

Pipeline (all endpoints are public, no token needed):
  1. Load our papers from "ICML 2026 Events.json" (keyed by virtualsite_url).
  2. Page HF GET /api/papers backward by cursor (newest first, ~100/page) until
     publishedAt is older than CUTOFF, building a normalized-title -> arxiv_id index.
  3. Match each of our papers to HF by normalized title.
  4. For each match, GET /api/papers/<arxiv_id> for linked models/datasets/spaces
     and the githubRepo / projectPage fields.
  5. Write the enriched JSON back (original backed up to .bak).

Resumable: per-arxiv-id artifact results are cached in .hf_cache.json so re-runs
skip already-fetched IDs. Re-run periodically to pick up newly-linked artifacts.

Usage:  python3 enrich_hf.py [--limit-pages N] [--max-hf-date YYYY-MM-DD]
"""

import json
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
JSON_PATH = os.path.join(HERE, "ICML 2026 Events.json")
BAK_PATH = JSON_PATH + ".bak"
CACHE_PATH = os.path.join(HERE, ".hf_cache.json")

HF_API = "https://huggingface.co/api/papers"
PAGE_LIMIT = 100
# Stop paging backward once we pass this date. ICML 2026 arXiv submissions cluster
# in early-mid 2026; going back to March 2026 captures the long tail.
DEFAULT_CUTOFF = "2026-02-01"
HF_TIMEOUT = 30
POLITE_SLEEP = 0.2  # seconds between HF requests

ARTIFACT_FIELDS = ("hf_paper_url", "code_url", "model_url", "dataset_url", "space_url")


# --------------------------------------------------------------------------
# Title normalization
# --------------------------------------------------------------------------
def normalize_title(t):
    """Aggressive normalization for fuzzy title matching.

    Strips LaTeX (inline $...$, backslash commands), drops non-alphanumeric,
    lowercases, collapses whitespace. Two titles that differ only in
    LaTeX/em-dashes/spacing should collide here.
    """
    if not t:
        return ""
    s = t
    # strip inline math $...$  (non-greedy, handles $A_2$, $\alpha$, etc.)
    s = re.sub(r"\$[^$]*\$", " ", s)
    # strip \cmd{...} and \cmd (latex commands like \textit, \mathbb, \mu)
    s = re.sub(r"\\[a-zA-Z]+\{([^{}]*)\}", r"\1", s)
    s = re.sub(r"\\[a-zA-Z]+", " ", s)
    # common substitutions before stripping punctuation
    s = s.replace("–", "-").replace("—", "-").replace("’", "'").replace("`", "'")
    s = s.lower()
    # keep only alphanumerics and spaces
    s = re.sub(r"[^a-z0-9 ]+", " ", s)
    s = re.sub(r"\s+", " ", s).strip()
    return s


# --------------------------------------------------------------------------
# HTTP helpers
# --------------------------------------------------------------------------
def http_get_json(url, headers=None):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0", **(headers or {})})
    resp = urllib.request.urlopen(req, timeout=HF_TIMEOUT)
    link = resp.headers.get("Link", "")
    body = resp.read().decode("utf-8", "ignore")
    return json.loads(body), link


def get_next_cursor(link_header):
    m = re.search(r'<([^>]+)>;\s*rel="next"', link_header or "")
    return m.group(1) if m else None


# --------------------------------------------------------------------------
# Step 2: build the HF title -> arxiv_id index by paging backward
# --------------------------------------------------------------------------
def build_hf_index(cutoff, max_pages=None, verbose=True):
    """Page GET /api/papers?limit=100 backward by cursor.

    Returns dict: normalized_title -> {"arxiv_id", "githubRepo", "projectPage",
    "publishedAt", "raw_title"}.
    """
    index = {}
    seen_ids = set()
    url = f"{HF_API}?limit={PAGE_LIMIT}"
    page = 0
    while True:
        page += 1
        if max_pages is not None and page > max_pages:
            if verbose:
                print(f"  [page {page-1}] hit max_pages={max_pages}, stopping")
            break
        try:
            entries, link = http_get_json(url)
        except urllib.error.HTTPError as e:
            print(f"  [page {page}] HTTP {e.code}; backing off and retrying once", file=sys.stderr)
            time.sleep(5)
            try:
                entries, link = http_get_json(url)
            except Exception as e2:
                print(f"  [page {page}] retry failed: {e2}; aborting paging", file=sys.stderr)
                break
        except Exception as e:
            print(f"  [page {page}] error: {e}; aborting paging", file=sys.stderr)
            break

        if not entries:
            if verbose:
                print(f"  [page {page}] empty page, done")
            break

        # ingest
        new_this_page = 0
        page_dates = []
        for e in entries:
            aid = e.get("id")
            title = e.get("title", "") or ""
            if not aid or not title:
                continue
            if aid in seen_ids:
                continue
            seen_ids.add(aid)
            new_this_page += 1
            nt = normalize_title(title)
            if not nt:
                continue
            # keep first occurrence only (newest); don't overwrite
            if nt not in index:
                index[nt] = {
                    "arxiv_id": aid,
                    "githubRepo": e.get("githubRepo"),
                    "projectPage": e.get("projectPage"),
                    "publishedAt": e.get("publishedAt", ""),
                    "raw_title": title,
                }
            pd = e.get("publishedAt", "")[:10]
            if pd:
                page_dates.append(pd)

        drange = ""
        if page_dates:
            drange = f"{min(page_dates)}..{max(page_dates)}"
        if verbose:
            print(f"  [page {page}] {len(entries)} entries, {new_this_page} new, "
                  f"dateRange={drange}, indexSize={len(index)}")

        # stop if oldest entry on this page is older than cutoff
        if page_dates and min(page_dates) < cutoff:
            if verbose:
                print(f"  reached pre-cutoff ({min(page_dates)} < {cutoff}), done")
            break

        nxt = get_next_cursor(link)
        if not nxt:
            if verbose:
                print("  no next cursor, done")
            break
        url = nxt
        time.sleep(POLITE_SLEEP)

    return index


# --------------------------------------------------------------------------
# Step 4: fetch linked artifacts for one arxiv id (cached)
# --------------------------------------------------------------------------
def load_cache():
    if os.path.exists(CACHE_PATH):
        try:
            with open(CACHE_PATH, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            return {}
    return {}


def save_cache(cache):
    with open(CACHE_PATH, "w", encoding="utf-8") as f:
        json.dump(cache, f, ensure_ascii=False)


def fetch_paper_detail(arxiv_id, cache):
    """GET /api/papers/<id> with retry; cache result keyed by arxiv_id.

    Returns dict with keys: githubRepo, projectPage, model_ids, dataset_ids,
    space_ids (lists of repo ids), or None on failure / 404.
    """
    if arxiv_id in cache:
        return cache[arxiv_id]

    url = f"{HF_API}/{urllib.parse.quote(arxiv_id, safe='')}"
    for attempt in range(3):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
            resp = urllib.request.urlopen(req, timeout=HF_TIMEOUT)
            d = json.loads(resp.read().decode("utf-8", "ignore"))
            detail = {
                "githubRepo": d.get("githubRepo"),
                "projectPage": d.get("projectPage"),
                "model_ids": [m.get("id") for m in (d.get("linkedModels") or []) if m.get("id")],
                "dataset_ids": [m.get("id") for m in (d.get("linkedDatasets") or []) if m.get("id")],
                "space_ids": [m.get("id") for m in (d.get("linkedSpaces") or []) if m.get("id")],
            }
            cache[arxiv_id] = detail
            return detail
        except urllib.error.HTTPError as e:
            if e.code == 404:
                cache[arxiv_id] = None  # not indexed
                return None
            if e.code in (429, 503):
                time.sleep(5 * (attempt + 1))
                continue
            cache[arxiv_id] = None
            return None
        except Exception:
            time.sleep(2 * (attempt + 1))
            continue
    cache[arxiv_id] = None
    return None


def urls_from_detail(detail, arxiv_id):
    """Build the five artifact URL fields from a /api/papers/<id> detail dict."""
    out = {f: None for f in ARTIFACT_FIELDS}
    if not detail:
        return out
    out["hf_paper_url"] = f"https://huggingface.co/papers/{arxiv_id}"
    gh = detail.get("githubRepo")
    if gh:
        out["code_url"] = gh
    elif detail.get("projectPage") and "github.com" in (detail.get("projectPage") or ""):
        out["code_url"] = detail["projectPage"]
    if detail.get("model_ids"):
        out["model_url"] = f"https://huggingface.co/{detail['model_ids'][0]}"
    if detail.get("dataset_ids"):
        out["dataset_url"] = f"https://huggingface.co/datasets/{detail['dataset_ids'][0]}"
    if detail.get("space_ids"):
        out["space_url"] = f"https://huggingface.co/spaces/{detail['space_ids'][0]}"
    return out


# --------------------------------------------------------------------------
# Main
# --------------------------------------------------------------------------
def main():
    args = sys.argv[1:]
    cutoff = DEFAULT_CUTOFF
    max_pages = None
    if "--limit-pages" in args:
        i = args.index("--limit-pages")
        max_pages = int(args[i + 1])
    if "--max-hf-date" in args:
        i = args.index("--max-hf-date")
        cutoff = args[i + 1]

    print(f"Loading our papers from {os.path.basename(JSON_PATH)} ...")
    with open(JSON_PATH, "r", encoding="utf-8") as f:
        raw = json.load(f)
    print(f"  {len(raw)} rows")

    # normalize our titles, keep original + position
    ours = []
    norm_to_rows = {}
    for i, row in enumerate(raw):
        nt = normalize_title(row.get("name", ""))
        ours.append({"i": i, "title": row.get("name", ""), "norm": nt})
        norm_to_rows.setdefault(nt, []).append(i)
    print(f"  {len(norm_to_rows)} unique normalized titles")

    print(f"\nPaging HF /api/papers backward to before {cutoff} ...")
    hf_index = build_hf_index(cutoff, max_pages=max_pages)
    print(f"  HF index size: {len(hf_index)} papers")

    # match
    matched_norms = []
    unmatched = []
    for o in ours:
        if o["norm"] and o["norm"] in hf_index:
            matched_norms.append(o["norm"])
        else:
            unmatched.append(o)
    matched_unique = set(matched_norms)
    print(f"\nMatch: {len(matched_unique)}/{len(norm_to_rows)} unique titles matched "
          f"({sum(len(norm_to_rows[n]) for n in matched_unique)}/{len(raw)} rows)")
    print(f"Unmatched: {len(unmatched)} rows")

    print("\nFetching linked artifacts for matched papers (cached in .hf_cache.json) ...")
    cache = load_cache()
    enriched_rows = 0
    with_field = {f: 0 for f in ARTIFACT_FIELDS}
    sample_unmatched = []
    for n, norm in enumerate(matched_unique, 1):
        hit = hf_index[norm]
        aid = hit["arxiv_id"]
        detail = fetch_paper_detail(aid, cache)
        urls = urls_from_detail(detail, aid)
        # merge githubRepo/projectPage from the listing if detail missing
        if not urls["code_url"]:
            gh = hit.get("githubRepo")
            pp = hit.get("projectPage")
            if not gh and isinstance(pp, str) and pp.startswith("http") and "github.com" in pp:
                gh = pp
            if gh:
                urls["code_url"] = gh
        for row_i in norm_to_rows[norm]:
            row = raw[row_i]
            changed = False
            for f in ARTIFACT_FIELDS:
                if urls[f]:
                    row[f] = urls[f]
                    changed = True
            if changed:
                enriched_rows += 1
            for f in ARTIFACT_FIELDS:
                if row.get(f):
                    with_field[f] += 1
        if n % 200 == 0:
            print(f"  ... {n}/{len(matched_unique)} matched processed, "
                  f"cache={len(cache)}")
            save_cache(cache)
        time.sleep(POLITE_SLEEP)
    save_cache(cache)

    # unmatched sample
    sample_unmatched = [o["title"] for o in unmatched[:25]]

    print("\n================ COVERAGE ================")
    print(f"Total rows:              {len(raw)}")
    print(f"Matched to HF (unique):   {len(matched_unique)}")
    print(f"Enriched rows (>=1 url):  {enriched_rows}")
    print(f"Rows with hf_paper_url:  {with_field['hf_paper_url']}")
    print(f"Rows with code_url:      {with_field['code_url']}")
    print(f"Rows with model_url:     {with_field['model_url']}")
    print(f"Rows with dataset_url:   {with_field['dataset_url']}")
    print(f"Rows with space_url:     {with_field['space_url']}")
    if sample_unmatched:
        print(f"\nFirst {len(sample_unmatched)} unmatched titles:")
        for t in sample_unmatched:
            print(f"  - {t[:90]}")

    # write
    if not os.path.exists(BAK_PATH):
        import shutil
        shutil.copy2(JSON_PATH, BAK_PATH)
        print(f"\nBacked up original to {os.path.basename(BAK_PATH)}")
    with open(JSON_PATH, "w", encoding="utf-8") as f:
        json.dump(raw, f, ensure_ascii=False, indent=2)
    print(f"Wrote enriched JSON to {os.path.basename(JSON_PATH)}")


if __name__ == "__main__":
    main()
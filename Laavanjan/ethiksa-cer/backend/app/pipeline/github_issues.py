"""GitHub Issues write-back — create and close scan result issues.

Called at the end of run_scan() after status = COMPLETE.
Skipped automatically when:
  - scan was a ZIP upload (no github_url)
  - GITHUB_ISSUES_TOKEN is not configured

Re-scan flow:
  1. Create new issue with latest results.
  2. Close the previous scan's issue with a comment pointing to the new one.
"""

from __future__ import annotations

import logging
import urllib.error
import urllib.request
import json
from datetime import datetime, UTC

logger = logging.getLogger(__name__)

_GITHUB_API = "https://api.github.com"

_PILLAR_LABELS: dict[str, str] = {
    "ACC":  "Accessibility & Inclusion",
    "DOC":  "Documentation & Traceability",
    "FAIR": "Fairness & Non-Discrimination",
    "FAI":  "Fairness & Non-Discrimination",
    "GOV":  "Governance & Accountability",
    "HUMO": "Human Oversight & Recourse",
    "HUM":  "Human Oversight & Recourse",
    "PRIV": "Data Governance & Privacy",
    "PRI":  "Data Governance & Privacy",
    "RISK": "Risk Management",
    "RIS":  "Risk Management",
    "SAFE": "Safety & Robustness",
    "SAF":  "Safety & Robustness",
    "SEC":  "Security & Misuse Prevention",
    "SOC":  "Societal & Environmental Impact",
    "TRAN": "Transparency & Explainability",
    "TRA":  "Transparency & Explainability",
}


def _pillar(control_id: str) -> str:
    prefix = control_id.split("-")[0].upper()
    return _PILLAR_LABELS.get(prefix, prefix)


def _group_by_pillar(control_ids: list[str]) -> dict[str, list[str]]:
    """Group a list of control IDs by their pillar, preserving ID order."""
    grouped: dict[str, list[str]] = {}
    for cid in control_ids:
        p = _pillar(cid)
        grouped.setdefault(p, []).append(cid)
    return grouped


def _api(method: str, path: str, token: str, body: dict | None = None) -> dict:
    """Make a GitHub API call and return the parsed JSON response."""
    url = f"{_GITHUB_API}{path}"
    data = json.dumps(body).encode() if body else None
    req = urllib.request.Request(url, data=data, method=method)
    req.add_header("Authorization", f"Bearer {token}")
    req.add_header("Accept", "application/vnd.github+json")
    req.add_header("X-GitHub-Api-Version", "2022-11-28")
    req.add_header("Content-Type", "application/json")
    with urllib.request.urlopen(req, timeout=30) as resp:
        return json.loads(resp.read())


def _parse_owner_repo(github_url: str) -> tuple[str, str]:
    """Extract (owner, repo) from a GitHub URL. Returns ('', '') on failure."""
    parts = github_url.rstrip("/").rstrip(".git").split("/")
    if len(parts) >= 2:
        return parts[-2], parts[-1]
    return "", ""


def _build_issue_body(
    scan_id: str,
    commit_sha: str | None,
    outcome_counts: dict[str, int],
    missing_controls: list[str],
    partial_controls: list[str],
    app_url: str,
) -> str:
    passed  = outcome_counts.get("evidence_found", 0)
    partial = outcome_counts.get("partial", 0)
    missing = outcome_counts.get("missing", 0)
    total   = passed + partial + missing
    pass_rate = round((passed / total) * 100) if total else 0

    report_link = f"{app_url.rstrip('/')}/report/{scan_id}" if app_url else ""
    date_str = datetime.now(UTC).strftime("%Y-%m-%d %H:%M UTC")
    short_sha = commit_sha[:12] if commit_sha and commit_sha not in ("zip-upload", "unknown") else None

    if pass_rate == 100:
        verdict = "All controls satisfied full compliance achieved."
    elif pass_rate >= 70:
        verdict = f"{pass_rate}% of controls satisfied  minor gaps remain."
    elif pass_rate >= 40:
        verdict = f"{pass_rate}% of controls satisfied  significant gaps require attention."
    else:
        verdict = f"{pass_rate}% of controls satisfied  immediate remediation required."

    L = []

    # Header
    L += [
        "## EthikSA AI Ethics Compliance Report",
        "",
        f"> Automated scan completed on **{date_str}**"
        + (f" against commit `{short_sha}`" if short_sha else ""),
        "",
    ]

    if report_link:
        L += [f"**[View Full Report]({report_link})**", ""]

    L += ["---", ""]

    # Summary table
    L += [
        "## Summary",
        "",
        "| Outcome | Controls | Share |",
        "|---------|----------|-------|",
        f"| Passed  | {passed}  | {pass_rate}% |",
        f"| Partial | {partial} | {round((partial/total)*100) if total else 0}% |",
        f"| Missing | {missing} | {round((missing/total)*100) if total else 0}% |",
        f"| **Total evaluated** | **{total}** |  |",
        "",
        f"**{verdict}**",
        "",
        "---",
        "",
    ]

    # Missing controls grouped by pillar
    if missing_controls:
        L += [
            f"## Missing Controls ({len(missing_controls)})",
            "",
            "These controls have no evidence in the codebase and represent the highest compliance risk.",
            "",
        ]
        for pillar, ids in sorted(_group_by_pillar(missing_controls).items()):
            L.append(f"### {pillar}")
            for cid in ids:
                L.append(f"- `{cid}`")
            L.append("")
        L += ["---", ""]

    # Partial controls grouped by pillar
    if partial_controls:
        L += [
            f"## Partial Controls ({len(partial_controls)})",
            "",
            "These controls have some evidence but do not fully satisfy all required conditions.",
            "",
        ]
        for pillar, ids in sorted(_group_by_pillar(partial_controls).items()):
            L.append(f"### {pillar}")
            for cid in ids:
                L.append(f"- `{cid}`")
            L.append("")
        L += ["---", ""]

    # What these results mean
    L += [
        "## What These Results Mean",
        "",
        "| Status | Meaning |",
        "|--------|---------|",
        "| Passed  | All required evidence was found in the codebase |",
        "| Partial | Some conditions are met but the control is not fully satisfied |",
        "| Missing | No evidence found  this area requires implementation or documentation |",
        "",
        "Controls marked Missing indicate areas where the AI system either lacks the required "
        "safeguards or has not documented them in the scanned repository. "
        "Controls marked Partial indicate incomplete implementation or documentation.",
        "",
        "---",
        "",
    ]

    # Recommended next steps
    L += [
        "## Recommended Next Steps",
        "",
        "1. **Review the full report** for per-control evidence quotes, exact file locations, and step-by-step remediation guidance.",
        "2. **Prioritise Missing controls** these represent unaddressed compliance gaps with the highest risk.",
        "3. **Complete Partial controls** by addressing the specific sub-conditions not yet satisfied.",
        "4. **Re-scan** after making changes the scanner performs an incremental diff and only re-evaluates changed files.",
        "",
        "---",
        "",
    ]

    # Scan metadata collapsible
    meta_rows = [f"| Scan ID | `{scan_id}` |"]
    if short_sha:
        meta_rows.append(f"| Commit | `{short_sha}` |")
    meta_rows.append(f"| Scanned | {date_str} |")
    if report_link:
        meta_rows.append(f"| Full report | [View report]({report_link}) |")

    L += [
        "<details>",
        "<summary>Scan metadata</summary>",
        "",
        "| Field | Value |",
        "|-------|-------|",
        *meta_rows,
        "",
        "</details>",
        "",
        "---",
        "",
        "*Generated by [EthikSA](https://ethiksa.vercel.app) - AI Ethics Compliance Scanner.*",
    ]

    return "\n".join(L)


def create_issue(
    github_url: str,
    token: str,
    scan_id: str,
    commit_sha: str | None,
    outcome_counts: dict[str, int],
    missing_controls: list[str],
    partial_controls: list[str],
    app_url: str,
) -> int | None:
    """Create a GitHub issue with scan results. Returns the issue number or None on failure."""
    owner, repo = _parse_owner_repo(github_url)
    if not owner or not repo:
        logger.warning("GitHub write-back: cannot parse owner/repo from %s", github_url)
        return None

    passed = outcome_counts.get("evidence_found", 0)
    total  = passed + len(missing_controls) + len(partial_controls)
    pass_rate = round((passed / total) * 100) if total else 0

    date_str = datetime.now(UTC).strftime("%Y-%m-%d")
    title = f"[EthikSA] Ethics Scan - {pass_rate}% pass rate - {date_str}"
    body  = _build_issue_body(scan_id, commit_sha, outcome_counts, missing_controls, partial_controls, app_url)

    try:
        result = _api("POST", f"/repos/{owner}/{repo}/issues", token, {"title": title, "body": body})
        issue_number: int = result["number"]
        logger.info("GitHub write-back: created issue #%d in %s/%s", issue_number, owner, repo)
        return issue_number
    except urllib.error.HTTPError as exc:
        logger.error("GitHub write-back: failed to create issue (%d): %s", exc.code, exc.reason)
        return None
    except Exception as exc:
        logger.error("GitHub write-back: unexpected error creating issue: %s", exc)
        return None


def close_issue(github_url: str, token: str, issue_number: int, new_issue_number: int | None) -> None:
    """Close a previous scan's GitHub issue with a comment pointing to the new one."""
    owner, repo = _parse_owner_repo(github_url)
    if not owner or not repo:
        return

    # Add a comment before closing so the thread is traceable.
    comment = (
        f"This issue has been superseded by a new scan."
        + (f" See issue #{new_issue_number} for the latest results." if new_issue_number else "")
    )
    try:
        _api("POST", f"/repos/{owner}/{repo}/issues/{issue_number}/comments", token, {"body": comment})
        _api("PATCH", f"/repos/{owner}/{repo}/issues/{issue_number}", token, {"state": "closed"})
        logger.info("GitHub write-back: closed issue #%d in %s/%s", issue_number, owner, repo)
    except urllib.error.HTTPError as exc:
        logger.error("GitHub write-back: failed to close issue #%d (%d): %s", issue_number, exc.code, exc.reason)
    except Exception as exc:
        logger.error("GitHub write-back: unexpected error closing issue #%d: %s", issue_number, exc)

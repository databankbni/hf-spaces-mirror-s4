"""
Standalone verifier / benchmark scorer.

Runs an agent policy over every task in the dataset, collects generated stories,
scores against golden using the same composite as the live env, and prints a
leaderboard-style report. Used for offline evaluation in CI and for the
BA Agent Bench leaderboard.

Usage:
    python verifier.py --policy random       # random stub policy
    python verifier.py --policy file --plan plan.json
    python verifier.py --server http://localhost:8000 --policy random
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from typing import Any, Dict, List

from client import BAAgentClient


_STUB_PLAN = {
    "EXTRACT": "Feature extracted with entities and constraints from input docs.",
    "INTERVIEW": json.dumps([
        {"q": "Primary actor?", "a": "Operator"},
        {"q": "Trigger?", "a": "Inbound work item"},
    ]),
    "GRAPH": json.dumps({"nodes": ["Actor", "Document", "Audit"], "edges": [["Actor", "Document"], ["Document", "Audit"]]}),
    "STORY_GEN": json.dumps([
        {"title": "Receive item", "description": "As an operator, I want to receive a work item, so that I can process it.",
         "acceptance_criteria": "Given inbound, When received, Then a record is created."},
        {"title": "Validate item", "description": "As an operator, I want validation, so that errors are caught.",
         "acceptance_criteria": "Given a record, When validated, Then errors are flagged."},
        {"title": "Finalise item", "description": "As an operator, I want to finalise, so that the record is auditable.",
         "acceptance_criteria": "Given a validated record, When finalised, Then status=Finalised and audit row written."},
    ]),
    "FINISH": "",
}


def run_episode(env: BAAgentClient, plan: Dict[str, str]) -> Dict[str, Any]:
    obs = env.reset()
    task_id = obs.get("task_id")
    total_reward = 0.0
    steps = 0
    terminal: Dict[str, Any] = {}
    order = ["EXTRACT", "INTERVIEW", "GRAPH", "STORY_GEN", "FINISH"]
    for at in order:
        payload = plan.get(at, _STUB_PLAN[at])
        obs, r, done, meta = env.step(at, payload)
        total_reward += r
        steps += 1
        if done:
            terminal = meta
            break
    return {
        "task_id": task_id,
        "total_reward": round(total_reward, 4),
        "composite_0_to_100": terminal.get("composite_0_to_100"),
        "scores_0_to_100": terminal.get("scores_0_to_100", {}),
        "engine": terminal.get("engine"),
        "steps": steps,
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--server", default="http://localhost:8000")
    parser.add_argument("--policy", choices=["random", "stub", "file"], default="stub")
    parser.add_argument("--plan", default="", help="JSON file with action_type -> payload mapping (used when --policy file)")
    parser.add_argument("--limit", type=int, default=0, help="Limit tasks (0 = all)")
    args = parser.parse_args()

    env = BAAgentClient(args.server)
    tasks = env.tasks()
    if args.limit:
        tasks = tasks[: args.limit]

    plan = dict(_STUB_PLAN)
    if args.policy == "file" and args.plan:
        with open(args.plan) as f:
            plan.update(json.load(f))

    print(f"Running {len(tasks)} tasks against {args.server} ...")
    rows: List[Dict[str, Any]] = []
    for t in tasks:
        try:
            row = run_episode(env, plan)
        except Exception as exc:
            row = {"task_id": t["task_id"], "error": str(exc)}
        rows.append(row)
        c = row.get("composite_0_to_100")
        print(f"  {row['task_id']:<10} reward={row.get('total_reward',0):+.3f} composite={c if c is not None else '-':>6}/100 ({row.get('engine','-')})")

    n = max(1, sum(1 for r in rows if r.get("composite_0_to_100") is not None))
    avg = sum(r["composite_0_to_100"] for r in rows if r.get("composite_0_to_100") is not None) / n
    print(f"\nAverage composite: {avg:.2f}/100 over {n} tasks")
    print(json.dumps({"summary": {"avg_composite_0_to_100": round(avg, 2), "n": n}, "rows": rows}, indent=2))


if __name__ == "__main__":
    main()

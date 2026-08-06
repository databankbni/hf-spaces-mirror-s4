"""
portfolio.py — the PORTFOLIO stage.

The product of QX is not one bot but a *portfolio* of decorrelated
specialists. This module builds candidate portfolios from whatever is in the
vault:

  * Best_Mix      — highest-scoring survivors overall
  * Balanced_Mix  — a greedy decorrelated basket (low average pairwise
                    correlation of trade returns)
  * per-symbol    — one portfolio per symbol that has enough members

For each portfolio it computes the combined equity curve, basket drawdown,
average pairwise correlation, and a diversity grade across many dimensions
(symbol / currency / archetype / timeframe / session / direction / exec …).
"""
from __future__ import annotations
import numpy as np

DIM_KEYS = [
    ("SYMBOL", "asset"), ("ARCHETYPE", "archetype"), ("MECHANISM", "mechanism"),
    ("TIMEFRAME", "tf"), ("SESSION", "session"), ("DIRECTION", "direction"),
    ("EXEC MODE", "exec"), ("BIAS", "bias"), ("FILTERS", "filter"),
]


def _corr(a, b) -> float:
    a = np.asarray(a, float)
    b = np.asarray(b, float)
    n = min(len(a), len(b))
    if n < 8:
        return 0.0
    a, b = a[-n:], b[-n:]
    if a.std() < 1e-9 or b.std() < 1e-9:
        return 0.0
    return float(np.clip(np.corrcoef(a, b)[0, 1], -1, 1))


def _avg_corr(members) -> float:
    samples = [np.asarray(m.get("trade_sample", []), float) for m in members]
    samples = [s for s in samples if len(s) >= 8]
    if len(samples) < 2:
        return 0.0
    cs = []
    for i in range(len(samples)):
        for j in range(i + 1, len(samples)):
            cs.append(abs(_corr(samples[i], samples[j])))
    return round(float(np.mean(cs)), 2) if cs else 0.0


def _greedy_decorrelated(entries, k=20):
    """Pick k members keeping average correlation low, scores high."""
    pool = [e for e in entries if len(e.get("trade_sample", [])) >= 8]
    if not pool:
        return entries[:k]
    pool = sorted(pool, key=lambda e: -e["score"])
    chosen = [pool[0]]
    for cand in pool[1:]:
        if len(chosen) >= k:
            break
        cs = np.asarray(cand.get("trade_sample", []), float)
        worst = max((abs(_corr(cs, np.asarray(m.get("trade_sample", []), float)))
                     for m in chosen), default=0.0)
        if worst < 0.45:
            chosen.append(cand)
    # top up if too small
    for cand in pool:
        if len(chosen) >= k:
            break
        if cand not in chosen:
            chosen.append(cand)
    return chosen


def _combined_equity(members, points=120):
    curves = []
    for m in members:
        eq = np.asarray(m.get("equity", []), float)
        if len(eq) >= 4:
            idx = np.linspace(0, len(eq) - 1, points).astype(int)
            curves.append(eq[idx])
    if not curves:
        return [0.0] * points
    combined = np.mean(np.vstack(curves), axis=0)
    return [round(float(x), 2) for x in combined]


def _basket_dd(curve) -> float:
    eq = 100.0 + np.asarray(curve, float)
    peak = np.maximum.accumulate(eq)
    dd = (eq / np.maximum(peak, 1e-9) - 1.0) * 100.0
    return round(float(dd.min()), 1)


def _grade_from_corr(corr, n) -> str:
    score = (1 - corr) * 0.6 + min(n / 20, 1) * 0.4
    if score >= 0.8:
        return "A"
    if score >= 0.65:
        return "B"
    if score >= 0.5:
        return "C"
    if score >= 0.35:
        return "D"
    return "E"


def _currency_of(sym: str) -> str:
    s = sym.lstrip(".")
    if s.startswith("XAU"):
        return "XAU"
    if "Cash" in sym or "US" in s[:3] and len(s) <= 8 and "USD" not in s:
        return "IDX"
    return s[:3] if len(s) >= 3 else s


def build_portfolios(entries: list[dict]) -> list[dict]:
    """Top-level portfolio list (matches the PORTFOLIOS tab rows)."""
    ports = []
    groups: dict[str, list[dict]] = {}

    if entries:
        best = sorted(entries, key=lambda e: -e["score"])[:min(10, len(entries))]
        groups["Best_Mix"] = best
        groups["Balanced_Mix"] = _greedy_decorrelated(entries, k=min(26, len(entries)))

    # per-symbol portfolios with >=4 members
    by_sym: dict[str, list[dict]] = {}
    for e in entries:
        by_sym.setdefault(e["asset"], []).append(e)
    for sym, es in by_sym.items():
        if len(es) >= 4:
            name = sym.lstrip(".").replace("Cash", "").lower() or sym
            groups[name] = sorted(es, key=lambda e: -e["score"])[:20]

    for name, members in groups.items():
        if not members:
            continue
        corr = _avg_corr(members)
        curve = _combined_equity(members)
        total_ret = sum(m["ret"] for m in members)
        ports.append({
            "id": name, "grade": _grade_from_corr(corr, len(members)),
            "bots": len(members), "ret": round(total_ret, 1),
            "dd": _basket_dd(curve), "corr": corr,
        })
    ports.sort(key=lambda p: -p["ret"])
    return ports


def portfolio_detail(entries: list[dict], pid: str) -> dict:
    ports = build_portfolios(entries)
    p = next((x for x in ports if x["id"] == pid), ports[0] if ports else None)
    if p is None:
        return {"portfolio": {"id": pid, "grade": "—", "bots": 0, "ret": 0,
                              "dd": 0, "corr": 0}, "members": [],
                "grade": {"overall": "—", "count": 0, "worst_exposure": 0,
                          "sub": {}, "dims": []},
                "equity": {"avg_ret": 0, "basket_dd": 0, "total_ret": 0,
                           "curve": [], "days": 0}}

    # reconstruct members for this portfolio
    if pid == "Best_Mix":
        members = sorted(entries, key=lambda e: -e["score"])[:min(10, len(entries))]
    elif pid == "Balanced_Mix":
        members = _greedy_decorrelated(entries, k=min(26, len(entries)))
    else:
        members = sorted([e for e in entries
                          if e["asset"].lstrip(".").replace("Cash", "").lower() == pid
                          or e["asset"] == pid],
                         key=lambda e: -e["score"])[:20]
    if not members:
        members = sorted(entries, key=lambda e: -e["score"])[:p["bots"]]

    corr = _avg_corr(members)
    curve = _combined_equity(members)
    member_rows = [{
        "id": m["id"], "asset": m["asset"], "tf": m["tf"], "ret": m["ret"],
        "dd": m["dd"], "trades": m["trades"], "score": m["score"],
        "archetype": m["archetype"], "session": m["session"],
        "exec": m["exec"], "dep": True} for m in members]

    # diversity dimensions
    dims = []
    worst_exposure = 0
    for label, key in DIM_KEYS:
        counts: dict[str, int] = {}
        for m in members:
            v = str(m.get(key, "—"))
            counts[v] = counts.get(v, 0) + 1
        top_v = max(counts, key=counts.get)
        pct = int(round(100 * counts[top_v] / len(members)))
        tone = "green" if pct <= 45 else ("orange" if pct <= 70 else "red")
        if pct > 70:
            worst_exposure += 1
        dims.append({"name": label, "buckets": len(counts),
                     "top": f"{top_v} {pct}%", "tone": tone})

    sub = {
        "concentration": _grade_from_corr(corr, len(members)),
        "size": "A" if len(members) >= 10 else ("B" if len(members) >= 6 else "C"),
        "exposure": "A" if worst_exposure == 0 else ("C" if worst_exposure <= 2 else "D"),
        "correlation": "A" if corr < 0.2 else ("B" if corr < 0.35 else "C"),
    }
    avg_ret = round(np.mean([m["ret"] for m in members]), 1) if members else 0
    return {
        "portfolio": p, "members": member_rows,
        "grade": {"overall": p["grade"], "count": len(members),
                  "worst_exposure": worst_exposure, "sub": sub, "dims": dims},
        "equity": {"avg_ret": avg_ret, "basket_dd": _basket_dd(curve),
                   "total_ret": round(sum(m["ret"] for m in members), 1),
                   "curve": curve, "days": max(len(curve) * 4, 120)},
    }

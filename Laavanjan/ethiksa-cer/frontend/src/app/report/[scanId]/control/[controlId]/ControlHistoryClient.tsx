"use client";

import { useState, useMemo } from "react";
import { useQuery } from "@tanstack/react-query";
import { useParams, useRouter } from "next/navigation";
import { apiClient, type ControlHistoryEntry, type ControlResultRead } from "@/lib/api";

type Features = Record<string, boolean>;

// ---------------------------------------------------------------------------
// Outcome config (mirrors ReportPageClient)
// ---------------------------------------------------------------------------

const OUTCOME_CONFIG: Record<string, { label: string; badge: string; dot: string }> = {
  evidence_found: { label: "Pass",          badge: "bg-emerald-100 text-emerald-700 border-emerald-200", dot: "bg-emerald-500" },
  pass:           { label: "Pass",          badge: "bg-emerald-100 text-emerald-700 border-emerald-200", dot: "bg-emerald-500" },
  partial:        { label: "Partial",       badge: "bg-amber-100 text-amber-700 border-amber-200",      dot: "bg-amber-400"  },
  missing:        { label: "Missing",       badge: "bg-red-100 text-red-700 border-red-200",            dot: "bg-red-400"    },
  not_evaluable:  { label: "Supplement",    badge: "bg-purple-100 text-purple-700 border-purple-200",   dot: "bg-purple-400" },
  not_triggered:  { label: "Not triggered", badge: "bg-gray-100 text-gray-500 border-gray-200",         dot: "bg-gray-300"   },
  error:          { label: "Error",         badge: "bg-orange-100 text-orange-700 border-orange-200",   dot: "bg-orange-400" },
};

function outcomeConfig(outcome: string | null | undefined) {
  const key = (outcome ?? "").toLowerCase();
  return OUTCOME_CONFIG[key] ?? { label: outcome ?? "—", badge: "bg-gray-100 text-gray-500 border-gray-200", dot: "bg-gray-300" };
}

// ---------------------------------------------------------------------------
// Remediation parse (same logic as ReportPageClient)
// ---------------------------------------------------------------------------

type RemediationStep = {
  step_number?: number;
  action?: string;
  artifact_to_produce?: string;
  example_approach?: string;
  priority?: string;
};

function parseRemediation(raw: string | null | undefined): RemediationStep[] | null {
  if (!raw) return null;
  try {
    const parsed = JSON.parse(raw);
    if (Array.isArray(parsed)) return parsed;
    if (parsed?.remediation_steps) return parsed.remediation_steps;
  } catch {}
  return null;
}

const PRIORITY_COLORS: Record<string, string> = {
  immediate:        "bg-red-50 text-red-700 border-red-200",
  before_reviewer:  "bg-amber-50 text-amber-700 border-amber-200",
  before_certifier: "bg-blue-50 text-blue-700 border-blue-200",
};

// ---------------------------------------------------------------------------
// Sub-condition type
// ---------------------------------------------------------------------------

type SubCondition = {
  name: string;
  text: string;
  present: boolean;
  held: boolean;
  confidence: number;
  evidence_span?: string;
  source_file?: string;
  line_number?: number | null;
  line_end?: number | null;
};

/** "line 15" for a single line, "lines 15–18" for a range spanning several lines. */
function formatLineRange(start?: number | null, end?: number | null): string | null {
  if (!start) return null;
  if (!end || end <= start) return `line ${start}`;
  return `lines ${start}–${end}`;
}

// ---------------------------------------------------------------------------
// Trend dot
// ---------------------------------------------------------------------------

function TrendDot({
  outcome, active, version, isCurrent, onClick,
}: {
  outcome: string;
  active: boolean;
  version: number;
  isCurrent: boolean;
  onClick: () => void;
}) {
  const cfg = outcomeConfig(outcome);
  return (
    <button
      onClick={onClick}
      title={`Version ${version}: ${cfg.label}${isCurrent ? " (current scan)" : ""}`}
      className={`relative flex-shrink-0 transition-all ${
        active
          ? "w-5 h-5 ring-2 ring-offset-2 ring-indigo-400 rounded-full"
          : "w-3.5 h-3.5 hover:scale-125 rounded-full"
      } ${cfg.dot}`}
    >
      {isCurrent && (
        <span className="absolute -top-1 -right-1 w-2 h-2 rounded-full bg-indigo-500 border border-white" />
      )}
    </button>
  );
}

// ---------------------------------------------------------------------------
// Version detail card
// ---------------------------------------------------------------------------

function VersionCard({
  entry, isCurrent, features,
}: {
  entry: ControlHistoryEntry;
  isCurrent: boolean;
  features: Features;
}) {
  const result: ControlResultRead | null = entry.result;
  const outcome = result ? (result.final_outcome ?? result.outcome) : null;
  const cfg = outcomeConfig(outcome);

  const evidence = (result?.evidence ?? null) as {
    paths?: string[];
    gaps?: string[];
    sub_conditions?: SubCondition[];
    confidence?: number | null;
  } | null;

  const evidencePaths = evidence?.paths ?? [];
  const subConditions: SubCondition[] = evidence?.sub_conditions ?? [];
  const confidencePct = subConditions.length > 0
    ? Math.round((subConditions.reduce((sum, c) => sum + c.confidence, 0) / subConditions.length) * 100)
    : evidence?.confidence != null
      ? Math.round(evidence.confidence * 100)
      : null;
  const steps = parseRemediation(result?.remediation);

  const isPass = outcome === "evidence_found" || outcome === "pass";
  const shortCommit = entry.commit_sha && entry.commit_sha !== "unknown" && entry.commit_sha !== "zip-upload"
    ? entry.commit_sha.slice(0, 8)
    : entry.commit_sha ?? "—";

  return (
    <div className="rounded-xl border border-gray-200 bg-white overflow-hidden">
      {/* Meta row */}
      <div className="px-5 py-4 border-b border-gray-100 flex items-center justify-between gap-4 flex-wrap bg-gray-50/60">
        <div className="flex items-center gap-3 flex-wrap">
          {outcome ? (
            <span className={`inline-flex items-center px-3 py-1 rounded-full text-sm font-semibold border ${cfg.badge}`}>
              {cfg.label}
            </span>
          ) : (
            <span className="inline-flex items-center px-3 py-1 rounded-full text-sm font-medium border bg-gray-100 text-gray-400 border-gray-200">
              Not evaluated
            </span>
          )}
          {isCurrent && (
            <span className="inline-flex items-center px-2 py-0.5 rounded-full text-xs font-semibold bg-indigo-50 text-indigo-600 border border-indigo-200">
              current scan
            </span>
          )}
          {features.human_reviewer && (result?.review_status === "confirmed" || result?.review_status === "overridden") ? (
            <span className="inline-flex items-center px-2 py-0.5 rounded-full text-xs font-medium bg-blue-50 text-blue-700 border border-blue-200">
              Human reviewed
            </span>
          ) : null}
        </div>
        <div className="text-right text-xs text-gray-400 space-y-0.5">
          <p>{new Date(entry.completed_at).toLocaleString(undefined, { month: "short", day: "numeric", year: "numeric", hour: "2-digit", minute: "2-digit" })}</p>
          {shortCommit !== "—" && (
            <p className="font-mono">{shortCommit}</p>
          )}
        </div>
      </div>

      {!result ? (
        <div className="px-5 py-8 text-center text-sm text-gray-400">
          This control was not evaluated in this scan version.
        </div>
      ) : (
        <div className="px-5 py-5 space-y-5">

          {/* What is present / missing */}
          {(result.what_is_present || result.what_is_missing) && (
            <div className="grid sm:grid-cols-2 gap-3">
              {result.what_is_present && (
                <div className="rounded-lg bg-emerald-50 border border-emerald-100 px-4 py-3">
                  <p className="text-xs font-bold text-emerald-600 uppercase tracking-widest mb-1">Present</p>
                  <p className="text-sm text-emerald-800 leading-relaxed">{result.what_is_present}</p>
                </div>
              )}
              {result.what_is_missing && (
                <div className="rounded-lg bg-red-50 border border-red-100 px-4 py-3">
                  <p className="text-xs font-bold text-red-500 uppercase tracking-widest mb-1">Missing</p>
                  <p className="text-sm text-red-800 leading-relaxed">{result.what_is_missing}</p>
                </div>
              )}
            </div>
          )}

          {/* Scanner analysis */}
          {subConditions.length > 0 || evidencePaths.length > 0 ? (
            <div className="rounded-lg border border-gray-200 overflow-hidden">
              <div className="px-4 py-2.5 border-b border-gray-100 bg-white flex items-center justify-between">
                <h4 className="text-xs font-bold text-gray-500 uppercase tracking-widest">Scanner Analysis</h4>
                {confidencePct != null && (
                  <span className="text-xs text-gray-400">
                    Confidence <span className="font-mono font-semibold text-gray-700">{confidencePct}%</span>
                  </span>
                )}
              </div>

              {evidencePaths.length > 0 && (
                <div className="px-4 py-3 border-b border-gray-100">
                  <p className="text-xs font-semibold text-gray-500 mb-1.5">Files inspected</p>
                  <div className="flex flex-wrap gap-1.5">
                    {evidencePaths.map((p) => (
                      <span key={p} className="text-xs font-mono bg-white border border-gray-200 text-gray-600 px-2 py-0.5 rounded">
                        {p}
                      </span>
                    ))}
                  </div>
                </div>
              )}

              {subConditions.length > 0 && (
                <div className="px-4 py-3">
                  <p className="text-xs font-semibold text-gray-500 mb-2">Checks performed</p>
                  <ul className="space-y-2.5">
                    {subConditions.map((cond, i) => {
                      const status = cond.held ? "held" : cond.present ? "pass" : "fail";
                      const icon = status === "pass" ? "✓" : status === "fail" ? "✗" : "?";
                      const iconColor =
                        status === "pass" ? "text-emerald-600 bg-emerald-50 border-emerald-200" :
                        status === "fail" ? "text-red-600 bg-red-50 border-red-200" :
                        "text-amber-600 bg-amber-50 border-amber-200";
                      const confPct = Math.round(cond.confidence * 100);
                      const confBadge =
                        confPct >= 80 ? "bg-emerald-50 text-emerald-700 border-emerald-200" :
                        confPct >= 60 ? "bg-amber-50 text-amber-700 border-amber-200" :
                        "bg-red-50 text-red-600 border-red-200";
                      return (
                        <li key={i} className="flex gap-2.5">
                          <span className={`flex-shrink-0 w-5 h-5 rounded-full border flex items-center justify-center text-xs font-bold mt-0.5 ${iconColor}`}>
                            {icon}
                          </span>
                          <div className="flex-1 min-w-0">
                            <div className="flex items-start justify-between gap-3">
                              <p className="text-sm text-gray-800 leading-snug">{cond.text}</p>
                              <span className={`flex-shrink-0 text-xs font-mono font-semibold px-2 py-0.5 rounded-full border ${confBadge}`}>
                                {confPct}%
                              </span>
                            </div>
                            {features.code_lines && cond.source_file && (
                              <p className="mt-0.5 text-[11px] font-mono text-gray-400">
                                {cond.source_file}
                                {formatLineRange(cond.line_number, cond.line_end) &&
                                  ` · ${formatLineRange(cond.line_number, cond.line_end)}`}
                              </p>
                            )}
                            {status === "pass" && cond.evidence_span && (
                              <p className="mt-0.5 text-xs text-emerald-700 font-mono bg-emerald-50 border border-emerald-100 rounded px-2 py-1 break-words">
                                &ldquo;{cond.evidence_span}&rdquo;
                              </p>
                            )}
                            {status === "fail" && cond.evidence_span && (
                              <p className="mt-0.5 text-xs text-red-600 font-mono bg-red-50 border border-red-100 rounded px-2 py-1 break-words">
                                &ldquo;{cond.evidence_span}&rdquo;
                              </p>
                            )}
                            {status === "held" && (
                              <p className="mt-0.5 text-xs text-amber-600 italic">
                                Could not verify with sufficient confidence.
                              </p>
                            )}
                          </div>
                        </li>
                      );
                    })}
                  </ul>
                </div>
              )}
            </div>
          ) : result.deterministic_explanation ? (
            <p className="text-sm text-gray-700 leading-relaxed">{result.deterministic_explanation}</p>
          ) : null}

          {/* Remediation steps */}
          {steps && steps.length > 0 && !isPass && (
            <div>
              <h4 className="text-xs font-bold text-gray-400 uppercase tracking-widest mb-3">Remediation Steps</h4>
              <ol className="space-y-3">
                {steps.map((step, i) => (
                  <li key={i} className="flex gap-3">
                    <span className="flex-shrink-0 w-6 h-6 rounded-full bg-gray-100 text-gray-600 text-xs font-bold flex items-center justify-center">
                      {step.step_number ?? i + 1}
                    </span>
                    <div className="flex-1 min-w-0">
                      <p className="text-sm font-medium text-gray-800">{step.action}</p>
                      {step.artifact_to_produce && (
                        <p className="text-xs text-gray-500 mt-0.5">
                          Produce: <span className="font-mono text-gray-700">{step.artifact_to_produce}</span>
                        </p>
                      )}
                      {step.example_approach && (
                        <p className="text-xs text-gray-500 mt-1 italic">{step.example_approach}</p>
                      )}
                      {step.priority && (
                        <span className={`inline-block mt-1.5 text-xs px-2 py-0.5 rounded border font-medium ${PRIORITY_COLORS[step.priority] ?? "bg-gray-50 text-gray-500 border-gray-200"}`}>
                          {step.priority.replace(/_/g, " ")}
                        </span>
                      )}
                    </div>
                  </li>
                ))}
              </ol>
            </div>
          )}

          {/* Human review — shown only when feature is enabled */}
          {features.human_reviewer && (result.review_status === "confirmed" || result.review_status === "overridden") && (
            <div className="p-3 bg-blue-50 border border-blue-100 rounded-lg">
              <p className="text-sm font-semibold text-blue-800">
                {result.review_status === "overridden" ? "Human overridden" : "Human confirmed"} as{" "}
                {outcomeConfig(result.final_outcome).label}
              </p>
              <p className="text-xs text-blue-600 mt-0.5">
                by {result.reviewer ?? "anonymous"}
                {result.reviewer_note ? ` — ${result.reviewer_note}` : ""}
                {result.reviewed_at
                  ? ` · ${new Date(result.reviewed_at).toLocaleDateString()}`
                  : ""}
              </p>
            </div>
          )}

          {/* Doc classification badge */}
          {result.doc_classification && result.doc_classification !== "NEEDS_IMPROVEMENT" && (
            <div className="flex items-center gap-2">
              <span className="text-xs text-gray-400">Doc quality:</span>
              <span className={`text-xs font-semibold px-2 py-0.5 rounded border ${
                result.doc_classification === "ADEQUATE"
                  ? "bg-emerald-50 text-emerald-700 border-emerald-200"
                  : "bg-gray-50 text-gray-500 border-gray-200"
              }`}>
                {result.doc_classification}
              </span>
            </div>
          )}

        </div>
      )}
    </div>
  );
}

// ---------------------------------------------------------------------------
// Main component
// ---------------------------------------------------------------------------

export default function ControlHistoryClient() {
  const params = useParams();
  const router = useRouter();
  const scanId = params.scanId as string;
  const controlId = params.controlId as string;

  const [selectedIdx, setSelectedIdx] = useState<number | null>(null);

  const { data: history = [], isLoading, isError } = useQuery<ControlHistoryEntry[]>({
    queryKey: ["control-history", scanId, controlId],
    queryFn: () => apiClient.getControlHistory(scanId, controlId),
    enabled: !!(scanId && controlId),
  });

  const { data: scan } = useQuery({
    queryKey: ["scan", scanId],
    queryFn: () => apiClient.getScan(scanId),
    enabled: !!scanId,
  });

  const { data: features = {} } = useQuery({
    queryKey: ["features", scan?.project_id],
    queryFn: () => apiClient.getProjectFeatures(scan!.project_id),
    enabled: !!scan?.project_id,
  });

  // Default to the version that matches the scanId the user came from; fallback to latest.
  const effectiveIdx = useMemo(() => {
    if (!history.length) return 0;
    if (selectedIdx !== null) return Math.min(selectedIdx, history.length - 1);
    const i = history.findIndex((e) => e.scan_id === scanId);
    return i >= 0 ? i : history.length - 1;
  }, [history, selectedIdx, scanId]);

  const current = history[effectiveIdx] ?? null;
  const isFirst = effectiveIdx === 0;
  const isLast = effectiveIdx === history.length - 1;

  // Improvement summary: compare first and last evaluated outcomes
  const evaluated = history.filter((e) => e.result !== null);
  const first = evaluated[0];
  const latest = evaluated[evaluated.length - 1];
  const improved =
    evaluated.length >= 2 &&
    first?.result?.outcome !== latest?.result?.outcome &&
    (latest?.result?.outcome === "evidence_found" || latest?.result?.outcome === "pass");

  return (
    <div className="max-w-3xl mx-auto py-8 px-4">

      {/* Header */}
      <div className="mb-8">
        <button
          onClick={() => router.back()}
          className="text-sm text-gray-500 hover:text-gray-800 mb-4 flex items-center gap-1"
        >
          ← Back to report
        </button>
        <div className="flex items-start justify-between gap-4 flex-wrap">
          <div>
            <p className="text-xs font-semibold text-gray-400 uppercase tracking-widest mb-1">Control</p>
            <h1 className="text-3xl font-bold text-gray-900 font-mono">{controlId}</h1>
            <p className="text-sm text-gray-500 mt-1">Version history across all scans</p>
          </div>
          {improved && (
            <div className="flex items-center gap-2 px-4 py-2 bg-emerald-50 border border-emerald-200 rounded-xl">
              <span className="text-emerald-600 text-lg">↑</span>
              <div>
                <p className="text-sm font-semibold text-emerald-800">Improvement detected</p>
                <p className="text-xs text-emerald-600">
                  {outcomeConfig(first?.result?.outcome).label} → {outcomeConfig(latest?.result?.outcome).label}
                </p>
              </div>
            </div>
          )}
        </div>
      </div>

      {isLoading ? (
        <div className="text-center py-16">
          <div className="w-8 h-8 border-2 border-indigo-500 border-t-transparent rounded-full animate-spin mx-auto mb-3" />
          <p className="text-gray-400 text-sm">Loading history…</p>
        </div>
      ) : isError ? (
        <div className="text-center py-16">
          <p className="text-red-600 font-medium">Failed to load history.</p>
        </div>
      ) : history.length === 0 ? (
        <div className="text-center py-16 text-gray-400 text-sm">No completed scans found for this project.</div>
      ) : (
        <>
          {/* Trend timeline */}
          <div className="mb-6 p-4 bg-white border border-gray-200 rounded-xl">
            <p className="text-xs font-semibold text-gray-400 uppercase tracking-widest mb-3">Outcome trend</p>
            <div className="flex items-center gap-2 flex-wrap">
              {history.map((entry, i) => (
                <TrendDot
                  key={entry.scan_id}
                  outcome={entry.result?.outcome ?? "none"}
                  active={i === effectiveIdx}
                  version={entry.version}
                  isCurrent={entry.scan_id === scanId}
                  onClick={() => setSelectedIdx(i)}
                />
              ))}
              <span className="text-xs text-gray-300 ml-2">
                {history.length} scan{history.length !== 1 ? "s" : ""}
              </span>
            </div>
          </div>

          {/* Version navigation */}
          <div className="flex items-center justify-between mb-4">
            <button
              disabled={isFirst}
              onClick={() => setSelectedIdx(effectiveIdx - 1)}
              className="flex items-center gap-1 px-3 py-1.5 text-sm font-medium text-gray-600 border border-gray-200 rounded-lg hover:bg-gray-50 disabled:opacity-30 disabled:cursor-not-allowed transition-colors"
            >
              ← Previous
            </button>
            <div className="text-center">
              <span className="text-sm font-semibold text-gray-800">
                Version {effectiveIdx + 1} of {history.length}
              </span>
              {isLast && (
                <span className="ml-2 text-xs font-medium text-indigo-600 bg-indigo-50 border border-indigo-100 px-2 py-0.5 rounded-full">
                  latest
                </span>
              )}
            </div>
            <button
              disabled={isLast}
              onClick={() => setSelectedIdx(effectiveIdx + 1)}
              className="flex items-center gap-1 px-3 py-1.5 text-sm font-medium text-gray-600 border border-gray-200 rounded-lg hover:bg-gray-50 disabled:opacity-30 disabled:cursor-not-allowed transition-colors"
            >
              Next →
            </button>
          </div>

          {/* Version detail */}
          {current && (
            <VersionCard
              entry={current}
              isCurrent={current.scan_id === scanId}
              features={features}
            />
          )}
        </>
      )}
    </div>
  );
}

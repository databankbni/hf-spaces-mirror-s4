"use client";

import { useState } from "react";
import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import { useParams, useRouter } from "next/navigation";
import { apiClient, type ConditionChallengeRead, type ConditionOverrideRead, type ControlResultRead, type ReviewSubmit } from "@/lib/api";
import { useAuth } from "@/lib/auth-context";

type Features = Record<string, boolean>;

// Outcome styles — lowercase values from the new pipeline
const OUTCOME_CONFIG: Record<string, { label: string; badge: string; row: string }> = {
  evidence_found: { label: "Pass",          badge: "bg-emerald-100 text-emerald-700 border-emerald-200", row: "" },
  pass:           { label: "Pass",          badge: "bg-emerald-100 text-emerald-700 border-emerald-200", row: "" },
  partial:        { label: "Partial",       badge: "bg-amber-100 text-amber-700 border-amber-200",      row: "" },
  missing:        { label: "Missing",       badge: "bg-red-100 text-red-700 border-red-200",            row: "bg-red-50/30" },
  not_evaluable:  { label: "Supplement",    badge: "bg-purple-100 text-purple-700 border-purple-200",   row: "bg-purple-50/20" },
  not_triggered:  { label: "Not triggered", badge: "bg-gray-100 text-gray-500 border-gray-200",         row: "" },
  error:          { label: "Error",         badge: "bg-orange-100 text-orange-700 border-orange-200",   row: "" },
  // Legacy uppercase fallbacks
  PASS:           { label: "Pass",          badge: "bg-emerald-100 text-emerald-700 border-emerald-200", row: "" },
  PARTIAL:        { label: "Partial",       badge: "bg-amber-100 text-amber-700 border-amber-200",      row: "" },
  MISSING:        { label: "Missing",       badge: "bg-red-100 text-red-700 border-red-200",            row: "bg-red-50/30" },
};

const PILLAR_MAP: Record<string, string> = {
  ACC:  "Accessibility & Inclusion",
  DOC:  "Documentation & Traceability",
  FAIR: "Fairness & Non-Discrimination",
  FAI:  "Fairness & Non-Discrimination",
  GOV:  "Governance & Accountability",
  HUMO: "Human Oversight & Recourse",
  HUM:  "Human Oversight & Recourse",
  PRIV: "Data Governance & Privacy",
  PRI:  "Data Governance & Privacy",
  RISK: "Risk Management",
  RIS:  "Risk Management",
  SAFE: "Safety & Robustness",
  SAF:  "Safety & Robustness",
  SEC:  "Security & Misuse Prevention",
  SOC:  "Societal & Environmental",
  TRAN: "Transparency & Explainability",
  TRA:  "Transparency & Explainability",
};

function getPillar(controlId: string): string {
  const prefix = controlId.split("-")[0];
  return PILLAR_MAP[prefix] ?? prefix;
}

const isPass = (o: string) => o === "pass" || o === "evidence_found";

// The final answer is the human decision if one exists, else the LLM outcome.
const effectiveOutcome = (f: ControlResultRead) =>
  (f.final_outcome ?? f.outcome ?? "").toLowerCase();

const REVIEW_OUTCOMES: { value: string; label: string }[] = [
  { value: "evidence_found", label: "Pass" },
  { value: "partial",        label: "Partial" },
  { value: "missing",        label: "Missing" },
  { value: "not_evaluable",  label: "Supplement" },
];

function ReviewPanel({ finding, scanId, enabled }: { finding: ControlResultRead; scanId: string; enabled: boolean }) {
  const qc = useQueryClient();
  const [mode, setMode] = useState<"idle" | "override">("idle");
  const [outcome, setOutcome] = useState("partial");
  const [note, setNote] = useState("");
  if (!enabled) return null;

  const mutation = useMutation({
    mutationFn: (body: ReviewSubmit) => apiClient.submitReview(scanId, finding.control_id, body),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["findings", scanId] }),
  });

  const status = finding.review_status ?? "auto";

  if (status === "confirmed" || status === "overridden") {
    const label = OUTCOME_CONFIG[finding.final_outcome ?? ""]?.label ?? finding.final_outcome;
    return (
      <div className="p-3 bg-blue-50 border border-blue-100 rounded-lg">
        <p className="text-sm font-semibold text-blue-800">
          Human reviewed — {status === "overridden" ? "overridden" : "confirmed"} as {label}
        </p>
        <p className="text-xs text-blue-600 mt-0.5">
          by {finding.reviewer ?? "anonymous"}
          {finding.reviewer_note ? ` — ${finding.reviewer_note}` : ""}
        </p>
      </div>
    );
  }

  if (status !== "pending_review") return null;

  return (
    <div className="p-3 bg-amber-50 border border-amber-200 rounded-lg">
      <p className="text-sm font-semibold text-amber-800">Awaiting human review</p>
      <p className="text-xs text-amber-700 mt-0.5 mb-3">
        The AI was not confident enough here. Confirm its result or set the correct one.
      </p>
      {mode === "idle" ? (
        <div className="flex gap-2 flex-wrap">
          <button
            disabled={mutation.isPending}
            onClick={() => mutation.mutate({ decision: "confirm" })}
            className="px-3 py-1.5 text-xs font-semibold bg-emerald-600 text-white rounded-lg hover:bg-emerald-700 disabled:opacity-50 transition-colors"
          >
            Confirm AI result
          </button>
          <button
            onClick={() => setMode("override")}
            className="px-3 py-1.5 text-xs font-semibold bg-white border border-amber-300 text-amber-700 rounded-lg hover:bg-amber-100 transition-colors"
          >
            Override…
          </button>
        </div>
      ) : (
        <div className="space-y-2">
          <select
            value={outcome}
            onChange={(e) => setOutcome(e.target.value)}
            className="w-full text-sm border border-gray-200 rounded-lg px-2 py-1.5 bg-white"
          >
            {REVIEW_OUTCOMES.map((o) => (
              <option key={o.value} value={o.value}>{o.label}</option>
            ))}
          </select>
          <input
            value={note}
            onChange={(e) => setNote(e.target.value)}
            placeholder="Reason (optional)"
            className="w-full text-sm border border-gray-200 rounded-lg px-2 py-1.5"
          />
          <div className="flex gap-2">
            <button
              disabled={mutation.isPending}
              onClick={() => mutation.mutate({ decision: "override", final_outcome: outcome, note })}
              className="px-3 py-1.5 text-xs font-semibold bg-amber-600 text-white rounded-lg hover:bg-amber-700 disabled:opacity-50 transition-colors"
            >
              Save decision
            </button>
            <button onClick={() => setMode("idle")} className="px-3 py-1.5 text-xs text-gray-500 hover:text-gray-700">
              Cancel
            </button>
          </div>
        </div>
      )}
      {mutation.isError && <p className="text-xs text-red-600 mt-2">Failed to save. Try again.</p>}
    </div>
  );
}

type RemediationStep = {
  step_number?: number;
  action?: string;
  artifact_to_produce?: string;
  example_approach?: string;
  priority?: string;
};

function parseRemediation(raw: string | null | undefined): RemediationStep[] | null {
  if (!raw) return null;

  // 1. Try clean JSON parse first (new format from backend)
  try {
    const parsed = JSON.parse(raw);
    if (Array.isArray(parsed)) return parsed;
    if (parsed?.remediation_steps) return parsed.remediation_steps;
  } catch {}

  // 2. Python repr with apostrophes in values — extract each step with regex
  // Matches: {'step_number': N, 'action': '...', 'artifact_to_produce': '...', ...}
  try {
    const steps: RemediationStep[] = [];
    // Split on dict boundaries: look for }, { pattern
    const dictPattern = /\{[^{}]+\}/g;
    const matches = raw.match(dictPattern);
    if (matches) {
      for (const dictStr of matches) {
        const step: RemediationStep = {};
        // Extract each key-value pair carefully
        const kvPattern = /'(\w+)':\s*(?:'((?:[^'\\]|\\.|'')*)'|(\d+))/g;
        let m: RegExpExecArray | null;
        while ((m = kvPattern.exec(dictStr)) !== null) {
          const key = m[1];
          const val = m[2] !== undefined ? m[2] : m[3] !== undefined ? parseInt(m[3]) : "";
          (step as Record<string, unknown>)[key] = val;
        }
        if (step.action) steps.push(step);
      }
      if (steps.length > 0) return steps;
    }
  } catch {}

  return null;
}

const PRIORITY_COLORS: Record<string, string> = {
  immediate:        "bg-red-50 text-red-700 border-red-200",
  before_reviewer:  "bg-amber-50 text-amber-700 border-amber-200",
  before_certifier: "bg-blue-50 text-blue-700 border-blue-200",
};

type SubConditionResult = {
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

function ConditionChallengePanel({
  scanId,
  controlId,
  conditionName,
  challenge,
  canReview,
  existingOverride,
  scannerPresent,
}: {
  scanId: string;
  controlId: string;
  conditionName: string;
  challenge: ConditionChallengeRead | undefined;
  canReview: boolean;
  existingOverride: ConditionOverrideRead | undefined;
  scannerPresent: boolean;
}) {
  const qc = useQueryClient();
  const [open, setOpen] = useState(false);
  const [message, setMessage] = useState("");
  const [reviewNote, setReviewNote] = useState("");

  const submitMutation = useMutation({
    mutationFn: () =>
      apiClient.submitChallenge(scanId, { control_id: controlId, condition_name: conditionName, message }),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["challenges", scanId] });
      setOpen(false);
      setMessage("");
    },
  });

  const reviewMutation = useMutation({
    mutationFn: (decision: "accepted" | "dismissed") => {
      if (!challenge) return Promise.reject(new Error("No challenge to review"));
      return apiClient.reviewChallenge(scanId, challenge.id, {
        decision,
        note: reviewNote,
        // Accept flips the scanner result; dismiss leaves it unchanged
        ...(decision === "accepted" ? { overridden_present: !scannerPresent } : {}),
      });
    },
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["challenges", scanId] });
      qc.invalidateQueries({ queryKey: ["overrides", scanId] });
      setReviewNote("");
    },
  });

  // No challenge yet — show "Challenge" button or the inline form
  if (!challenge) {
    return (
      <div className="mt-1.5">
        {!open ? (
          <button
            onClick={() => setOpen(true)}
            className="text-[11px] text-gray-400 hover:text-indigo-600 transition-colors"
          >
            Challenge this result
          </button>
        ) : (
          <div className="mt-1 p-2.5 rounded-lg border border-indigo-200 bg-indigo-50 space-y-2">
            <textarea
              value={message}
              onChange={(e) => setMessage(e.target.value)}
              placeholder="Explain why you disagree with this result…"
              rows={2}
              className="w-full text-xs text-gray-900 border border-indigo-200 rounded-md px-2 py-1.5 bg-white resize-none focus:outline-none focus:ring-1 focus:ring-indigo-400"
            />
            <div className="flex gap-2">
              <button
                disabled={!message.trim() || submitMutation.isPending}
                onClick={() => submitMutation.mutate()}
                className="px-2.5 py-1 text-xs font-semibold bg-indigo-600 text-white rounded-md hover:bg-indigo-700 disabled:opacity-50 transition-colors"
              >
                {submitMutation.isPending ? "Submitting…" : "Submit"}
              </button>
              <button
                onClick={() => { setOpen(false); setMessage(""); }}
                className="px-2.5 py-1 text-xs text-gray-500 hover:text-gray-700"
              >
                Cancel
              </button>
            </div>
            {submitMutation.isError && (
              <p className="text-xs text-red-600">Failed to submit. Try again.</p>
            )}
          </div>
        )}
      </div>
    );
  }

  // Challenge exists — show its status
  const statusStyles = {
    pending:   { badge: "bg-amber-50 text-amber-700 border-amber-200",   label: "Pending review" },
    accepted:  { badge: "bg-emerald-50 text-emerald-700 border-emerald-200", label: "Accepted" },
    dismissed: { badge: "bg-gray-100 text-gray-500 border-gray-200",     label: "Dismissed" },
  }[challenge.status] ?? { badge: "bg-gray-100 text-gray-500 border-gray-200", label: challenge.status };

  return (
    <div className="mt-1.5 p-2.5 rounded-lg border border-gray-200 bg-gray-50 space-y-1.5">
      <div className="flex items-center gap-2 flex-wrap">
        <span className="text-[10px] font-bold text-gray-400 uppercase tracking-wider">Challenge</span>
        <span className={`text-[10px] font-semibold px-1.5 py-0.5 rounded-full border ${statusStyles.badge}`}>
          {statusStyles.label}
        </span>
      </div>
      <p className="text-xs text-gray-700 italic">&ldquo;{challenge.message}&rdquo;</p>

      {/* Reviewer's response */}
      {(challenge.reviewer_note || challenge.reviewed_by) && (
        <div className="pt-1 border-t border-gray-200">
          <p className="text-[11px] text-gray-500">
            <span className="font-semibold">{challenge.reviewed_by ?? "Reviewer"}</span>
            {challenge.reviewer_note ? `: ${challenge.reviewer_note}` : ""}
          </p>
        </div>
      )}

      {/* Reviewer action panel — only for pending challenges */}
      {canReview && challenge.status === "pending" && (
        <div className="pt-1.5 border-t border-gray-200 space-y-1.5">
          <input
            value={reviewNote}
            onChange={(e) => setReviewNote(e.target.value)}
            placeholder="Note (optional)"
            className="w-full text-xs text-gray-900 border border-gray-200 rounded-md px-2 py-1 bg-white focus:outline-none focus:ring-1 focus:ring-gray-300"
          />
          <div className="flex gap-2">
            <button
              disabled={reviewMutation.isPending}
              onClick={() => reviewMutation.mutate("accepted")}
              className="px-2.5 py-1 text-xs font-semibold bg-emerald-600 text-white rounded-md hover:bg-emerald-700 disabled:opacity-50 transition-colors"
            >
              Accept
            </button>
            <button
              disabled={reviewMutation.isPending}
              onClick={() => reviewMutation.mutate("dismissed")}
              className="px-2.5 py-1 text-xs font-semibold bg-white border border-gray-300 text-gray-600 rounded-md hover:bg-gray-100 disabled:opacity-50 transition-colors"
            >
              Dismiss
            </button>
          </div>
          {reviewMutation.isError && (
            <p className="text-xs text-red-600">Failed to save decision. Try again.</p>
          )}
        </div>
      )}

      {/* Show override confirmation to everyone once accepted */}
      {existingOverride && (
        <div className="pt-1 border-t border-gray-200">
          <p className="text-[11px] text-purple-700">
            <span className="font-semibold">{existingOverride.reviewer_name}</span> overrode to{" "}
            {existingOverride.overridden_present ? "✓ Pass" : "✗ Fail"}
            {existingOverride.note ? ` — ${existingOverride.note}` : ""}
          </p>
        </div>
      )}
    </div>
  );
}

function FindingCard({ finding, scanId, features, canReview, challengesByKey, overridesByKey }: { finding: ControlResultRead; scanId: string; features: Features; canReview: boolean; challengesByKey: Record<string, ConditionChallengeRead>; overridesByKey: Record<string, ConditionOverrideRead> }) {
  const router = useRouter();
  const [expanded, setExpanded] = useState(false);
  const displayOutcome = finding.final_outcome ?? finding.outcome;
  const outcome = (displayOutcome ?? "").toLowerCase();
  const cfg = OUTCOME_CONFIG[displayOutcome] ?? OUTCOME_CONFIG[outcome] ?? {
    label: displayOutcome, badge: "bg-gray-100 text-gray-600 border-gray-200", row: "",
  };
  const reviewStatus = finding.review_status ?? "auto";
  const steps = parseRemediation(finding.remediation);
  const evidence = (finding.evidence ?? null) as {
    paths?: string[];
    gaps?: string[];
    sub_conditions?: SubConditionResult[];
    confidence?: number | null;
  } | null;
  const evidencePaths: string[] = evidence?.paths ?? [];
  const subConditions: SubConditionResult[] = evidence?.sub_conditions ?? [];

  // Conditions that were NOT overridden by a reviewer contribute to scanner confidence
  const overriddenNames = new Set(
    subConditions
      .filter((c) => overridesByKey[`${finding.control_id}__${c.name}`] !== undefined)
      .map((c) => c.name)
  );
  const allOverridden = subConditions.length > 0 && subConditions.every((c) => overriddenNames.has(c.name));
  const votingConditions = subConditions.filter((c) => !overriddenNames.has(c.name));

  const scannerConfidencePct = votingConditions.length > 0
    ? Math.round((votingConditions.reduce((sum, c) => sum + c.confidence, 0) / votingConditions.length) * 100)
    : !allOverridden && evidence?.confidence != null
      ? Math.round(evidence.confidence * 100)
      : null;

  const presentCount = subConditions.filter((c) => c.present && !c.held).length;
  const absentCount = subConditions.filter((c) => !c.present && !c.held).length;
  const heldCount = subConditions.filter((c) => c.held).length;
  const isNotEvaluable = outcome === "not_evaluable";

  return (
    <div className={`rounded-xl border border-gray-200 overflow-hidden transition-shadow hover:shadow-md ${cfg.row}`}>
      <button
        className="w-full flex items-center justify-between px-5 py-3.5 text-left hover:bg-gray-50/60 transition-colors"
        onClick={() => setExpanded(!expanded)}
      >
        <div className="flex items-center gap-3 min-w-0">
          <span className="font-mono text-sm font-bold text-gray-800 flex-shrink-0">{finding.control_id}</span>
          <span className={`inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-semibold border flex-shrink-0 ${cfg.badge}`}>
            {cfg.label}
          </span>
          {isNotEvaluable && (
            <span className="text-xs text-purple-500 hidden sm:block">Human supplement required</span>
          )}
          {features.human_reviewer && canReview && reviewStatus === "pending_review" && (
            <span className="inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-semibold border flex-shrink-0 bg-amber-50 text-amber-700 border-amber-200">
              Awaiting review
            </span>
          )}
          {features.human_reviewer && (reviewStatus === "confirmed" || reviewStatus === "overridden") && (
            <span className="inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-medium border flex-shrink-0 bg-blue-50 text-blue-700 border-blue-200">
              Human reviewed
            </span>
          )}
        </div>
        <svg
          className={`w-4 h-4 text-gray-400 flex-shrink-0 transition-transform ${expanded ? "rotate-180" : ""}`}
          fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2}
        >
          <path strokeLinecap="round" strokeLinejoin="round" d="M19 9l-7 7-7-7" />
        </svg>
      </button>

      {expanded && (
        <div className="border-t border-gray-100 px-5 py-4 space-y-5 bg-white">
          {/* Version history link — pro only */}
          {features.version_history && (
            <div className="flex justify-end">
              <button
                onClick={(e) => { e.stopPropagation(); router.push(`/report/${scanId}/control/${encodeURIComponent(finding.control_id)}/history`); }}
                className="text-xs font-medium text-indigo-600 hover:text-indigo-800 hover:underline transition-colors"
              >
                View version history →
              </button>
            </div>
          )}

          {/* Human-in-the-loop review panel — pro plan + reviewer/admin role */}
          <ReviewPanel finding={finding} scanId={scanId} enabled={!!features.human_reviewer && canReview} />

          {/* Not evaluable notice — T3 controls only */}
          {isNotEvaluable && (
            <div className="flex items-start justify-between gap-3 p-3 bg-purple-50 border border-purple-100 rounded-lg">
              <div className="flex gap-3">
                <span className="text-purple-500 text-lg leading-none flex-shrink-0">📋</span>
                <div>
                  <p className="text-sm font-semibold text-purple-800">Design-only control — supplement required</p>
                  <p className="text-xs text-purple-600 mt-0.5">
                    This control cannot be assessed from code alone. Declare the artefact path via the supplement form.
                  </p>
                </div>
              </div>
              <button
                onClick={() => router.push(`/supplement/${scanId}`)}
                className="flex-shrink-0 text-xs font-semibold px-3 py-1.5 bg-purple-600 text-white rounded-lg hover:bg-purple-700 transition-colors"
              >
                Fill in →
              </button>
            </div>
          )}

          {/* Scanner analysis — structured, not prose */}
          {!isNotEvaluable && (
            <div className="rounded-lg border border-gray-200 bg-gray-50/50 overflow-hidden">
              <div className="px-4 py-2.5 border-b border-gray-200 bg-white flex items-center justify-between">
                <h4 className="text-xs font-bold text-gray-500 uppercase tracking-widest">Scanner Analysis</h4>
                {allOverridden ? (
                  <span className="text-xs font-semibold px-2 py-0.5 rounded-full bg-purple-50 text-purple-700 border border-purple-200">
                    Reviewer determined
                  </span>
                ) : scannerConfidencePct != null ? (
                  <span className="text-xs text-gray-500">
                    Confidence <span className="font-mono font-semibold text-gray-700">{scannerConfidencePct}%</span>
                  </span>
                ) : null}
              </div>

              {/* Summary line */}
              {subConditions.length > 0 ? (
                <div className="px-4 py-3 border-b border-gray-200 text-sm text-gray-700">
                  <span className="font-medium">Result:</span>{" "}
                  <span className={`font-semibold ${
                    outcome === "evidence_found" ? "text-emerald-700" :
                    outcome === "partial" ? "text-amber-700" : "text-red-700"
                  }`}>{cfg.label}</span>
                  <span className="text-gray-500"> — </span>
                  <span className="text-gray-600">
                    {presentCount} of {subConditions.length} checks satisfied
                    {heldCount > 0 && `, ${heldCount} unverified`}
                  </span>
                </div>
              ) : (
                finding.deterministic_explanation && (
                  <p className="px-4 py-3 text-sm text-gray-700 leading-relaxed border-b border-gray-200">
                    {finding.deterministic_explanation}
                  </p>
                )
              )}

              {/* Files inspected */}
              {evidencePaths.length > 0 && (
                <div className="px-4 py-3 border-b border-gray-200">
                  <div className="text-xs font-semibold text-gray-500 mb-1.5">Files inspected</div>
                  <div className="flex flex-wrap gap-1.5">
                    {evidencePaths.map((p) => (
                      <span key={p} className="text-xs font-mono bg-white border border-gray-200 text-gray-700 px-2 py-0.5 rounded">
                        {p}
                      </span>
                    ))}
                  </div>
                </div>
              )}

              {/* Per-condition checklist */}
              {subConditions.length > 0 && (
                <div className="px-4 py-3">
                  <div className="text-xs font-semibold text-gray-500 mb-2">Checks performed</div>
                  <ul className="space-y-3">
                    {subConditions.map((cond, i) => {
                      const condOverride = overridesByKey[`${finding.control_id}__${cond.name}`];
                      const effectivePresent = condOverride ? condOverride.overridden_present : cond.present;
                      const status: "pass" | "fail" | "held" = condOverride
                        ? (condOverride.overridden_present ? "pass" : "fail")
                        : cond.held
                          ? "held"
                          : cond.present ? "pass" : "fail";
                      const icon = status === "pass" ? "✓" : status === "fail" ? "✗" : "?";
                      const iconColor =
                        status === "pass" ? "text-emerald-600 bg-emerald-50 border-emerald-200" :
                        status === "fail" ? "text-red-600 bg-red-50 border-red-200" :
                        "text-amber-600 bg-amber-50 border-amber-200";
                      const lineRange = formatLineRange(cond.line_number, cond.line_end);
                      const fileLabel = features.code_lines && cond.source_file
                        ? lineRange
                          ? `${cond.source_file} · ${lineRange}`
                          : cond.source_file
                        : null;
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
                              {condOverride ? (
                                <span className="flex-shrink-0 text-xs font-semibold px-2 py-0.5 rounded-full border bg-purple-50 text-purple-700 border-purple-200">
                                  Reviewer verified
                                </span>
                              ) : (
                                <span className={`flex-shrink-0 text-xs font-mono font-semibold px-2 py-0.5 rounded-full border ${confBadge}`}>
                                  {confPct}%
                                </span>
                              )}
                            </div>

                            {/* File + line pointer — shown for pass and fail */}
                            {fileLabel && (
                              <p className="mt-1 text-[11px] font-mono text-gray-400 flex items-center gap-1">
                                <svg className="w-3 h-3 flex-shrink-0" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2}>
                                  <path strokeLinecap="round" strokeLinejoin="round" d="M9 12h6m-6 4h6m2 5H7a2 2 0 01-2-2V5a2 2 0 012-2h5.586a1 1 0 01.707.293l5.414 5.414a1 1 0 01.293.707V19a2 2 0 01-2 2z" />
                                </svg>
                                {fileLabel}
                              </p>
                            )}

                            {/* Evidence span — green for pass, red for fail to distinguish intent */}
                            {status === "pass" && cond.evidence_span && (
                              <p className="mt-0.5 text-xs text-emerald-700 font-mono leading-snug bg-emerald-50 border border-emerald-100 rounded px-2 py-1 break-words" title={cond.evidence_span}>
                                &ldquo;{cond.evidence_span}&rdquo;
                              </p>
                            )}
                            {status === "fail" && cond.evidence_span && (
                              <p className="mt-0.5 text-xs text-red-600 font-mono leading-snug bg-red-50 border border-red-100 rounded px-2 py-1 break-words" title={cond.evidence_span}>
                                &ldquo;{cond.evidence_span}&rdquo;
                              </p>
                            )}

                            {status === "held" && (
                              <p className="mt-0.5 text-xs text-amber-600 italic">
                                Could not verify with sufficient confidence.
                              </p>
                            )}

                            <ConditionChallengePanel
                              scanId={scanId}
                              controlId={finding.control_id}
                              conditionName={cond.name}
                              challenge={challengesByKey[`${finding.control_id}__${cond.name}`]}
                              canReview={canReview}
                              existingOverride={condOverride}
                              scannerPresent={cond.present}
                            />
                          </div>
                        </li>
                      );
                    })}
                  </ul>
                  {presentCount > 0 && absentCount > 0 && (
                    <p className="mt-3 text-xs text-gray-500">
                      Mixed result — some checks satisfied, others not. Reviewed as <strong>partial</strong>.
                    </p>
                  )}
                  {presentCount > 0 && absentCount === 0 && heldCount === 0 && (
                    <p className="mt-3 text-xs text-emerald-700">
                      All checks satisfied. Reviewed as <strong>pass</strong>.
                    </p>
                  )}
                  {presentCount === 0 && absentCount > 0 && (
                    <p className="mt-3 text-xs text-red-700">
                      No checks satisfied. Reviewed as <strong>missing</strong>.
                    </p>
                  )}
                </div>
              )}
            </div>
          )}

          {/* Remediation steps */}
          {steps && steps.length > 0 && !isPass(outcome) && (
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
                        <p className="text-xs text-gray-500 mt-1 leading-relaxed italic">{step.example_approach}</p>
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

          {/* Raw remediation fallback (if not parseable) */}
          {!steps && finding.remediation && !isPass(outcome) && (
            <div>
              <h4 className="text-xs font-bold text-gray-400 uppercase tracking-widest mb-2">Remediation</h4>
              <p className="text-sm text-gray-700 whitespace-pre-line leading-relaxed">{finding.remediation}</p>
            </div>
          )}

        </div>
      )}
    </div>
  );
}

type Filter = "all" | "pass" | "partial" | "missing" | "not_evaluable";

const FILTER_TABS: { key: Filter; label: string; color: string; activeColor: string }[] = [
  { key: "all",          label: "All",       color: "text-gray-600 border-transparent",      activeColor: "text-gray-900 border-gray-900 font-semibold" },
  { key: "pass",         label: "Pass",      color: "text-emerald-600 border-transparent",   activeColor: "text-emerald-700 border-emerald-600 font-semibold" },
  { key: "partial",      label: "Partial",   color: "text-amber-600 border-transparent",     activeColor: "text-amber-700 border-amber-600 font-semibold" },
  { key: "missing",      label: "Missing",   color: "text-red-600 border-transparent",       activeColor: "text-red-700 border-red-600 font-semibold" },
  { key: "not_evaluable",label: "Supplement",color: "text-purple-600 border-transparent",    activeColor: "text-purple-700 border-purple-600 font-semibold" },
];

export default function ReportPageClient() {
  const params = useParams();
  const router = useRouter();
  const scanId = params.scanId as string;
  const [filter, setFilter] = useState<Filter>("all");
  const { user } = useAuth();
  const canReview = user?.role === "reviewer" || user?.role === "admin";

  const { data: findings = [], isLoading, isError } = useQuery({
    queryKey: ["findings", scanId],
    queryFn: () => apiClient.getFindings(scanId),
    enabled: !!scanId,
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

  const { data: challengesList = [] } = useQuery({
    queryKey: ["challenges", scanId],
    queryFn: () => apiClient.getChallenges(scanId),
    enabled: !!scanId && !!user,
  });

  const { data: overridesList = [] } = useQuery<ConditionOverrideRead[]>({
    queryKey: ["overrides", scanId],
    queryFn: () => apiClient.getOverrides(scanId),
    enabled: !!scanId && !!user,
  });

  // Index challenges by "controlId__conditionName" for O(1) lookup in condition rows
  const challengesByKey = challengesList.reduce<Record<string, ConditionChallengeRead>>(
    (acc, c) => { acc[`${c.control_id}__${c.condition_name}`] = c; return acc; },
    {},
  );

  const overridesByKey = overridesList.reduce<Record<string, ConditionOverrideRead>>(
    (acc, o) => { acc[`${o.control_id}__${o.condition_name}`] = o; return acc; },
    {},
  );

  const counts = {
    all:          findings.length,
    pass:         findings.filter((f) => isPass(effectiveOutcome(f))).length,
    partial:      findings.filter((f) => effectiveOutcome(f) === "partial").length,
    missing:      findings.filter((f) => effectiveOutcome(f) === "missing").length,
    not_evaluable:findings.filter((f) => effectiveOutcome(f) === "not_evaluable").length,
  };

  const pendingReview = findings.filter((f) => f.review_status === "pending_review").length;

  const filtered = filter === "all"
    ? findings
    : filter === "pass"
      ? findings.filter((f) => isPass(effectiveOutcome(f)))
      : findings.filter((f) => effectiveOutcome(f) === filter);

  const grouped = filtered.reduce<Record<string, ControlResultRead[]>>((acc, f) => {
    const p = getPillar(f.control_id);
    (acc[p] ??= []).push(f);
    return acc;
  }, {});

  const passRate = counts.all > 0 ? Math.round((counts.pass / counts.all) * 100) : 0;

  if (isLoading) return (
    <div className="max-w-3xl mx-auto text-center py-20">
      <div className="w-8 h-8 border-2 border-blue-500 border-t-transparent rounded-full animate-spin mx-auto mb-3" />
      <p className="text-gray-500 text-sm">Loading report…</p>
    </div>
  );
  if (isError) return (
    <div className="max-w-3xl mx-auto text-center py-20">
      <p className="text-red-600 font-medium">Failed to load report.</p>
    </div>
  );

  return (
    <div className="max-w-3xl mx-auto py-8 px-4">
      {/* Header */}
      <div className="mb-8">
        <h1 className="text-2xl font-bold text-gray-900">Ethics Review Report</h1>
        <p className="text-xs text-gray-400 font-mono mt-1 break-all">Scan ID: {scanId}</p>
      </div>

      {/* Human review banner — shown only to reviewers/admins when the feature is enabled */}
      {features.human_reviewer && canReview && pendingReview > 0 && (
        <div className="mb-6 p-4 bg-amber-50 border border-amber-200 rounded-xl">
          <p className="text-sm font-semibold text-amber-800">
            {pendingReview} control{pendingReview !== 1 ? "s" : ""} awaiting human review
          </p>
          <p className="text-xs text-amber-700 mt-0.5">
            The AI had low confidence on {pendingReview === 1 ? "this control" : "these controls"}. Expand to confirm or override the result.
          </p>
        </div>
      )}

      {/* Supplement action banner */}
      {counts.not_evaluable > 0 && (
        <div className="mb-6 p-4 bg-purple-50 border border-purple-200 rounded-xl flex items-center justify-between gap-4 flex-wrap">
          <div>
            <p className="text-sm font-semibold text-purple-800">
              {counts.not_evaluable} control{counts.not_evaluable !== 1 ? "s" : ""} need your input
            </p>
            <p className="text-xs text-purple-600 mt-0.5">
              Declare artefact paths for design-only controls to complete the review.
            </p>
          </div>
          <button
            onClick={() => router.push(`/supplement/${scanId}`)}
            className="flex-shrink-0 px-4 py-2 bg-purple-600 text-white text-sm font-semibold rounded-lg hover:bg-purple-700 transition-colors"
          >
            Fill in now →
          </button>
        </div>
      )}

      {/* Summary cards */}
      <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 mb-6">
        {[
          { label: "Total",      value: counts.all,          bg: "bg-gray-50  border-gray-200",   text: "text-gray-800" },
          { label: "Pass",       value: counts.pass,         bg: "bg-emerald-50 border-emerald-200", text: "text-emerald-700" },
          { label: "Partial",    value: counts.partial,      bg: "bg-amber-50 border-amber-200",  text: "text-amber-700" },
          { label: "Missing",    value: counts.missing,      bg: "bg-red-50   border-red-200",    text: "text-red-700" },
        ].map(({ label, value, bg, text }) => (
          <div key={label} className={`rounded-xl border p-4 text-center ${bg}`}>
            <p className={`text-3xl font-bold ${text}`}>{value}</p>
            <p className={`text-xs font-medium mt-0.5 ${text} opacity-80`}>{label}</p>
          </div>
        ))}
      </div>

      {/* Progress bar */}
      {counts.all > 0 && (
        <div className="mb-6">
          <div className="h-2 rounded-full overflow-hidden bg-gray-100 flex gap-0.5">
            <div className="bg-emerald-500 transition-all" style={{ width: `${(counts.pass / counts.all) * 100}%` }} />
            <div className="bg-amber-400 transition-all"  style={{ width: `${(counts.partial / counts.all) * 100}%` }} />
            <div className="bg-red-400 transition-all"    style={{ width: `${(counts.missing / counts.all) * 100}%` }} />
            <div className="bg-purple-300 transition-all" style={{ width: `${(counts.not_evaluable / counts.all) * 100}%` }} />
          </div>
          <div className="flex justify-between text-xs text-gray-400 mt-1.5">
            <span className="text-emerald-600 font-medium">{passRate}% pass</span>
            <span>{counts.not_evaluable} supplement required</span>
          </div>
        </div>
      )}

      {/* Filter tabs */}
      <div className="flex gap-1 border-b border-gray-200 mb-6 overflow-x-auto">
        {FILTER_TABS.map(({ key, label, color, activeColor }) => (
          <button
            key={key}
            onClick={() => setFilter(key)}
            className={`flex items-center gap-1.5 px-3 py-2 text-sm border-b-2 -mb-px transition-all whitespace-nowrap ${
              filter === key ? activeColor : `${color} hover:text-gray-700`
            }`}
          >
            {label}
            <span className={`text-xs rounded-full px-1.5 py-0.5 font-medium ${
              filter === key ? "bg-gray-900 text-white" : "bg-gray-100 text-gray-500"
            }`}>{counts[key]}</span>
          </button>
        ))}
        {filter !== "all" && (
          <button onClick={() => setFilter("all")} className="ml-auto text-xs text-gray-400 hover:text-gray-600 px-2 whitespace-nowrap">
            Clear ×
          </button>
        )}
      </div>

      {/* Findings grouped by pillar */}
      {filtered.length === 0 ? (
        <div className="text-center py-12 text-gray-400">
          <p className="text-sm">No controls match this filter.</p>
        </div>
      ) : (
        <div className="space-y-8">
          {Object.entries(grouped)
            .sort(([a], [b]) => a.localeCompare(b))
            .map(([pillar, items]) => (
              <div key={pillar}>
                <div className="flex items-center gap-3 mb-3">
                  <h2 className="text-xs font-bold text-gray-500 uppercase tracking-widest whitespace-nowrap">{pillar}</h2>
                  <span className="text-xs text-gray-300 font-medium flex-shrink-0">{items.length}</span>
                  <div className="flex-1 h-px bg-gray-100" />
                </div>
                <div className="space-y-2">
                  {items.map((finding) => (
                    <FindingCard key={finding.control_id} finding={finding} scanId={scanId} features={features} canReview={canReview} challengesByKey={challengesByKey} overridesByKey={overridesByKey} />
                  ))}
                </div>
              </div>
            ))}
        </div>
      )}
    </div>
  );
}

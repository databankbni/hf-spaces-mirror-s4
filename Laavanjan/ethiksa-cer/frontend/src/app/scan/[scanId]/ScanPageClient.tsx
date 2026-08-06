"use client";

import { useEffect, useState, type ReactNode } from "react";
import { useQuery } from "@tanstack/react-query";
import { useParams, useRouter } from "next/navigation";
import { apiClient, type ChangedFile } from "@/lib/api";

type PhaseId = "ingest" | "detect" | "analyze" | "output";

const PHASE_META: Record<PhaseId, {
  name: string; dot: string; text: string; ring: string; spin: string; tint: string;
}> = {
  ingest:  { name: "Ingest",            dot: "bg-blue-500",   text: "text-blue-600",   ring: "ring-blue-300",   spin: "bg-blue-500",   tint: "bg-blue-50" },
  detect:  { name: "Detect & route",    dot: "bg-violet-500", text: "text-violet-600", ring: "ring-violet-300", spin: "bg-violet-500", tint: "bg-violet-50" },
  analyze: { name: "Analyze",           dot: "bg-teal-500",   text: "text-teal-600",   ring: "ring-teal-300",   spin: "bg-teal-500",   tint: "bg-teal-50" },
  output:  { name: "Assemble & output", dot: "bg-amber-500",  text: "text-amber-600",  ring: "ring-amber-300",  spin: "bg-amber-500",  tint: "bg-amber-50" },
};

const PHASE_ORDER: PhaseId[] = ["ingest", "detect", "analyze", "output"];

const STAGES: { id: string; label: string; description: string; phase: PhaseId }[] = [
  { id: "S1_INTAKE",    label: "S1 Intake",    description: "Validate registry and accept repository", phase: "ingest" },
  { id: "S2_MANIFEST",  label: "S2 Manifest",  description: "Download repo and build file manifest",   phase: "ingest" },
  { id: "S3_AI_DETECT", label: "S3 AI Detect", description: "Scan imports and detect AI signals",      phase: "detect" },
  { id: "S4_FILTER",    label: "S4 Filter",    description: "Activate controls by project profile",    phase: "detect" },
  { id: "S5_RUNNER",    label: "S5 Runner",    description: "Run all keyword plugins in parallel",     phase: "analyze" },
  { id: "S5_LLM",       label: "S5 LLM",       description: "LLM file selector + content evaluator",   phase: "analyze" },
  { id: "S6_TAG",       label: "S6 Tag",       description: "Route GEN/REL overlay findings",          phase: "analyze" },
  { id: "S7_EVIDENCE",  label: "S7 Evidence",  description: "Map findings to outcomes",                phase: "analyze" },
  { id: "S8_HONESTY",   label: "S8 Honesty",   description: "Compare declared vs detected profile",    phase: "analyze" },
  { id: "S9_LLM",       label: "S9 LLM",       description: "Generate explanations and remediation",   phase: "analyze" },
  { id: "S10_ASSEMBLE", label: "S10 Assemble", description: "Build output packages",                   phase: "output" },
  { id: "S11_AUDIT",    label: "S11 Audit",    description: "Seal immutable audit record",             phase: "output" },
];

const STAGE_ORDER = STAGES.map((s) => s.id);
type StageStatus = "complete" | "active" | "pending" | "failed";

function getStageStatus(stageId: string, currentStatus: string): StageStatus {
  if (currentStatus === "COMPLETE") return "complete";
  if (currentStatus === "FAILED") {
    const idx = STAGE_ORDER.indexOf(stageId);
    const cur = STAGE_ORDER.indexOf(currentStatus);
    return idx < cur ? "complete" : "failed";
  }
  const idx = STAGE_ORDER.indexOf(stageId);
  const cur = STAGE_ORDER.indexOf(currentStatus);
  if (idx < cur) return "complete";
  if (idx === cur) return "active";
  return "pending";
}

function formatDuration(seconds: number): string {
  if (seconds < 60) return `${seconds.toFixed(1)}s`;
  const m = Math.floor(seconds / 60);
  const s = Math.round(seconds % 60);
  return `${m}m ${s}s`;
}

type CacheState = "cached" | "fresh" | "mixed";

function cacheState(hits: number, total: number): CacheState | null {
  if (total <= 0) return null;
  if (hits >= total) return "cached";
  if (hits <= 0) return "fresh";
  return "mixed";
}

const BoltIcon = () => (
  <svg className="w-3 h-3" viewBox="0 0 24 24" fill="currentColor"><path d="M13 2L3 14h7l-1 8 10-12h-7l1-8z" /></svg>
);
const CacheIcon = () => (
  <svg className="w-3 h-3" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth={2}>
    <ellipse cx="12" cy="6" rx="8" ry="3" /><path d="M4 6v6c0 1.7 3.6 3 8 3s8-1.3 8-3V6" /><path d="M4 12v6c0 1.7 3.6 3 8 3s8-1.3 8-3v-6" />
  </svg>
);

function CacheBadge({ hits, total }: { hits: number; total: number }) {
  const state = cacheState(hits, total);
  if (!state) return null;
  const fresh = total - hits;
  const cfg: Record<CacheState, { cls: string; label: string; icon: ReactNode; title: string }> = {
    cached: {
      cls: "bg-gray-100 text-gray-500 border-gray-200",
      label: "cached", icon: <CacheIcon />,
      title: "All LLM checks were reused from a previous scan of identical code — no live model call.",
    },
    fresh: {
      cls: "bg-amber-50 text-amber-700 border-amber-200",
      label: "fresh", icon: <BoltIcon />,
      title: "All LLM checks ran live against the model (nothing reused from cache).",
    },
    mixed: {
      cls: "bg-indigo-50 text-indigo-700 border-indigo-200",
      label: `${hits} cached · ${fresh} fresh`, icon: <BoltIcon />,
      title: "Some checks were reused from cache; the rest ran live because their files changed.",
    },
  };
  const c = cfg[state];
  return (
    <span title={c.title} className={`inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-[11px] font-medium border whitespace-nowrap ${c.cls}`}>
      {c.icon}{c.label}
    </span>
  );
}

const STATUS_CFG = {
  modified: { label: "MODIFIED", dot: "bg-amber-400",  text: "text-amber-700",  bg: "bg-amber-50"  },
  added:    { label: "ADDED",    dot: "bg-emerald-400", text: "text-emerald-700", bg: "bg-emerald-50" },
  deleted:  { label: "DELETED",  dot: "bg-red-400",     text: "text-red-700",    bg: "bg-red-50"    },
};

function ChangedFilesPanel({ files }: { files: ChangedFile[] }) {
  const [open, setOpen] = useState(false);
  const n_modified = files.filter((f) => f.status === "modified").length;
  const n_added    = files.filter((f) => f.status === "added").length;
  const n_deleted  = files.filter((f) => f.status === "deleted").length;

  return (
    <div className="mt-3 rounded-xl border border-gray-100 bg-white shadow-sm overflow-hidden">
      <button
        onClick={() => setOpen((v) => !v)}
        className="w-full flex items-center justify-between px-4 py-2.5 text-left hover:bg-gray-50 transition-colors"
      >
        <div className="flex items-center gap-2 text-xs font-medium text-gray-700">
          <svg className="w-3.5 h-3.5 text-gray-400" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2}>
            <path strokeLinecap="round" strokeLinejoin="round" d="M9 12h6m-6 4h6m2 5H7a2 2 0 01-2-2V5a2 2 0 012-2h5.586a1 1 0 01.707.293l5.414 5.414a1 1 0 01.293.707V19a2 2 0 01-2 2z" />
          </svg>
          Incremental scan — {files.length} file{files.length !== 1 ? "s" : ""} changed since last scan
        </div>
        <div className="flex items-center gap-2">
          {n_modified > 0 && <span className="text-[11px] font-semibold text-amber-600 bg-amber-50 border border-amber-200 px-1.5 py-0.5 rounded-full">{n_modified} modified</span>}
          {n_added    > 0 && <span className="text-[11px] font-semibold text-emerald-600 bg-emerald-50 border border-emerald-200 px-1.5 py-0.5 rounded-full">{n_added} added</span>}
          {n_deleted  > 0 && <span className="text-[11px] font-semibold text-red-600 bg-red-50 border border-red-200 px-1.5 py-0.5 rounded-full">{n_deleted} deleted</span>}
          <svg
            className={`w-4 h-4 text-gray-400 transition-transform duration-200 ${open ? "rotate-180" : ""}`}
            fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2}
          >
            <path strokeLinecap="round" strokeLinejoin="round" d="M19 9l-7 7-7-7" />
          </svg>
        </div>
      </button>

      {open && (
        <div className="border-t border-gray-100 px-4 py-2 max-h-64 overflow-y-auto">
          <div className="font-mono text-[11px] space-y-1">
            {files.map((f) => {
              const cfg = STATUS_CFG[f.status];
              return (
                <div key={f.path} className={`flex items-center gap-2 px-2 py-1 rounded ${cfg.bg}`}>
                  <span className={`w-1.5 h-1.5 rounded-full flex-shrink-0 ${cfg.dot}`} />
                  <span className={`w-16 flex-shrink-0 font-semibold ${cfg.text}`}>{cfg.label}</span>
                  <span className="text-gray-600 break-all">{f.path}</span>
                </div>
              );
            })}
          </div>
        </div>
      )}
    </div>
  );
}

function StageRow({ stage, status, duration, cache, isLast }: {
  stage: (typeof STAGES)[0];
  status: StageStatus;
  duration?: number;
  cache?: { hits: number; total: number };
  isLast: boolean;
}) {
  const phase = PHASE_META[stage.phase];
  const iconBg: Record<StageStatus, string> = {
    complete: "bg-emerald-500 border-emerald-500 text-white",
    active:   `${phase.spin} border-transparent text-white ring-4 ${phase.ring}`,
    pending:  "bg-white border-gray-200 text-gray-300",
    failed:   "bg-red-500 border-red-500 text-white",
  };
  const labelColor: Record<StageStatus, string> = {
    complete: "text-gray-900 font-semibold",
    active:   "text-gray-900 font-semibold",
    pending:  "text-gray-400",
    failed:   "text-red-700 font-semibold",
  };
  const descColor: Record<StageStatus, string> = {
    complete: "text-gray-500",
    active:   "text-gray-500",
    pending:  "text-gray-300",
    failed:   "text-red-400",
  };

  return (
    <div className="flex gap-4">
      <div className="flex flex-col items-center">
        <div className={`w-9 h-9 rounded-full border-2 flex items-center justify-center flex-shrink-0 text-sm font-bold transition-all duration-300 ${iconBg[status]}`}>
          {status === "complete" ? (
            <svg className="w-4 h-4" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={3}>
              <path strokeLinecap="round" strokeLinejoin="round" d="M5 13l4 4L19 7" />
            </svg>
          ) : status === "active" ? (
            <svg className="w-4 h-4 animate-spin" fill="none" viewBox="0 0 24 24">
              <circle className="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="4"/>
              <path className="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8v8z"/>
            </svg>
          ) : status === "failed" ? "✕" : (
            <span className="w-2 h-2 rounded-full bg-gray-200" />
          )}
        </div>
        {!isLast && (
          <div className={`w-0.5 my-1 flex-1 rounded-full ${status === "complete" ? "bg-emerald-200" : "bg-gray-100"}`} style={{ minHeight: "1.25rem" }} />
        )}
      </div>
      <div className={`flex-1 mb-3 rounded-xl px-3 py-2 -mx-1 transition-colors ${status === "active" ? phase.tint : ""} ${isLast ? "mb-1" : ""}`}>
        <div className="flex items-center justify-between gap-2">
          <span className={`text-sm ${labelColor[status]}`}>{stage.label}</span>
          <div className="flex items-center gap-1.5 flex-shrink-0">
            {duration != null && status === "complete" && (
              <span className="text-xs font-mono text-gray-400 bg-gray-50 border border-gray-100 px-2 py-0.5 rounded-full">
                {formatDuration(duration)}
              </span>
            )}
            {status === "active" && (
              <span className={`text-xs font-medium ${phase.text} flex items-center gap-1`}>
                <span className={`w-1.5 h-1.5 rounded-full ${phase.spin} animate-pulse`} />
                running…
              </span>
            )}
          </div>
        </div>
        <p className={`text-xs mt-0.5 ${descColor[status]}`}>{stage.description}</p>
      </div>
    </div>
  );
}

export default function ScanPageClient() {
  const params = useParams();
  const router = useRouter();
  const scanId = params.scanId as string;

  const { data: scan, isError } = useQuery({
    queryKey: ["scan", scanId],
    queryFn: () => apiClient.getScan(scanId),
    refetchInterval: (query) => {
      const s = query.state.data?.status;
      if (!s || s === "COMPLETE" || s === "FAILED") return false;
      return 2000;
    },
    enabled: !!scanId,
  });

  const { data: auditLog } = useQuery({
    queryKey: ["audit", scanId],
    queryFn: () => apiClient.getAuditLog(scanId),
    refetchInterval: () => {
      const s = scan?.status;
      if (!s || s === "COMPLETE" || s === "FAILED") return false;
      return 3000;
    },
    enabled: !!scanId,
  });

  const timings: Record<string, number> = {};
  const stageCache: Record<string, { hits: number; total: number }> = {};
  let totalDuration: number | undefined;
  if (auditLog) {
    for (const entry of auditLog) {
      const d = entry.payload?.duration_s;
      if (typeof d === "number") timings[entry.stage] = d;
      const tot = entry.payload?.total_duration_s;
      if (typeof tot === "number") totalDuration = tot;

      // Cache provenance for the LLM stages (S5/S9 record cache_hits).
      const hits = entry.payload?.cache_hits;
      if (typeof hits === "number") {
        let total = 0;
        const cnt = entry.payload?.count;
        const outcomes = entry.payload?.outcomes;
        if (typeof cnt === "number") {
          total = cnt;
        } else if (outcomes && typeof outcomes === "object") {
          total = Object.values(outcomes as Record<string, unknown>)
            .reduce((acc: number, v) => acc + (typeof v === "number" ? v : 0), 0);
        }
        stageCache[entry.stage] = { hits, total };
      }
    }
  }

  // Scan-level rollup across the two LLM stages (badge A).
  let llmHits = 0;
  let llmTotal = 0;
  for (const sid of ["S5_LLM", "S9_LLM"]) {
    const c = stageCache[sid];
    if (c) { llmHits += c.hits; llmTotal += c.total; }
  }
  const scanCacheState = cacheState(llmHits, llmTotal);
  const scanCacheSummary: Record<CacheState, string> = {
    cached: "LLM results served from cache — identical to a previous scan of this code.",
    fresh: "Fresh LLM analysis — every control was evaluated live.",
    mixed: "Partial cache — only the changed controls were re-evaluated.",
  };

  const currentStatus = scan?.status ?? "PENDING";
  const isComplete = currentStatus === "COMPLETE";
  const isFailed   = currentStatus === "FAILED";
  const isRunning  = !isComplete && !isFailed && currentStatus !== "PENDING";

  // Live elapsed clock while the scan is running.
  const [now, setNow] = useState(() => Date.now());
  useEffect(() => {
    if (!isRunning) return;
    const t = setInterval(() => setNow(Date.now()), 1000);
    return () => clearInterval(t);
  }, [isRunning]);

  let elapsedLabel: string | undefined;
  if (totalDuration != null) {
    elapsedLabel = formatDuration(totalDuration);
  } else if (scan?.started_at) {
    const start = new Date(scan.started_at).getTime();
    const end = isComplete && scan.completed_at ? new Date(scan.completed_at).getTime() : now;
    const secs = (end - start) / 1000;
    // Guard against timezone/clock skew producing nonsense values.
    if (secs >= 0 && secs < 86_400) elapsedLabel = formatDuration(secs);
  }

  if (isError) return (
    <div className="max-w-lg mx-auto text-center py-16">
      <p className="text-red-600 font-medium">Failed to load scan.</p>
    </div>
  );

  const completedCount = STAGES.filter((s) =>
    isComplete ? true : STAGE_ORDER.indexOf(s.id) < STAGE_ORDER.indexOf(currentStatus)
  ).length;
  const pct = Math.round((completedCount / STAGES.length) * 100);

  const statusFor = (stageId: string): StageStatus =>
    isComplete ? "complete"
    : currentStatus === "PENDING" ? "pending"
    : getStageStatus(stageId, currentStatus);

  return (
    <div className="max-w-xl mx-auto py-8 px-4">
      {/* Header */}
      <div className="mb-6">
        <div className="flex items-start justify-between gap-4 flex-wrap">
          <div>
            <h1 className="text-2xl font-bold text-gray-900 tracking-tight">Scan progress</h1>
            <p className="text-xs text-gray-400 font-mono mt-1 break-all">{scanId}</p>
          </div>
          <div className="flex items-center gap-3 flex-wrap">
            {elapsedLabel != null && (
              <span className="inline-flex items-center gap-1.5 text-sm text-gray-500">
                <svg className="w-3.5 h-3.5 text-gray-400" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2}>
                  <circle cx="12" cy="12" r="9" /><path strokeLinecap="round" d="M12 7v5l3 2" />
                </svg>
                <span className="font-semibold text-gray-700 tabular-nums">{elapsedLabel}</span>
              </span>
            )}
            <span className={`inline-flex items-center gap-1.5 px-3 py-1.5 rounded-full text-xs font-semibold border ${
              isComplete ? "bg-emerald-50 text-emerald-700 border-emerald-200"
              : isFailed  ? "bg-red-50 text-red-700 border-red-200"
              : "bg-blue-50 text-blue-700 border-blue-200"
            }`}>
              <span className={`w-1.5 h-1.5 rounded-full ${isComplete ? "bg-emerald-500" : isFailed ? "bg-red-500" : "bg-blue-500 animate-pulse"}`} />
              {isComplete ? "Complete" : isFailed ? "Failed" : currentStatus === "PENDING" ? "Queued" : "Running"}
            </span>
          </div>
        </div>

        {/* Progress bar */}
        <div className="mt-4">
          <div className="flex justify-between text-xs text-gray-400 mb-1.5">
            <span>{completedCount} / {STAGES.length} stages</span>
            <span className="tabular-nums">{pct}%</span>
          </div>
          <div className="h-2 bg-gray-100 rounded-full overflow-hidden">
            <div
              className={`relative h-full rounded-full overflow-hidden transition-all duration-700 ease-out ${isComplete ? "bg-emerald-500" : isFailed ? "bg-red-500" : "bg-blue-500"}`}
              style={{ width: `${pct}%` }}
            >
              {isRunning && (
                <span className="absolute inset-0 -translate-x-full animate-[shimmer_1.5s_infinite] bg-gradient-to-r from-transparent via-white/50 to-transparent" />
              )}
            </div>
          </div>
        </div>

        {/* Scan-level cache provenance */}
        {scan?.cache_mode && (
          <div className="mt-3 flex items-center gap-2 text-xs">
            <span className={"inline-flex items-center px-2.5 py-1 rounded-full border font-semibold " + (scan.cache_mode === "incremental" ? "bg-violet-50 text-violet-700 border-violet-200" : scan.cache_mode === "full_cache_hit" ? "bg-gray-50 text-gray-600 border-gray-200" : "bg-blue-50 text-blue-700 border-blue-200")}>
              {scan.cache_mode === "incremental" ? "Incremental scan" : scan.cache_mode === "full_cache_hit" ? "Cached result" : "Fresh analysis"}
            </span>
            <span className="text-gray-500">
              {scan.cache_mode === "incremental" ? (String(scan.changed_files?.length ?? 0) + " changed file" + (scan.changed_files?.length === 1 ? "" : "s") + " re-analyzed") : scan.cache_mode === "full_cache_hit" ? "All results reused from the previous scan." : "Controls analyzed from the current repository."}
            </span>
          </div>
        )}

      </div>

      {/* Changed files panel — only shown for incremental scans */}
      {scan?.changed_files && scan.changed_files.length > 0 && (
        <ChangedFilesPanel files={scan.changed_files} />
      )}

      {/* Stages grouped by phase */}
      <div className="bg-white rounded-2xl border border-gray-100 shadow-sm px-6 pt-5 pb-4">
        {PHASE_ORDER.map((phaseId, phaseIdx) => {
          const phase = PHASE_META[phaseId];
          const phaseStages = STAGES.filter((s) => s.phase === phaseId);
          const doneInPhase = phaseStages.filter((s) => statusFor(s.id) === "complete").length;
          const phaseTime = phaseStages.reduce((acc, s) => acc + (timings[s.id] ?? 0), 0);
          const isLastPhase = phaseIdx === PHASE_ORDER.length - 1;
          return (
            <div key={phaseId} className={phaseIdx === 0 ? "" : "mt-2"}>
              <div className="flex items-center gap-2 mb-3 pl-0.5">
                <span className={`w-2 h-2 rounded-full ${phase.dot}`} />
                <span className={`text-xs font-semibold uppercase tracking-wider ${phase.text}`}>{phase.name}</span>
                <span className="text-xs text-gray-300 tabular-nums">{doneInPhase}/{phaseStages.length}</span>
                <div className="h-px flex-1 bg-gray-100" />
                {phaseTime > 0 && (
                  <span className="text-[11px] font-mono text-gray-400 tabular-nums">{formatDuration(phaseTime)}</span>
                )}
              </div>
              {phaseStages.map((stage, i) => (
                <StageRow
                  key={stage.id}
                  stage={stage}
                  status={statusFor(stage.id)}
                  duration={timings[stage.id]}
                  cache={stageCache[stage.id]}
                  isLast={isLastPhase && i === phaseStages.length - 1}
                />
              ))}
            </div>
          );
        })}
      </div>

      {/* CTA */}
      {isComplete && (
        <button
          onClick={() => router.push(`/report/${scanId}`)}
          className="mt-5 w-full py-3 bg-emerald-600 text-white font-semibold rounded-xl hover:bg-emerald-700 active:scale-[0.99] transition-all shadow-sm text-sm flex items-center justify-center gap-2"
        >
          View report
          <svg className="w-4 h-4" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2}>
            <path strokeLinecap="round" strokeLinejoin="round" d="M13 7l5 5m0 0l-5 5m5-5H6" />
          </svg>
        </button>
      )}
      {isFailed && (
        <div className="mt-5 p-4 bg-red-50 border border-red-100 rounded-xl">
          <p className="text-sm font-semibold text-red-700 mb-3">The scan failed. Check the audit log for details.</p>
          <button
            onClick={() => router.push(`/audit/${scanId}`)}
            className="w-full py-2.5 bg-red-600 text-white text-sm font-medium rounded-lg hover:bg-red-700 transition-colors"
          >
            View audit log →
          </button>
        </div>
      )}

      <style jsx global>{`
        @keyframes shimmer {
          100% { transform: translateX(100%); }
        }
      `}</style>
    </div>
  );
}

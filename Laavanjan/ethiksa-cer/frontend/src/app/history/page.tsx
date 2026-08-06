"use client";

import { useMemo, useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { useRouter } from "next/navigation";
import { apiClient, type PendingReviewScanRead, type ProjectRead, type ScanRead } from "@/lib/api";
import { useAuth } from "@/lib/auth-context";

function formatDate(iso: string) {
  return new Date(iso).toLocaleString(undefined, {
    month: "short", day: "numeric", year: "numeric",
    hour: "2-digit", minute: "2-digit",
  });
}

function statusStyle(status: string) {
  if (status === "COMPLETE") return "bg-emerald-50 text-emerald-700 border-emerald-200";
  if (status === "FAILED") return "bg-red-50 text-red-700 border-red-200";
  if (status === "PENDING") return "bg-gray-50 text-gray-600 border-gray-200";
  return "bg-blue-50 text-blue-700 border-blue-200";
}

function statusLabel(status: string) {
  if (status === "COMPLETE") return "Complete";
  if (status === "FAILED") return "Failed";
  if (status === "PENDING") return "Queued";
  return "Running";
}

function cacheLabel(scan: ScanRead | PendingReviewScanRead) {
  if ("cache_mode" in scan && scan.cache_mode === "incremental") return "Incremental";
  if ("cache_mode" in scan && scan.cache_mode === "full_cache_hit") return "Cached";
  if ("cache_mode" in scan && scan.cache_mode === "fresh") return "Fresh";
  return null;
}

function ScanHistoryRow({ scan, project }: { scan: ScanRead | PendingReviewScanRead; project?: ProjectRead }) {
  const router = useRouter();
  const mode = cacheLabel(scan);
  const isComplete = scan.status === "COMPLETE";
  const isRunning = !isComplete && scan.status !== "FAILED" && scan.status !== "PENDING";

  return (
    <div className="group flex flex-col gap-4 px-5 py-4 transition-colors hover:bg-slate-50/80 sm:flex-row sm:items-center sm:justify-between">
      <div className="flex min-w-0 items-start gap-3">
        <span className={"mt-1.5 h-2.5 w-2.5 shrink-0 rounded-full " + (isComplete ? "bg-emerald-500" : isRunning ? "bg-blue-500 animate-pulse" : scan.status === "FAILED" ? "bg-red-500" : "bg-gray-400")} />
        <div className="min-w-0">
          <div className="flex flex-wrap items-center gap-2">
            <span className="truncate text-sm font-semibold text-slate-900">{project?.name ?? "Project"}</span>
            {mode && (
              <span className={"rounded-full border px-2 py-0.5 text-[11px] font-semibold " + (mode === "Incremental" ? "border-violet-200 bg-violet-50 text-violet-700" : mode === "Cached" ? "border-gray-200 bg-gray-50 text-gray-600" : "border-blue-200 bg-blue-50 text-blue-700")}>{mode}</span>
            )}
          </div>
          <p className="mt-1 break-all font-mono text-xs text-slate-400">{scan.id}</p>
          <p className="mt-1 text-xs text-slate-500">{formatDate(scan.created_at)}{project?.github_url ? " · " + project.github_url : ""}</p>
        </div>
      </div>
      <div className="flex shrink-0 items-center gap-3 pl-5 sm:pl-0">
        {"pending_count" in scan && scan.pending_count > 0 && (
          <span className="rounded-full border border-amber-200 bg-amber-50 px-2.5 py-1 text-xs font-semibold text-amber-700">{scan.pending_count} to review</span>
        )}
        <span className={"rounded-full border px-2.5 py-1 text-xs font-semibold " + statusStyle(scan.status)}>{statusLabel(scan.status)}</span>
        {isComplete && (
          <button onClick={() => router.push("/report/" + scan.id)} className="text-xs font-semibold text-indigo-600 hover:text-indigo-800 hover:underline">View report →</button>
        )}
        {isRunning && (
          <button onClick={() => router.push("/scan/" + scan.id)} className="text-xs font-semibold text-blue-600 hover:text-blue-800 hover:underline">View progress →</button>
        )}
      </div>
    </div>
  );
}


function ProjectHistoryCard({ project, scans }: { project: ProjectRead; scans: (ScanRead | PendingReviewScanRead)[] }) {
  const sorted = [...scans].sort((a, b) => new Date(b.created_at).getTime() - new Date(a.created_at).getTime());
  const completeCount = sorted.filter((scan) => scan.status === "COMPLETE").length;

  return (
    <article className="overflow-hidden rounded-2xl border border-slate-200 bg-white shadow-sm transition-shadow hover:shadow-md">
      <div className="flex flex-col gap-4 border-b border-slate-100 px-5 py-5 sm:flex-row sm:items-start sm:justify-between">
        <div className="min-w-0">
          <div className="flex flex-wrap items-center gap-2">
            <h3 className="truncate text-base font-bold text-slate-950">{project.name}</h3>
            <span className="rounded-md border border-indigo-100 bg-indigo-50 px-2 py-0.5 text-xs font-semibold text-indigo-700">{project.assurance_level.toUpperCase()}</span>
            {project.uses_genai && <span className="rounded-md border border-violet-100 bg-violet-50 px-2 py-0.5 text-xs font-medium text-violet-700">GenAI</span>}
            {project.uses_rel_ai && <span className="rounded-md border border-blue-100 bg-blue-50 px-2 py-0.5 text-xs font-medium text-blue-700">Rel.AI</span>}
          </div>
          {project.github_url && <p className="mt-1 truncate font-mono text-xs text-slate-400">{project.github_url}</p>}
        </div>
        <span className="shrink-0 text-xs font-medium text-slate-400">{completeCount}/{sorted.length} complete</span>
      </div>
      <div className="divide-y divide-slate-100">
        {sorted.map((scan) => <ScanHistoryRow key={scan.id} scan={scan} project={project} />)}
      </div>
    </article>
  );
}
export default function HistoryPage() {
  const { user } = useAuth();
  const isReviewer = user?.role === "reviewer";
  const [query, setQuery] = useState("");
  const [view, setView] = useState<"list" | "projects">("list");
  const [reviewerView, setReviewerView] = useState<"mine" | "review">("review");

  const { data: projects = [], isLoading: loadingProjects } = useQuery({
    queryKey: ["historyProjects"],
    queryFn: () => apiClient.listProjects(),
  });
  const { data: ownScans = [], isLoading: loadingScans } = useQuery({
    queryKey: ["historyScans"],
    queryFn: () => apiClient.listAllScans(),
  });
  const { data: pendingScans = [], isLoading: loadingPending } = useQuery({
    queryKey: ["historyPendingReviews"],
    queryFn: () => apiClient.listPendingReviewScans(),
    enabled: isReviewer,
  });

  const scans = useMemo(() => {
    const combined = [...ownScans, ...pendingScans.filter((pending) => !ownScans.some((scan) => scan.id === pending.id))];
    return combined.sort((a, b) => new Date(b.created_at).getTime() - new Date(a.created_at).getTime());
  }, [ownScans, pendingScans]);

  const projectById = useMemo(() => new Map(projects.map((project) => [project.id, project])), [projects]);
  const displayScans = isReviewer ? (reviewerView === "mine" ? ownScans : pendingScans) : scans;
  const normalizedQuery = query.trim().toLowerCase();
  const filteredScans = useMemo(() => displayScans.filter((scan) => {
    if (!normalizedQuery) return true;
    const project = projectById.get(scan.project_id);
    return [scan.id, scan.status, project?.name, project?.github_url, cacheLabel(scan)]
      .filter(Boolean)
      .some((value) => String(value).toLowerCase().includes(normalizedQuery));
  }), [normalizedQuery, projectById, displayScans]);

  const completeCount = displayScans.filter((scan) => scan.status === "COMPLETE").length;
  const runningCount = displayScans.filter((scan) => !["COMPLETE", "FAILED", "PENDING"].includes(scan.status)).length;
  const failedCount = displayScans.filter((scan) => scan.status === "FAILED").length;
  const pendingCount = pendingScans.reduce((total, scan) => total + scan.pending_count, 0);

  const groupedScans = useMemo(() => {
    const groups = new Map<string, (ScanRead | PendingReviewScanRead)[]>();
    for (const scan of filteredScans) groups.set(scan.project_id, [...(groups.get(scan.project_id) ?? []), scan]);
    return projects.filter((project) => groups.has(project.id)).map((project) => ({ project, scans: groups.get(project.id) ?? [] }));
  }, [filteredScans, projects]);

  return (
    <main className="min-h-[calc(100vh-3.5rem)] bg-[#f7f9fc]">
      <section className="relative overflow-hidden border-b border-slate-200 bg-white">
        <div className="absolute inset-y-0 right-0 w-1/2 bg-gradient-to-l from-teal-50 via-white to-transparent" />
        <div className="relative mx-auto max-w-6xl px-4 py-12 sm:px-6 lg:px-8">
          <p className="text-xs font-semibold uppercase tracking-[0.24em] text-teal-700">Scan archive</p>
          <h1 className="mt-3 text-4xl font-semibold tracking-tight text-slate-950 sm:text-5xl">Review history</h1>
          <p className="mt-3 max-w-2xl text-base leading-7 text-slate-600">Search every scan available to you, compare outcomes, and jump back into the evidence.</p>
          <div className="mt-8 flex max-w-5xl flex-col gap-3 sm:flex-row sm:items-center">
            <div className="flex min-w-0 flex-1 items-center gap-3 rounded-2xl border border-slate-200 bg-white px-4 py-3 shadow-lg shadow-slate-200/50">
              <svg className="h-5 w-5 shrink-0 text-slate-400" fill="none" viewBox="0 0 24 24"><circle cx="11" cy="11" r="7" /><path strokeLinecap="round" d="m20 20-4-4" /></svg>
              <input value={query} onChange={(event) => setQuery(event.target.value)} placeholder="Search by project, scan ID, repository, or status" className="min-w-0 flex-1 bg-transparent text-sm text-slate-900 outline-none placeholder:text-slate-400" />
              {query && <button type="button" onClick={() => setQuery("")} className="text-xs font-semibold text-slate-500 hover:text-slate-900">Clear</button>}
            </div>
'            {isReviewer && (
              <div className="flex shrink-0 items-center rounded-xl border border-slate-200 bg-white p-1" aria-label="Reviewer history section">
                <button type="button" onClick={() => setReviewerView("review")} className={"rounded-lg px-3 py-2 text-xs font-semibold transition-colors " + (reviewerView === "review" ? "bg-amber-500 text-white shadow-sm" : "text-slate-500 hover:bg-slate-50")}>Needs review</button>
                <button type="button" onClick={() => setReviewerView("mine")} className={"rounded-lg px-3 py-2 text-xs font-semibold transition-colors " + (reviewerView === "mine" ? "bg-slate-900 text-white shadow-sm" : "text-slate-500 hover:bg-slate-50")}>My scans</button>
              </div>
            )}
'            <div className="flex shrink-0 items-center rounded-xl border border-slate-200 bg-white p-1" aria-label="History view">
              <button type="button" onClick={() => setView("list")} className={"rounded-lg px-3 py-2 text-xs font-semibold transition-colors " + (view === "list" ? "bg-slate-900 text-white shadow-sm" : "text-slate-500 hover:bg-slate-50")}>All scans</button>
              <button type="button" onClick={() => setView("projects")} className={"rounded-lg px-3 py-2 text-xs font-semibold transition-colors " + (view === "projects" ? "bg-slate-900 text-white shadow-sm" : "text-slate-500 hover:bg-slate-50")}>By project</button>
            </div>
          </div>
        </div>
      </section>

      <section className="mx-auto max-w-6xl px-4 py-8 sm:px-6 lg:px-8">
        <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
          {[
            ["Scans", scans.length, "text-slate-950"],
            ["Completed", completeCount, "text-emerald-700"],
            ["Failed", failedCount, "text-red-700"],
            ["Needs review", pendingCount, "text-amber-700"],
          ].map(([label, value, color]) => (
            <div key={String(label)} className="rounded-2xl border border-slate-200 bg-white px-4 py-4 shadow-sm">
              <p className="text-[10px] font-semibold uppercase tracking-[0.2em] text-slate-400">{label}</p>
              <p className={"mt-2 text-2xl font-semibold " + color}>{value}</p>
            </div>
          ))}
        </div>

        <div className="mt-8 overflow-hidden rounded-2xl border border-slate-200 bg-white shadow-sm">
          <div className="flex flex-col gap-2 border-b border-slate-100 px-5 py-4 sm:flex-row sm:items-center sm:justify-between">
            <div>
              <h2 className="text-lg font-semibold text-slate-950">{isReviewer ? (reviewerView === "mine" ? "My scans" : "Needs review") : (view === "list" ? "All scans" : "Scans by project")}</h2>
              <p className="mt-1 text-xs text-slate-500">{filteredScans.length} result{filteredScans.length === 1 ? "" : "s"}{query ? " matching your search" : ""}</p>
            </div>
            <button type="button" onClick={() => window.history.back()} className="text-sm font-semibold text-indigo-600 hover:text-indigo-800">Back to home</button>
          </div>
          {loadingProjects || loadingScans || (isReviewer && loadingPending) ? (
            <div className="px-5 py-16 text-center text-sm text-slate-400">Loading scan history…</div>
          ) : filteredScans.length === 0 ? (
            <div className="px-5 py-16 text-center">
              <p className="text-sm font-semibold text-slate-700">{query ? "No scans match your search" : "No scans yet"}</p>
              <p className="mt-1 text-xs text-slate-400">{query ? "Try another project name, scan ID, or status." : "Your completed scans will appear here."}</p>
            </div>
           ) : view === "list" ? (
              <div className="divide-y divide-slate-100">
                {filteredScans.map((scan) => <ScanHistoryRow key={scan.id} scan={scan} project={projectById.get(scan.project_id)} />)}
              </div>
            ) : (
              <div className="space-y-4 bg-[#f7f9fc] p-4 sm:p-5">
                {groupedScans.map(({ project, scans: projectScans }) => <ProjectHistoryCard key={project.id} project={project} scans={projectScans} />)}
              </div>
            )}
        </div>
      </section>
    </main>
  );
}
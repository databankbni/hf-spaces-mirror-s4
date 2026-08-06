"use client";
import React, { useEffect, useMemo, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  Activity,
  ChevronDown,
  ChevronRight,
  CreditCard,
  ExternalLink,
  FolderMinus,
  GitFork,
  KeyRound,
  Search,
  ToggleRight,
  Trash2,
  UserCog,
  UserMinus,
  UserPlus,
  type LucideIcon,
} from "lucide-react";
import {
  apiClient,
  type AdminAuditRead,
  type AdminProjectRead,
  type AdminScanRead,
  type DailyUsage,
  type FeatureFlagRead,
  type PendingReviewRead,
  type ScanTokenUsageEvent,
  type TokenUsageStats,
  type UserRead,
} from "@/lib/api";

// ---------------------------------------------------------------------------
// Login
// ---------------------------------------------------------------------------

function LoginForm({ onLogin, reason }: { onLogin: () => void; reason?: "expired" }) {
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const login = useMutation({
    mutationFn: () => apiClient.login(email, password),
    onSuccess: (result) => {
      sessionStorage.setItem("ethiksa_session", result.access_token);
      onLogin();
    },
  });
  return (
    <form
      onSubmit={(e) => { e.preventDefault(); login.mutate(); }}
      className="max-w-md mx-auto mt-16 bg-white border rounded-2xl p-7 space-y-4"
    >
      <div>
        <h1 className="text-2xl font-bold">Administrator login</h1>
        <p className="text-sm text-gray-500 mt-1">Use an account with the admin role.</p>
      </div>
      {reason === "expired" && (
        <p className="text-sm text-amber-700 bg-amber-50 border border-amber-200 rounded-xl px-4 py-2">
          Your session has expired. Please sign in again.
        </p>
      )}
      <input
        required
        type="email"
        value={email}
        onChange={(e) => setEmail(e.target.value)}
        placeholder="Email"
        className="w-full border rounded-xl px-4 py-3"
      />
      <input
        required
        type="password"
        value={password}
        onChange={(e) => setPassword(e.target.value)}
        placeholder="Password"
        className="w-full border rounded-xl px-4 py-3"
      />
      {login.isError && (
        <p className="text-sm text-red-600">{(login.error as Error).message}</p>
      )}
      <button
        disabled={login.isPending}
        className="w-full bg-indigo-600 text-white rounded-xl py-3 font-semibold disabled:opacity-50"
      >
        {login.isPending ? "Signing in…" : "Sign in"}
      </button>
    </form>
  );
}

// ---------------------------------------------------------------------------
// Users tab
// ---------------------------------------------------------------------------

const ROLE_FILTERS = ["all", "user", "reviewer", "admin"] as const;
type RoleFilter = (typeof ROLE_FILTERS)[number];

function ChangePasswordModal({
  user,
  onClose,
}: {
  user: UserRead;
  onClose: () => void;
}) {
  const [password, setPassword] = useState("");
  const resetPassword = useMutation({
    mutationFn: () => apiClient.adminResetPassword(user.id, password),
    onSuccess: () => onClose(),
  });

  return (
    <div className="fixed inset-0 bg-black/40 flex items-center justify-center z-50 p-4">
      <div className="bg-white rounded-2xl p-6 w-full max-w-sm space-y-4">
        <div>
          <h3 className="font-semibold text-gray-900">Change password</h3>
          <p className="text-sm text-gray-500 mt-1">
            Set a new password for {user.name} ({user.email}).
          </p>
        </div>
        <form
          onSubmit={(e) => {
            e.preventDefault();
            resetPassword.mutate();
          }}
          className="space-y-3"
        >
          <input
            required
            autoFocus
            type="password"
            placeholder="New password (min 10 chars)"
            minLength={10}
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            className="w-full border rounded-xl px-3 py-2 text-sm text-gray-900"
          />
          {resetPassword.isError && (
            <p className="text-sm text-red-600">{(resetPassword.error as Error).message}</p>
          )}
          <div className="flex justify-end gap-2">
            <button
              type="button"
              onClick={onClose}
              className="border rounded-lg px-4 py-2 text-sm text-gray-900"
            >
              Cancel
            </button>
            <button
              type="submit"
              disabled={resetPassword.isPending}
              className="bg-indigo-600 text-white rounded-lg px-4 py-2 text-sm font-semibold disabled:opacity-50"
            >
              {resetPassword.isPending ? "Saving…" : "Save"}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}

function DeleteConfirmModal({
  title,
  description,
  confirmLabel = "Delete",
  pending,
  error,
  onConfirm,
  onClose,
}: {
  title: string;
  description: string;
  confirmLabel?: string;
  pending: boolean;
  error?: string | null;
  onConfirm: () => void;
  onClose: () => void;
}) {
  return (
    <div className="fixed inset-0 bg-black/40 flex items-center justify-center z-50 p-4">
      <div className="bg-white rounded-2xl p-6 w-full max-w-sm space-y-4">
        <div>
          <h3 className="font-semibold text-gray-900">{title}</h3>
          <p className="text-sm text-gray-500 mt-1">{description}</p>
        </div>
        {error && <p className="text-sm text-red-600">{error}</p>}
        <div className="flex justify-end gap-2">
          <button
            type="button"
            onClick={onClose}
            className="border rounded-lg px-4 py-2 text-sm text-gray-900"
          >
            Cancel
          </button>
          <button
            type="button"
            disabled={pending}
            onClick={onConfirm}
            className="bg-red-600 text-white rounded-lg px-4 py-2 text-sm font-semibold disabled:opacity-50 hover:bg-red-700"
          >
            {pending ? "Deleting…" : confirmLabel}
          </button>
        </div>
      </div>
    </div>
  );
}

function Users({ current }: { current: UserRead }) {
  const qc = useQueryClient();
  const [search, setSearch] = useState("");
  const [roleFilter, setRoleFilter] = useState<RoleFilter>("all");
  const { data = [], isLoading, isError } = useQuery({
    queryKey: ["admin-users"],
    queryFn: apiClient.adminListUsers,
  });
  const update = useMutation({
    mutationFn: ({ id, patch }: { id: string; patch: { role?: string; is_active?: boolean } }) =>
      apiClient.adminUpdateUser(id, patch),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["admin-users"] }),
  });
  const deleteUser = useMutation({
    mutationFn: (id: string) => apiClient.adminDeleteUser(id),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["admin-users"] });
      setDeleteTarget(null);
    },
  });

  const [showCreate, setShowCreate] = useState(false);
  const [form, setForm] = useState({ name: "", email: "", password: "", role: "user" });
  const create = useMutation({
    mutationFn: () => apiClient.adminCreateUser(form),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["admin-users"] });
      setShowCreate(false);
      setForm({ name: "", email: "", password: "", role: "user" });
    },
  });

  const [passwordUser, setPasswordUser] = useState<UserRead | null>(null);
  const [deleteTarget, setDeleteTarget] = useState<UserRead | null>(null);

  const filteredUsers = useMemo(() => {
    const query = search.trim().toLowerCase();
    return data
      .filter((user) => roleFilter === "all" || user.role === roleFilter)
      .filter((user) => {
        if (!query) return true;
        return [user.name, user.email, user.role, user.is_active ? "active" : "disabled"]
          .some((value) => value.toLowerCase().includes(query));
      });
  }, [data, search, roleFilter]);
  if (isLoading) return <p className="p-4 text-gray-500">Loading users…</p>;
  if (isError) return <p className="p-4 text-red-600">Failed to load users. Try refreshing.</p>;

  return (
    <div className="space-y-4">
      <div className="flex flex-col sm:flex-row gap-3 sm:items-center sm:justify-between">
        <div className="flex flex-col sm:flex-row gap-3 w-full sm:max-w-lg">
          <label className="relative w-full">
            <span className="sr-only">Search users</span>
            <input
              type="search"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="Search by name, email, role, or status"
              className="w-full border rounded-xl px-4 py-2 text-sm text-gray-900 bg-white"
            />
          </label>
          <label className="relative w-full sm:w-44 shrink-0">
            <span className="sr-only">Filter by role</span>
            <select
              value={roleFilter}
              onChange={(e) => setRoleFilter(e.target.value as RoleFilter)}
              className="w-full border rounded-xl px-4 py-2 text-sm text-gray-900 bg-white capitalize"
            >
              {ROLE_FILTERS.map((r) => (
                <option key={r} value={r} className="capitalize">
                  {r === "all" ? "All" : r.charAt(0).toUpperCase() + r.slice(1)}
                </option>
              ))}
            </select>
          </label>
        </div>
        <button
          onClick={() => setShowCreate((v) => !v)}
          className="bg-indigo-600 text-white rounded-lg px-4 py-2 text-sm font-semibold shrink-0"
        >
          {showCreate ? "Cancel" : "Create user"}
        </button>
      </div>

      {showCreate && (
        <form
          onSubmit={(e) => { e.preventDefault(); create.mutate(); }}
          className="bg-white border rounded-2xl p-5 space-y-3"
        >
          <h3 className="font-semibold">New user</h3>
          <div className="grid grid-cols-2 gap-3 text-gray-900">
            <input
              required
              placeholder="Name"
              value={form.name}
              onChange={(e) => setForm((f) => ({ ...f, name: e.target.value }))}
              className="border rounded-xl px-3 py-2 text-sm"
            />
            <input
              required
              type="email"
              placeholder="Email"
              value={form.email}
              onChange={(e) => setForm((f) => ({ ...f, email: e.target.value }))}
              className="border rounded-xl px-3 py-2 text-sm"
            />
            <input
              required
              type="password"
              placeholder="Password (min 10 chars)"
              minLength={10}
              value={form.password}
              onChange={(e) => setForm((f) => ({ ...f, password: e.target.value }))}
              className="border rounded-xl px-3 py-2 text-sm"
            />
            <select
              value={form.role}
              onChange={(e) => setForm((f) => ({ ...f, role: e.target.value }))}
              className="border rounded-xl px-3 py-2 text-sm"
            >
              <option value="user">User</option>
              <option value="reviewer">Reviewer</option>
              <option value="admin">Admin</option>
            </select>
          </div>
          {create.isError && (
            <p className="text-sm text-red-600">{(create.error as Error).message}</p>
          )}
          <button
            type="submit"
            disabled={create.isPending}
            className="bg-indigo-600 text-white rounded-lg px-4 py-2 text-sm font-semibold disabled:opacity-50"
          >
            {create.isPending ? "Creating…" : "Create"}
          </button>
        </form>
      )}

      <div className="bg-white border rounded-2xl overflow-x-auto">
        <table className="w-full text-sm">
          <thead className="bg-gray-50">
            <tr>
              <th className="text-left p-3 text-gray-900">User</th>
              <th className="text-left p-3 text-gray-900">Role</th>
              <th className="text-left p-3 text-gray-900">Status</th>
              <th className="text-center p-3 text-gray-900">Action</th>
            </tr>
          </thead>
          <tbody>
            {filteredUsers.map((u) => (
              <tr key={u.id} className="border-t">
                <td className="p-3">
                  <div className="font-semibold text-gray-900">{u.name}</div>
                  <div className="text-gray-500 text-xs">{u.email}</div>
                </td>
                <td className="p-3">
                  <select
                    value={u.role}
                    disabled={u.id === current.id || update.isPending}
                    onChange={(e) => update.mutate({ id: u.id, patch: { role: e.target.value } })}
                    className="border rounded-lg px-2 py-1 text-sm text-gray-900"
                  >
                    <option value="user">User</option>
                    <option value="reviewer">Reviewer</option>
                    <option value="admin">Admin</option>
                  </select>
                </td>
                <td className="p-3">
                  <span className={u.is_active ? "text-green-700" : "text-gray-400"}>
                    {u.is_active ? "Active" : "Disabled"}
                  </span>
                </td>
                <td className="p-3 space-x-2 flex justify-center">
                  <button
                    disabled={u.id === current.id || update.isPending}
                    onClick={() => update.mutate({ id: u.id, patch: { is_active: !u.is_active } })}
                    className="border rounded-lg px-3 py-1 text-sm text-gray-900 disabled:opacity-40"
                  >
                    {u.is_active ? "Disable" : "Activate"}
                  </button>
                  <button
                    onClick={() => setPasswordUser(u)}
                    className="border rounded-lg px-3 py-1 text-sm text-gray-900"
                  >
                    Change password
                  </button>
                  <button
                    disabled={u.id === current.id || update.isPending}
                    onClick={() => setDeleteTarget(u)}
                    className="border border-red-200 rounded-lg px-3 py-1 text-sm text-red-600 hover:bg-red-50 disabled:opacity-40"
                  >
                    Delete
                  </button>
                </td>
              </tr>
            ))}
            {filteredUsers.length === 0 && (
              <tr className="border-t">
                <td colSpan={4} className="p-8 text-center text-gray-500">
                  {search.trim() ? `No users match "${search.trim()}".` : "No users match this filter."}
                </td>
              </tr>
            )}
          </tbody>
        </table>
      </div>
      {update.isError && (
        <p className="text-sm text-red-600">{(update.error as Error).message}</p>
      )}
      {passwordUser && (
        <ChangePasswordModal user={passwordUser} onClose={() => setPasswordUser(null)} />
      )}
      {deleteTarget && (
        <DeleteConfirmModal
          title="Delete user"
          description={`Delete ${deleteTarget.name} (${deleteTarget.email})? This action cannot be undone.`}
          pending={deleteUser.isPending}
          error={deleteUser.isError ? (deleteUser.error as Error).message : null}
          onConfirm={() => deleteUser.mutate(deleteTarget.id)}
          onClose={() => setDeleteTarget(null)}
        />
      )}
    </div>
  );
}

// ---------------------------------------------------------------------------
// Projects tab
// ---------------------------------------------------------------------------

/** Parses a GitHub URL into an "owner/repo" label; falls back to the raw URL. */
function repoLabel(githubUrl: string): string {
  try {
    const url = new URL(githubUrl);
    const path = url.pathname.replace(/^\/|\/$/g, "").replace(/\.git$/, "");
    return path || githubUrl;
  } catch {
    return githubUrl.replace(/^https?:\/\//, "").replace(/\.git$/, "");
  }
}

/** The GitHub account/org that owns the repo, parsed from the repo path (e.g. "laavanjan"). */
function repoOwner(githubUrl: string): string | null {
  return repoLabel(githubUrl).split("/")[0] || null;
}

/** Normalizes a GitHub URL for grouping so scheme/case/trailing-slash/.git differences still match. */
function repoKey(githubUrl: string): string {
  return repoLabel(githubUrl).toLowerCase();
}

const PLAN_BADGE_STYLES: Record<string, string> = {
  pro: "bg-indigo-50 border-indigo-200 text-indigo-700",
  free: "bg-gray-50 border-gray-200 text-gray-700",
};

function PlanBadge({ plan }: { plan: string }) {
  return (
    <span
      className={`inline-flex items-center border rounded-full px-2.5 py-0.5 text-xs font-medium capitalize ${
        PLAN_BADGE_STYLES[plan] ?? PLAN_BADGE_STYLES.free
      }`}
    >
      {plan}
    </span>
  );
}

const SCAN_STATUS_STYLES: Record<string, { label: string; className: string; dot: string }> = {
  COMPLETE: { label: "Complete", className: "bg-green-50 text-green-700 border-green-200", dot: "bg-green-500" },
  FAILED: { label: "Failed", className: "bg-red-50 text-red-700 border-red-200", dot: "bg-red-500" },
  PENDING: { label: "Pending", className: "bg-amber-50 text-amber-700 border-amber-200", dot: "bg-amber-500" },
};

function scanStatusStyle(status: string) {
  return (
    SCAN_STATUS_STYLES[status] ?? {
      label: status.replace(/^S\d+_/, "").replace(/_/g, " ").toLowerCase(),
      className: "bg-blue-50 text-blue-700 border-blue-200",
      dot: "bg-blue-500 animate-pulse",
    }
  );
}

function StatusBadge({ status }: { status: string }) {
  const style = scanStatusStyle(status);
  return (
    <span
      className={`inline-flex items-center gap-1.5 border rounded-full px-2.5 py-0.5 text-xs font-medium capitalize ${style.className}`}
    >
      <span className={`w-1.5 h-1.5 rounded-full ${style.dot}`} />
      {style.label}
    </span>
  );
}

function ScanList({
  scans,
  projectNameById,
  onRequestDelete,
}: {
  scans: AdminScanRead[];
  /** When set, each row shows which project it came from — used when a repo groups several projects. */
  projectNameById?: Map<string, string>;
  onRequestDelete: (scan: AdminScanRead) => void;
}) {
  if (scans.length === 0) {
    return <p className="px-5 py-4 text-sm text-gray-500">No scans yet for this repository.</p>;
  }
  return (
    <ul className="divide-y">
      {scans.map((s) => (
        <li key={s.id} className="flex items-center justify-between gap-4 px-5 py-3">
          <div className="flex items-center gap-3 min-w-0">
            <StatusBadge status={s.status} />
            <div className="min-w-0">
              <p className="text-sm text-gray-900">
                Started {new Date(s.created_at).toLocaleString()}
                {projectNameById && (
                  <span className="text-gray-400"> · {projectNameById.get(s.project_id) ?? "Unknown"}</span>
                )}
              </p>
              {s.completed_at && (
                <p className="text-xs text-gray-500">
                  Completed {new Date(s.completed_at).toLocaleString()}
                </p>
              )}
            </div>
          </div>
          <div className="shrink-0 flex items-center gap-4">
            <a
              href={`/scan/${s.id}`}
              className="text-sm font-medium text-indigo-600 hover:text-indigo-700"
            >
              Open
            </a>
            <button
              onClick={() => onRequestDelete(s)}
              className="text-sm font-medium text-red-600 hover:text-red-700"
            >
              Delete
            </button>
          </div>
        </li>
      ))}
    </ul>
  );
}

interface RepoGroup {
  key: string;
  githubUrl: string | null;
  label: string;
  projects: AdminProjectRead[];
  scans: AdminScanRead[];
  plans: string[];
  latestStatus: string | null;
}

function ProjectPlanToggle({
  project,
  onToggle,
  pending,
}: {
  project: AdminProjectRead;
  onToggle: () => void;
  pending: boolean;
}) {
  return (
    <button
      disabled={pending}
      onClick={onToggle}
      className={`shrink-0 border rounded-lg px-3 py-1.5 text-sm font-medium disabled:opacity-50 ${
        project.plan === "pro"
          ? "bg-indigo-50 border-indigo-200 text-indigo-700"
          : "bg-gray-50 border-gray-200 text-gray-700"
      }`}
    >
      {project.plan === "pro" ? "Pro → Free" : "Free → Pro"}
    </button>
  );
}

function Projects() {
  const qc = useQueryClient();
  const [expanded, setExpanded] = useState<Set<string>>(new Set());
  const [search, setSearch] = useState("");
  const { data: projects = [], isLoading, isError } = useQuery({
    queryKey: ["admin-projects"],
    queryFn: apiClient.adminListProjects,
  });
  const { data: scans = [] } = useQuery({
    queryKey: ["admin-scans"],
    queryFn: apiClient.adminListScans,
  });
  const update = useMutation({
    mutationFn: ({ id, plan }: { id: string; plan: string }) =>
      apiClient.adminUpdateProjectPlan(id, plan),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["admin-projects"] }),
  });
  const [projectToDelete, setProjectToDelete] = useState<AdminProjectRead | null>(null);
  const [scanToDelete, setScanToDelete] = useState<AdminScanRead | null>(null);

  const deleteProject = useMutation({
    mutationFn: (id: string) => apiClient.adminDeleteProject(id),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["admin-projects"] });
      qc.invalidateQueries({ queryKey: ["admin-scans"] });
      setProjectToDelete(null);
    },
  });
  const deleteScan = useMutation({
    mutationFn: (id: string) => apiClient.adminDeleteScan(id),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["admin-scans"] });
      qc.invalidateQueries({ queryKey: ["admin-projects"] });
      setScanToDelete(null);
    },
  });

  const scansByProject = useMemo(() => {
    const map = new Map<string, AdminScanRead[]>();
    for (const s of scans) {
      const list = map.get(s.project_id) ?? [];
      list.push(s);
      map.set(s.project_id, list);
    }
    for (const list of map.values()) {
      list.sort((a, b) => new Date(b.created_at).getTime() - new Date(a.created_at).getTime());
    }
    return map;
  }, [scans]);

  // Multiple project submissions can point at the same GitHub repo (e.g. repeated
  // scans of the same codebase) — group those into a single repo entry so the repo
  // only appears once, with every project's scans merged underneath it.
  const repoGroups = useMemo<RepoGroup[]>(() => {
    const groups = new Map<string, RepoGroup>();
    for (const p of projects) {
      const key = p.github_url ? repoKey(p.github_url) : `project:${p.id}`;
      let group = groups.get(key);
      if (!group) {
        group = {
          key,
          githubUrl: p.github_url,
          label: p.github_url ? repoLabel(p.github_url) : p.name,
          projects: [],
          scans: [],
          plans: [],
          latestStatus: null,
        };
        groups.set(key, group);
      }
      group.projects.push(p);
      group.scans.push(...(scansByProject.get(p.id) ?? []));
    }
    for (const group of groups.values()) {
      group.scans.sort((a, b) => new Date(b.created_at).getTime() - new Date(a.created_at).getTime());
      group.plans = [...new Set(group.projects.map((p) => p.plan))];
      group.latestStatus = group.scans[0]?.status ?? null;
      // Newest activity first: projects with no scans of their own sort last.
      group.projects.sort((a, b) => {
        const aTime = scansByProject.get(a.id)?.[0]?.created_at ?? a.created_at;
        const bTime = scansByProject.get(b.id)?.[0]?.created_at ?? b.created_at;
        return new Date(bTime).getTime() - new Date(aTime).getTime();
      });
    }
    return [...groups.values()].sort((a, b) => {
      const aTime = a.scans[0]?.created_at ?? a.projects[0]?.created_at ?? "";
      const bTime = b.scans[0]?.created_at ?? b.projects[0]?.created_at ?? "";
      return new Date(bTime).getTime() - new Date(aTime).getTime();
    });
  }, [projects, scansByProject]);

  const toggle = (key: string) =>
    setExpanded((prev) => {
      const next = new Set(prev);
      next.has(key) ? next.delete(key) : next.add(key);
      return next;
    });

  const filteredGroups = useMemo(() => {
    const query = search.trim().toLowerCase();
    if (!query) return repoGroups;
    return repoGroups.filter((group) => {
      const owner = group.githubUrl ? repoOwner(group.githubUrl) : null;
      const haystack = [
        group.label,
        owner,
        group.latestStatus,
        ...group.plans,
        ...group.projects.map((p) => p.name),
        ...group.projects.map((p) => p.owner_email),
      ];
      return haystack.some((value) => value?.toLowerCase().includes(query));
    });
  }, [repoGroups, search]);

  if (isLoading) return <p className="p-4 text-gray-500">Loading projects…</p>;
  if (isError) return <p className="p-4 text-red-600">Failed to load projects. Try refreshing.</p>;
  if (repoGroups.length === 0) {
    return (
      <div className="bg-white border rounded-2xl p-10 text-center text-gray-500">
        No projects have been submitted yet.
      </div>
    );
  }

  return (
    <div className="space-y-4">
      <label className="relative block w-full sm:max-w-sm">
        <span className="sr-only">Search projects</span>
        <input
          type="search"
          value={search}
          onChange={(e) => setSearch(e.target.value)}
          placeholder="Search by repo, owner, plan, or status"
          className="w-full border rounded-xl px-4 py-2 text-sm text-gray-900 bg-white"
        />
      </label>

      {filteredGroups.length === 0 && (
        <div className="bg-white border rounded-2xl p-10 text-center text-gray-500">
          No projects match "{search.trim()}".
        </div>
      )}

      <div className="space-y-3">
        {filteredGroups.map((group) => {
        const isOpen = expanded.has(group.key);
        const owner = group.githubUrl ? repoOwner(group.githubUrl) : null;
        const multiProject = group.projects.length > 1;
        const projectNameById = multiProject
          ? new Map(group.projects.map((p) => [p.id, p.name]))
          : undefined;

        return (
          <div key={group.key} className="bg-white border rounded-2xl overflow-hidden">
            <button
              onClick={() => toggle(group.key)}
              className="w-full flex flex-wrap items-center gap-x-6 gap-y-2 px-5 py-4 text-left hover:bg-gray-50"
            >
              <span className="shrink-0 text-gray-400">
                {isOpen ? <ChevronDown size={18} /> : <ChevronRight size={18} />}
              </span>

              <div className="min-w-0 flex-1">
                <div className="flex items-center gap-2">
                  <h3 className="font-semibold text-gray-900 truncate">
                    {group.githubUrl ? group.label : group.projects[0].name}
                  </h3>
                  {group.latestStatus && <StatusBadge status={group.latestStatus} />}
                </div>
                {group.githubUrl ? (
                  <a
                    href={group.githubUrl}
                    target="_blank"
                    rel="noopener noreferrer"
                    onClick={(e) => e.stopPropagation()}
                    className="mt-0.5 inline-flex items-center gap-1.5 text-sm text-gray-500 hover:text-indigo-600 truncate"
                  >
                    <GitFork size={14} className="shrink-0" />
                    <span className="truncate">{group.label}</span>
                    <ExternalLink size={12} className="shrink-0" />
                  </a>
                ) : (
                  <p className="mt-0.5 text-sm text-gray-400">No repository linked</p>
                )}
              </div>

              <div className="shrink-0 text-sm text-gray-500 w-32 truncate">
                {owner ?? "Unassigned"}
              </div>

              <div className="shrink-0 text-sm text-gray-900 w-24 tabular-nums">
                {group.scans.length} scan{group.scans.length === 1 ? "" : "s"}
              </div>

              <div className="shrink-0 flex gap-1.5">
                {group.plans.map((plan) => (
                  <PlanBadge key={plan} plan={plan} />
                ))}
              </div>
            </button>

            {isOpen && (
              <div className="border-t bg-gray-50/60 divide-y">
                {multiProject
                  ? group.projects.map((p) => (
                      <div key={p.id}>
                        <div className="flex flex-wrap items-center justify-between gap-3 px-5 py-3">
                          <div>
                            <p className="text-sm font-medium text-gray-900">{p.name}</p>
                            <p className="text-xs text-gray-500">
                              Submitted by {p.owner_email ?? "Unassigned"}
                            </p>
                          </div>
                          <div className="flex items-center gap-2">
                            <ProjectPlanToggle
                              project={p}
                              pending={update.isPending}
                              onToggle={() =>
                                update.mutate({ id: p.id, plan: p.plan === "pro" ? "free" : "pro" })
                              }
                            />
                            <button
                              onClick={() => setProjectToDelete(p)}
                              className="border border-red-200 rounded-lg px-3 py-1.5 text-sm text-red-600 hover:bg-red-50"
                            >
                              Delete project
                            </button>
                          </div>
                        </div>
                        <ScanList
                          scans={scansByProject.get(p.id) ?? []}
                          onRequestDelete={setScanToDelete}
                        />
                      </div>
                    ))
                  : (
                      <div>
                        <div className="flex justify-end items-center gap-2 px-5 py-3">
                          <ProjectPlanToggle
                            project={group.projects[0]}
                            pending={update.isPending}
                            onToggle={() =>
                              update.mutate({
                                id: group.projects[0].id,
                                plan: group.projects[0].plan === "pro" ? "free" : "pro",
                              })
                            }
                          />
                          <button
                            onClick={() => setProjectToDelete(group.projects[0])}
                            className="border border-red-200 rounded-lg px-3 py-1.5 text-sm text-red-600 hover:bg-red-50"
                          >
                            Delete project
                          </button>
                        </div>
                        <ScanList
                          scans={group.scans}
                          projectNameById={projectNameById}
                          onRequestDelete={setScanToDelete}
                        />
                      </div>
                    )}
              </div>
            )}
          </div>
        );
        })}
      </div>
      {update.isError && (
        <p className="text-sm text-red-600">{(update.error as Error).message}</p>
      )}
      {deleteProject.isError && (
        <p className="text-sm text-red-600">{(deleteProject.error as Error).message}</p>
      )}
      {deleteScan.isError && (
        <p className="text-sm text-red-600">{(deleteScan.error as Error).message}</p>
      )}
      {projectToDelete && (
        <DeleteConfirmModal
          title="Delete project"
          description={`Delete "${projectToDelete.name}" and all its scans? This action cannot be undone.`}
          pending={deleteProject.isPending}
          onConfirm={() => deleteProject.mutate(projectToDelete.id)}
          onClose={() => setProjectToDelete(null)}
        />
      )}
      {scanToDelete && (
        <DeleteConfirmModal
          title="Delete scan"
          description={`Delete the scan started ${new Date(scanToDelete.created_at).toLocaleString()}? This action cannot be undone.`}
          pending={deleteScan.isPending}
          onConfirm={() => deleteScan.mutate(scanToDelete.id)}
          onClose={() => setScanToDelete(null)}
        />
      )}
    </div>
  );
}

// ---------------------------------------------------------------------------
// Features tab
// ---------------------------------------------------------------------------

function Features() {
  const qc = useQueryClient();
  const { data = [], isLoading, isError } = useQuery({
    queryKey: ["admin-features"],
    queryFn: apiClient.adminListFeatures,
  });
  const update = useMutation({
    mutationFn: ({
      name,
      patch,
    }: {
      name: string;
      patch: { enabled_for_free?: boolean; enabled_for_pro?: boolean };
    }) => apiClient.adminUpdateFeature(name, patch),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["admin-features"] }),
  });

  if (isLoading) return <p className="p-4 text-gray-500">Loading features…</p>;
  if (isError) return <p className="p-4 text-red-600">Failed to load feature flags. Try refreshing.</p>;

  return (
    <div className="space-y-2">
      <div className="bg-white border rounded-2xl overflow-hidden">
        <table className="w-full text-sm">
          <thead className="bg-gray-50">
            <tr>
              <th className="text-left p-3 text-gray-900">Feature</th>
              <th className="p-3 text-center text-gray-900">Free</th>
              <th className="p-3 text-center text-gray-900">Pro</th>
            </tr>
          </thead>
          <tbody>
            {data.map((f: FeatureFlagRead) => (
              <tr key={f.name} className="border-t">
                <td className="p-3">
                  <div className="font-semibold text-gray-900">{f.label}</div>
                  <div className="text-gray-500 text-xs">{f.description}</div>
                </td>
                <td className="p-3 text-center">
                  <input
                    type="checkbox"
                    checked={f.enabled_for_free}
                    onChange={(e) =>
                      update.mutate({ name: f.name, patch: { enabled_for_free: e.target.checked } })
                    }
                  />
                </td>
                <td className="p-3 text-center">
                  <input
                    type="checkbox"
                    checked={f.enabled_for_pro}
                    onChange={(e) =>
                      update.mutate({ name: f.name, patch: { enabled_for_pro: e.target.checked } })
                    }
                  />
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {update.isError && (
        <p className="text-sm text-red-600">{(update.error as Error).message}</p>
      )}
    </div>
  );
}

// ---------------------------------------------------------------------------
// Monitoring tab
// ---------------------------------------------------------------------------

const OUTCOME_STYLES: Record<string, { label: string; className: string; dot: string }> = {
  missing: { label: "Missing", className: "bg-red-50 text-red-700 border-red-200", dot: "bg-red-500" },
  partial: { label: "Partial", className: "bg-amber-50 text-amber-700 border-amber-200", dot: "bg-amber-500" },
  evidence_found: { label: "Evidence found", className: "bg-green-50 text-green-700 border-green-200", dot: "bg-green-500" },
  not_evaluable: { label: "Not evaluable", className: "bg-gray-50 text-gray-600 border-gray-200", dot: "bg-gray-400" },
  not_triggered: { label: "Not triggered", className: "bg-gray-50 text-gray-600 border-gray-200", dot: "bg-gray-400" },
};

function outcomeStyle(outcome: string) {
  return (
    OUTCOME_STYLES[outcome] ?? {
      label: outcome.replace(/_/g, " "),
      className: "bg-gray-50 text-gray-600 border-gray-200",
      dot: "bg-gray-400",
    }
  );
}

/** Maps an audit action string to an icon + human-readable verb + colour tint. */
function auditActionMeta(action: string): { icon: LucideIcon; label: string; tint: string } {
  switch (action) {
    case "user.created": return { icon: UserPlus, label: "created a user", tint: "bg-green-50 text-green-600" };
    case "user.updated": return { icon: UserCog, label: "updated a user", tint: "bg-blue-50 text-blue-600" };
    case "user.deleted": return { icon: UserMinus, label: "deleted a user", tint: "bg-red-50 text-red-600" };
    case "user.password_changed": return { icon: KeyRound, label: "changed a password", tint: "bg-amber-50 text-amber-600" };
    case "feature.updated": return { icon: ToggleRight, label: "updated a feature flag", tint: "bg-purple-50 text-purple-600" };
    case "project.plan_updated": return { icon: CreditCard, label: "changed a project plan", tint: "bg-blue-50 text-blue-600" };
    case "project.deleted": return { icon: FolderMinus, label: "deleted a project", tint: "bg-red-50 text-red-600" };
    case "scan.deleted": return { icon: Trash2, label: "deleted a scan", tint: "bg-red-50 text-red-600" };
    default: return { icon: Activity, label: action, tint: "bg-gray-100 text-gray-500" };
  }
}

/** Parses the stored JSON details blob into readable "key: value" chips. */
function parseAuditDetails(details: string | null): [string, string][] {
  if (!details) return [];
  try {
    const obj = JSON.parse(details) as Record<string, unknown>;
    return Object.entries(obj).map(([k, v]) => [k.replace(/_/g, " "), String(v)]);
  } catch {
    return [["details", details]];
  }
}

function relativeTime(iso: string): string {
  const diff = Date.now() - new Date(iso).getTime();
  const s = Math.round(diff / 1000);
  if (s < 60) return "just now";
  const m = Math.round(s / 60);
  if (m < 60) return `${m}m ago`;
  const h = Math.round(m / 60);
  if (h < 24) return `${h}h ago`;
  const d = Math.round(h / 24);
  if (d < 30) return `${d}d ago`;
  return new Date(iso).toLocaleDateString();
}

interface PendingGroup {
  scanId: string;
  projectName: string;
  controls: PendingReviewRead[];
}

function PendingReviews({ data, isError }: { data?: PendingReviewRead[]; isError: boolean }) {
  const [search, setSearch] = useState("");

  const groups = useMemo<PendingGroup[]>(() => {
    const map = new Map<string, PendingGroup>();
    (data ?? []).forEach((x) => {
      const g = map.get(x.scan_id) ?? { scanId: x.scan_id, projectName: x.project_name, controls: [] };
      g.controls.push(x);
      map.set(x.scan_id, g);
    });
    return [...map.values()].sort((a, b) => b.controls.length - a.controls.length);
  }, [data]);

  const filteredGroups = useMemo(() => {
    const q = search.trim().toLowerCase();
    if (!q) return groups;
    return groups
      .map((g) => ({
        ...g,
        controls: g.projectName.toLowerCase().includes(q)
          ? g.controls
          : g.controls.filter(
              (c) =>
                c.control_id.toLowerCase().includes(q) ||
                outcomeStyle(c.outcome).label.toLowerCase().includes(q)
            ),
      }))
      .filter((g) => g.controls.length > 0);
  }, [groups, search]);

  return (
    <section>
      <div className="flex mb-3">
        <label className="relative w-full sm:max-w-sm">
          <span className="sr-only">Search pending reviews</span>
          <Search size={15} className="absolute left-3 top-1/2 -translate-y-1/2 text-gray-400" />
          <input
            type="search"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Search by project, control ID, or outcome"
            className="w-full border rounded-xl pl-9 pr-4 py-2 text-sm text-gray-900 bg-white"
          />
        </label>
      </div>

      {isError ? (
        <p className="text-sm text-red-600">Failed to load pending reviews.</p>
      ) : filteredGroups.length === 0 ? (
        <div className="bg-white border rounded-2xl p-8 text-center text-sm text-gray-500">
          {search.trim()
            ? `No pending reviews match "${search.trim()}".`
            : "No controls are waiting for review. All caught up."}
        </div>
      ) : (
        <div className="grid gap-3 sm:grid-cols-2">
          {filteredGroups.map((g) => (
            <a
              key={g.scanId}
              href={`/report/${g.scanId}`}
              className="group bg-white border rounded-2xl p-4 hover:border-indigo-300 hover:shadow-sm transition"
            >
              <div className="flex items-center justify-between gap-2 mb-3">
                <span className="font-medium text-gray-900 truncate">{g.projectName}</span>
                <span className="shrink-0 inline-flex items-center gap-1 text-xs text-indigo-600 font-medium opacity-0 group-hover:opacity-100 transition">
                  Review <ExternalLink size={12} />
                </span>
              </div>
              <div className="flex flex-wrap gap-1.5">
                {g.controls.map((c) => {
                  const style = outcomeStyle(c.outcome);
                  return (
                    <span
                      key={c.control_id}
                      className={`inline-flex items-center gap-1.5 border rounded-full pl-2 pr-2.5 py-0.5 text-xs ${style.className}`}
                    >
                      <span className={`w-1.5 h-1.5 rounded-full ${style.dot}`} />
                      <span className="font-mono font-medium">{c.control_id}</span>
                      <span className="opacity-70">{style.label}</span>
                    </span>
                  );
                })}
              </div>
            </a>
          ))}
        </div>
      )}
    </section>
  );
}

function RecentScans() {
  const qc = useQueryClient();
  const [search, setSearch] = useState("");
  const [scanToDelete, setScanToDelete] = useState<AdminScanRead | null>(null);
  const scans = useQuery({ queryKey: ["admin-scans"], queryFn: apiClient.adminListScans });
  const deleteScan = useMutation({
    mutationFn: (id: string) => apiClient.adminDeleteScan(id),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["admin-scans"] });
      qc.invalidateQueries({ queryKey: ["admin-projects"] });
      setScanToDelete(null);
    },
  });

  const filtered = useMemo(() => {
    const q = search.trim().toLowerCase();
    const list = scans.data ?? [];
    if (!q) return list;
    return list.filter((s) =>
      [s.project_name, s.owner_email ?? "", s.status].some((v) => v.toLowerCase().includes(q))
    );
  }, [scans.data, search]);

  return (
    <section>
      <div className="flex mb-3">
        <label className="relative w-full sm:max-w-sm">
          <span className="sr-only">Search scans</span>
          <Search size={15} className="absolute left-3 top-1/2 -translate-y-1/2 text-gray-400" />
          <input
            type="search"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Search by project, owner, or status"
            className="w-full border rounded-xl pl-9 pr-4 py-2 text-sm text-gray-900 bg-white"
          />
        </label>
      </div>

      {scans.isError ? (
        <p className="text-sm text-red-600">Failed to load scans.</p>
      ) : (
        <div className="bg-white border rounded-2xl overflow-x-auto">
          <table className="w-full text-sm">
            <thead className="bg-gray-50 text-left text-xs uppercase tracking-wide text-gray-500">
              <tr>
                <th className="px-4 py-2.5 font-medium">Project</th>
                <th className="px-4 py-2.5 font-medium">Submitted by</th>
                <th className="px-4 py-2.5 font-medium">Status</th>
                <th className="px-4 py-2.5 font-medium">Started</th>
                <th className="px-4 py-2.5 font-medium text-right">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y">
              {filtered.slice(0, 100).map((x) => (
                <tr key={x.id} className="hover:bg-gray-50">
                  <td className="px-4 py-3 font-medium text-gray-900">{x.project_name}</td>
                  <td className="px-4 py-3 text-gray-500">{x.owner_email ?? "Unassigned"}</td>
                  <td className="px-4 py-3"><StatusBadge status={x.status} /></td>
                  <td className="px-4 py-3 text-gray-500" title={new Date(x.created_at).toLocaleString()}>
                    {relativeTime(x.created_at)}
                  </td>
                  <td className="px-4 py-3">
                    <div className="flex items-center justify-end gap-4">
                      <a className="font-medium text-indigo-600 hover:text-indigo-700" href={`/scan/${x.id}`}>
                        Open
                      </a>
                      <button
                        onClick={() => setScanToDelete(x)}
                        className="inline-flex items-center gap-1 font-medium text-red-600 hover:text-red-700"
                      >
                        <Trash2 size={14} /> Delete
                      </button>
                    </div>
                  </td>
                </tr>
              ))}
              {filtered.length === 0 && (
                <tr>
                  <td colSpan={5} className="px-4 py-8 text-center text-gray-500">
                    {search.trim() ? `No scans match "${search.trim()}".` : "No scans yet."}
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
      )}
      {deleteScan.isError && (
        <p className="mt-2 text-sm text-red-600">{(deleteScan.error as Error).message}</p>
      )}
      {scanToDelete && (
        <DeleteConfirmModal
          title="Delete scan"
          description={`Delete the scan of "${scanToDelete.project_name}" started ${new Date(scanToDelete.created_at).toLocaleString()}? This action cannot be undone.`}
          pending={deleteScan.isPending}
          onConfirm={() => deleteScan.mutate(scanToDelete.id)}
          onClose={() => setScanToDelete(null)}
        />
      )}
    </section>
  );
}

/** Capitalizes an auditActionMeta verb phrase for use as a filter option label. */
function actionFilterLabel(action: string): string {
  const { label } = auditActionMeta(action);
  return label.charAt(0).toUpperCase() + label.slice(1);
}

function AuditLog({
  data,
  isError,
  userEmail,
}: {
  data?: AdminAuditRead[];
  isError: boolean;
  userEmail: Record<string, string>;
}) {
  const [actionFilter, setActionFilter] = useState("all");

  const actionOptions = useMemo(() => {
    const seen = new Set<string>();
    (data ?? []).forEach((x) => seen.add(x.action));
    return [...seen].sort((a, b) => actionFilterLabel(a).localeCompare(actionFilterLabel(b)));
  }, [data]);

  const filtered = useMemo(() => {
    const list = data ?? [];
    return actionFilter === "all" ? list : list.filter((x) => x.action === actionFilter);
  }, [data, actionFilter]);

  return (
    <section>
      {(data?.length ?? 0) > 0 && (
        <div className="flex mb-3">
          <label className="relative w-full sm:w-64">
            <span className="sr-only">Filter by activity type</span>
            <select
              value={actionFilter}
              onChange={(e) => setActionFilter(e.target.value)}
              className="w-full border rounded-xl px-3 py-2 text-sm text-gray-900 bg-white"
            >
              <option value="all">All activity</option>
              {actionOptions.map((a) => (
                <option key={a} value={a}>
                  {actionFilterLabel(a)}
                </option>
              ))}
            </select>
          </label>
        </div>
      )}

      {isError ? (
        <p className="text-sm text-red-600">Failed to load audit log.</p>
      ) : (data?.length ?? 0) === 0 ? (
        <div className="bg-white border rounded-2xl p-8 text-center text-sm text-gray-500">
          No admin actions recorded yet.
        </div>
      ) : filtered.length === 0 ? (
        <div className="bg-white border rounded-2xl p-8 text-center text-sm text-gray-500">
          No actions of this type yet.
        </div>
      ) : (
        <div className="bg-white border rounded-2xl divide-y">
          {filtered.slice(0, 50).map((x) => {
            const meta = auditActionMeta(x.action);
            const Icon = meta.icon;
            const details = parseAuditDetails(x.details);
            const who = userEmail[x.admin_user_id] ?? "Unknown admin";
            return (
              <div key={x.id} className="flex items-start gap-3 px-4 py-3">
                <span className={`shrink-0 w-8 h-8 rounded-full flex items-center justify-center ${meta.tint}`}>
                  <Icon size={16} />
                </span>
                <div className="min-w-0 flex-1">
                  <p className="text-sm text-gray-900">
                    <span className="font-medium">{who}</span> {meta.label}
                  </p>
                  {details.length > 0 && (
                    <div className="mt-1 flex flex-wrap gap-1.5">
                      {details.map(([k, v]) => (
                        <span
                          key={k}
                          className="inline-flex items-center gap-1 rounded-md bg-gray-50 border border-gray-200 px-1.5 py-0.5 text-xs text-gray-600"
                        >
                          <span className="text-gray-400">{k}</span>
                          <span className="font-medium text-gray-700 truncate max-w-[16rem]">{v}</span>
                        </span>
                      ))}
                    </div>
                  )}
                </div>
                <span
                  className="shrink-0 text-xs text-gray-400"
                  title={new Date(x.created_at).toLocaleString()}
                >
                  {relativeTime(x.created_at)}
                </span>
              </div>
            );
          })}
        </div>
      )}
    </section>
  );
}

// ---------------------------------------------------------------------------
// Token Usage helpers
// ---------------------------------------------------------------------------

function _polarToCart(cx: number, cy: number, r: number, angleDeg: number) {
  const rad = (angleDeg - 90) * (Math.PI / 180);
  return { x: cx + r * Math.cos(rad), y: cy + r * Math.sin(rad) };
}

function _donutSlicePath(cx: number, cy: number, outerR: number, innerR: number, startDeg: number, endDeg: number): string {
  const end = Math.min(endDeg, startDeg + 359.9);
  const o1 = _polarToCart(cx, cy, outerR, startDeg);
  const o2 = _polarToCart(cx, cy, outerR, end);
  const i1 = _polarToCart(cx, cy, innerR, end);
  const i2 = _polarToCart(cx, cy, innerR, startDeg);
  const large = end - startDeg > 180 ? 1 : 0;
  return [
    `M ${o1.x.toFixed(3)} ${o1.y.toFixed(3)}`,
    `A ${outerR} ${outerR} 0 ${large} 1 ${o2.x.toFixed(3)} ${o2.y.toFixed(3)}`,
    `L ${i1.x.toFixed(3)} ${i1.y.toFixed(3)}`,
    `A ${innerR} ${innerR} 0 ${large} 0 ${i2.x.toFixed(3)} ${i2.y.toFixed(3)}`,
    "Z",
  ].join(" ");
}

const _MODEL_PALETTE: Record<string, string> = {
  "claude-haiku-4-5-20251001": "#6366f1",
  "claude-sonnet-4-6":         "#8b5cf6",
  "ollama":                    "#06b6d4",
  "gemini":                    "#f59e0b",
  "cache":                     "#d1d5db",
};
function _modelColor(model: string) { return _MODEL_PALETTE[model] ?? "#94a3b8"; }
function _modelLabel(model: string) {
  const m: Record<string, string> = {
    "claude-haiku-4-5-20251001": "Haiku 4.5",
    "claude-sonnet-4-6":         "Sonnet 4.6",
    "ollama": "Ollama",
    "gemini": "Gemini",
    "cache":  "Cache hit",
  };
  return m[model] ?? model;
}
function _fmtTokens(n: number) {
  if (n >= 1_000_000) return `${(n / 1_000_000).toFixed(2)}M`;
  if (n >= 1_000) return `${(n / 1_000).toFixed(1)}K`;
  return String(n);
}
function _fmtCost(usd: number) {
  if (usd >= 0.01) return `$${usd.toFixed(4)}`;
  if (usd > 0) return `$${usd.toFixed(6)}`;
  return "$0.00";
}
function _relDate(iso: string) {
  if (!iso) return "—";
  return new Date(iso).toLocaleDateString(undefined, { month: "short", day: "numeric", year: "numeric" });
}

function _StatTile({ label, value, sub }: { label: string; value: string; sub?: string }) {
  return (
    <div className="bg-white border rounded-2xl px-5 py-4">
      <p className="text-xs text-gray-500 font-medium uppercase tracking-wide">{label}</p>
      <p className="text-2xl font-bold text-gray-900 mt-1">{value}</p>
      {sub && <p className="text-xs text-gray-400 mt-0.5">{sub}</p>}
    </div>
  );
}

function _BarChart({ daily }: { daily: DailyUsage[] }) {
  const last30 = daily.slice(-30);
  if (last30.length === 0) {
    return <p className="text-sm text-gray-400 text-center py-8">No data yet</p>;
  }
  const maxCost = Math.max(...last30.map((d) => d.cost_usd), 1e-9);
  const W = 540;
  const chartH = 110;
  const totalH = 135;
  const gap = 2;
  const barW = Math.max(2, Math.floor(W / last30.length) - gap);
  const step = W / last30.length;

  return (
    <svg viewBox={`0 0 ${W} ${totalH}`} width="100%" className="overflow-visible">
      {last30.map((d, i) => {
        const barH = Math.max(2, (d.cost_usd / maxCost) * chartH);
        const x = i * step + (step - barW) / 2;
        const y = chartH - barH;
        const showLabel = last30.length <= 8 || i % Math.ceil(last30.length / 6) === 0;
        return (
          <g key={d.date}>
            <rect x={x} y={y} width={barW} height={barH} rx={2} fill="#6366f1" opacity={0.82}>
              <title>{d.date} — {_fmtCost(d.cost_usd)} ({_fmtTokens(d.input_tokens + d.output_tokens)} tokens, {d.total_calls} calls)</title>
            </rect>
            {showLabel && (
              <text x={x + barW / 2} y={totalH - 2} textAnchor="middle" fontSize={9} fill="#9ca3af">
                {d.date.slice(5)}
              </text>
            )}
          </g>
        );
      })}
      <line x1={0} y1={chartH} x2={W} y2={chartH} stroke="#e5e7eb" strokeWidth={1} />
    </svg>
  );
}

function _DonutChart({ modelTotals }: { modelTotals: TokenUsageStats["model_totals"] }) {
  const entries = Object.entries(modelTotals).filter(([, v]) => v.calls > 0);
  const totalCalls = entries.reduce((s, [, v]) => s + v.calls, 0);
  if (totalCalls === 0) {
    return <p className="text-sm text-gray-400 text-center py-8">No data yet</p>;
  }
  let cursor = 0;
  const slices = entries.map(([model, v]) => {
    const angle = (v.calls / totalCalls) * 360;
    const s = { model, calls: v.calls, start: cursor, end: cursor + angle };
    cursor += angle;
    return s;
  });
  const cx = 90, cy = 90, outerR = 72, innerR = 46;
  return (
    <div className="flex flex-col sm:flex-row items-center gap-5">
      <svg viewBox="0 0 180 180" width={150} height={150} className="shrink-0">
        {slices.map((s) => (
          <path
            key={s.model}
            d={_donutSlicePath(cx, cy, outerR, innerR, s.start, s.end)}
            fill={_modelColor(s.model)}
            stroke="white"
            strokeWidth={2}
          >
            <title>{_modelLabel(s.model)}: {s.calls} calls</title>
          </path>
        ))}
        <text x={cx} y={cy - 7} textAnchor="middle" fontSize={11} fill="#374151" fontWeight="600">
          {totalCalls}
        </text>
        <text x={cx} y={cy + 8} textAnchor="middle" fontSize={10} fill="#9ca3af">calls</text>
      </svg>
      <ul className="space-y-1.5 text-sm min-w-0 flex-1">
        {slices.map((s) => (
          <li key={s.model} className="flex items-center gap-2 min-w-0">
            <span className="w-2.5 h-2.5 rounded-full shrink-0" style={{ background: _modelColor(s.model) }} />
            <span className="text-gray-700 truncate">{_modelLabel(s.model)}</span>
            <span className="text-gray-400 text-xs ml-auto pl-2 shrink-0">{s.calls}</span>
          </li>
        ))}
      </ul>
    </div>
  );
}

function _DrillDownTable({ events }: { events: ScanTokenUsageEvent[] }) {
  if (events.length === 0) return <p className="text-sm text-gray-400 py-3 text-center">No LLM events recorded for this scan.</p>;
  const totalCost = events.reduce((s, e) => s + e.cost_usd, 0);
  return (
    <div className="overflow-x-auto rounded-xl border border-gray-100 bg-gray-50 mt-1">
      <table className="w-full text-xs">
        <thead>
          <tr className="text-gray-500 border-b border-gray-200">
            <th className="text-left px-3 py-2 font-semibold">Control</th>
            <th className="text-left px-3 py-2 font-semibold">Stage</th>
            <th className="text-left px-3 py-2 font-semibold">Kind</th>
            <th className="text-left px-3 py-2 font-semibold">Model</th>
            <th className="text-right px-3 py-2 font-semibold">In</th>
            <th className="text-right px-3 py-2 font-semibold">Out</th>
            <th className="text-center px-3 py-2 font-semibold">Cache</th>
            <th className="text-right px-3 py-2 font-semibold">Cost</th>
          </tr>
        </thead>
        <tbody>
          {events.map((e, i) => (
            <tr key={i} className="border-b border-gray-100 last:border-0 hover:bg-white">
              <td className="px-3 py-1.5 font-mono text-gray-700">{e.control_id}</td>
              <td className="px-3 py-1.5 text-gray-500">{e.stage}</td>
              <td className="px-3 py-1.5 text-gray-500">{e.prompt_kind}</td>
              <td className="px-3 py-1.5">
                <span className="inline-flex items-center gap-1">
                  <span className="w-2 h-2 rounded-full" style={{ background: _modelColor(e.model) }} />
                  {_modelLabel(e.model)}
                </span>
              </td>
              <td className="px-3 py-1.5 text-right tabular-nums text-gray-600">{_fmtTokens(e.input_tokens)}</td>
              <td className="px-3 py-1.5 text-right tabular-nums text-gray-600">{_fmtTokens(e.output_tokens)}</td>
              <td className="px-3 py-1.5 text-center">
                {e.cache_hit
                  ? <span className="text-green-600 font-semibold">✓</span>
                  : <span className="text-gray-300">—</span>}
              </td>
              <td className="px-3 py-1.5 text-right tabular-nums text-gray-700">{_fmtCost(e.cost_usd)}</td>
            </tr>
          ))}
          <tr className="bg-gray-100 font-semibold text-gray-700">
            <td colSpan={7} className="px-3 py-1.5 text-right">Total</td>
            <td className="px-3 py-1.5 text-right tabular-nums">{_fmtCost(totalCost)}</td>
          </tr>
        </tbody>
      </table>
    </div>
  );
}

function TokenUsage() {
  const [drillScanId, setDrillScanId] = useState<string | null>(null);
  const stats = useQuery({ queryKey: ["admin-token-usage"], queryFn: apiClient.adminTokenUsage });
  const drill = useQuery({
    queryKey: ["admin-token-drill", drillScanId],
    queryFn: () => apiClient.adminScanTokenUsage(drillScanId!),
    enabled: !!drillScanId,
  });

  if (stats.isLoading) {
    return <p className="text-sm text-gray-500 text-center py-12">Loading token usage…</p>;
  }
  if (stats.isError) {
    return <p className="text-sm text-red-600 text-center py-12">Failed to load token usage data.</p>;
  }

  const { totals, this_month, model_totals, daily_usage, per_scan } = stats.data!;

  return (
    <div className="space-y-5">
      {/* KPI tiles */}
      <div className="grid grid-cols-2 lg:grid-cols-4 gap-3">
        <_StatTile
          label="All-time tokens"
          value={_fmtTokens(totals.input_tokens + totals.output_tokens)}
          sub={`${_fmtTokens(totals.input_tokens)} in · ${_fmtTokens(totals.output_tokens)} out`}
        />
        <_StatTile
          label="All-time cost"
          value={_fmtCost(totals.cost_usd)}
          sub={`${totals.total_calls} LLM calls`}
        />
        <_StatTile
          label="This month"
          value={_fmtCost(this_month.cost_usd)}
          sub={`${_fmtTokens(this_month.input_tokens + this_month.output_tokens)} tokens`}
        />
        <_StatTile
          label="Cache hit rate"
          value={`${(totals.cache_hit_rate * 100).toFixed(1)}%`}
          sub={`${totals.cache_hits} of ${totals.total_calls} calls`}
        />
      </div>

      {/* Charts */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-4">
        <div className="lg:col-span-2 bg-white border rounded-2xl p-5">
          <p className="text-sm font-semibold text-gray-700 mb-3">Daily cost — last 30 days</p>
          <_BarChart daily={daily_usage} />
        </div>
        <div className="bg-white border rounded-2xl p-5">
          <p className="text-sm font-semibold text-gray-700 mb-3">Model distribution</p>
          <_DonutChart modelTotals={model_totals} />
        </div>
      </div>

      {/* Per-scan table */}
      <div className="bg-white border rounded-2xl overflow-hidden">
        <div className="px-5 py-3 border-b bg-gray-50">
          <p className="text-sm font-semibold text-gray-700">Per-scan breakdown</p>
        </div>
        {per_scan.length === 0 ? (
          <p className="text-sm text-gray-400 text-center py-8">No scans with LLM usage recorded yet.</p>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead>
                <tr className="text-gray-500 border-b text-xs">
                  <th className="text-left px-4 py-2.5 font-semibold">Project</th>
                  <th className="text-left px-4 py-2.5 font-semibold">Date</th>
                  <th className="text-right px-4 py-2.5 font-semibold">Input</th>
                  <th className="text-right px-4 py-2.5 font-semibold">Output</th>
                  <th className="text-right px-4 py-2.5 font-semibold">Cost</th>
                  <th className="text-right px-4 py-2.5 font-semibold">Calls</th>
                  <th className="text-right px-4 py-2.5 font-semibold">Cache hits</th>
                  <th className="px-4 py-2.5" />
                </tr>
              </thead>
              <tbody>
                {per_scan.map((s) => {
                  const isOpen = drillScanId === s.scan_id;
                  return (
                    <React.Fragment key={s.scan_id}>
                      <tr className={`border-b last:border-0 hover:bg-gray-50 ${isOpen ? "bg-indigo-50" : ""}`}>
                        <td className="px-4 py-2.5 font-medium text-gray-900 max-w-[12rem] truncate" title={s.project_name}>
                          {s.project_name}
                        </td>
                        <td className="px-4 py-2.5 text-gray-500 whitespace-nowrap">{_relDate(s.created_at)}</td>
                        <td className="px-4 py-2.5 text-right tabular-nums text-gray-600">{_fmtTokens(s.input_tokens)}</td>
                        <td className="px-4 py-2.5 text-right tabular-nums text-gray-600">{_fmtTokens(s.output_tokens)}</td>
                        <td className="px-4 py-2.5 text-right tabular-nums font-medium text-gray-800">{_fmtCost(s.cost_usd)}</td>
                        <td className="px-4 py-2.5 text-right tabular-nums text-gray-500">{s.total_calls}</td>
                        <td className="px-4 py-2.5 text-right tabular-nums text-green-600">{s.cache_hits}</td>
                        <td className="px-4 py-2.5 text-right">
                          <button
                            onClick={() => setDrillScanId(isOpen ? null : s.scan_id)}
                            className="text-xs text-indigo-600 hover:text-indigo-800 font-medium flex items-center gap-0.5 ml-auto"
                          >
                            {isOpen ? <ChevronDown size={13} /> : <ChevronRight size={13} />}
                            {isOpen ? "Hide" : "Details"}
                          </button>
                        </td>
                      </tr>
                      {isOpen && (
                        <tr className="border-b bg-indigo-50/40">
                          <td colSpan={8} className="px-6 pb-4 pt-1">
                            {drill.isLoading && <p className="text-xs text-gray-400 py-2">Loading…</p>}
                            {drill.isError && <p className="text-xs text-red-500 py-2">Failed to load events.</p>}
                            {drill.data && <_DrillDownTable events={drill.data} />}
                          </td>
                        </tr>
                      )}
                    </React.Fragment>
                  );
                })}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  );
}

// ---------------------------------------------------------------------------
// Monitoring (tab container)
// ---------------------------------------------------------------------------

const MONITORING_TABS = ["pending", "scans", "audit", "token_usage"] as const;
type MonitoringTab = (typeof MONITORING_TABS)[number];

function Monitoring() {
  const [subTab, setSubTab] = useState<MonitoringTab>("pending");
  const pending = useQuery({ queryKey: ["admin-pending"], queryFn: apiClient.adminPendingReviews });
  const scans = useQuery({ queryKey: ["admin-scans"], queryFn: apiClient.adminListScans });
  const audit = useQuery({ queryKey: ["admin-audit"], queryFn: apiClient.adminAudit });
  // Reuse the cached users list to resolve admin UUIDs in the audit log
  const users = useQuery({ queryKey: ["admin-users"], queryFn: apiClient.adminListUsers });

  const userEmail = useMemo(() => {
    const map: Record<string, string> = {};
    (users.data ?? []).forEach((u) => { map[u.id] = u.email; });
    return map;
  }, [users.data]);

  const tabLabel: Record<MonitoringTab, string> = {
    pending: "Pending reviews",
    scans: "Recent scans",
    audit: "Audit log",
    token_usage: "Token usage",
  };
  const tabCount: Record<MonitoringTab, number | null> = {
    pending: pending.data?.length ?? null,
    scans: scans.data?.length ?? null,
    audit: audit.data?.length ?? null,
    token_usage: null,
  };

  return (
    <div className="space-y-5">
      <div className="flex gap-1.5 border-b flex-wrap">
        {MONITORING_TABS.map((t) => (
          <button
            key={t}
            onClick={() => setSubTab(t)}
            className={`flex items-center gap-1.5 px-3.5 py-2 -mb-px text-sm font-medium border-b-2 transition ${
              subTab === t
                ? "border-indigo-600 text-indigo-600"
                : "border-transparent text-gray-500 hover:text-gray-900"
            }`}
          >
            {tabLabel[t]}
            {tabCount[t] !== null && (
              <span
                className={`inline-flex items-center justify-center min-w-5 h-5 px-1.5 rounded-full text-xs font-semibold ${
                  subTab === t ? "bg-indigo-100 text-indigo-700" : "bg-gray-100 text-gray-500"
                }`}
              >
                {tabCount[t]}
              </span>
            )}
          </button>
        ))}
      </div>

      {subTab === "pending" && <PendingReviews data={pending.data} isError={pending.isError} />}
      {subTab === "scans" && <RecentScans />}
      {subTab === "audit" && (
        <AuditLog data={audit.data} isError={audit.isError} userEmail={userEmail} />
      )}
      {subTab === "token_usage" && <TokenUsage />}
    </div>
  );
}

// ---------------------------------------------------------------------------
// Root
// ---------------------------------------------------------------------------

export default function AdminClient() {
  const [authVersion, setAuthVersion] = useState(0);
  const [tab, setTab] = useState<"users" | "projects" | "features" | "monitoring">("users");
  const [ready, setReady] = useState(false);

  useEffect(() => setReady(true), []);

  const token = ready ? sessionStorage.getItem("ethiksa_session") : null;

  const me = useQuery({
    queryKey: ["admin-me", authVersion],
    queryFn: apiClient.me,
    enabled: !!token,
    retry: false,
  });

  if (!ready) return null;

  // Token exists but query errored → session expired
  const sessionExpired = !!token && me.isError;

  if (!token || me.isError) {
    return (
      <LoginForm
        onLogin={() => setAuthVersion((v) => v + 1)}
        reason={sessionExpired ? "expired" : undefined}
      />
    );
  }

  if (me.isLoading) {
    return <p className="p-10 text-gray-500">Checking administrator access…</p>;
  }

  if (me.data?.role !== "admin") {
    return (
      <div className="max-w-lg mx-auto mt-16 bg-red-50 border border-red-200 rounded-2xl p-6">
        <h1 className="font-bold text-red-800">Access denied</h1>
        <p className="text-sm text-red-700 mt-1">This account is not an administrator.</p>
        <button
          onClick={() => {
            sessionStorage.removeItem("ethiksa_session");
            setAuthVersion((v) => v + 1);
          }}
          className="mt-4 underline text-sm"
        >
          Sign out
        </button>
      </div>
    );
  }

  const tabs = ["users", "projects", "features", "monitoring"] as const;

  return (
    <div className="max-w-6xl mx-auto py-8 px-4">
      <div className="flex items-start justify-between mb-7">
        <div>
          <h1 className="text-2xl font-bold text-gray-900">Admin Panel</h1>
          <p className="text-sm text-gray-500">Signed in as {me.data.email}</p>
        </div>
        <button
          onClick={async () => {
            await apiClient.logout();
            sessionStorage.removeItem("ethiksa_session");
            setAuthVersion((v) => v + 1);
          }}
          className="border rounded-lg px-3 py-2 text-sm"
        >
          Sign out
        </button>
      </div>

      <div className="flex gap-2 mb-5">
        {tabs.map((x) => (
          <button
            key={x}
            onClick={() => setTab(x)}
            className={`px-4 py-2 rounded-lg capitalize text-sm ${
              tab === x ? "bg-indigo-600 text-white" : "bg-white border text-gray-900"
            }`}
          >
            {x}
          </button>
        ))}
      </div>

      {tab === "users" && <Users current={me.data} />}
      {tab === "projects" && <Projects />}
      {tab === "features" && <Features />}
      {tab === "monitoring" && <Monitoring />}
    </div>
  );
}




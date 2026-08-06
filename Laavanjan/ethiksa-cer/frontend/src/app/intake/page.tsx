"use client";

import { useState } from "react";
import { useRouter } from "next/navigation";
import { useMutation, useQuery } from "@tanstack/react-query";
import { apiClient, type ProjectCreate, type ScanRead } from "@/lib/api";

type AssessmentValue = string | string[];
type AssessmentAnswers = Record<string, AssessmentValue>;

const GROUP_ORDER = [
  "Review Scope & System Overview",
  "AI Technology & Architecture",
  "Users & Impact",
  "Data & Privacy",
  "Deployment & Operations",
  "Governance & Assurance",
] as const;

type QuestionGroup = (typeof GROUP_ORDER)[number];

type AssessmentQuestion = {
  id: string;
  label: string;
  options: string[];
  multiple?: boolean;
  otherDetailKey?: string;
  group: QuestionGroup;
};

// Numeric badge shown per-question is parsed from its id (e.g. "q6_..." → 6)
// rather than array position, since grouping reorders the array but the
// original Q-numbers stay meaningful for cross-referencing.
function questionNumber(id: string): number {
  const match = id.match(/^q(\d+)_/);
  return match ? parseInt(match[1], 10) : 0;
}

const ASSESSMENT_QUESTIONS: AssessmentQuestion[] = [
  {
    id: "q1_domains",
    label: "Q1. Which domain(s) does your AI system operate in?",
    options: [
      "Environmental / Climate",
      "General Utility / Productivity",
      "Creative / Media / Art",
      "Healthcare / Medical",
      "Finance / Fintech",
      "Education",
      "Legal / Compliance",
      "Retail / E-commerce",
      "Government / Public Sector",
      "Security / Surveillance",
      "HR / Recruitment",
      "Transportation / Autonomous Systems",
      "Agriculture",
      "Manufacturing / Industrial",
      "Other",
    ],
    multiple: true,
    otherDetailKey: "q1_other_details",
    group: "Review Scope & System Overview",
  },
  {
    id: "q2_intended_users",
    label: "Q2. Who are the intended users of your system?",
    options: ["Children / Minors (under 18)", "Vulnerable Adults", "General Public", "Professionals", "Internal Employees Only"],
    multiple: true,
    group: "Users & Impact",
  },
  {
    id: "q3_deployment_model",
    label: "Q3. How will your system be deployed?",
    options: ["Regulated sector deployment", "Internal tool", "Pilot / limited trial", "API for restricted use", "Other"],
    otherDetailKey: "q3_other_details",
    group: "Deployment & Operations",
  },
  {
    id: "q4_rights_or_opportunities",
    label: "Q4. Does your system make or influence decisions that affect users' rights or opportunities?",
    options: ["Yes", "No"],
    group: "Users & Impact",
  },
  {
    id: "q5_data_processed",
    label: "Q5. What types of data does your system process?",
    options: ["Biometric data", "Health or financial data", "PII", "Special category data", "Children's data", "Other"],
    multiple: true,
    otherDetailKey: "q5_other_details",
    group: "Data & Privacy",
  },
  {
    id: "q6_primary_capability",
    label: "Q6. What is the primary capability of your AI system?",
    options: ["Autonomous / Prescriptive", "Diagnostic / Decision Support", "Predictive / Analytical", "Generative", "Descriptive"],
    group: "Review Scope & System Overview",
  },
  { id: "q7_human_oversight", label: "Q7. What level of human oversight exists?", options: ["Always", "Sometimes", "Never"], group: "Governance & Assurance" },
  { id: "q8_testing_completed", label: "Q8. What level of testing has been completed?", options: ["Fully tested", "Pilot tested", "No testing"], group: "Governance & Assurance" },
  { id: "q9_generative_capabilities", label: "Q9. Does your system include generative AI capabilities?", options: ["Yes", "No"], group: "AI Technology & Architecture" },
  { id: "q10_current_stage", label: "Q10. What is the current stage of your system?", options: ["Concept", "Prototype", "Pilot", "Production", "Post-deployment"], group: "Review Scope & System Overview" },
  { id: "q11_influence_behaviour", label: "Q11. Does your system attempt to influence user behaviour?", options: ["Yes", "No"], group: "Users & Impact" },
  { id: "q12_continuous_learning", label: "Q12. Does your system continuously learn or adapt after deployment?", options: ["Yes", "No"], group: "AI Technology & Architecture" },
  { id: "q13_external_dependencies", label: "Q13. Does your system rely on external APIs or third-party services?", options: ["Yes", "No"], group: "Deployment & Operations" },
  { id: "q14_certification_intent", label: "Q14. Do you intend to obtain formal certification or compliance documentation?", options: ["Yes", "No"], group: "Governance & Assurance" },
  { id: "q15_foundation_models", label: "Q15. Does your system use pre-trained or foundation models?", options: ["Yes", "No"], group: "AI Technology & Architecture" },
  { id: "q16_cross_country_processing", label: "Q16. Does your system transfer or process data across countries?", options: ["Yes", "No", "Unsure"], group: "Data & Privacy" },
  { id: "q17_synthetic_data", label: "Q17. Do you use synthetic or artificially generated data?", options: ["Yes", "No"], group: "Data & Privacy" },
  {
    id: "q18_deployment_location",
    label: "Q18. Where will your system be deployed?",
    options: ["EU / EEA", "UK", "US Federal", "US State laws", "South Africa", "China", "Global", "Internal only", "Other"],
    multiple: true,
    otherDetailKey: "q18_other_details",
    group: "Deployment & Operations",
  },
  { id: "q19_usage_scale", label: "Q19. What is the expected scale of system usage?", options: ["Small", "Medium", "Large", "Population-scale"], group: "Review Scope & System Overview" },
  { id: "q20_interpretability", label: "Q20. How interpretable is your model?", options: ["High", "Medium", "Low", "Unknown"], group: "AI Technology & Architecture" },
  { id: "q21_safety_time_sensitive", label: "Q21. Does your system operate in a safety-critical or time-sensitive environment?", options: ["Safety-critical", "Time-sensitive", "No"], group: "Users & Impact" },
  // Disabled for now — doesn't map to anything this app actually runs
  // (ethiksa-cer only performs the Code Ethics Reviewer flow).
  // {
  //   id: "q22_ethiksa_subsystems",
  //   label: "Q22. Which Ethiksa subsystems do you want to use for this assessment?",
  //   options: ["Dataset Ethics Analyzer", "Code Ethics Reviewer", "AI Design Reviewer", "AI Certifier"],
  //   multiple: true,
  //   group: "Review Scope & System Overview",
  // },
  { id: "q23_multiple_models", label: "Q23. Does your system use multiple AI models?", options: ["Single model", "2-3 models", "4+ models / agent system"], group: "AI Technology & Architecture" },
  { id: "q24_retention_deletion", label: "Q24. Do you support data retention limits and deletion?", options: ["Fully implemented", "Partial", "None", "Not applicable"], group: "Data & Privacy" },
];

function SectionCard({
  title,
  badge,
  children,
}: {
  title: string;
  badge?: React.ReactNode;
  children: React.ReactNode;
}) {
  return (
    <div className="bg-white rounded-lg border border-gray-200 shadow-sm overflow-hidden">
      <div className="px-5 py-3 bg-gray-50 border-b border-gray-200 flex items-center justify-between gap-3">
        <h2 className="text-sm font-semibold text-gray-700 uppercase tracking-wide">{title}</h2>
        {badge}
      </div>
      <div className="p-5">{children}</div>
    </div>
  );
}

function YesNoToggle({
  label,
  value,
  onChange,
}: {
  label: string;
  value: boolean;
  onChange: (v: boolean) => void;
}) {
  return (
    <div className="space-y-2">
      <p className="text-sm font-semibold text-gray-800">{label}</p>
      <div className="flex gap-2">
        {[
          { text: "Yes", v: true },
          { text: "No", v: false },
        ].map(({ text, v }) => (
          <button
            key={text}
            type="button"
            onClick={() => onChange(v)}
            className={`rounded-md border px-4 py-2 text-xs font-medium transition-colors ${
              value === v
                ? "border-blue-500 bg-blue-50 text-blue-700"
                : "border-gray-200 bg-white text-gray-700 hover:border-gray-300 hover:bg-gray-50"
            }`}
          >
            {text}
          </button>
        ))}
      </div>
    </div>
  );
}

// Fields below are no longer collected via their own checkboxes — they're
// derived from the corresponding assessment question so the same fact isn't
// asked twice through two different, unsynchronized UI elements.
type DerivedField =
  | "vulnerable_users"
  | "rights_affecting"
  | "regulated_sector"
  | "uses_genai"
  | "cross_border_transfer"
  | "jurisdiction"
  | "user_facing";

// Q2 (who uses it) and Q3 (how it's deployed) don't map to a clean yes/no on
// their own — e.g. "Professionals" alone doesn't say whether they're internal
// staff or external users. Rather than guess wrong on the ambiguous middle
// ground, this only resolves to "not public-facing" when BOTH signals clearly
// agree it's internal-only; every other case (including no answer) defaults
// to public-facing, so accessibility controls (ACC-02, ACC-04) are never
// silently skipped — same "raise, never lower" bias used elsewhere (S4).
function deriveUserFacing(q2: string[], q3: AssessmentValue | undefined): boolean {
  if (q2.includes("General Public")) return true;
  const usersAreInternalOnly = q2.length === 1 && q2[0] === "Internal Employees Only";
  const deploymentIsInternalTool = q3 === "Internal tool";
  if (usersAreInternalOnly && deploymentIsInternalTool) return false;
  return true;
}

function deriveRiskFlags(answers: AssessmentAnswers): Pick<ProjectCreate, DerivedField> {
  const q2 = Array.isArray(answers.q2_intended_users) ? (answers.q2_intended_users as string[]) : [];
  const q18 = Array.isArray(answers.q18_deployment_location) ? (answers.q18_deployment_location as string[]) : [];

  return {
    vulnerable_users: q2.includes("Children / Minors (under 18)") || q2.includes("Vulnerable Adults"),
    regulated_sector: answers.q3_deployment_model === "Regulated sector deployment",
    rights_affecting: answers.q4_rights_or_opportunities === "Yes",
    uses_genai: answers.q9_generative_capabilities === "Yes",
    cross_border_transfer: answers.q16_cross_country_processing === "Yes",
    jurisdiction: q18.length > 0 ? q18.join(", ") : undefined,
    user_facing: deriveUserFacing(q2, answers.q3_deployment_model),
  };
}

export default function IntakePage() {
  const router = useRouter();
  const { data: registryInfo } = useQuery({
    queryKey: ["registry-info"],
    queryFn: () => apiClient.getRegistryInfo(),
    staleTime: Infinity,
  });
  const [form, setForm] = useState<Omit<ProjectCreate, DerivedField>>({
    name: "",
    github_url: "",
    assurance_level: "ug",
    assessment_answers: {},
    uses_rel_ai: false,
  });
  const [error, setError] = useState<string | null>(null);
  // Holds the newly-created project ID while the cache consent dialog is open.
  const [pendingProjectId, setPendingProjectId] = useState<string | null>(null);

  const createProject = useMutation({
    mutationFn: (data: ProjectCreate) => apiClient.createProject(data),
  });

  const startScan = useMutation({
    mutationFn: ({ projectId, allowCache }: { projectId: string; allowCache: boolean }) =>
      apiClient.createScan(projectId, allowCache),
    onSuccess: (scan: ScanRead) => {
      router.push(`/scan/${scan.id}`);
    },
    onError: (err: unknown) => {
      setError(err instanceof Error ? err.message : "Failed to start scan");
      setPendingProjectId(null);
    },
  });

  // Step 1: form submit → create project → show consent dialog.
  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    try {
      const payload: ProjectCreate = {
        ...form,
        ...deriveRiskFlags((form.assessment_answers ?? {}) as AssessmentAnswers),
      };
      const project = await createProject.mutateAsync(payload);
      setPendingProjectId(project.id);
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "An unexpected error occurred");
    }
  };

  // Step 2: user answers the consent dialog → start scan with chosen flag.
  function handleCacheChoice(allowCache: boolean) {
    if (!pendingProjectId) return;
    startScan.mutate({ projectId: pendingProjectId, allowCache });
  }

  // Also disable the form while the dialog is open (project already created).
  const isLoading = createProject.isPending || startScan.isPending || !!pendingProjectId;

  const assessmentAnswers = (form.assessment_answers ?? {}) as AssessmentAnswers;

  const setAssessmentAnswer = (key: string, value: AssessmentValue) => {
    setForm({
      ...form,
      assessment_answers: {
        ...assessmentAnswers,
        [key]: value,
      },
    });
  };

  const toggleAssessmentOption = (question: AssessmentQuestion, option: string) => {
    if (question.multiple) {
      const selected = Array.isArray(assessmentAnswers[question.id])
        ? (assessmentAnswers[question.id] as string[])
        : [];
      const next = selected.includes(option)
        ? selected.filter((value) => value !== option)
        : [...selected, option];
      setAssessmentAnswer(question.id, next);
      return;
    }

    setAssessmentAnswer(question.id, option);
  };

  const isAssessmentOptionSelected = (question: AssessmentQuestion, option: string) => {
    const value = assessmentAnswers[question.id];
    return question.multiple ? Array.isArray(value) && value.includes(option) : value === option;
  };

  const isQuestionAnswered = (question: AssessmentQuestion) => {
    const value = assessmentAnswers[question.id];
    return question.multiple ? Array.isArray(value) && value.length > 0 : typeof value === "string" && value.length > 0;
  };

  const answeredCount = ASSESSMENT_QUESTIONS.filter(isQuestionAnswered).length;
  const totalQuestions = ASSESSMENT_QUESTIONS.length;

  const questionsByGroup = GROUP_ORDER.map((group) => ({
    group,
    questions: ASSESSMENT_QUESTIONS.filter((q) => q.group === group),
  })).filter((g) => g.questions.length > 0);

  return (
    <div className="max-w-3xl mx-auto pb-10">

      {/* Cache consent dialog — shown after project is created */}
      {pendingProjectId && (
        <div
          className="fixed inset-0 z-[9999] flex items-center justify-center bg-black/40 backdrop-blur-sm"
        >
          <div className="bg-white rounded-2xl shadow-xl border border-gray-200 p-6 max-w-md w-full mx-4">
            <h3 className="text-base font-semibold text-gray-900 mb-1">
              Keep scan results as cache?
            </h3>
            <p className="text-sm text-gray-600 mb-6">
              If you allow caching, future scans on this project will reuse results
              for files that have not changed — making those scans significantly faster.
              If you decline, this scan&apos;s results will not be stored as a cache
              source for future scans.
            </p>
            {startScan.isError && (
              <p className="text-xs text-red-600 mb-3">Failed to start scan. Please try again.</p>
            )}
            <div className="flex flex-col gap-2">
              <button
                disabled={startScan.isPending}
                onClick={() => handleCacheChoice(true)}
                className="w-full px-4 py-2.5 bg-indigo-600 text-white text-sm font-semibold rounded-xl hover:bg-indigo-700 disabled:opacity-50 transition-colors"
              >
                {startScan.isPending ? "Starting scan…" : "Yes — keep results as cache"}
              </button>
              <button
                disabled={startScan.isPending}
                onClick={() => handleCacheChoice(false)}
                className="w-full px-4 py-2.5 bg-white border border-gray-200 text-gray-700 text-sm font-semibold rounded-xl hover:bg-gray-50 disabled:opacity-50 transition-colors"
              >
                No — run without caching
              </button>
            </div>
          </div>
        </div>
      )}
      {/* Header */}
      <div className="mb-6">
        <h1 className="text-2xl font-bold text-gray-900">Project Intake</h1>
        <p className="text-gray-500 mt-1 text-sm">
          Submit an AI system repository for an ethics review against the AIGAP control registry.
        </p>
      </div>

      <form onSubmit={handleSubmit} className="space-y-5">

        {/* ── Section 1: Project Details ── */}
        <SectionCard title="Project Details">
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
            <div className="sm:col-span-2">
              <label className="block text-sm font-medium text-gray-700 mb-1">
                Project Name <span className="text-red-500">*</span>
              </label>
              <input
                type="text"
                required
                value={form.name}
                onChange={(e) => setForm({ ...form, name: e.target.value })}
                placeholder="My AI System"
                className="w-full px-3 py-2 border border-gray-300 rounded-md focus:outline-none focus:ring-2 focus:ring-blue-500 text-gray-900 text-sm"
              />
            </div>

            <div className="sm:col-span-2">
              <label className="block text-sm font-medium text-gray-700 mb-1">
                GitHub Repository URL
              </label>
              <input
                type="url"
                value={form.github_url ?? ""}
                onChange={(e) => setForm({ ...form, github_url: e.target.value || undefined })}
                placeholder="https://github.com/org/repo"
                className="w-full px-3 py-2 border border-gray-300 rounded-md focus:outline-none focus:ring-2 focus:ring-blue-500 text-gray-900 text-sm"
              />
            </div>

            <div>
              <label className="block text-sm font-medium text-gray-700 mb-1">
                Assurance Level <span className="text-red-500">*</span>
              </label>
              <select
                value={form.assurance_level}
                onChange={(e) => setForm({ ...form, assurance_level: e.target.value })}
                className="w-full px-3 py-2 border border-gray-300 rounded-md focus:outline-none focus:ring-2 focus:ring-blue-500 text-gray-900 text-sm"
              >
                <option value="ug">UG — Undergraduate (Tier 1 only)</option>
                <option value="pg">PG — Postgraduate (Tier 1–2)</option>
                <option value="capstone">Capstone (All tiers · vulnerable / rights-affecting)</option>
                <option value="industrial">Industrial (All tiers · regulated — highest scrutiny)</option>
              </select>
            </div>

            <div>
              <label className="block text-sm font-medium text-gray-700 mb-1">
                Registry Version
              </label>
              <div className="w-full px-3 py-2 border border-gray-200 rounded-md bg-gray-50 text-gray-500 text-sm">
                {registryInfo?.version ?? "…"}
              </div>
              <p className="mt-1 text-xs text-gray-400">
                Set by the server — every project is reviewed against the currently loaded control registry.
              </p>
            </div>
          </div>
        </SectionCard>

        {/* ── Section 2: New Review Assessment Questions (grouped) ── */}
        <div className="flex items-center justify-between gap-4">
          <p className="text-xs font-medium text-gray-500">
            {answeredCount} of {totalQuestions} answered overall
          </p>
          <div className="w-40 h-1.5 bg-gray-100 rounded-full overflow-hidden shrink-0">
            <div
              className="h-full bg-blue-500 transition-all"
              style={{ width: `${(answeredCount / totalQuestions) * 100}%` }}
            />
          </div>
        </div>

        {questionsByGroup.map(({ group, questions }) => {
          const groupAnswered = questions.filter(isQuestionAnswered).length;
          return (
            <SectionCard
              key={group}
              title={group}
              badge={
                <span className="text-[11px] font-medium text-gray-400 shrink-0">
                  {groupAnswered} of {questions.length}
                </span>
              }
            >
              {group === "AI Technology & Architecture" && (
                <div className="pb-4 mb-4 border-b border-gray-100">
                  <YesNoToggle
                    label="Does your system use reliability / classical AI (e.g. TensorFlow, scikit-learn, XGBoost) in safety-critical roles?"
                    value={form.uses_rel_ai}
                    onChange={(v) => setForm({ ...form, uses_rel_ai: v })}
                  />
                </div>
              )}
              <div className="divide-y divide-gray-100">
                {questions.map((question) => {
                  const showOtherDetails =
                    question.otherDetailKey && isAssessmentOptionSelected(question, "Other");
                  const answered = isQuestionAnswered(question);

                  return (
                    <div key={question.id} className="flex items-start gap-3 py-4 first:pt-0 last:pb-0">
                      <span
                        className={`shrink-0 mt-0.5 flex items-center justify-center w-6 h-6 rounded-full text-[11px] font-semibold transition-colors ${
                          answered ? "bg-blue-500 text-white" : "bg-gray-100 text-gray-400"
                        }`}
                      >
                        {questionNumber(question.id)}
                      </span>
                      <div className="flex-1 min-w-0 space-y-2">
                        <p className="text-sm font-semibold text-gray-800">
                          {question.label.replace(/^Q\d+\.\s*/, "")}
                        </p>
                        <div className="flex flex-wrap gap-2">
                          {question.options.map((option) => {
                            const selected = isAssessmentOptionSelected(question, option);
                            return (
                              <button
                                key={option}
                                type="button"
                                onClick={() => toggleAssessmentOption(question, option)}
                                className={`rounded-md border px-3 py-2 text-xs font-medium transition-colors ${
                                  selected
                                    ? "border-blue-500 bg-blue-50 text-blue-700"
                                    : "border-gray-200 bg-white text-gray-700 hover:border-gray-300 hover:bg-gray-50"
                                }`}
                              >
                                {option}
                              </button>
                            );
                          })}
                        </div>
                        {showOtherDetails && (
                          <input
                            type="text"
                            value={String(assessmentAnswers[question.otherDetailKey!] ?? "")}
                            onChange={(e) => setAssessmentAnswer(question.otherDetailKey!, e.target.value)}
                            placeholder="Please specify other details"
                            className="w-full px-3 py-2 border border-gray-300 rounded-md focus:outline-none focus:ring-2 focus:ring-blue-500 text-gray-900 text-sm"
                          />
                        )}
                      </div>
                    </div>
                  );
                })}
              </div>
            </SectionCard>
          );
        })}

        {/* Error */}
        {error && (
          <div className="p-3 bg-red-50 border border-red-200 rounded-md text-red-700 text-sm">
            {error}
          </div>
        )}

        {/* Submit */}
        <button
          type="submit"
          disabled={isLoading}
          className="w-full py-3 px-4 bg-blue-600 text-white font-semibold rounded-lg hover:bg-blue-700 disabled:opacity-50 disabled:cursor-not-allowed transition-colors text-sm"
        >
          {isLoading ? "Starting scan…" : "Start Ethics Review"}
        </button>
      </form>
    </div>
  );
}

import { useParams, useNavigate } from "react-router-dom";
import { AppLayout } from "@/components/layout/AppLayout";
import { ProjectSidebar } from "@/components/layout/ProjectSidebar";
import { Button } from "@/components/ui/button";
import {
  Loader2,
  TrendingUp,
  AlertCircle,
  CheckCircle,
  Info,
  Check,
  X,
} from "lucide-react";
import { useProject, useBenchmarks, useDecisionSupport } from "@/hooks/useProjects";
import { useState, useMemo, useCallback } from "react";
import type {
  PubMedArticle,
  ClinicalTrialEntry,
  DecisionSupportOverrides,
  RiskDimensionScore,
  PhaseComparison,
} from "@/lib/api";

// ── Debounce helper ──────────────────────────────────────────────────────

function useDebounce<T>(value: T, delay: number): T {
  const [debounced, setDebounced] = useState(value);
  useMemo(() => {
    const timer = setTimeout(() => setDebounced(value), delay);
    return () => clearTimeout(timer);
  }, [value, delay]);
  return debounced;
}

// ── Sub-components ───────────────────────────────────────────────────────

function KPICard({
  icon,
  iconBgColor,
  label,
  value,
  suffix,
  subtitle,
}: {
  icon: React.ReactNode;
  iconBgColor: string;
  label: string;
  value: number | null;
  suffix?: string;
  subtitle: string;
}) {
  return (
    <div className="bg-white rounded-xl border border-gray-200 p-5">
      <div className="flex items-start justify-between">
        <div className={`p-2.5 rounded-lg ${iconBgColor}`}>{icon}</div>
      </div>
      <div className="mt-4">
        <p className="text-sm text-gray-500">{label}</p>
        <p className="text-3xl font-bold text-gray-900 mt-1">
          {value !== null && value !== undefined ? `${Math.round(value)}${suffix || ""}` : "—"}
        </p>
        <p className="text-xs text-gray-400 mt-1">{subtitle}</p>
      </div>
    </div>
  );
}

function RiskProgressBar({
  area,
  score,
  confidence,
}: {
  area: string;
  score: number;
  confidence?: number;
}) {
  const getColor = (score: number) => {
    if (score <= 30) return "bg-green-500";
    if (score <= 50) return "bg-amber-500";
    return "bg-red-500";
  };

  return (
    <div className="space-y-2">
      <div className="flex justify-between items-center">
        <span className="text-sm text-gray-700 capitalize">{area}</span>
        <div className="flex items-center gap-2">
          <span className="text-sm font-medium text-gray-900">{Math.round(score)}</span>
          {confidence !== undefined && (
            <span className="text-xs text-gray-400">({Math.round(confidence * 100)}% conf.)</span>
          )}
        </div>
      </div>
      <div className="w-full bg-gray-100 rounded-full h-2.5">
        <div
          className={`h-2.5 rounded-full ${getColor(score)}`}
          style={{ width: `${Math.min(score, 100)}%` }}
        />
      </div>
    </div>
  );
}

function BayesianSlider({
  label,
  value,
  description,
  onChange,
}: {
  label: string;
  value: number;
  description: string;
  onChange: (value: number) => void;
}) {
  return (
    <div className="space-y-2">
      <div className="flex justify-between items-center">
        <span className="text-sm font-medium text-gray-700">{label}</span>
        <span className="text-sm font-semibold text-blue-600">{value}%</span>
      </div>
      <input
        type="range"
        min="0"
        max="100"
        value={value}
        onChange={(e) => onChange(parseInt(e.target.value))}
        className="w-full h-2 bg-gray-200 rounded-lg appearance-none cursor-pointer slider"
        style={{
          background: `linear-gradient(to right, #3b82f6 0%, #3b82f6 ${value}%, #e5e7eb ${value}%, #e5e7eb 100%)`,
        }}
      />
      <p className="text-xs text-gray-400">{description}</p>
    </div>
  );
}

function PhaseSuccessChart({ data }: { data: PhaseComparison[] }) {
  return (
    <div className="bg-white rounded-xl border border-gray-200 p-5">
      <div className="flex items-start justify-between mb-4">
        <div>
          <h3 className="font-semibold text-gray-900">Phase Success Rates</h3>
          <p className="text-sm text-gray-500">vs. Industry benchmark</p>
        </div>
        <button className="text-gray-400 hover:text-gray-600">
          <Info className="w-4 h-4" />
        </button>
      </div>
      <div className="space-y-4">
        {data.map((item) => (
          <div key={item.phase} className="space-y-1">
            <div className="flex justify-between items-center text-sm">
              <span className="text-gray-600">{item.phase}</span>
              <div className="flex gap-4">
                <span className="text-blue-600 font-medium">
                  {Math.round(item.project_rate)}%
                </span>
                <span className="text-gray-400">
                  ({Math.round(item.industry_benchmark)}% avg)
                </span>
              </div>
            </div>
            <div className="relative w-full bg-gray-100 rounded-full h-3">
              <div
                className="absolute top-0 left-0 h-3 rounded-full bg-blue-500"
                style={{ width: `${Math.min(item.project_rate, 100)}%` }}
              />
              <div
                className="absolute top-0 h-3 w-0.5 bg-gray-400"
                style={{ left: `${Math.min(item.industry_benchmark, 100)}%` }}
              />
            </div>
          </div>
        ))}
      </div>
      <div className="flex items-center gap-4 mt-4 pt-4 border-t border-gray-100">
        <div className="flex items-center gap-2">
          <div className="w-3 h-3 rounded-full bg-blue-500" />
          <span className="text-xs text-gray-500">Your asset</span>
        </div>
        <div className="flex items-center gap-2">
          <div className="w-3 h-0.5 bg-gray-400" />
          <span className="text-xs text-gray-500">Industry benchmark</span>
        </div>
      </div>
    </div>
  );
}

function POSForecastChart({
  phasePos,
}: {
  phasePos: Record<string, number>;
}) {
  const entries = Object.entries(phasePos);
  if (entries.length === 0) return null;

  return (
    <div className="bg-white rounded-xl border border-gray-200 p-5">
      <div className="flex items-start justify-between mb-4">
        <div>
          <h3 className="font-semibold text-gray-900">POS by Phase Transition</h3>
          <p className="text-sm text-gray-500">
            Bayesian-adjusted probability at each gate
          </p>
        </div>
        <button className="text-gray-400 hover:text-gray-600">
          <Info className="w-4 h-4" />
        </button>
      </div>
      <div className="space-y-3">
        {entries.map(([label, pct]) => (
          <div key={label} className="flex items-center gap-3">
            <span className="text-sm text-gray-600 w-40 shrink-0">{label}</span>
            <div className="flex-1 bg-gray-100 rounded-full h-5 relative">
              <div
                className="h-5 rounded-full bg-gradient-to-r from-blue-400 to-blue-600 flex items-center justify-end pr-2"
                style={{ width: `${Math.min(pct, 100)}%` }}
              >
                <span className="text-xs font-semibold text-white">
                  {Math.round(pct)}%
                </span>
              </div>
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}

const MILESTONE_LABELS: Record<string, string> = {
  pre_ind_meeting: "Pre-IND Meeting",
  ind_cleared: "IND Cleared",
  fast_track: "Fast Track",
  orphan_drug: "Orphan Drug",
  breakthrough_therapy: "Breakthrough Therapy",
  eop2_meeting: "End of Phase 2",
  pivotal_aligned: "Pivotal Aligned",
  cmc_validation: "CMC Validation",
  nda_bla_prep: "NDA/BLA Prep",
};

function RegulatoryMilestones({
  milestones,
}: {
  milestones: Record<string, boolean>;
}) {
  return (
    <div className="bg-white rounded-xl border border-gray-200 p-5">
      <h3 className="font-semibold text-gray-900 mb-1">
        Regulatory Milestones
      </h3>
      <p className="text-sm text-gray-500 mb-4">
        Key milestones detected from documents
      </p>
      <div className="grid grid-cols-2 sm:grid-cols-3 gap-3">
        {Object.entries(milestones).map(([key, achieved]) => (
          <div
            key={key}
            className={`flex items-center gap-2 p-2 rounded-lg text-sm ${
              achieved
                ? "bg-green-50 text-green-700"
                : "bg-gray-50 text-gray-400"
            }`}
          >
            {achieved ? (
              <Check className="w-4 h-4 shrink-0" />
            ) : (
              <X className="w-4 h-4 shrink-0" />
            )}
            <span>{MILESTONE_LABELS[key] || key}</span>
          </div>
        ))}
      </div>
    </div>
  );
}

function ExplainabilitySection({
  topPositive,
  topNegative,
}: {
  topPositive: string[];
  topNegative: string[];
}) {
  if (topPositive.length === 0 && topNegative.length === 0) return null;

  return (
    <div className="bg-white rounded-xl border border-gray-200 p-5">
      <h3 className="font-semibold text-gray-900 mb-1">Key Drivers</h3>
      <p className="text-sm text-gray-500 mb-4">
        Factors influencing probability of success
      </p>
      <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
        {topPositive.length > 0 && (
          <div>
            <h4 className="text-sm font-medium text-green-700 mb-2">
              Positive Signals
            </h4>
            <ul className="space-y-1.5">
              {topPositive.map((item, i) => (
                <li key={i} className="flex items-start gap-2 text-sm text-gray-700">
                  <TrendingUp className="w-4 h-4 text-green-500 mt-0.5 shrink-0" />
                  {item}
                </li>
              ))}
            </ul>
          </div>
        )}
        {topNegative.length > 0 && (
          <div>
            <h4 className="text-sm font-medium text-red-700 mb-2">
              Risk Signals
            </h4>
            <ul className="space-y-1.5">
              {topNegative.map((item, i) => (
                <li key={i} className="flex items-start gap-2 text-sm text-gray-700">
                  <AlertCircle className="w-4 h-4 text-red-500 mt-0.5 shrink-0" />
                  {item}
                </li>
              ))}
            </ul>
          </div>
        )}
      </div>
    </div>
  );
}

// ── Main Page ────────────────────────────────────────────────────────────

export default function DecisionSupport() {
  const { projectId } = useParams<{ projectId: string }>();
  const navigate = useNavigate();
  const numericProjectId = projectId ? parseInt(projectId, 10) : 0;

  const { project, isLoading } = useProject(numericProjectId);
  const { benchmarks, isLoading: benchmarksLoading } = useBenchmarks(
    numericProjectId || null
  );

  // Slider state
  const [sliders, setSliders] = useState<DecisionSupportOverrides>({
    efficacy_confidence: 50,
    safety_confidence: 50,
    regulatory_confidence: 50,
    commercial_confidence: 50,
  });
  const debouncedSliders = useDebounce(sliders, 300);

  // Only pass non-default overrides
  const activeOverrides = useMemo(() => {
    const o: DecisionSupportOverrides = {};
    if (debouncedSliders.efficacy_confidence !== 50) o.efficacy_confidence = debouncedSliders.efficacy_confidence;
    if (debouncedSliders.safety_confidence !== 50) o.safety_confidence = debouncedSliders.safety_confidence;
    if (debouncedSliders.regulatory_confidence !== 50) o.regulatory_confidence = debouncedSliders.regulatory_confidence;
    if (debouncedSliders.commercial_confidence !== 50) o.commercial_confidence = debouncedSliders.commercial_confidence;
    return Object.keys(o).length > 0 ? o : undefined;
  }, [debouncedSliders]);

  const { decisionSupport, isLoading: dsLoading } = useDecisionSupport(
    numericProjectId || null,
    activeOverrides
  );

  const [expandedAbstracts, setExpandedAbstracts] = useState<Set<string>>(
    new Set()
  );

  const updateSlider = useCallback(
    (key: keyof DecisionSupportOverrides, value: number) => {
      setSliders((prev) => ({ ...prev, [key]: value }));
    },
    []
  );

  if (isLoading) {
    return (
      <AppLayout projectName="Loading...">
        <div className="flex items-center justify-center py-16">
          <Loader2 className="w-8 h-8 animate-spin text-muted-foreground" />
        </div>
      </AppLayout>
    );
  }

  if (!project) {
    return (
      <AppLayout projectName="Not Found">
        <div className="text-center py-16">
          <h2 className="text-xl font-semibold mb-2">Project not found</h2>
          <Button onClick={() => navigate("/projects")} variant="outline">
            Back to Projects
          </Button>
        </div>
      </AppLayout>
    );
  }

  const ds = decisionSupport;
  const hasData = ds && ds.status === "ready";

  return (
    <AppLayout projectName={project.name} projectId={numericProjectId}>
      <div className="flex gap-8">
        <ProjectSidebar />

        <div className="flex-1 max-w-5xl space-y-6">
          {/* Header */}
          <div>
            <h1 className="text-2xl font-bold text-gray-900">
              Decision Support
            </h1>
            <p className="text-gray-500 mt-1">
              Bayesian probability modeling and risk analysis from extracted
              documents
            </p>
          </div>

          {dsLoading && (
            <div className="flex items-center justify-center py-8">
              <Loader2 className="w-6 h-6 animate-spin text-gray-400" />
              <span className="ml-2 text-sm text-gray-500">
                Computing decision metrics...
              </span>
            </div>
          )}

          {ds && ds.status === "no_data" && !dsLoading && (
            <div className="bg-white rounded-xl border border-gray-200 p-8 text-center">
              <AlertCircle className="w-10 h-10 text-gray-300 mx-auto mb-3" />
              <h3 className="font-semibold text-gray-700 mb-1">
                No Data Available
              </h3>
              <p className="text-sm text-gray-500 max-w-md mx-auto">
                Upload documents and tag them with categories to generate
                decision support metrics. The engine computes probability of
                success, risk scores, and regulatory readiness from extracted
                insights.
              </p>
            </div>
          )}

          {hasData && (
            <>
              {/* Decision Summary Banner */}
              {ds.decision_summary && (
                <div className="bg-gradient-to-r from-blue-50 to-indigo-50 rounded-xl border border-blue-200 p-5">
                  <h3 className="font-semibold text-gray-900">
                    {ds.decision_summary.headline}
                  </h3>
                  <p className="text-sm text-gray-600 mt-1">
                    {ds.decision_summary.recommendation}
                  </p>
                  {ds.data_completeness !== null && (
                    <p className="text-xs text-gray-400 mt-2">
                      Data completeness: {Math.round(ds.data_completeness)}% of
                      categories covered
                    </p>
                  )}
                </div>
              )}

              {/* KPI Cards */}
              <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
                <KPICard
                  icon={<TrendingUp className="w-5 h-5 text-blue-600" />}
                  iconBgColor="bg-blue-100"
                  label="Probability of Success"
                  value={ds.probability_of_success?.overall_pos ?? null}
                  suffix="%"
                  subtitle="Computed from documents"
                />
                <KPICard
                  icon={<AlertCircle className="w-5 h-5 text-amber-600" />}
                  iconBgColor="bg-amber-100"
                  label="Overall Risk Score"
                  value={ds.overall_risk_score}
                  subtitle="Computed from documents"
                />
                <KPICard
                  icon={<CheckCircle className="w-5 h-5 text-green-600" />}
                  iconBgColor="bg-green-100"
                  label="Regulatory Readiness"
                  value={ds.regulatory_readiness}
                  suffix="%"
                  subtitle="Computed from documents"
                />
              </div>

              {/* Explainability */}
              {ds.decision_summary && (
                <ExplainabilitySection
                  topPositive={ds.decision_summary.top_positive}
                  topNegative={ds.decision_summary.top_negative}
                />
              )}

              {/* Charts Row */}
              <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
                {ds.probability_of_success && (
                  <POSForecastChart
                    phasePos={ds.probability_of_success.phase_pos}
                  />
                )}
                {ds.phase_comparison && ds.phase_comparison.length > 0 && (
                  <PhaseSuccessChart data={ds.phase_comparison} />
                )}
              </div>

              {/* Risk and Sliders Row */}
              <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
                {/* Risk by Functional Area */}
                <div className="bg-white rounded-xl border border-gray-200 p-5">
                  <div className="flex items-start justify-between mb-6">
                    <div>
                      <h3 className="font-semibold text-gray-900">
                        Risk by Functional Area
                      </h3>
                      <p className="text-sm text-gray-500">
                        Assessed risk scores (0-100)
                      </p>
                    </div>
                    <button className="text-gray-400 hover:text-gray-600">
                      <Info className="w-4 h-4" />
                    </button>
                  </div>
                  <div className="space-y-5">
                    {ds.risk_scores &&
                      ds.risk_scores.map((item: RiskDimensionScore) => (
                        <RiskProgressBar
                          key={item.dimension}
                          area={item.dimension}
                          score={item.score}
                          confidence={item.confidence}
                        />
                      ))}
                  </div>
                </div>

                {/* Bayesian Confidence Overrides */}
                <div className="bg-white rounded-xl border border-gray-200 p-5">
                  <div className="flex items-start justify-between mb-6">
                    <div>
                      <h3 className="font-semibold text-gray-900">
                        Bayesian Model Inputs
                      </h3>
                      <p className="text-sm text-gray-500">
                        Adjust confidence to recalculate POS
                      </p>
                    </div>
                    <button className="text-gray-400 hover:text-gray-600">
                      <Info className="w-4 h-4" />
                    </button>
                  </div>
                  <div className="space-y-6">
                    <BayesianSlider
                      label="Efficacy Confidence"
                      value={sliders.efficacy_confidence ?? 50}
                      description="Adjust based on your assessment of clinical efficacy data"
                      onChange={(v) => updateSlider("efficacy_confidence", v)}
                    />
                    <BayesianSlider
                      label="Safety Confidence"
                      value={sliders.safety_confidence ?? 50}
                      description="Adjust based on safety/tolerability profile"
                      onChange={(v) => updateSlider("safety_confidence", v)}
                    />
                    <BayesianSlider
                      label="Regulatory Confidence"
                      value={sliders.regulatory_confidence ?? 50}
                      description="Adjust based on regulatory pathway clarity"
                      onChange={(v) => updateSlider("regulatory_confidence", v)}
                    />
                    <BayesianSlider
                      label="Commercial Confidence"
                      value={sliders.commercial_confidence ?? 50}
                      description="Adjust based on commercial opportunity assessment"
                      onChange={(v) => updateSlider("commercial_confidence", v)}
                    />
                  </div>
                </div>
              </div>

              {/* Regulatory Milestones */}
              {ds.regulatory_milestones && (
                <RegulatoryMilestones milestones={ds.regulatory_milestones} />
              )}
            </>
          )}

          {/* ── NCBI Literature Benchmarks ─────────────────────────── */}
          <div className="bg-white rounded-xl border border-gray-200 p-5">
            <div className="flex items-start justify-between mb-4">
              <div>
                <h3 className="font-semibold text-gray-900">
                  NCBI Literature Benchmarks
                </h3>
                <p className="text-sm text-gray-500">
                  Related PubMed publications for competitive analysis
                </p>
              </div>
              <button className="text-gray-400 hover:text-gray-600">
                <Info className="w-4 h-4" />
              </button>
            </div>

            {benchmarksLoading ? (
              <div className="flex items-center justify-center py-8">
                <Loader2 className="w-6 h-6 animate-spin text-gray-400" />
                <span className="ml-2 text-sm text-gray-500">
                  Searching PubMed...
                </span>
              </div>
            ) : !benchmarks ||
              benchmarks.status === "no_molecule_data" ? (
              <div className="text-center py-8 text-sm text-gray-400">
                No molecule data available. Upload and tag documents to enable
                competitive benchmarking.
              </div>
            ) : benchmarks.pubmed_articles.length === 0 ? (
              <div className="text-center py-8 text-sm text-gray-400">
                No related PubMed articles found.
              </div>
            ) : (
              <div className="overflow-x-auto">
                <table className="w-full text-sm">
                  <thead>
                    <tr className="border-b border-gray-100">
                      <th className="text-left py-2 pr-3 font-medium text-gray-500">
                        Title
                      </th>
                      <th className="text-left py-2 pr-3 font-medium text-gray-500">
                        Journal
                      </th>
                      <th className="text-left py-2 pr-3 font-medium text-gray-500">
                        Year
                      </th>
                      <th className="text-left py-2 font-medium text-gray-500">
                        Link
                      </th>
                    </tr>
                  </thead>
                  <tbody>
                    {benchmarks.pubmed_articles.map(
                      (article: PubMedArticle) => (
                        <tr
                          key={article.pmid}
                          className="border-b border-gray-50"
                        >
                          <td className="py-2.5 pr-3">
                            <button
                              className="text-left text-gray-800 hover:text-blue-600 font-medium"
                              onClick={() =>
                                setExpandedAbstracts((prev) => {
                                  const next = new Set(prev);
                                  if (next.has(article.pmid))
                                    next.delete(article.pmid);
                                  else next.add(article.pmid);
                                  return next;
                                })
                              }
                            >
                              {article.title}
                            </button>
                            {expandedAbstracts.has(article.pmid) && (
                              <p className="mt-2 text-xs text-gray-500 leading-relaxed">
                                {article.abstract || "No abstract available."}
                              </p>
                            )}
                          </td>
                          <td className="py-2.5 pr-3 text-gray-600">
                            {article.journal}
                          </td>
                          <td className="py-2.5 pr-3 text-gray-600">
                            {article.year}
                          </td>
                          <td className="py-2.5">
                            {article.doi ? (
                              <a
                                href={`https://doi.org/${article.doi}`}
                                target="_blank"
                                rel="noopener noreferrer"
                                className="text-blue-600 hover:underline"
                              >
                                DOI
                              </a>
                            ) : (
                              <a
                                href={`https://pubmed.ncbi.nlm.nih.gov/${article.pmid}/`}
                                target="_blank"
                                rel="noopener noreferrer"
                                className="text-blue-600 hover:underline"
                              >
                                PubMed
                              </a>
                            )}
                          </td>
                        </tr>
                      )
                    )}
                  </tbody>
                </table>
              </div>
            )}
          </div>

          {/* ── Competitive Trial Landscape ─────────────────────────── */}
          <div className="bg-white rounded-xl border border-gray-200 p-5">
            <div className="flex items-start justify-between mb-4">
              <div>
                <h3 className="font-semibold text-gray-900">
                  Competitive Trial Landscape
                </h3>
                <p className="text-sm text-gray-500">
                  Related studies from ClinicalTrials.gov
                </p>
              </div>
              <button className="text-gray-400 hover:text-gray-600">
                <Info className="w-4 h-4" />
              </button>
            </div>

            {benchmarksLoading ? (
              <div className="flex items-center justify-center py-8">
                <Loader2 className="w-6 h-6 animate-spin text-gray-400" />
                <span className="ml-2 text-sm text-gray-500">
                  Searching ClinicalTrials.gov...
                </span>
              </div>
            ) : !benchmarks ||
              benchmarks.status === "no_molecule_data" ? (
              <div className="text-center py-8 text-sm text-gray-400">
                No molecule data available. Upload and tag documents to enable
                trial landscape analysis.
              </div>
            ) : benchmarks.clinical_trials.length === 0 ? (
              <div className="text-center py-8 text-sm text-gray-400">
                No related clinical trials found.
              </div>
            ) : (
              <div className="overflow-x-auto">
                <table className="w-full text-sm">
                  <thead>
                    <tr className="border-b border-gray-100">
                      <th className="text-left py-2 pr-3 font-medium text-gray-500">
                        NCT ID
                      </th>
                      <th className="text-left py-2 pr-3 font-medium text-gray-500">
                        Title
                      </th>
                      <th className="text-left py-2 pr-3 font-medium text-gray-500">
                        Phase
                      </th>
                      <th className="text-left py-2 pr-3 font-medium text-gray-500">
                        Status
                      </th>
                      <th className="text-left py-2 pr-3 font-medium text-gray-500">
                        Enrollment
                      </th>
                      <th className="text-left py-2 font-medium text-gray-500">
                        Sponsor
                      </th>
                    </tr>
                  </thead>
                  <tbody>
                    {benchmarks.clinical_trials.map(
                      (trial: ClinicalTrialEntry) => (
                        <tr
                          key={trial.nct_id}
                          className="border-b border-gray-50"
                        >
                          <td className="py-2.5 pr-3">
                            <a
                              href={`https://clinicaltrials.gov/study/${trial.nct_id}`}
                              target="_blank"
                              rel="noopener noreferrer"
                              className="text-blue-600 hover:underline font-medium"
                            >
                              {trial.nct_id}
                            </a>
                          </td>
                          <td className="py-2.5 pr-3 text-gray-800 max-w-xs truncate">
                            {trial.title}
                          </td>
                          <td className="py-2.5 pr-3 text-gray-600">
                            {trial.phase}
                          </td>
                          <td className="py-2.5 pr-3">
                            <span
                              className={`inline-block px-2 py-0.5 rounded-full text-xs font-medium ${
                                trial.status === "RECRUITING"
                                  ? "bg-green-100 text-green-700"
                                  : trial.status === "COMPLETED"
                                  ? "bg-blue-100 text-blue-700"
                                  : trial.status === "ACTIVE_NOT_RECRUITING"
                                  ? "bg-amber-100 text-amber-700"
                                  : "bg-gray-100 text-gray-700"
                              }`}
                            >
                              {trial.status.replace(/_/g, " ")}
                            </span>
                          </td>
                          <td className="py-2.5 pr-3 text-gray-600">
                            {trial.enrollment ?? "\u2014"}
                          </td>
                          <td className="py-2.5 text-gray-600 max-w-[150px] truncate">
                            {trial.sponsor}
                          </td>
                        </tr>
                      )
                    )}
                  </tbody>
                </table>
              </div>
            )}
          </div>
        </div>
      </div>
    </AppLayout>
  );
}

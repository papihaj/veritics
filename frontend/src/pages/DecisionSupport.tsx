import { useParams, useNavigate } from "react-router-dom";
import { AppLayout } from "@/components/layout/AppLayout";
import { ProjectSidebar } from "@/components/layout/ProjectSidebar";
import { Button } from "@/components/ui/button";
import {
  Loader2,
  ArrowLeft,
  TrendingUp,
  TrendingDown,
  AlertCircle,
  CheckCircle,
  Info,
} from "lucide-react";
import { useProject, useBenchmarks, useDecisionMetrics } from "@/hooks/useProjects";
import { useState } from "react";
import type { PubMedArticle, ClinicalTrialEntry } from "@/lib/api";

// Mock data for the decision support dashboard
const mockData = {
  probabilityOfSuccess: {
    value: 72,
    change: 4.2,
    trend: "up" as const,
    subtitle: "from last assessment",
  },
  overallRiskScore: {
    value: 42,
    change: -3.7,
    trend: "down" as const,
    subtitle: "from last week",
  },
  regulatoryReadiness: {
    value: 78,
    change: 11.3,
    trend: "up" as const,
    subtitle: "from last month",
  },
  riskByArea: [
    { area: "Clinical", score: 25, color: "bg-green-500" },
    { area: "CMC", score: 42, color: "bg-amber-500" },
    { area: "Regulatory", score: 18, color: "bg-green-500" },
    { area: "IP", score: 55, color: "bg-red-500" },
    { area: "Commercial", score: 32, color: "bg-amber-500" },
  ],
  bayesianInputs: [
    {
      id: "baseline",
      label: "Baseline Success Rate",
      value: 65,
      description: "Historical approval rates for similar assets",
    },
    {
      id: "dataQuality",
      label: "Phase III Data Quality",
      value: 70,
      description: "Strength of clinical efficacy and safety data",
    },
    {
      id: "regulatoryFit",
      label: "Regulatory Fit",
      value: 80,
      description: "Alignment with regulatory requirements",
    },
    {
      id: "marketAttractiveness",
      label: "Market Attractiveness",
      value: 75,
      description: "Commercial opportunity and competitive landscape",
    },
  ],
  phaseSuccessRates: [
    { phase: "Phase I", rate: 65, benchmark: 63 },
    { phase: "Phase II", rate: 45, benchmark: 31 },
    { phase: "Phase III", rate: 72, benchmark: 58 },
    { phase: "NDA/BLA", rate: 85, benchmark: 90 },
  ],
};

function KPICard({
  icon,
  iconBgColor,
  label,
  value,
  suffix,
  change,
  trend,
  subtitle,
}: {
  icon: React.ReactNode;
  iconBgColor: string;
  label: string;
  value: number;
  suffix?: string;
  change: number;
  trend: "up" | "down";
  subtitle: string;
}) {
  return (
    <div className="bg-white rounded-xl border border-gray-200 p-5">
      <div className="flex items-start justify-between">
        <div className={`p-2.5 rounded-lg ${iconBgColor}`}>{icon}</div>
        <div
          className={`flex items-center gap-1 text-sm font-medium ${
            trend === "up" ? "text-green-600" : "text-red-600"
          }`}
        >
          {trend === "up" ? (
            <TrendingUp className="w-4 h-4" />
          ) : (
            <TrendingDown className="w-4 h-4" />
          )}
          {change > 0 ? "+" : ""}
          {change}%
        </div>
      </div>
      <div className="mt-4">
        <p className="text-sm text-gray-500">{label}</p>
        <p className="text-3xl font-bold text-gray-900 mt-1">
          {value}
          {suffix}
        </p>
        <p className="text-xs text-gray-400 mt-1">{subtitle}</p>
      </div>
    </div>
  );
}

function RiskProgressBar({
  area,
  score,
  color,
}: {
  area: string;
  score: number;
  color: string;
}) {
  const getColor = (score: number) => {
    if (score <= 30) return "bg-green-500";
    if (score <= 50) return "bg-amber-500";
    return "bg-red-500";
  };

  return (
    <div className="space-y-2">
      <div className="flex justify-between items-center">
        <span className="text-sm text-gray-700">{area}</span>
        <span className="text-sm font-medium text-gray-900">{score}</span>
      </div>
      <div className="w-full bg-gray-100 rounded-full h-2.5">
        <div
          className={`h-2.5 rounded-full ${getColor(score)}`}
          style={{ width: `${score}%` }}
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

function ChartPlaceholder({
  title,
  subtitle,
}: {
  title: string;
  subtitle: string;
}) {
  return (
    <div className="bg-white rounded-xl border border-gray-200 p-5">
      <div className="flex items-start justify-between mb-4">
        <div>
          <h3 className="font-semibold text-gray-900">{title}</h3>
          <p className="text-sm text-gray-500">{subtitle}</p>
        </div>
        <button className="text-gray-400 hover:text-gray-600">
          <Info className="w-4 h-4" />
        </button>
      </div>
      <div className="h-64 bg-gray-50 rounded-lg flex items-center justify-center border border-dashed border-gray-200">
        <p className="text-sm text-gray-400">Chart visualization coming soon</p>
      </div>
    </div>
  );
}

function PhaseSuccessChart({
  data,
}: {
  data: { phase: string; rate: number; benchmark: number }[];
}) {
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
                <span className="text-blue-600 font-medium">{item.rate}%</span>
                <span className="text-gray-400">({item.benchmark}% avg)</span>
              </div>
            </div>
            <div className="relative w-full bg-gray-100 rounded-full h-3">
              <div
                className="absolute top-0 left-0 h-3 rounded-full bg-blue-500"
                style={{ width: `${item.rate}%` }}
              />
              <div
                className="absolute top-0 h-3 w-0.5 bg-gray-400"
                style={{ left: `${item.benchmark}%` }}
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

export default function DecisionSupport() {
  const { projectId } = useParams<{ projectId: string }>();
  const navigate = useNavigate();
  const numericProjectId = projectId ? parseInt(projectId, 10) : 0;

  const { project, isLoading } = useProject(numericProjectId);
  const { benchmarks, isLoading: benchmarksLoading } = useBenchmarks(numericProjectId || null);
  const { metrics, isLoading: metricsLoading } = useDecisionMetrics(numericProjectId || null);

  const [bayesianInputs, setBayesianInputs] = useState(mockData.bayesianInputs);
  const [expandedAbstracts, setExpandedAbstracts] = useState<Set<string>>(new Set());

  const updateBayesianInput = (id: string, value: number) => {
    setBayesianInputs((prev) =>
      prev.map((input) => (input.id === id ? { ...input, value } : input))
    );
  };

  // Calculate POS based on Bayesian inputs (simplified formula)
  const calculatedPOS = Math.round(
    bayesianInputs.reduce((acc, input) => acc + input.value, 0) /
      bayesianInputs.length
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

  return (
    <AppLayout projectName={project.name}>
      <div className="flex gap-8">
        {/* Left Navigation */}
        <ProjectSidebar />

        {/* Main Content */}
        <div className="flex-1 max-w-5xl space-y-6">
          {/* Header */}
          <div>
            <h1 className="text-2xl font-bold text-gray-900">
              Decision Support
            </h1>
            <p className="text-gray-500 mt-1">
              Real-time insights and probability modeling for strategic
              decisions
            </p>
          </div>

          {/* KPI Cards */}
          <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
            <KPICard
              icon={<TrendingUp className="w-5 h-5 text-blue-600" />}
              iconBgColor="bg-blue-100"
              label="Probability of Success"
              value={calculatedPOS}
              suffix="%"
              change={mockData.probabilityOfSuccess.change}
              trend={mockData.probabilityOfSuccess.trend}
              subtitle={mockData.probabilityOfSuccess.subtitle}
            />
            <KPICard
              icon={<AlertCircle className="w-5 h-5 text-amber-600" />}
              iconBgColor="bg-amber-100"
              label="Overall Risk Score"
              value={mockData.overallRiskScore.value}
              change={mockData.overallRiskScore.change}
              trend={mockData.overallRiskScore.trend}
              subtitle={mockData.overallRiskScore.subtitle}
            />
            <KPICard
              icon={<CheckCircle className="w-5 h-5 text-green-600" />}
              iconBgColor="bg-green-100"
              label="Regulatory Readiness"
              value={mockData.regulatoryReadiness.value}
              suffix="%"
              change={mockData.regulatoryReadiness.change}
              trend={mockData.regulatoryReadiness.trend}
              subtitle={mockData.regulatoryReadiness.subtitle}
            />
          </div>

          {/* Charts Row */}
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
            <ChartPlaceholder
              title="POS Forecast Timeline"
              subtitle="Projected approval probability"
            />
            <PhaseSuccessChart data={mockData.phaseSuccessRates} />
          </div>

          {/* Risk and Bayesian Inputs Row */}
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
                {mockData.riskByArea.map((item) => (
                  <RiskProgressBar
                    key={item.area}
                    area={item.area}
                    score={item.score}
                    color={item.color}
                  />
                ))}
              </div>
            </div>

            {/* Bayesian Model Inputs */}
            <div className="bg-white rounded-xl border border-gray-200 p-5">
              <div className="flex items-start justify-between mb-6">
                <div>
                  <h3 className="font-semibold text-gray-900">
                    Bayesian Model Inputs
                  </h3>
                  <p className="text-sm text-gray-500">
                    Adjust parameters to recalculate POS
                  </p>
                </div>
                <button className="text-gray-400 hover:text-gray-600">
                  <Info className="w-4 h-4" />
                </button>
              </div>
              <div className="space-y-6">
                {bayesianInputs.map((input) => (
                  <BayesianSlider
                    key={input.id}
                    label={input.label}
                    value={input.value}
                    description={input.description}
                    onChange={(value) => updateBayesianInput(input.id, value)}
                  />
                ))}
              </div>
            </div>
          </div>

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
                            {trial.enrollment ?? "—"}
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

          {/* ── Data-Driven Metrics ─────────────────────────────────── */}
          {metrics && metrics.status === "ready" && (
            <div className="bg-white rounded-xl border border-gray-200 p-5">
              <div className="flex items-start justify-between mb-6">
                <div>
                  <h3 className="font-semibold text-gray-900">
                    Data-Driven Metrics
                  </h3>
                  <p className="text-sm text-gray-500">
                    Computed from extracted project insights
                  </p>
                </div>
                <button className="text-gray-400 hover:text-gray-600">
                  <Info className="w-4 h-4" />
                </button>
              </div>

              <div className="grid grid-cols-3 gap-4 mb-6">
                {metrics.risk_score !== null && (
                  <div className="text-center p-3 bg-gray-50 rounded-lg">
                    <p className="text-xs text-gray-500">Risk Score</p>
                    <p className="text-2xl font-bold text-gray-900 mt-1">
                      {metrics.risk_score}
                    </p>
                  </div>
                )}
                {metrics.regulatory_readiness !== null && (
                  <div className="text-center p-3 bg-gray-50 rounded-lg">
                    <p className="text-xs text-gray-500">
                      Regulatory Readiness
                    </p>
                    <p className="text-2xl font-bold text-gray-900 mt-1">
                      {metrics.regulatory_readiness}%
                    </p>
                  </div>
                )}
                {metrics.data_completeness !== null && (
                  <div className="text-center p-3 bg-gray-50 rounded-lg">
                    <p className="text-xs text-gray-500">Data Completeness</p>
                    <p className="text-2xl font-bold text-gray-900 mt-1">
                      {metrics.data_completeness}%
                    </p>
                  </div>
                )}
              </div>

              {metrics.risk_by_area.length > 0 && (
                <div className="space-y-5">
                  <h4 className="text-sm font-medium text-gray-700">
                    Risk by Area (from insights)
                  </h4>
                  {metrics.risk_by_area.map((item) => (
                    <RiskProgressBar
                      key={item.area}
                      area={item.area}
                      score={item.score}
                      color=""
                    />
                  ))}
                </div>
              )}
            </div>
          )}
        </div>
      </div>
    </AppLayout>
  );
}

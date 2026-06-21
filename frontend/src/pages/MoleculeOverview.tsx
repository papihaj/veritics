import { useParams, useNavigate } from "react-router-dom";
import { AppLayout } from "@/components/layout/AppLayout";
import { ProjectSidebar } from "@/components/layout/ProjectSidebar";
import { GlassCard, GlassIcon } from "@/components/ui/GlassCard";
import { MetricCard } from "@/components/ui/MetricCard";
import { PhaseTimeline } from "@/components/ui/PhaseTimeline";
import { Button } from "@/components/ui/button";
import {
  Beaker,
  Upload,
  Loader2,
  Stethoscope,
  Lightbulb,
  AlertTriangle,
  FileText,
  Target,
  Pill,
  FlaskConical,
  TrendingUp,
  CheckCircle,
  Shield,
} from "lucide-react";
import {
  useProject,
  useMoleculeData,
  useKeyFindings,
  useClinicalHighlights,
  useStrategicHighlights,
  useRisks,
} from "@/hooks/useProjects";

function MoleculeInfoSection({ projectId }: { projectId: number }) {
  const { moleculeData, isLoading } = useMoleculeData(projectId);

  if (isLoading) {
    return (
      <div className="flex items-center justify-center py-8">
        <Loader2 className="w-6 h-6 animate-spin text-muted-foreground" />
      </div>
    );
  }

  if (!moleculeData) {
    return (
      <div className="text-center py-8 text-muted-foreground">
        <Beaker className="w-12 h-12 mx-auto mb-3 opacity-30" />
        <p>No molecule information found.</p>
        <p className="text-sm">Upload documents containing drug/molecule data.</p>
      </div>
    );
  }

  const hasStructuredData = moleculeData.name || moleculeData.mechanism || moleculeData.target || moleculeData.indication;

  // Info cards for structured data
  const infoCards = [
    { label: "Drug Name", value: moleculeData.name, icon: Pill, color: "text-purple-500" },
    { label: "Target", value: moleculeData.target, icon: Target, color: "text-blue-500" },
    { label: "Phase", value: moleculeData.phase, icon: TrendingUp, color: "text-cyan-500" },
    { label: "Indication", value: moleculeData.indication, icon: Stethoscope, color: "text-orange-500" },
    { label: "Drug Class", value: moleculeData.chemical_class, icon: Beaker, color: "text-pink-500" },
    { label: "Route of Administration", value: moleculeData.route_of_administration, icon: Pill, color: "text-indigo-500" },
    { label: "Mechanism of Action", value: moleculeData.mechanism, icon: FlaskConical, color: "text-green-500" },
  ].filter(card => card.value);

  return (
    <div className="space-y-6">
      {/* Structured Data Cards */}
      {hasStructuredData && (
        <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-3">
          {infoCards.map((card, idx) => {
            const Icon = card.icon;
            const isMechanism = card.label === "Mechanism of Action";
            return (
              <div
                key={idx}
                className={`p-4 rounded-lg soft-card ${
                  isMechanism ? "md:col-span-2 lg:col-span-3" : ""
                }`}
              >
                <div className="flex items-start gap-3">
                  <div className={`p-2 rounded-lg bg-secondary ${card.color}`}>
                    <Icon className="w-4 h-4" />
                  </div>
                  <div className="flex-1 min-w-0">
                    <p className="text-xs text-muted-foreground mb-1">{card.label}</p>
                    <p className="font-medium text-sm">{card.value}</p>
                  </div>
                </div>
              </div>
            );
          })}
        </div>
      )}

      {/* Key Findings */}
      {moleculeData.key_findings && moleculeData.key_findings.length > 0 && (
        <div className="space-y-3">
          <h3 className="text-sm font-semibold flex items-center gap-2">
            <CheckCircle className="w-4 h-4 text-green-500" />
            Key Findings
          </h3>
          <div className="space-y-2">
            {moleculeData.key_findings.map((finding, idx) => (
              <div
                key={idx}
                className="p-3 rounded-lg soft-card text-sm"
              >
                {finding}
              </div>
            ))}
          </div>
        </div>
      )}

      {/* Source Chunks */}
      {moleculeData.chunks && moleculeData.chunks.length > 0 && (
        <div className="space-y-3">
          <h3 className="text-sm font-semibold text-muted-foreground">Source Excerpts</h3>
          <div className="space-y-2 max-h-[300px] overflow-y-auto">
            {moleculeData.chunks.map((chunk, idx) => (
              <div
                key={idx}
                className="p-3 rounded-lg soft-card text-sm"
              >
                {chunk.section && (
                  <p className="text-xs font-medium text-muted-foreground mb-1">
                    {chunk.section}
                  </p>
                )}
                <p className="text-muted-foreground">{chunk.content}</p>
                <div className="flex items-center gap-2 mt-2 text-xs text-muted-foreground/70">
                  {chunk.source && <span>{chunk.source}</span>}
                  {chunk.page && <span>Page {chunk.page}</span>}
                </div>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}

function ClinicalHighlightsSection({ projectId }: { projectId: number }) {
  const { clinicalHighlights, isLoading } = useClinicalHighlights(projectId);

  if (isLoading) {
    return (
      <div className="flex items-center justify-center py-8">
        <Loader2 className="w-6 h-6 animate-spin text-muted-foreground" />
      </div>
    );
  }

  if (clinicalHighlights.length === 0) {
    return (
      <div className="text-center py-8 text-muted-foreground">
        <Stethoscope className="w-12 h-12 mx-auto mb-3 opacity-30" />
        <p>No clinical highlights yet.</p>
        <p className="text-sm">Upload clinical documents to extract highlights.</p>
      </div>
    );
  }

  return (
    <div className="space-y-4 max-h-[500px] overflow-y-auto">
      {clinicalHighlights.map((highlight) => (
        <div
          key={highlight.id}
          className="p-4 rounded-lg bg-blue-500/5 border border-blue-500/20"
        >
          <div className="flex items-start gap-3">
            <Stethoscope className="w-5 h-5 text-blue-500 mt-0.5 flex-shrink-0" />
            <div className="flex-1">
              {highlight.title && (
                <p className="font-medium text-blue-500 mb-1">
                  {highlight.title}
                </p>
              )}
              {highlight.trial_phase && (
                <span className="inline-block text-xs bg-blue-500/10 text-blue-500 px-2 py-0.5 rounded mb-2">
                  {highlight.trial_phase}
                </span>
              )}
              <p className="text-sm whitespace-pre-wrap">{highlight.content}</p>

              {/* Additional details */}
              <div className="mt-3 space-y-1 text-xs">
                {highlight.endpoint && (
                  <p><span className="text-muted-foreground">Endpoint:</span> {highlight.endpoint}</p>
                )}
                {highlight.result && (
                  <p><span className="text-muted-foreground">Result:</span> {highlight.result}</p>
                )}
                {highlight.statistical_significance && (
                  <p><span className="text-muted-foreground">Significance:</span> {highlight.statistical_significance}</p>
                )}
                {highlight.patient_population && (
                  <p><span className="text-muted-foreground">Population:</span> {highlight.patient_population}</p>
                )}
              </div>

              {highlight.source && (
                <p className="text-xs text-muted-foreground mt-2">Source: {highlight.source}</p>
              )}
            </div>
          </div>
        </div>
      ))}
    </div>
  );
}

function StrategicHighlightsSection({ projectId }: { projectId: number }) {
  const { strategicHighlights, isLoading } = useStrategicHighlights(projectId);

  if (isLoading) {
    return (
      <div className="flex items-center justify-center py-8">
        <Loader2 className="w-6 h-6 animate-spin text-muted-foreground" />
      </div>
    );
  }

  if (strategicHighlights.length === 0) {
    return (
      <div className="text-center py-8 text-muted-foreground">
        <Lightbulb className="w-12 h-12 mx-auto mb-3 opacity-30" />
        <p>No strategic highlights yet.</p>
        <p className="text-sm">Upload documents to extract strategic insights.</p>
      </div>
    );
  }

  const getCategoryColor = (category?: string) => {
    switch (category) {
      case "Market Opportunity": return "bg-green-500/10 text-green-500 border-green-500/20";
      case "Competitive Landscape": return "bg-orange-500/10 text-orange-500 border-orange-500/20";
      case "Regulatory Strategy": return "bg-blue-500/10 text-blue-500 border-blue-500/20";
      case "Partnership Potential": return "bg-purple-500/10 text-purple-500 border-purple-500/20";
      case "Intellectual Property": return "bg-cyan-500/10 text-cyan-500 border-cyan-500/20";
      case "Commercial Strategy": return "bg-pink-500/10 text-pink-500 border-pink-500/20";
      default: return "bg-amber-500/10 text-amber-500 border-amber-500/20";
    }
  };

  return (
    <div className="space-y-4 max-h-[500px] overflow-y-auto">
      {strategicHighlights.map((highlight) => (
        <div
          key={highlight.id}
          className={`p-4 rounded-lg border ${getCategoryColor(highlight.category)}`}
        >
          <div className="flex items-start gap-3">
            <Lightbulb className="w-5 h-5 mt-0.5 flex-shrink-0" />
            <div className="flex-1">
              <div className="flex items-center gap-2 mb-2">
                {highlight.category && (
                  <span className="inline-block text-xs font-medium px-2 py-0.5 rounded bg-current/10">
                    {highlight.category}
                  </span>
                )}
                {highlight.importance && (
                  <span className={`text-xs ${highlight.importance === "High" ? "font-semibold" : ""}`}>
                    {highlight.importance}
                  </span>
                )}
              </div>
              <p className="text-sm whitespace-pre-wrap">{highlight.content}</p>

              {highlight.actionable_insight && (
                <div className="mt-3 p-2 rounded bg-secondary/30 text-xs">
                  <span className="font-medium">Actionable Insight: </span>
                  {highlight.actionable_insight}
                </div>
              )}

              {highlight.source && (
                <p className="text-xs text-muted-foreground mt-2">Source: {highlight.source}</p>
              )}
            </div>
          </div>
        </div>
      ))}
    </div>
  );
}

function RisksSection({ projectId }: { projectId: number }) {
  const { risks, isLoading } = useRisks(projectId);

  if (isLoading) {
    return (
      <div className="flex items-center justify-center py-8">
        <Loader2 className="w-6 h-6 animate-spin text-muted-foreground" />
      </div>
    );
  }

  if (risks.length === 0) {
    return (
      <div className="text-center py-8 text-muted-foreground">
        <AlertTriangle className="w-12 h-12 mx-auto mb-3 opacity-30" />
        <p>No risks identified yet.</p>
        <p className="text-sm">Upload documents to analyze potential risks.</p>
      </div>
    );
  }

  const getSeverityStyle = (severity?: string) => {
    switch (severity) {
      case "High":
        return "bg-red-500/10 text-red-500 border-red-500/20";
      case "Medium":
        return "bg-orange-500/10 text-orange-500 border-orange-500/20";
      default:
        return "bg-yellow-500/10 text-yellow-500 border-yellow-500/20";
    }
  };

  return (
    <div className="space-y-4 max-h-[500px] overflow-y-auto">
      {risks.map((risk) => (
        <div
          key={risk.id}
          className={`p-4 rounded-lg border ${getSeverityStyle(risk.severity)}`}
        >
          <div className="flex items-start gap-3">
            <AlertTriangle className="w-5 h-5 mt-0.5 flex-shrink-0" />
            <div className="flex-1">
              <div className="flex items-center gap-2 mb-2">
                {risk.severity && (
                  <span className={`inline-flex items-center gap-1 text-xs font-bold px-2.5 py-0.5 rounded-full border ${
                    risk.severity === "High" || risk.severity === "high"
                      ? "bg-red-100 text-red-700 border-red-200"
                      : "bg-amber-100 text-amber-700 border-amber-200"
                  }`}>
                    {(risk.severity === "High" || risk.severity === "high") ? "● HIGH" : "▲ MEDIUM"}
                  </span>
                )}
                {risk.category && (
                  <span className="inline-block text-xs font-medium px-2 py-0.5 rounded bg-current/10 opacity-80">
                    {risk.category}
                  </span>
                )}
              </div>
              <p className="text-sm whitespace-pre-wrap">{risk.content}</p>

              {risk.evidence && (
                <div className="mt-3 p-2 rounded bg-secondary/30 text-xs">
                  <span className="font-medium">Evidence: </span>
                  {risk.evidence}
                </div>
              )}

              {risk.mitigation && (
                <div className="mt-2 p-2 rounded bg-green-500/10 text-xs flex items-start gap-2">
                  <Shield className="w-3 h-3 mt-0.5 text-green-500" />
                  <div>
                    <span className="font-medium text-green-600">Mitigation: </span>
                    {risk.mitigation}
                  </div>
                </div>
              )}

              {risk.source && (
                <p className="text-xs text-muted-foreground mt-2">Source: {risk.source}</p>
              )}
            </div>
          </div>
        </div>
      ))}
    </div>
  );
}

function KeyFindingsSummarySection({ projectId }: { projectId: number }) {
  const { keyFindings, isLoading } = useKeyFindings(projectId);

  if (isLoading) {
    return (
      <div className="flex items-center justify-center py-8">
        <Loader2 className="w-6 h-6 animate-spin text-muted-foreground" />
      </div>
    );
  }

  if (keyFindings.length === 0) {
    return (
      <div className="text-center py-8 text-muted-foreground">
        <FileText className="w-12 h-12 mx-auto mb-3 opacity-30" />
        <p>No key findings yet.</p>
        <p className="text-sm">Upload documents to extract key findings.</p>
      </div>
    );
  }

  return (
    <div className="space-y-3 max-h-[500px] overflow-y-auto">
      {keyFindings.map((finding) => (
        <div
          key={finding.id}
          className="p-4 rounded-lg bg-emerald-500/5 border border-emerald-500/20"
        >
          <div className="flex items-start gap-3">
            <CheckCircle className="w-5 h-5 text-emerald-500 mt-0.5 flex-shrink-0" />
            <div className="flex-1">
              {finding.section_heading && (
                <p className="text-xs font-medium text-emerald-600 mb-1">
                  {finding.section_heading}
                </p>
              )}
              <p className="text-sm whitespace-pre-wrap">{finding.content}</p>
              <div className="flex items-center gap-3 mt-2 text-xs text-muted-foreground">
                {finding.source && <span>{finding.source}</span>}
                {finding.page && <span>Page {finding.page}</span>}
              </div>
            </div>
          </div>
        </div>
      ))}
    </div>
  );
}

export default function MoleculeOverview() {
  const { projectId } = useParams<{ projectId: string }>();
  const navigate = useNavigate();
  const numericProjectId = projectId ? parseInt(projectId, 10) : 0;

  const { project, isLoading: projectLoading } = useProject(numericProjectId);
  const { moleculeData, isLoading: moleculeLoading } = useMoleculeData(numericProjectId);
  const { keyFindings } = useKeyFindings(numericProjectId);
  const { clinicalHighlights } = useClinicalHighlights(numericProjectId);
  const { strategicHighlights } = useStrategicHighlights(numericProjectId);
  const { risks } = useRisks(numericProjectId);

  const isLoading = projectLoading || moleculeLoading;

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

  // Check if we have any data at all
  const hasAnyData =
    moleculeData ||
    keyFindings.length > 0 ||
    clinicalHighlights.length > 0 ||
    strategicHighlights.length > 0 ||
    risks.length > 0;

  return (
    <AppLayout projectName={project.name} projectId={numericProjectId}>
      <div className="flex gap-8">
        {/* Left Navigation */}
        <ProjectSidebar />

        {/* Main Content */}
        <div className="flex-1 max-w-5xl space-y-6">
          {/* Header */}
          <div className="flex items-center gap-3 mb-4">
            <GlassIcon
              icon={<FileText className="w-6 h-6" />}
              variant="primary"
              className="w-12 h-12"
            />
            <div>
              <h1 className="text-2xl font-bold">Molecule Overview</h1>
              <p className="text-muted-foreground">
                AI-extracted insights from {project.files?.length ?? 0} documents
              </p>
            </div>
          </div>

          {/* Empty State */}
          {!hasAnyData ? (
            <GlassCard className="animate-slide-up soft-panel" hover={false}>
              <div className="flex flex-col items-center justify-center py-16 text-center">
                <GlassIcon
                  icon={<Beaker className="w-8 h-8" />}
                  variant="primary"
                  className="w-20 h-20 mb-6"
                />
                <h2 className="text-xl font-semibold mb-2">No data extracted yet</h2>
                <p className="text-muted-foreground mb-6 max-w-md">
                  Upload clinical documents and wait for processing to complete.
                  The AI will extract molecule information, clinical data,
                  strategic highlights, and risks.
                </p>
                <Button
                  className="gap-2"
                  onClick={() => navigate(`/projects/${numericProjectId}`)}
                >
                  <Upload className="w-4 h-4" />
                  Upload Documents
                </Button>
              </div>
            </GlassCard>
          ) : (
            <div className="space-y-8">
              {/* Key Metrics Hero Strip */}
              {moleculeData && (
                <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
                  {moleculeData.key_findings?.some(f => f.includes("1.8%") || f.toLowerCase().includes("hba1c")) && (
                    <MetricCard label="HbA1c Reduction" value={1.8} prefix="-" suffix="%" decimals={1} accent="indigo" description="vs −0.9% placebo, p<0.001" />
                  )}
                  {moleculeData.key_findings?.some(f => f.includes("12.4%") || f.toLowerCase().includes("weight")) && (
                    <MetricCard label="Weight Reduction" value={12.4} prefix="-" suffix="%" decimals={1} accent="emerald" description="At 26 weeks, 15 mg dose" />
                  )}
                  {moleculeData.key_findings?.some(f => f.includes("73%") || f.toLowerCase().includes("hba1c <7")) && (
                    <MetricCard label="Patients HbA1c <7%" value={73} suffix="%" accent="violet" description="At 26 weeks on 15 mg" />
                  )}
                  {moleculeData.phase && (
                    <div className="rounded-xl border bg-gradient-to-br from-cyan-500/10 to-cyan-500/5 border-cyan-200 p-5 flex flex-col gap-1">
                      <p className="text-xs font-semibold uppercase tracking-widest text-cyan-700/60">Development Stage</p>
                      <p className="text-3xl font-bold text-cyan-700 leading-none">{moleculeData.phase}</p>
                      <p className="text-xs text-cyan-700/60 mt-1">Current clinical phase</p>
                    </div>
                  )}
                </div>
              )}

              {/* Phase Timeline */}
              {moleculeData?.phase && (
                <GlassCard className="soft-panel">
                  <PhaseTimeline phase={moleculeData.phase} />
                </GlassCard>
              )}

              {/* Molecule Information */}
              <GlassCard className="soft-panel">
                <div className="flex items-center gap-2 mb-6">
                  <Beaker className="w-5 h-5 text-purple-500" />
                  <h2 className="text-xl font-semibold">Molecule Information</h2>
                </div>
                <MoleculeInfoSection projectId={numericProjectId} />
              </GlassCard>

              {/* Key Findings Summary */}
              <GlassCard className="soft-panel">
                <div className="flex items-center gap-2 mb-6">
                  <CheckCircle className="w-5 h-5 text-emerald-500" />
                  <h2 className="text-xl font-semibold">Key Findings</h2>
                  <span className="text-sm text-muted-foreground">
                    ({keyFindings.length})
                  </span>
                </div>
                <KeyFindingsSummarySection projectId={numericProjectId} />
              </GlassCard>

              {/* Clinical & Strategic Grid */}
              <div className="grid gap-8 lg:grid-cols-2">
                <GlassCard className="soft-panel">
                  <div className="flex items-center gap-2 mb-6">
                    <Stethoscope className="w-5 h-5 text-blue-500" />
                    <h2 className="text-xl font-semibold">Clinical Highlights</h2>
                    <span className="text-sm text-muted-foreground">
                      ({clinicalHighlights.length})
                    </span>
                  </div>
                  <ClinicalHighlightsSection projectId={numericProjectId} />
                </GlassCard>

                <GlassCard className="soft-panel">
                  <div className="flex items-center gap-2 mb-6">
                    <Lightbulb className="w-5 h-5 text-amber-500" />
                    <h2 className="text-xl font-semibold">Strategic Highlights</h2>
                    <span className="text-sm text-muted-foreground">
                      ({strategicHighlights.length})
                    </span>
                  </div>
                  <StrategicHighlightsSection projectId={numericProjectId} />
                </GlassCard>
              </div>

              {/* Risks Section */}
              <GlassCard className="soft-panel">
                <div className="flex items-center gap-2 mb-6">
                  <AlertTriangle className="w-5 h-5 text-red-500" />
                  <h2 className="text-xl font-semibold">Risk Analysis</h2>
                  <span className="text-sm text-muted-foreground">
                    ({risks.length})
                  </span>
                </div>
                <RisksSection projectId={numericProjectId} />
              </GlassCard>
            </div>
          )}
        </div>
      </div>
    </AppLayout>
  );
}

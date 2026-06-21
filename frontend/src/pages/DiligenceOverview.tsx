import { useParams, useNavigate } from "react-router-dom";
import { AppLayout } from "@/components/layout/AppLayout";
import { ProjectSidebar } from "@/components/layout/ProjectSidebar";
import { Button } from "@/components/ui/button";
import { Upload, Loader2, CheckCircle2, AlertTriangle, Star, Shield, TrendingUp } from "lucide-react";
import { AssetItem, AssetSection, Risk } from "@/lib/api";
import {
  useProject,
  useMoleculeData,
  useAssets,
  useRisks,
} from "@/hooks/useProjects";

// ── Signal scoring ────────────────────────────────────────────────────────────

type SignalStrength = "strong" | "high-potential" | "watch" | "gap" | "pending";

interface Signal {
  category: string;
  strength: SignalStrength;
  note: string;
}

function deriveSignals(
  assets: AssetSection[],
  risks: Risk[],
  hasFiles: boolean
): Signal[] {
  if (!hasFiles) return [];

  const assetMap = new Map<string, AssetItem[]>();
  assets.forEach((s) => {
    const key = s.category.toLowerCase();
    assetMap.set(key, s.items);
  });

  const countHigh = (items: AssetItem[]) =>
    items.filter((i) => i.importance === "high").length;

  const highRisks = risks.filter(
    (r) => r.severity === "High" || r.severity === "high"
  ).length;

  const categoryDefs: {
    key: string;
    label: string;
    aliases: string[];
  }[] = [
    { key: "clinical", label: "Clinical", aliases: ["clinical"] },
    { key: "regulatory", label: "Regulatory", aliases: ["regulatory"] },
    { key: "ip", label: "Intellectual Property", aliases: ["ip", "intellectual property"] },
    { key: "manufacturing", label: "Manufacturing", aliases: ["manufacturing", "manufacturing (cmc)", "manufacturing & cmc"] },
    { key: "commercial", label: "Commercial", aliases: ["commercial"] },
  ];

  return categoryDefs.map(({ key, label, aliases }) => {
    const items: AssetItem[] = [];
    for (const alias of aliases) {
      const found = assetMap.get(alias);
      if (found) items.push(...found);
    }

    if (items.length === 0) {
      if (key === "manufacturing" && highRisks > 0) {
        return { category: label, strength: "watch", note: "Supply chain risk flagged" };
      }
      return { category: label, strength: "pending", note: "Awaiting document upload" };
    }

    const highCount = countHigh(items);
    const ratio = highCount / items.length;

    if (key === "manufacturing" && highRisks > 0) {
      return { category: label, strength: "watch", note: `${items.length} findings · ${highRisks} high-priority risk${highRisks > 1 ? "s" : ""}` };
    }
    if (key === "commercial") {
      return { category: label, strength: "high-potential", note: `${items.length} findings · ${highCount} high importance` };
    }
    if (ratio >= 0.5 || highCount >= 2) {
      return { category: label, strength: "strong", note: `${items.length} findings · ${highCount} high importance` };
    }
    return { category: label, strength: "high-potential", note: `${items.length} findings extracted` };
  });
}

// ── Signal badge UI ───────────────────────────────────────────────────────────

const signalConfig: Record<SignalStrength, { icon: React.ReactNode; label: string; className: string }> = {
  strong: {
    icon: <CheckCircle2 className="w-4 h-4" />,
    label: "Strong",
    className: "bg-emerald-50 text-emerald-700 border-emerald-200",
  },
  "high-potential": {
    icon: <Star className="w-4 h-4" />,
    label: "High Potential",
    className: "bg-indigo-50 text-indigo-700 border-indigo-200",
  },
  watch: {
    icon: <AlertTriangle className="w-4 h-4" />,
    label: "Watch",
    className: "bg-amber-50 text-amber-700 border-amber-200",
  },
  gap: {
    icon: <Shield className="w-4 h-4" />,
    label: "Gap",
    className: "bg-red-50 text-red-700 border-red-200",
  },
  pending: {
    icon: <Loader2 className="w-4 h-4 opacity-40" />,
    label: "Pending",
    className: "bg-slate-50 text-slate-400 border-slate-200",
  },
};

function SignalRow({ signal }: { signal: Signal }) {
  const { icon, label, className } = signalConfig[signal.strength];
  return (
    <div className="flex items-center justify-between py-3 border-b border-slate-100 last:border-0">
      <div className="flex items-center gap-3">
        <div className="w-2 h-2 rounded-full bg-indigo-300" />
        <span className="font-medium text-slate-900 text-sm">{signal.category}</span>
        {signal.note && (
          <span className="text-xs text-slate-400 hidden sm:inline">{signal.note}</span>
        )}
      </div>
      <span className={`inline-flex items-center gap-1.5 px-3 py-1 rounded-full border text-xs font-semibold ${className}`}>
        {icon}
        {label}
      </span>
    </div>
  );
}

// ── Page ──────────────────────────────────────────────────────────────────────

export default function DiligenceOverview() {
  const { projectId } = useParams<{ projectId: string }>();
  const navigate = useNavigate();
  const numericProjectId = projectId ? parseInt(projectId, 10) : 0;

  const { project, isLoading: projectLoading } = useProject(numericProjectId);
  const { moleculeData, isLoading: moleculeLoading } = useMoleculeData(numericProjectId);
  const { assets, isLoading: assetsLoading } = useAssets(numericProjectId);
  const { risks, isLoading: risksLoading } = useRisks(numericProjectId);

  const isLoading = projectLoading || moleculeLoading || assetsLoading || risksLoading;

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

  const hasFiles = (project.files?.length ?? 0) > 0;
  const signals = deriveSignals(assets as AssetSection[], risks as Risk[], hasFiles);

  const kf = moleculeData?.key_findings ?? [];
  const showKeyFindings = hasFiles && kf.length > 0;

  return (
    <AppLayout projectName={project.name} projectId={numericProjectId}>
      <div className="flex gap-8">
        <ProjectSidebar />

        <div className="flex-1 max-w-5xl space-y-8">
          {/* Header */}
          <div>
            <h1 className="text-2xl font-bold text-gray-900">Diligence Overview</h1>
            <p className="text-gray-500 mt-1">
              AI-powered signal scoring and key metrics for your diligence review.
            </p>
          </div>

          {/* Empty State */}
          {!hasFiles ? (
            <div className="bg-white rounded-xl border border-gray-200 shadow-sm">
              <div className="flex flex-col items-center justify-center py-16 text-center">
                <TrendingUp className="w-16 h-16 text-gray-300 mb-6" />
                <h2 className="text-xl font-semibold text-gray-900 mb-2">No analysis available</h2>
                <p className="text-gray-500 mb-6 max-w-md">
                  Upload documents to generate AI-powered insights, signal scores, and key metrics.
                </p>
                <Button className="gap-2 bg-indigo-600 hover:bg-indigo-700 text-white" onClick={() => navigate(`/projects/${numericProjectId}`)}>
                  <Upload className="w-4 h-4" />
                  Upload Documents
                </Button>
              </div>
            </div>
          ) : (
            <>
              {/* Key Findings */}
              {showKeyFindings && (
                <div className="bg-white rounded-xl border border-gray-200 shadow-sm overflow-hidden">
                  <div className="px-6 py-4 border-b border-gray-100 flex items-center gap-2">
                    <TrendingUp className="w-5 h-5 text-indigo-500" />
                    <h2 className="font-semibold text-gray-900">Key Findings</h2>
                    {moleculeData?.name && (
                      <span className="text-xs bg-indigo-50 text-indigo-700 border border-indigo-200 px-2 py-0.5 rounded-full">
                        {moleculeData.name}
                      </span>
                    )}
                    {moleculeData?.phase && (
                      <span className="text-xs bg-slate-50 text-slate-600 border border-slate-200 px-2 py-0.5 rounded-full">
                        {moleculeData.phase}
                      </span>
                    )}
                  </div>
                  <ul className="divide-y divide-gray-50">
                    {kf.slice(0, 4).map((finding, i) => (
                      <li key={i} className="px-6 py-3 text-sm text-gray-700 flex items-start gap-3">
                        <span className="mt-1.5 w-1.5 h-1.5 rounded-full bg-indigo-400 shrink-0" />
                        {finding}
                      </li>
                    ))}
                  </ul>
                </div>
              )}

              {/* Category Signals */}
              {signals.length > 0 && (
                <div className="bg-white rounded-xl border border-gray-200 shadow-sm overflow-hidden">
                  <div className="px-6 py-4 border-b border-gray-100 flex items-center gap-2">
                    <Shield className="w-5 h-5 text-indigo-500" />
                    <h2 className="font-semibold text-gray-900">Category Signals</h2>
                    <span className="text-xs text-gray-400 ml-1">AI-scored from extracted insights</span>
                  </div>
                  <div className="px-6 py-2">
                    {signals.map((signal) => (
                      <SignalRow key={signal.category} signal={signal} />
                    ))}
                  </div>
                </div>
              )}
            </>
          )}
        </div>
      </div>
    </AppLayout>
  );
}

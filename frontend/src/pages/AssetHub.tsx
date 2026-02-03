import { useParams, useNavigate } from "react-router-dom";
import { AppLayout } from "@/components/layout/AppLayout";
import { GlassCard, GlassIcon } from "@/components/ui/GlassCard";
import { Button } from "@/components/ui/button";
import {
  Download,
  FolderOpen,
  Upload,
  Loader2,
  ArrowLeft,
  Stethoscope,
  FileText,
  Shield,
  Factory,
  Scale,
  TrendingUp,
  ChevronDown,
  ChevronUp,
  Tag,
} from "lucide-react";
import { useProject, useAssets } from "@/hooks/useProjects";
import { useState } from "react";
import { AssetSection, AssetItem } from "@/lib/api";

const categoryIcons: Record<string, React.ReactNode> = {
  Clinical: <Stethoscope className="w-5 h-5" />,
  Regulatory: <Shield className="w-5 h-5" />,
  "Manufacturing & CMC": <Factory className="w-5 h-5" />,
  "Intellectual Property": <Scale className="w-5 h-5" />,
  Commercial: <TrendingUp className="w-5 h-5" />,
};

const categoryColors: Record<string, string> = {
  Clinical: "text-blue-500 bg-blue-500/10 border-blue-500/20",
  Regulatory: "text-purple-500 bg-purple-500/10 border-purple-500/20",
  "Manufacturing & CMC": "text-orange-500 bg-orange-500/10 border-orange-500/20",
  "Intellectual Property": "text-cyan-500 bg-cyan-500/10 border-cyan-500/20",
  Commercial: "text-green-500 bg-green-500/10 border-green-500/20",
};

function AssetItemCard({ item }: { item: AssetItem }) {
  const [expanded, setExpanded] = useState(false);
  const isLongContent = item.content.length > 200;

  return (
    <div className="p-4 rounded-lg bg-secondary/30 border border-border/50 hover:border-border transition-colors">
      <div className="flex items-start justify-between gap-3">
        <div className="flex-1 min-w-0">
          <div className="flex items-center gap-2 mb-2">
            <h4 className="font-medium text-sm truncate">{item.title}</h4>
            {item.importance === "high" && (
              <span className="text-xs px-2 py-0.5 rounded-full bg-amber-500/10 text-amber-500 font-medium">
                Key Finding
              </span>
            )}
          </div>

          <p className={`text-sm text-muted-foreground ${!expanded && isLongContent ? "line-clamp-3" : ""}`}>
            {item.content}
          </p>

          {isLongContent && (
            <button
              onClick={() => setExpanded(!expanded)}
              className="text-xs text-primary hover:underline mt-2 flex items-center gap-1"
            >
              {expanded ? (
                <>
                  <ChevronUp className="w-3 h-3" /> Show less
                </>
              ) : (
                <>
                  <ChevronDown className="w-3 h-3" /> Show more
                </>
              )}
            </button>
          )}

          <div className="flex items-center gap-3 mt-3 text-xs text-muted-foreground">
            {item.source && (
              <span className="flex items-center gap-1">
                <FileText className="w-3 h-3" />
                {item.source}
              </span>
            )}
            {item.page && <span>Page {item.page}</span>}
            {item.tags && item.tags.length > 0 && (
              <div className="flex items-center gap-1">
                <Tag className="w-3 h-3" />
                {item.tags.map((tag, idx) => (
                  <span key={idx} className="px-1.5 py-0.5 rounded bg-secondary text-xs">
                    {tag}
                  </span>
                ))}
              </div>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}

function AssetSectionCard({ section }: { section: AssetSection & { total_count?: number } }) {
  const [showAll, setShowAll] = useState(false);
  const icon = categoryIcons[section.category] || <FileText className="w-5 h-5" />;
  const colorClass = categoryColors[section.category] || "text-gray-500 bg-gray-500/10 border-gray-500/20";
  const displayItems = showAll ? section.items : section.items.slice(0, 5);
  const hasMore = section.items.length > 5;

  return (
    <GlassCard className="overflow-hidden">
      {/* Header */}
      <div className={`flex items-center gap-3 p-4 border-b border-border/50 ${colorClass.split(" ")[1]}`}>
        <div className={`p-2 rounded-lg ${colorClass}`}>{icon}</div>
        <div className="flex-1">
          <div className="flex items-center gap-2">
            <h2 className="text-lg font-semibold">{section.category}</h2>
            <span className="text-sm text-muted-foreground">
              ({section.total_count || section.items.length} items)
            </span>
          </div>
          <p className="text-sm text-muted-foreground">{section.description}</p>
        </div>
      </div>

      {/* Items */}
      <div className="p-4 space-y-3">
        {displayItems.length > 0 ? (
          <>
            {displayItems.map((item) => (
              <AssetItemCard key={item.id} item={item} />
            ))}

            {hasMore && (
              <Button
                variant="ghost"
                className="w-full mt-2"
                onClick={() => setShowAll(!showAll)}
              >
                {showAll ? (
                  <>
                    <ChevronUp className="w-4 h-4 mr-2" /> Show fewer items
                  </>
                ) : (
                  <>
                    <ChevronDown className="w-4 h-4 mr-2" /> Show {section.items.length - 5} more items
                  </>
                )}
              </Button>
            )}
          </>
        ) : (
          <div className="text-center py-8 text-muted-foreground">
            <p className="text-sm">No items in this category yet.</p>
          </div>
        )}
      </div>
    </GlassCard>
  );
}

export default function AssetHub() {
  const { projectId } = useParams<{ projectId: string }>();
  const navigate = useNavigate();
  const numericProjectId = projectId ? parseInt(projectId, 10) : 0;

  const { project, isLoading: projectLoading } = useProject(numericProjectId);
  const { assets, isLoading: assetsLoading } = useAssets(numericProjectId);

  const isLoading = projectLoading || assetsLoading;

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

  const totalAssets = assets.reduce((sum, section) => sum + section.items.length, 0);

  return (
    <AppLayout projectName={project.name}>
      <div className="max-w-6xl space-y-8">
        {/* Back Button */}
        <Button
          variant="ghost"
          className="-ml-2"
          onClick={() => navigate(`/projects/${numericProjectId}`)}
        >
          <ArrowLeft className="w-4 h-4 mr-2" />
          Back to Project
        </Button>

        {/* Header */}
        <div className="flex flex-col lg:flex-row lg:items-center lg:justify-between gap-6 animate-slide-up">
          <div className="flex items-center gap-4">
            <GlassIcon
              icon={<FolderOpen className="w-6 h-6" />}
              variant="primary"
              className="w-14 h-14"
            />
            <div>
              <h1 className="text-2xl font-bold">Asset Hub</h1>
              <p className="text-muted-foreground">
                {totalAssets} items across {assets.length} categories from {project.files?.length ?? 0} documents
              </p>
            </div>
          </div>
          <Button
            className="glass-panel h-12 px-6 text-base font-semibold gap-2 hover:shadow-glow"
            disabled={totalAssets === 0}
          >
            <Download className="w-5 h-5" />
            Export Report
          </Button>
        </div>

        {/* Category Summary */}
        {assets.length > 0 && (
          <div className="grid grid-cols-2 md:grid-cols-5 gap-3 animate-slide-up">
            {assets.map((section) => {
              const colorClass = categoryColors[section.category] || "text-gray-500 bg-gray-500/10";
              const icon = categoryIcons[section.category] || <FileText className="w-4 h-4" />;
              return (
                <div
                  key={section.category}
                  className={`p-3 rounded-lg border ${colorClass} flex items-center gap-2`}
                >
                  {icon}
                  <div>
                    <p className="text-xs font-medium">{section.category}</p>
                    <p className="text-lg font-bold">{section.items.length}</p>
                  </div>
                </div>
              );
            })}
          </div>
        )}

        {/* Empty State */}
        {assets.length === 0 ? (
          <GlassCard className="animate-slide-up">
            <div className="flex flex-col items-center justify-center py-16 text-center">
              <FolderOpen className="w-16 h-16 text-muted-foreground/30 mb-6" />
              <h2 className="text-xl font-semibold mb-2">No assets yet</h2>
              <p className="text-muted-foreground mb-6 max-w-md">
                Upload documents to start building your asset hub. Documents will be analyzed
                and organized by category automatically.
              </p>
              <Button className="gap-2" onClick={() => navigate(`/projects/${numericProjectId}`)}>
                <Upload className="w-4 h-4" />
                Upload Documents
              </Button>
            </div>
          </GlassCard>
        ) : (
          <div className="space-y-6 animate-slide-up">
            {assets.map((section) => (
              <AssetSectionCard
                key={section.category}
                section={section as AssetSection & { total_count?: number }}
              />
            ))}
          </div>
        )}
      </div>
    </AppLayout>
  );
}

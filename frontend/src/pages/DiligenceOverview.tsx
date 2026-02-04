import { useParams, useNavigate } from "react-router-dom";
import { AppLayout } from "@/components/layout/AppLayout";
import { ProjectSidebar } from "@/components/layout/ProjectSidebar";
import { GlassCard, GlassIcon } from "@/components/ui/GlassCard";
import { Button } from "@/components/ui/button";
import { BarChart3, Upload, Loader2 } from "lucide-react";
import { useProject } from "@/hooks/useProjects";

export default function DiligenceOverview() {
  const { projectId } = useParams<{ projectId: string }>();
  const navigate = useNavigate();
  const numericProjectId = projectId ? parseInt(projectId, 10) : 0;

  const { project, isLoading } = useProject(numericProjectId);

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

  // TODO: Replace with API call to fetch real diligence data
  const hasData = false;

  return (
    <AppLayout projectName={project.name}>
      <div className="flex gap-8">
        {/* Left Navigation */}
        <ProjectSidebar />

        {/* Main Content */}
        <div className="flex-1 max-w-5xl space-y-6">
          {/* Header */}
          <div>
            <h1 className="text-2xl font-bold text-gray-900">Diligence Overview</h1>
            <p className="text-gray-500 mt-1">
              AI-powered insights, risk analysis, and probability modeling for your diligence review.
            </p>
          </div>

          {/* Empty State */}
          {!hasData ? (
            <GlassCard className="animate-slide-up" hover={false}>
              <div className="flex flex-col items-center justify-center py-16 text-center">
                <GlassIcon
                  icon={<BarChart3 className="w-8 h-8" />}
                  variant="primary"
                  className="w-20 h-20 mb-6"
                />
                <h2 className="text-xl font-semibold mb-2">No analysis available</h2>
                <p className="text-muted-foreground mb-6 max-w-md">
                  Upload documents to generate AI-powered insights, risk scores, and probability of success modeling.
                </p>
                <Button className="gap-2" onClick={() => navigate(`/projects/${numericProjectId}`)}>
                  <Upload className="w-4 h-4" />
                  Upload Documents
                </Button>
              </div>
            </GlassCard>
          ) : (
            <div className="space-y-12">
              {/* Analysis content will be rendered here when data is available */}
            </div>
          )}
        </div>
      </div>
    </AppLayout>
  );
}

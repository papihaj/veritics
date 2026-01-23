import { AppLayout } from "@/components/layout/AppLayout";
import { GlassCard } from "@/components/ui/GlassCard";
import { Button } from "@/components/ui/button";
import { Download, FolderOpen, Upload } from "lucide-react";
import { useNavigate } from "react-router-dom";

export default function AssetHub() {
  const navigate = useNavigate();

  // TODO: Replace with API call to fetch real asset sections
  const sections: unknown[] = [];

  return (
    <AppLayout projectName="Asset Hub">
      <div className="max-w-6xl space-y-12">
        {/* Header */}
        <div className="flex flex-col lg:flex-row lg:items-center lg:justify-between gap-6 animate-slide-up">
          <div>
            <h1 className="text-hero mb-4">Asset Hub</h1>
            <p className="text-body-large text-muted-foreground max-w-2xl">
              Comprehensive documentation and analysis across all diligence workstreams.
              Review findings, flag issues, and collaborate with your team.
            </p>
          </div>
          <Button className="glass-panel h-14 px-8 text-base font-semibold gap-3 hover:shadow-glow" disabled>
            <Download className="w-5 h-5" />
            Download All
          </Button>
        </div>

        {/* Empty State */}
        {sections.length === 0 ? (
          <GlassCard className="animate-slide-up">
            <div className="flex flex-col items-center justify-center py-16 text-center">
              <FolderOpen className="w-16 h-16 text-muted-foreground/30 mb-6" />
              <h2 className="text-xl font-semibold mb-2">No assets yet</h2>
              <p className="text-muted-foreground mb-6 max-w-md">
                Upload documents to start building your asset hub. Documents will be organized
                by category and analyzed automatically.
              </p>
              <Button className="gap-2" onClick={() => navigate("/my-files")}>
                <Upload className="w-4 h-4" />
                Upload Documents
              </Button>
            </div>
          </GlassCard>
        ) : (
          <div className="space-y-8">
            {/* Sections will be rendered here when data is available */}
          </div>
        )}
      </div>
    </AppLayout>
  );
}

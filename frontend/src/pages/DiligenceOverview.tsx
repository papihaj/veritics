import { AppLayout } from "@/components/layout/AppLayout";
import { GlassCard, GlassIcon } from "@/components/ui/GlassCard";
import { Button } from "@/components/ui/button";
import { BarChart3, Upload } from "lucide-react";
import { useNavigate } from "react-router-dom";

export default function DiligenceOverview() {
  const navigate = useNavigate();

  // TODO: Replace with API call to fetch real diligence data
  const hasData = false;

  return (
    <AppLayout projectName="Diligence Overview">
      <div className="max-w-7xl space-y-12">
        {/* Header */}
        <div className="animate-slide-up">
          <h1 className="text-hero mb-4">Diligence Overview</h1>
          <p className="text-body-large text-muted-foreground max-w-2xl">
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
              <Button className="gap-2" onClick={() => navigate("/my-files")}>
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
    </AppLayout>
  );
}

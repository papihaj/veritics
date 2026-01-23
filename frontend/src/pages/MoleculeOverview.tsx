import { AppLayout } from "@/components/layout/AppLayout";
import { GlassCard, GlassIcon } from "@/components/ui/GlassCard";
import { Button } from "@/components/ui/button";
import { Beaker, Upload } from "lucide-react";
import { useNavigate } from "react-router-dom";

export default function MoleculeOverview() {
  const navigate = useNavigate();

  // TODO: Replace with API call to fetch real molecule data
  const moleculeData = null;

  return (
    <AppLayout projectName="Molecule Overview">
      <div className="max-w-6xl space-y-16">
        {/* Empty State */}
        {!moleculeData ? (
          <GlassCard className="animate-slide-up" hover={false}>
            <div className="flex flex-col items-center justify-center py-16 text-center">
              <GlassIcon
                icon={<Beaker className="w-8 h-8" />}
                variant="primary"
                className="w-20 h-20 mb-6"
              />
              <h2 className="text-xl font-semibold mb-2">No molecule data</h2>
              <p className="text-muted-foreground mb-6 max-w-md">
                Upload clinical documents to extract molecule information, efficacy data,
                and strategic highlights.
              </p>
              <Button className="gap-2" onClick={() => navigate("/my-files")}>
                <Upload className="w-4 h-4" />
                Upload Documents
              </Button>
            </div>
          </GlassCard>
        ) : (
          <div className="space-y-16">
            {/* Molecule content will be rendered here when data is available */}
          </div>
        )}
      </div>
    </AppLayout>
  );
}

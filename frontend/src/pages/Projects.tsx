import { TopBar } from "@/components/layout/TopBar";
import { GlassCard } from "@/components/ui/GlassCard";
import { Folder, Plus } from "lucide-react";
import { Button } from "@/components/ui/button";

export default function Projects() {
  // TODO: Replace with API call to fetch real projects
  const projects: unknown[] = [];

  return (
    <div className="min-h-screen bg-vignette">
      <TopBar onProjectsClick={() => {}} />

      <main className="pt-24 px-8 md:px-16 lg:px-24 xl:px-32 pb-20">
        {/* Hero Section */}
        <div className="max-w-5xl mb-20 animate-slide-up">
          <h1 className="text-hero mb-6">My Projects</h1>
          <p className="text-body-large text-muted-foreground max-w-2xl">
            Your active due diligence reviews. Select a project to access detailed
            molecule analysis, asset documentation, and decision support tools.
          </p>
        </div>

        {/* Projects Grid or Empty State */}
        <div className="max-w-6xl">
          {projects.length === 0 ? (
            <GlassCard className="animate-slide-up">
              <div className="flex flex-col items-center justify-center py-16 text-center">
                <Folder className="w-16 h-16 text-muted-foreground/30 mb-6" />
                <h2 className="text-xl font-semibold mb-2">No projects yet</h2>
                <p className="text-muted-foreground mb-6 max-w-md">
                  Create your first diligence project to start analyzing assets and molecules.
                </p>
                <Button className="gap-2">
                  <Plus className="w-4 h-4" />
                  Create Project
                </Button>
              </div>
            </GlassCard>
          ) : (
            <div className="grid gap-10">
              {/* Projects will be rendered here when data is available */}
            </div>
          )}
        </div>
      </main>
    </div>
  );
}

import { useNavigate } from "react-router-dom";
import { TopBar } from "@/components/layout/TopBar";
import { GlassCard, StatusBadge, ProgressBar } from "@/components/ui/GlassCard";
import { Beaker, Users, Calendar, ArrowRight } from "lucide-react";

const projects = [
  {
    id: "1",
    name: "Nexavion-7 Acquisition",
    molecule: "NEX-7042",
    stage: "Phase 3",
    progress: 75,
    status: "medium" as const,
    statusLabel: "In Review",
    team: [
      { name: "Dr. Chen", role: "CMC Lead" },
      { name: "Dr. Miller", role: "Clinical" },
      { name: "J. Thompson", role: "Regulatory" },
    ],
    lastActivity: "2 hours ago",
    indication: "Oncology - NSCLC",
  },
  {
    id: "2",
    name: "Cardiozen Partnership",
    molecule: "CZN-1120",
    stage: "Phase 2b",
    progress: 45,
    status: "high" as const,
    statusLabel: "Urgent Review",
    team: [
      { name: "Dr. Patel", role: "Lead" },
      { name: "A. Rodriguez", role: "Commercial" },
    ],
    lastActivity: "4 hours ago",
    indication: "Cardiovascular",
  },
  {
    id: "3",
    name: "ImmunoCore Licensing",
    molecule: "IMC-3380",
    stage: "Phase 1",
    progress: 92,
    status: "done" as const,
    statusLabel: "Completed",
    team: [
      { name: "Dr. Kim", role: "Lead" },
      { name: "S. Williams", role: "IP" },
      { name: "M. Brown", role: "Finance" },
    ],
    lastActivity: "1 day ago",
    indication: "Immunology - RA",
  },
];

export default function Projects() {
  const navigate = useNavigate();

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

        {/* Projects Grid */}
        <div className="grid gap-10 max-w-6xl">
          {projects.map((project, index) => (
            <GlassCard
              key={project.id}
              className="animate-slide-up"
              onClick={() => navigate("/project/molecule")}
            >
              <div 
                className="flex flex-col lg:flex-row lg:items-center gap-8"
                style={{ animationDelay: `${index * 100}ms` }}
              >
                {/* Left: Main Info */}
                <div className="flex-1 space-y-6">
                  <div className="flex items-start gap-5">
                    <div className="glass-icon w-16 h-16 bg-primary/10 border-primary/20">
                      <Beaker className="w-7 h-7 text-primary" />
                    </div>
                    <div className="space-y-2">
                      <div className="flex items-center gap-3">
                        <h2 className="text-2xl font-semibold">{project.name}</h2>
                        <StatusBadge status={project.status}>
                          {project.statusLabel}
                        </StatusBadge>
                      </div>
                      <p className="text-muted-foreground">
                        {project.molecule} • {project.indication}
                      </p>
                    </div>
                  </div>

                  {/* Progress */}
                  <div className="space-y-3">
                    <div className="flex items-center justify-between">
                      <span className="text-sm text-muted-foreground">Review Progress</span>
                      <span className="text-sm font-medium">{project.stage}</span>
                    </div>
                    <ProgressBar value={project.progress} showLabel />
                  </div>
                </div>

                {/* Right: Team & Meta */}
                <div className="lg:w-72 space-y-6 lg:border-l lg:border-border/50 lg:pl-8">
                  {/* Team */}
                  <div className="space-y-3">
                    <div className="flex items-center gap-2 text-sm text-muted-foreground">
                      <Users className="w-4 h-4" />
                      <span>Review Team</span>
                    </div>
                    <div className="flex -space-x-2">
                      {project.team.map((member, i) => (
                        <div
                          key={i}
                          className="w-10 h-10 rounded-full bg-primary/10 border-2 border-background flex items-center justify-center"
                          title={`${member.name} - ${member.role}`}
                        >
                          <span className="text-xs font-medium text-primary">
                            {member.name.split(" ").map(n => n[0]).join("")}
                          </span>
                        </div>
                      ))}
                    </div>
                  </div>

                  {/* Last Activity */}
                  <div className="flex items-center gap-2 text-sm text-muted-foreground">
                    <Calendar className="w-4 h-4" />
                    <span>Updated {project.lastActivity}</span>
                  </div>

                  {/* CTA */}
                  <button className="flex items-center gap-2 text-primary font-medium hover:gap-3 transition-all">
                    Open Project
                    <ArrowRight className="w-4 h-4" />
                  </button>
                </div>
              </div>
            </GlassCard>
          ))}
        </div>
      </main>
    </div>
  );
}

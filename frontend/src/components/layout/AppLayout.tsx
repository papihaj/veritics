import { ReactNode } from "react";
import { TopBar } from "./TopBar";
import { useNavigate } from "react-router-dom";

interface AppLayoutProps {
  children: ReactNode;
  projectName?: string;
  projectId?: number;
}

export function AppLayout({ children, projectName, projectId }: AppLayoutProps) {
  const navigate = useNavigate();

  return (
    <div className="min-h-screen bg-vignette">
      <TopBar
        projectName={projectName}
        projectId={projectId}
        onProjectsClick={() => navigate("/")}
      />
      <main className="pt-16 min-h-screen">
        <div className="p-8 md:p-12 lg:p-16 xl:p-20">
          {children}
        </div>
      </main>
    </div>
  );
}

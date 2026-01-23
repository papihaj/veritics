import { ReactNode } from "react";
import { TopBar } from "./TopBar";
import { Sidebar } from "./Sidebar";
import { useNavigate } from "react-router-dom";

interface AppLayoutProps {
  children: ReactNode;
  projectName?: string;
  showSidebar?: boolean;
}

export function AppLayout({ children, projectName, showSidebar = true }: AppLayoutProps) {
  const navigate = useNavigate();

  return (
    <div className="min-h-screen bg-vignette">
      <TopBar 
        projectName={projectName} 
        onProjectsClick={() => navigate("/")} 
      />
      {showSidebar && <Sidebar />}
      <main 
        className={`pt-16 min-h-screen transition-all duration-300 ${
          showSidebar ? "pl-72" : ""
        }`}
      >
        <div className="p-8 md:p-12 lg:p-16 xl:p-20">
          {children}
        </div>
      </main>
    </div>
  );
}

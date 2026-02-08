import { useState } from "react";
import { useLocation, useNavigate } from "react-router-dom";
import {
  ChevronLeft,
  ChevronRight,
  Settings,
  Upload,
  Folder
} from "lucide-react";
import { cn } from "@/lib/utils";
import { Button } from "@/components/ui/button";
import { useProject, useProjects } from "@/hooks/useProjects";

const navItems = [
  {
    id: "projects",
    label: "Projects",
    icon: Folder,
    path: "/projects",
  },
];

export function Sidebar() {
  const [collapsed, setCollapsed] = useState(false);
  const location = useLocation();
  const navigate = useNavigate();
  const projectIdMatch = location.pathname.match(/^\/projects\/(\d+)/);
  const projectId = projectIdMatch ? parseInt(projectIdMatch[1], 10) : null;
  const { project } = useProject(projectId);
  const { projects } = useProjects();

  return (
    <aside
      className={cn(
        "fixed left-0 top-16 bottom-0 z-40 glass-sidebar transition-all duration-300 ease-out",
        collapsed ? "w-16" : "w-56"
      )}
    >
      <div className="flex flex-col h-full py-8">
        {/* Toggle button */}
        <Button
          variant="ghost"
          size="icon"
          onClick={() => setCollapsed(!collapsed)}
          className="absolute -right-3 top-8 w-6 h-6 rounded-full bg-background border shadow-sm hover:bg-accent"
        >
          {collapsed ? (
            <ChevronRight className="w-4 h-4" />
          ) : (
            <ChevronLeft className="w-4 h-4" />
          )}
        </Button>

        {/* Navigation */}
        <nav className="flex-1 px-4 space-y-2">
          {navItems.map((item) => {
            const Icon = item.icon;
            const isActive = location.pathname === item.path;
            
            return (
              <div key={item.id} className="space-y-2">
                <button
                  onClick={() => navigate(item.path)}
                  className={cn(
                    "w-full flex items-center gap-4 px-4 py-3.5 rounded-xl transition-all duration-200",
                    "hover:bg-accent group",
                    isActive 
                      ? "bg-primary/10 text-primary" 
                      : "text-muted-foreground hover:text-foreground"
                  )}
                >
                  <div className={cn(
                    "glass-icon shrink-0 transition-all",
                    isActive && "bg-primary/20 border-primary/30",
                    !collapsed && "w-10 h-10"
                  )}>
                    <Icon className={cn(
                      "w-5 h-5",
                      isActive ? "text-primary" : "text-muted-foreground group-hover:text-foreground"
                    )} />
                  </div>
                  {!collapsed && (
                    <span className={cn(
                      "font-medium text-sm whitespace-nowrap",
                      isActive && "text-primary"
                    )}>
                      {item.label}
                    </span>
                  )}
                </button>

                {item.id === "projects" && !collapsed && (
                  <div className="space-y-1">
                    {projects.map((proj) => {
                      const isCurrent = location.pathname.startsWith(`/projects/${proj.id}`);
                      return (
                        <button
                          key={proj.id}
                          onClick={() => navigate(`/projects/${proj.id}`)}
                          className={cn(
                            "w-full flex items-center gap-2 pl-14 pr-3 py-2 rounded-lg text-sm transition-colors",
                            "hover:bg-primary/5",
                            isCurrent ? "bg-primary/10 text-primary" : "text-muted-foreground"
                          )}
                        >
                          <span className="truncate">{proj.name}</span>
                        </button>
                      );
                    })}
                  </div>
                )}
              </div>
            );
          })}
        </nav>

        {/* Settings */}
        <div className="px-4 mt-auto">
          <button
            className={cn(
              "w-full flex items-center gap-4 px-4 py-3.5 rounded-xl transition-all duration-200",
              "text-muted-foreground hover:text-foreground hover:bg-accent group"
            )}
          >
            <div className="glass-icon shrink-0">
              <Settings className="w-5 h-5 text-muted-foreground group-hover:text-foreground" />
            </div>
            {!collapsed && (
              <span className="font-medium text-sm">Settings</span>
            )}
          </button>
        </div>
      </div>
    </aside>
  );
}

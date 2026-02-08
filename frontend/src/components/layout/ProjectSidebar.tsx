import { useLocation, useNavigate, useParams } from "react-router-dom";
import {
  Beaker,
  FolderOpen,
  TrendingUp,
  MessageSquare,
} from "lucide-react";
import { cn } from "@/lib/utils";

interface NavItem {
  id: string;
  label: string;
  icon: React.ComponentType<{ className?: string }>;
  path: string;
}

export function ProjectSidebar() {
  const location = useLocation();
  const navigate = useNavigate();
  const { projectId } = useParams<{ projectId: string }>();

  const navItems: NavItem[] = [
    {
      id: "documents",
      label: "Document Overview",
      icon: FolderOpen,
      path: `/projects/${projectId}`,
    },
    {
      id: "molecule",
      label: "Molecule Overview",
      icon: Beaker,
      path: `/projects/${projectId}/molecule`,
    },
    {
      id: "assets",
      label: "Asset Hub",
      icon: FolderOpen,
      path: `/projects/${projectId}/assets`,
    },
    {
      id: "decision",
      label: "Decision Support",
      icon: TrendingUp,
      path: `/projects/${projectId}/decision-support`,
    },
    {
      id: "chat",
      label: "Chatbot",
      icon: MessageSquare,
      path: `/projects/${projectId}/chat`,
    },
  ];

  return (
    <div className="w-40 flex-shrink-0">
      <div className="sticky top-24 pl-0 -ml-10">
        <p className="text-xs font-medium text-gray-400 uppercase tracking-wider mb-4 px-0">
          Explore
        </p>
        <nav className="space-y-1">
          {navItems.map((item) => {
            const Icon = item.icon;
            const isActive = location.pathname === item.path;

            return (
              <button
                key={item.id}
                onClick={() => navigate(item.path)}
                className={cn(
                  "w-full flex items-center gap-3 px-3 py-2.5 rounded-lg text-sm font-medium transition-all",
                  isActive
                    ? "bg-purple-100 text-purple-700 border border-purple-200 shadow-[0_10px_24px_rgba(124,58,237,0.15)]"
                    : "text-gray-600 hover:bg-purple-50/60 hover:text-purple-700"
                )}
              >
                <Icon
                  className={cn(
                    "w-5 h-5",
                    isActive ? "text-purple-600" : "text-gray-400"
                  )}
                />
                {item.label}
              </button>
            );
          })}
        </nav>
      </div>
    </div>
  );
}

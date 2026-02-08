import { Search, Bell, ChevronDown, User } from "lucide-react";
import { useNavigate } from "react-router-dom";
import { Button } from "@/components/ui/button";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuSeparator,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";
import { useAuth } from "@/context/AuthContext";

interface TopBarProps {
  projectName?: string;
  onProjectsClick?: () => void;
}

export function TopBar({ projectName, onProjectsClick }: TopBarProps) {
  const { user, logout } = useAuth();
  const navigate = useNavigate();

  const handleSignOut = () => {
    logout();
    navigate('/login');
  };

  // Get user initials for avatar
  const userInitials = user?.email
    ? user.email.split('@')[0].slice(0, 2).toUpperCase()
    : 'U';

  return (
    <header className="fixed top-0 left-0 right-0 z-50 h-16 glass-panel rounded-none border-x-0 border-t-0">
      <div className="flex items-center justify-between h-full px-6">
        {/* Left: Logo & Navigation */}
        <div className="flex items-center gap-6">
          <div className="flex items-center gap-3">
            <div className="w-10 h-10 rounded-xl bg-primary flex items-center justify-center">
              <span className="text-primary-foreground font-semibold text-lg">D</span>
            </div>
            <span className="text-xl font-semibold tracking-tight">Diligence Copilot</span>
          </div>
          
          <nav className="hidden md:flex items-center gap-1">
            <Button 
              variant="ghost" 
              className="text-muted-foreground hover:text-foreground hover:bg-accent"
              onClick={onProjectsClick}
            >
              My Projects
            </Button>
            {projectName && (
              <>
                <span className="text-muted-foreground">/</span>
                <span className="font-medium">{projectName}</span>
              </>
            )}
          </nav>
        </div>

        {/* Center: Search */}
        <div className="hidden lg:flex flex-1 max-w-md mx-8">
          <div className="relative w-full">
            <Search className="absolute left-4 top-1/2 -translate-y-1/2 w-4 h-4 text-muted-foreground" />
            <input
              type="text"
              placeholder="Search documents, insights..."
              className="w-full h-10 pl-11 pr-4 rounded-xl bg-white/80 text-sm placeholder:text-muted-foreground shadow-[0_10px_30px_rgba(15,23,42,0.12)] focus:outline-none focus:ring-2 focus:ring-primary/40 focus:bg-white transition-all"
            />
            <kbd className="absolute right-4 top-1/2 -translate-y-1/2 text-xs text-muted-foreground bg-background px-2 py-0.5 rounded border">
              ⌘K
            </kbd>
          </div>
        </div>

        {/* Right: Actions */}
        <div className="flex items-center gap-3">
          <Button variant="ghost" size="icon" className="relative">
            <Bell className="w-5 h-5 text-muted-foreground" />
            <span className="absolute top-2 right-2 w-2 h-2 bg-destructive rounded-full" />
          </Button>

          <DropdownMenu>
            <DropdownMenuTrigger asChild>
              <Button variant="ghost" className="gap-2 pl-2 pr-3">
                <div className="w-8 h-8 rounded-full bg-primary/10 flex items-center justify-center">
                  <span className="text-xs font-medium text-primary">{userInitials}</span>
                </div>
                <span className="hidden md:inline text-sm font-medium">{user?.email || 'User'}</span>
                <ChevronDown className="w-4 h-4 text-muted-foreground" />
              </Button>
            </DropdownMenuTrigger>
            <DropdownMenuContent align="end" className="w-56">
              <DropdownMenuItem>Profile Settings</DropdownMenuItem>
              <DropdownMenuItem>Team Management</DropdownMenuItem>
              <DropdownMenuSeparator />
              <DropdownMenuItem className="text-destructive" onClick={handleSignOut}>
                Sign Out
              </DropdownMenuItem>
            </DropdownMenuContent>
          </DropdownMenu>
        </div>
      </div>
    </header>
  );
}

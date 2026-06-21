import { useEffect, useRef, useState } from "react";
import { Search, Bell, ChevronDown } from "lucide-react";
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
import { filesApi, SearchResult } from "@/lib/api";

interface TopBarProps {
  projectName?: string;
  projectId?: number;
  onProjectsClick?: () => void;
}

export function TopBar({ projectName, projectId, onProjectsClick }: TopBarProps) {
  const { user, logout } = useAuth();
  const navigate = useNavigate();

  const [query, setQuery] = useState('');
  const [results, setResults] = useState<SearchResult[]>([]);
  const [isLoading, setIsLoading] = useState(false);
  const [isOpen, setIsOpen] = useState(false);
  const searchRef = useRef<HTMLDivElement>(null);
  const inputRef = useRef<HTMLInputElement>(null);
  const debounceRef = useRef<ReturnType<typeof setTimeout>>();

  const handleSignOut = () => {
    logout();
    navigate('/login');
  };

  const userInitials = user?.email
    ? user.email.split('@')[0].slice(0, 2).toUpperCase()
    : 'U';

  // ⌘K focuses the search input
  useEffect(() => {
    function onKeyDown(e: KeyboardEvent) {
      if ((e.metaKey || e.ctrlKey) && e.key === 'k') {
        e.preventDefault();
        inputRef.current?.focus();
      }
      if (e.key === 'Escape') {
        setIsOpen(false);
        inputRef.current?.blur();
      }
    }
    document.addEventListener('keydown', onKeyDown);
    return () => document.removeEventListener('keydown', onKeyDown);
  }, []);

  // Close dropdown on outside click
  useEffect(() => {
    function onMouseDown(e: MouseEvent) {
      if (searchRef.current && !searchRef.current.contains(e.target as Node)) {
        setIsOpen(false);
      }
    }
    document.addEventListener('mousedown', onMouseDown);
    return () => document.removeEventListener('mousedown', onMouseDown);
  }, []);

  // Debounced search
  useEffect(() => {
    if (debounceRef.current) clearTimeout(debounceRef.current);

    if (!query.trim() || query.length < 2) {
      setResults([]);
      setIsOpen(false);
      return;
    }

    debounceRef.current = setTimeout(async () => {
      setIsLoading(true);
      try {
        const data = await filesApi.searchVectors(query, {
          nResults: 6,
          ...(projectId ? { projectId } : {}),
        });
        setResults(data.results);
        setIsOpen(true);
      } catch {
        setResults([]);
      } finally {
        setIsLoading(false);
      }
    }, 300);

    return () => { if (debounceRef.current) clearTimeout(debounceRef.current); };
  }, [query, projectId]);

  function handleResultClick(result: SearchResult) {
    const pid = result.metadata.project_id;
    if (pid) navigate(`/projects/${pid}`);
    setIsOpen(false);
    setQuery('');
  }

  const showDropdown = isOpen && (isLoading || results.length > 0);

  return (
    <header className="fixed top-0 left-0 right-0 z-50 h-16 glass-panel rounded-none border-x-0 border-t-0">
      <div className="flex items-center justify-between h-full px-6">
        {/* Left: Logo & Navigation */}
        <div className="flex items-center gap-6">
          <div className="flex items-center gap-3">
            <div className="w-10 h-10 rounded-xl bg-primary flex items-center justify-center">
              <span className="text-primary-foreground font-semibold text-lg">V</span>
            </div>
            <span className="text-xl font-semibold tracking-tight">Veritics</span>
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
        <div className="hidden lg:flex flex-1 max-w-md mx-8" ref={searchRef}>
          <div className="relative w-full">
            <Search className="absolute left-4 top-1/2 -translate-y-1/2 w-4 h-4 text-muted-foreground pointer-events-none" />
            <input
              ref={inputRef}
              type="text"
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              onFocus={() => { if (results.length > 0) setIsOpen(true); }}
              placeholder="Search documents, insights..."
              className="w-full h-10 pl-11 pr-14 rounded-xl bg-white/80 text-sm placeholder:text-muted-foreground shadow-[0_10px_30px_rgba(15,23,42,0.12)] focus:outline-none focus:ring-2 focus:ring-primary/40 focus:bg-white transition-all"
            />
            {isLoading ? (
              <span className="absolute right-4 top-1/2 -translate-y-1/2 w-4 h-4 border-2 border-primary/40 border-t-primary rounded-full animate-spin" />
            ) : (
              <kbd className="absolute right-4 top-1/2 -translate-y-1/2 text-xs text-muted-foreground bg-background px-2 py-0.5 rounded border">
                ⌘K
              </kbd>
            )}

            {showDropdown && (
              <div className="absolute top-full left-0 right-0 mt-2 rounded-xl bg-white shadow-2xl border border-border/50 overflow-hidden z-50">
                {isLoading ? (
                  <div className="px-4 py-3 text-sm text-muted-foreground">Searching…</div>
                ) : (
                  <ul>
                    {results.map((result) => (
                      <li key={result.chunk_id}>
                        <button
                          className="w-full text-left px-4 py-3 hover:bg-accent/50 transition-colors border-b border-border/30 last:border-0"
                          onClick={() => handleResultClick(result)}
                        >
                          <div className="flex items-center gap-2 mb-1">
                            <span className="text-xs font-medium text-primary bg-primary/10 px-2 py-0.5 rounded capitalize">
                              {result.metadata.chunk_type || 'text'}
                            </span>
                            {result.metadata.section_heading && (
                              <span className="text-xs text-muted-foreground truncate max-w-[200px]">
                                {result.metadata.section_heading}
                              </span>
                            )}
                          </div>
                          <p className="text-sm text-foreground line-clamp-2">{result.content}</p>
                          {result.metadata.source && (
                            <p className="text-xs text-muted-foreground mt-1 truncate">
                              {result.metadata.source}
                              {result.metadata.start_page && ` · p. ${result.metadata.start_page}`}
                            </p>
                          )}
                        </button>
                      </li>
                    ))}
                  </ul>
                )}
              </div>
            )}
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

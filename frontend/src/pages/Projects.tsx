import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { TopBar } from "@/components/layout/TopBar";
import { Folder, Plus, Clock, TrendingUp, Users, ArrowRight, Loader2, Trash2 } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Textarea } from "@/components/ui/textarea";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import {
  AlertDialog,
  AlertDialogAction,
  AlertDialogCancel,
  AlertDialogContent,
  AlertDialogDescription,
  AlertDialogFooter,
  AlertDialogHeader,
  AlertDialogTitle,
} from "@/components/ui/alert-dialog";
import { useProjects } from "@/hooks/useProjects";
import { useToast } from "@/hooks/use-toast";
import { Project, TeamMember } from "@/lib/api";

// Helper to format relative time
function getRelativeTime(dateString: string): string {
  const date = new Date(dateString);
  const now = new Date();
  const diffInSeconds = Math.floor((now.getTime() - date.getTime()) / 1000);

  if (diffInSeconds < 60) return "Updated just now";
  if (diffInSeconds < 3600) {
    const mins = Math.floor(diffInSeconds / 60);
    return `Updated ${mins} ${mins === 1 ? "minute" : "minutes"} ago`;
  }
  if (diffInSeconds < 86400) {
    const hours = Math.floor(diffInSeconds / 3600);
    return `Updated ${hours} ${hours === 1 ? "hour" : "hours"} ago`;
  }
  const days = Math.floor(diffInSeconds / 86400);
  if (days < 30) {
    return `Updated ${days} ${days === 1 ? "day" : "days"} ago`;
  }
  const months = Math.floor(days / 30);
  return `Updated ${months} ${months === 1 ? "month" : "months"} ago`;
}

// Status badge component
function StatusBadge({ status }: { status: "active" | "review" | "completed" }) {
  if (status === "active") {
    return (
      <span className="inline-flex items-center gap-1.5 px-3 py-1 text-xs font-semibold rounded-full border bg-green-100 text-green-700 border-green-200">
        <span className="relative flex h-2 w-2">
          <span className="animate-ping absolute inline-flex h-full w-full rounded-full bg-green-400 opacity-75" />
          <span className="relative inline-flex rounded-full h-2 w-2 bg-green-500" />
        </span>
        ACTIVE
      </span>
    );
  }

  const styles = {
    review: "bg-amber-100 text-amber-700 border-amber-200",
    completed: "bg-slate-100 text-slate-600 border-slate-200",
  };
  const labels = {
    review: "REVIEW",
    completed: "COMPLETED",
  };

  return (
    <span className={`px-3 py-1 text-xs font-semibold rounded-full border ${styles[status]}`}>
      {labels[status]}
    </span>
  );
}

// Phase badge component
function PhaseBadge({ phase }: { phase?: string | null }) {
  if (!phase) return null;

  return (
    <div className="inline-flex items-center gap-2 px-4 py-2 rounded-full bg-indigo-50 border border-indigo-100">
      <TrendingUp className="w-4 h-4 text-indigo-600" />
      <span className="text-sm font-medium text-indigo-700">{phase}</span>
    </div>
  );
}

// Team avatars component
function TeamAvatars({ members }: { members: TeamMember[] }) {
  if (!members || members.length === 0) return null;

  const colors = [
    "bg-indigo-100 text-indigo-600",
    "bg-purple-100 text-purple-600",
    "bg-blue-100 text-blue-600",
    "bg-teal-100 text-teal-600",
  ];

  const displayMembers = members.slice(0, 4);
  const remainingCount = members.length - 4;

  return (
    <div className="mt-4">
      <div className="flex items-center gap-2 text-slate-500 mb-2">
        <Users className="w-4 h-4" />
        <span className="text-sm">Team ({members.length} {members.length === 1 ? "member" : "members"})</span>
      </div>
      <div className="flex -space-x-2">
        {displayMembers.map((member, index) => (
          <div
            key={member.email || member.name}
            className={`w-8 h-8 rounded-full flex items-center justify-center text-xs font-semibold border-2 border-white ${colors[index % colors.length]}`}
            title={member.name}
          >
            {member.initials}
          </div>
        ))}
        {remainingCount > 0 && (
          <div className="w-8 h-8 rounded-full flex items-center justify-center text-xs font-semibold border-2 border-white bg-slate-100 text-slate-600">
            +{remainingCount}
          </div>
        )}
      </div>
    </div>
  );
}

function ProjectCard({ 
  project, 
  onClick, 
  onDelete,
  isDeleting,
}: { 
  project: Project; 
  onClick: () => void;
  onDelete: () => void;
  isDeleting: boolean;
}) {
  const status = project.status || "active";
  const lastUpdated = project.updated_at || project.created_at;

  const handleDelete = (e: React.MouseEvent) => {
    e.stopPropagation(); // Prevent card click navigation
    onDelete();
  };

  return (
    <div
      className="bg-white rounded-2xl border border-slate-200 cursor-pointer transition-all hover:shadow-lg hover:border-slate-300 relative group overflow-hidden"
      onClick={onClick}
    >
      {/* Gradient top accent stripe */}
      <div className="h-1 w-full bg-gradient-to-r from-indigo-500 via-violet-500 to-purple-500" />

      <div className="p-6">
        {/* Delete button - appears on hover */}
        <button
          onClick={handleDelete}
          disabled={isDeleting}
          className="absolute top-5 right-4 p-2 rounded-lg bg-red-50 text-red-600 opacity-0 group-hover:opacity-100 transition-opacity hover:bg-red-100 disabled:opacity-50"
          title="Delete project"
        >
          {isDeleting ? (
            <Loader2 className="w-4 h-4 animate-spin" />
          ) : (
            <Trash2 className="w-4 h-4" />
          )}
        </button>

        {/* Header: Name + Status */}
        <div className="flex items-start justify-between mb-3 pr-10">
          <h3 className="text-xl font-bold text-slate-900 tracking-tight">{project.name}</h3>
          <StatusBadge status={status} />
        </div>

        {/* Description */}
        {project.description && (
          <p className="text-slate-600 text-sm mb-5 line-clamp-2">
            {project.description}
          </p>
        )}

        {/* Phase Badge - from molecule data or fall back to document count */}
        <div className="mb-4">
          <PhaseBadge phase={project.phase || (project.file_count > 0 ? `${project.file_count} ${project.file_count === 1 ? "Document" : "Documents"}` : null)} />
        </div>

        {/* Team Members */}
        {project.team_members && project.team_members.length > 0 && (
          <TeamAvatars members={project.team_members} />
        )}

        {/* Divider */}
        <div className="border-t border-slate-100 my-4" />

        {/* Footer: Updated time + Arrow */}
        <div className="flex items-center justify-between">
          <div className="flex items-center gap-2 text-slate-500">
            <Clock className="w-4 h-4" />
            <span className="text-sm">{getRelativeTime(lastUpdated)}</span>
          </div>
          <ArrowRight className="w-5 h-5 text-slate-400" />
        </div>
      </div>
    </div>
  );
}

function CreateProjectDialog({
  open,
  onOpenChange,
  onSubmit,
  isCreating,
}: {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  onSubmit: (name: string, description: string) => void;
  isCreating: boolean;
}) {
  const [name, setName] = useState("");
  const [description, setDescription] = useState("");

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    if (name.trim()) {
      onSubmit(name.trim(), description.trim());
    }
  };

  const handleOpenChange = (newOpen: boolean) => {
    if (!newOpen) {
      setName("");
      setDescription("");
    }
    onOpenChange(newOpen);
  };

  return (
    <Dialog open={open} onOpenChange={handleOpenChange}>
      <DialogContent className="sm:max-w-[425px] rounded-2xl">
        <form onSubmit={handleSubmit}>
          <DialogHeader>
            <DialogTitle className="text-xl font-bold text-slate-900">Create New Project</DialogTitle>
            <DialogDescription className="text-slate-500">
              Create a new diligence project to start analyzing documents.
            </DialogDescription>
          </DialogHeader>
          <div className="grid gap-4 py-4">
            <div className="grid gap-2">
              <label htmlFor="name" className="text-sm font-medium text-slate-700">
                Project Name
              </label>
              <Input
                id="name"
                value={name}
                onChange={(e) => setName(e.target.value)}
                placeholder="e.g., ONCO-452"
                className="rounded-lg border-slate-200 focus:border-indigo-500 focus:ring-indigo-500"
                required
              />
            </div>
            <div className="grid gap-2">
              <label htmlFor="description" className="text-sm font-medium text-slate-700">
                Indication / Description (optional)
              </label>
              <Textarea
                id="description"
                value={description}
                onChange={(e) => setDescription(e.target.value)}
                placeholder="e.g., Non-Small Cell Lung Cancer (NSCLC)"
                className="rounded-lg border-slate-200 focus:border-indigo-500 focus:ring-indigo-500"
                rows={3}
              />
            </div>
          </div>
          <DialogFooter>
            <Button type="button" variant="outline" onClick={() => handleOpenChange(false)} className="rounded-lg">
              Cancel
            </Button>
            <Button type="submit" disabled={!name.trim() || isCreating} className="rounded-lg bg-indigo-600 hover:bg-indigo-700">
              {isCreating ? (
                <>
                  <Loader2 className="w-4 h-4 mr-2 animate-spin" />
                  Creating...
                </>
              ) : (
                "Create Project"
              )}
            </Button>
          </DialogFooter>
        </form>
      </DialogContent>
    </Dialog>
  );
}

export default function Projects() {
  const navigate = useNavigate();
  const { projects, isLoading, createProject, isCreating, deleteProject, isDeleting } = useProjects();
  const { toast } = useToast();
  const [dialogOpen, setDialogOpen] = useState(false);
  const [deleteDialogOpen, setDeleteDialogOpen] = useState(false);
  const [projectToDelete, setProjectToDelete] = useState<Project | null>(null);

  const handleCreateProject = async (name: string, description: string) => {
    try {
      const newProject = await createProject({ name, description: description || undefined });
      setDialogOpen(false);
      navigate(`/projects/${newProject.id}`);
    } catch (error) {
      console.error("Failed to create project:", error);
      toast({
        title: "Failed to create project",
        description: error instanceof Error ? error.message : "Please check that the backend is running and you are logged in.",
        variant: "destructive",
      });
    }
  };

  const handleDeleteClick = (project: Project) => {
    setProjectToDelete(project);
    setDeleteDialogOpen(true);
  };

  const handleDeleteConfirm = async () => {
    if (projectToDelete) {
      try {
        await deleteProject(projectToDelete.id);
        setDeleteDialogOpen(false);
        setProjectToDelete(null);
        toast({ title: "Project deleted", description: `"${projectToDelete.name}" has been removed.` });
      } catch (error) {
        console.error("Failed to delete project:", error);
        toast({ title: "Delete failed", description: "Could not delete the project. Please try again.", variant: "destructive" });
      }
    }
  };

  return (
    <div className="min-h-screen bg-slate-50">
      <TopBar onProjectsClick={() => {}} />

      <main className="pt-24 px-6 md:px-12 lg:px-16 xl:px-24 pb-20">
        {/* Hero Section */}
        <div className="max-w-7xl mx-auto mb-10">
          <div className="flex items-center justify-between mb-4">
            <h1 className="text-3xl font-bold text-slate-900">My Projects</h1>
            <Button onClick={() => setDialogOpen(true)} className="gap-2 bg-indigo-600 hover:bg-indigo-700">
              <Plus className="w-4 h-4" />
              New Project
            </Button>
          </div>
          <p className="text-slate-600 max-w-2xl">
            Your active due diligence reviews. Select a project to access detailed
            molecule analysis, asset documentation, and decision support tools.
          </p>
        </div>

        {/* Stats banner */}
        {!isLoading && projects.length > 0 && (
          <div className="max-w-7xl mx-auto mb-8">
            <div className="flex items-center gap-6 px-5 py-3 rounded-xl bg-white border border-slate-200 shadow-sm w-fit">
              <div className="flex items-center gap-2 text-sm">
                <span className="w-2 h-2 rounded-full bg-green-500 animate-pulse" />
                <span className="font-semibold text-slate-900">{projects.filter(p => (p.status || "active") === "active").length}</span>
                <span className="text-slate-500">Active {projects.filter(p => (p.status || "active") === "active").length === 1 ? "Project" : "Projects"}</span>
              </div>
              <div className="w-px h-4 bg-slate-200" />
              <div className="flex items-center gap-2 text-sm">
                <span className="font-semibold text-slate-900">{projects.reduce((sum, p) => sum + (p.file_count || 0), 0)}</span>
                <span className="text-slate-500">{projects.reduce((sum, p) => sum + (p.file_count || 0), 0) === 1 ? "Document" : "Documents"}</span>
              </div>
              <div className="w-px h-4 bg-slate-200" />
              <div className="flex items-center gap-2 text-sm">
                <span className="font-semibold text-indigo-700">AI</span>
                <span className="text-slate-500">Analysis Ready</span>
              </div>
            </div>
          </div>
        )}

        {/* Projects Grid or Empty State */}
        <div className="max-w-7xl mx-auto">
          {isLoading ? (
            <div className="flex items-center justify-center py-16">
              <Loader2 className="w-8 h-8 animate-spin text-slate-400" />
            </div>
          ) : projects.length === 0 ? (
            <div className="bg-white rounded-2xl border border-slate-200 p-12">
              <div className="flex flex-col items-center justify-center py-8 text-center">
                <div className="w-20 h-20 rounded-full bg-slate-100 flex items-center justify-center mb-6">
                  <Folder className="w-10 h-10 text-slate-400" />
                </div>
                <h2 className="text-xl font-semibold text-slate-900 mb-2">No projects yet</h2>
                <p className="text-slate-500 mb-6 max-w-md">
                  Create your first diligence project to start analyzing assets and molecules.
                </p>
                <Button onClick={() => setDialogOpen(true)} className="gap-2 bg-indigo-600 hover:bg-indigo-700">
                  <Plus className="w-4 h-4" />
                  Create Project
                </Button>
              </div>
            </div>
          ) : (
            <div className="grid gap-6 md:grid-cols-2 lg:grid-cols-3">
              {projects.map((project) => (
                <ProjectCard
                  key={project.id}
                  project={project}
                  onClick={() => navigate(`/projects/${project.id}`)}
                  onDelete={() => handleDeleteClick(project)}
                  isDeleting={isDeleting && projectToDelete?.id === project.id}
                />
              ))}
            </div>
          )}
        </div>
      </main>

      <CreateProjectDialog
        open={dialogOpen}
        onOpenChange={setDialogOpen}
        onSubmit={handleCreateProject}
        isCreating={isCreating}
      />

      <AlertDialog open={deleteDialogOpen} onOpenChange={setDeleteDialogOpen}>
        <AlertDialogContent>
          <AlertDialogHeader>
            <AlertDialogTitle>Delete Project</AlertDialogTitle>
            <AlertDialogDescription>
              Are you sure you want to delete "{projectToDelete?.name}"? This will permanently delete all files, 
              insights, and analysis data associated with this project. This action cannot be undone.
            </AlertDialogDescription>
          </AlertDialogHeader>
          <AlertDialogFooter>
            <AlertDialogCancel onClick={() => setProjectToDelete(null)}>Cancel</AlertDialogCancel>
            <AlertDialogAction
              onClick={handleDeleteConfirm}
              className="bg-red-600 hover:bg-red-700"
            >
              {isDeleting ? (
                <>
                  <Loader2 className="w-4 h-4 mr-2 animate-spin" />
                  Deleting...
                </>
              ) : (
                "Delete Project"
              )}
            </AlertDialogAction>
          </AlertDialogFooter>
        </AlertDialogContent>
      </AlertDialog>
    </div>
  );
}

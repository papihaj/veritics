import { useState, useRef } from "react";
import { useParams, useNavigate } from "react-router-dom";
import { TopBar } from "@/components/layout/TopBar";
import { GlassCard } from "@/components/ui/GlassCard";
import {
  ArrowLeft,
  Upload,
  FileText,
  CheckCircle,
  AlertCircle,
  Loader2,
  Clock,
  Lightbulb,
  Beaker,
  FolderOpen,
  Trash2,
} from "lucide-react";
import { Button } from "@/components/ui/button";
import { useProject, useKeyFindings, useFileUpload, useFileStatus, useFileDelete } from "@/hooks/useProjects";
import { ProjectFile } from "@/lib/api";

function FileStatusBadge({ status }: { status: ProjectFile["status"] }) {
  switch (status) {
    case "completed":
      return (
        <span className="flex items-center gap-1 text-green-500 text-sm">
          <CheckCircle className="w-4 h-4" />
          Processed
        </span>
      );
    case "processing":
      return (
        <span className="flex items-center gap-1 text-blue-500 text-sm">
          <Loader2 className="w-4 h-4 animate-spin" />
          Processing
        </span>
      );
    case "pending":
      return (
        <span className="flex items-center gap-1 text-yellow-500 text-sm">
          <Clock className="w-4 h-4" />
          Pending
        </span>
      );
    case "failed":
      return (
        <span className="flex items-center gap-1 text-red-500 text-sm">
          <AlertCircle className="w-4 h-4" />
          Failed
        </span>
      );
  }
}

function FileCard({
  file,
  projectId,
  onDelete,
  isDeleting,
}: {
  file: ProjectFile;
  projectId: number;
  onDelete: (fileId: number) => void;
  isDeleting: boolean;
}) {
  const { fileStatus } = useFileStatus(
    projectId,
    file.id,
    file.status === "pending" || file.status === "processing"
  );

  const currentStatus = fileStatus?.status ?? file.status;
  const currentFile = fileStatus ?? file;

  return (
    <div className="flex items-center justify-between p-4 rounded-lg bg-secondary/30 border border-border/50 group">
      <div className="flex items-center gap-3">
        <FileText className="w-8 h-8 text-muted-foreground" />
        <div>
          <p className="font-medium">{currentFile.filename}</p>
          <p className="text-xs text-muted-foreground">
            Uploaded {new Date(currentFile.uploaded_at).toLocaleDateString()}
            {fileStatus?.chunk_count !== undefined && (
              <span> &bull; {fileStatus.chunk_count} chunks</span>
            )}
          </p>
        </div>
      </div>
      <div className="flex items-center gap-3">
        <div className="flex flex-col items-end gap-1">
          <FileStatusBadge status={currentStatus} />
          {currentFile.error_message && (
            <p className="text-xs text-red-400 max-w-[200px] truncate" title={currentFile.error_message}>
              {currentFile.error_message}
            </p>
          )}
        </div>
        <Button
          variant="ghost"
          size="icon"
          className="opacity-0 group-hover:opacity-100 transition-opacity text-muted-foreground hover:text-destructive"
          onClick={() => onDelete(file.id)}
          disabled={isDeleting || currentStatus === "processing"}
          title="Delete file"
        >
          {isDeleting ? (
            <Loader2 className="w-4 h-4 animate-spin" />
          ) : (
            <Trash2 className="w-4 h-4" />
          )}
        </Button>
      </div>
    </div>
  );
}

function KeyFindingsSection({ projectId }: { projectId: number }) {
  const { keyFindings, isLoading } = useKeyFindings(projectId);

  if (isLoading) {
    return (
      <div className="flex items-center justify-center py-8">
        <Loader2 className="w-6 h-6 animate-spin text-muted-foreground" />
      </div>
    );
  }

  if (keyFindings.length === 0) {
    return (
      <div className="text-center py-8 text-muted-foreground">
        <Lightbulb className="w-12 h-12 mx-auto mb-3 opacity-30" />
        <p>No key findings yet.</p>
        <p className="text-sm">Upload and process documents to extract key findings.</p>
      </div>
    );
  }

  return (
    <div className="space-y-4">
      {keyFindings.map((finding) => (
        <div
          key={finding.id}
          className="p-4 rounded-lg bg-primary/5 border border-primary/20"
        >
          <div className="flex items-start gap-3">
            <Lightbulb className="w-5 h-5 text-primary mt-0.5 flex-shrink-0" />
            <div className="flex-1">
              {finding.section_heading && (
                <p className="text-sm font-medium text-primary mb-1">
                  {finding.section_heading}
                </p>
              )}
              <p className="text-sm">{finding.content}</p>
              <div className="flex items-center gap-3 mt-2 text-xs text-muted-foreground">
                {finding.source && <span>Source: {finding.source}</span>}
                {finding.page && <span>Page {finding.page}</span>}
              </div>
            </div>
          </div>
        </div>
      ))}
    </div>
  );
}

export default function ProjectDetail() {
  const { projectId } = useParams<{ projectId: string }>();
  const navigate = useNavigate();
  const fileInputRef = useRef<HTMLInputElement>(null);
  const numericProjectId = projectId ? parseInt(projectId, 10) : 0;

  const { project, isLoading, refetch } = useProject(numericProjectId);
  const { uploadFile, isUploading } = useFileUpload(numericProjectId);
  const { deleteFile, isDeleting } = useFileDelete(numericProjectId);

  const handleDelete = async (fileId: number) => {
    try {
      await deleteFile(fileId);
      refetch();
    } catch (error) {
      console.error("Failed to delete file:", error);
    }
  };

  const handleFileSelect = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const files = e.target.files;
    if (!files || files.length === 0) return;

    for (const file of Array.from(files)) {
      try {
        await uploadFile(file);
        refetch();
      } catch (error) {
        console.error("Failed to upload file:", error);
      }
    }

    // Reset input
    if (fileInputRef.current) {
      fileInputRef.current.value = "";
    }
  };

  if (isLoading) {
    return (
      <div className="min-h-screen bg-vignette flex items-center justify-center">
        <Loader2 className="w-8 h-8 animate-spin text-muted-foreground" />
      </div>
    );
  }

  if (!project) {
    return (
      <div className="min-h-screen bg-vignette">
        <TopBar onProjectsClick={() => navigate("/projects")} />
        <main className="pt-24 px-8 md:px-16 lg:px-24 xl:px-32 pb-20">
          <div className="text-center py-16">
            <h2 className="text-xl font-semibold mb-2">Project not found</h2>
            <Button onClick={() => navigate("/projects")} variant="outline">
              Back to Projects
            </Button>
          </div>
        </main>
      </div>
    );
  }

  return (
    <div className="min-h-screen bg-vignette">
      <TopBar onProjectsClick={() => navigate("/projects")} />

      <main className="pt-24 px-8 md:px-16 lg:px-24 xl:px-32 pb-20">
        {/* Header */}
        <div className="max-w-5xl mb-12 animate-slide-up">
          <Button
            variant="ghost"
            className="mb-4 -ml-2"
            onClick={() => navigate("/projects")}
          >
            <ArrowLeft className="w-4 h-4 mr-2" />
            Back to Projects
          </Button>
          <div className="flex items-start justify-between">
            <div>
              <h1 className="text-hero mb-2">{project.name}</h1>
              {project.description && (
                <p className="text-body-large text-muted-foreground max-w-2xl">
                  {project.description}
                </p>
              )}
            </div>
            <div className="flex gap-2">
              <Button
                variant="outline"
                className="gap-2"
                onClick={() => navigate(`/projects/${numericProjectId}/molecule`)}
              >
                <Beaker className="w-4 h-4" />
                Molecule Overview
              </Button>
              <Button
                variant="outline"
                className="gap-2"
                onClick={() => navigate(`/projects/${numericProjectId}/assets`)}
              >
                <FolderOpen className="w-4 h-4" />
                Asset Hub
              </Button>
            </div>
          </div>
        </div>

        <div className="grid gap-8 lg:grid-cols-2 max-w-6xl">
          {/* Files Section */}
          <GlassCard>
            <div className="flex items-center justify-between mb-6">
              <h2 className="text-xl font-semibold">Documents</h2>
              <div>
                <input
                  type="file"
                  ref={fileInputRef}
                  onChange={handleFileSelect}
                  accept=".pdf,.doc,.docx,.txt"
                  multiple
                  className="hidden"
                />
                <Button
                  onClick={() => fileInputRef.current?.click()}
                  disabled={isUploading}
                  className="gap-2"
                >
                  {isUploading ? (
                    <>
                      <Loader2 className="w-4 h-4 animate-spin" />
                      Uploading...
                    </>
                  ) : (
                    <>
                      <Upload className="w-4 h-4" />
                      Upload
                    </>
                  )}
                </Button>
              </div>
            </div>

            {project.files.length === 0 ? (
              <div className="text-center py-12 text-muted-foreground">
                <FileText className="w-12 h-12 mx-auto mb-3 opacity-30" />
                <p>No documents uploaded yet.</p>
                <p className="text-sm">Upload PDFs or documents to analyze.</p>
              </div>
            ) : (
              <div className="space-y-3">
                {project.files.map((file) => (
                  <FileCard
                    key={file.id}
                    file={file}
                    projectId={numericProjectId}
                    onDelete={handleDelete}
                    isDeleting={isDeleting}
                  />
                ))}
              </div>
            )}
          </GlassCard>

          {/* Key Findings Section */}
          <GlassCard>
            <div className="flex items-center gap-2 mb-6">
              <Lightbulb className="w-5 h-5 text-primary" />
              <h2 className="text-xl font-semibold">Key Findings</h2>
            </div>
            <KeyFindingsSection projectId={numericProjectId} />
          </GlassCard>
        </div>
      </main>
    </div>
  );
}

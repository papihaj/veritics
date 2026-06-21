import { useState, useRef, useEffect } from "react";
import { createPortal } from "react-dom";
import { useParams, useNavigate } from "react-router-dom";
import { AppLayout } from "@/components/layout/AppLayout";
import { ProjectSidebar } from "@/components/layout/ProjectSidebar";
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
  Plus,
  RefreshCw,
} from "lucide-react";
import { Button } from "@/components/ui/button";
import { useProject, useKeyFindings, useFileUpload, useFileStatus, useFileDelete } from "@/hooks/useProjects";
import { ProjectFile, DocumentCategory, projectsApi } from "@/lib/api";

// Notion-style tag colors
const TAG_COLORS: Record<DocumentCategory, { bg: string; text: string; dot: string }> = {
  Clinical: { bg: "bg-purple-100", text: "text-purple-800", dot: "bg-purple-500" },
  Regulatory: { bg: "bg-blue-100", text: "text-blue-800", dot: "bg-blue-500" },
  Manufacturing: { bg: "bg-orange-100", text: "text-orange-800", dot: "bg-orange-500" },
  IP: { bg: "bg-cyan-100", text: "text-cyan-800", dot: "bg-cyan-500" },
  Commercial: { bg: "bg-pink-100", text: "text-pink-800", dot: "bg-pink-500" },
  Other: { bg: "bg-gray-100", text: "text-gray-800", dot: "bg-gray-500" },
};

const ALL_CATEGORIES: DocumentCategory[] = ["Clinical", "Regulatory", "Manufacturing", "IP", "Commercial", "Other"];

// Notion-style tag component
function NotionTag({ category, onRemove }: { category: DocumentCategory; onRemove?: () => void }) {
  const colors = TAG_COLORS[category];
  return (
    <span
      className={`inline-flex items-center gap-1.5 px-2 py-0.5 rounded text-xs font-medium ${colors.bg} ${colors.text}`}
    >
      <span className={`w-2 h-2 rounded-full ${colors.dot}`} />
      {category}
      {onRemove && (
        <button
          onClick={(e) => { e.stopPropagation(); onRemove(); }}
          className="ml-0.5 hover:bg-black/10 rounded p-0.5 -mr-1"
        >
          <span className="text-xs leading-none">&times;</span>
        </button>
      )}
    </span>
  );
}

// Inline tag selector (Notion-style dropdown)
function InlineTagSelector({
  currentTags,
  onUpdate,
  isUpdating,
}: {
  currentTags: DocumentCategory[];
  onUpdate: (tags: DocumentCategory[]) => void;
  isUpdating: boolean;
}) {
  const [isOpen, setIsOpen] = useState(false);
  const buttonRef = useRef<HTMLButtonElement>(null);
  const [dropdownPos, setDropdownPos] = useState<{ top: number; left: number }>({ top: 0, left: 0 });

  const addTag = (tag: DocumentCategory) => {
    if (!currentTags.includes(tag)) {
      onUpdate([...currentTags, tag]);
    }
    setIsOpen(false);
  };

  const removeTag = (tag: DocumentCategory) => {
    onUpdate(currentTags.filter(t => t !== tag));
  };

  const handleOpen = () => {
    if (buttonRef.current) {
      const rect = buttonRef.current.getBoundingClientRect();
      setDropdownPos({ top: rect.bottom + 4, left: rect.left });
    }
    setIsOpen(!isOpen);
  };

  return (
    <div className="flex flex-wrap items-center gap-1.5">
      {currentTags.map((tag) => (
        <NotionTag key={tag} category={tag} onRemove={() => removeTag(tag)} />
      ))}

      <div className="relative inline-block">
        <button
          ref={buttonRef}
          onClick={handleOpen}
          disabled={isUpdating}
          className="inline-flex items-center gap-1 px-1.5 py-0.5 rounded text-xs text-gray-400 hover:text-gray-600 hover:bg-gray-100 transition-colors"
        >
          {isUpdating ? (
            <Loader2 className="w-3 h-3 animate-spin" />
          ) : (
            <>
              <Plus className="w-3 h-3" />
              <span>Add</span>
            </>
          )}
        </button>

        {isOpen && createPortal(
          <>
            <div className="fixed inset-0 z-[9998]" onClick={() => setIsOpen(false)} />
            <div
              className="fixed z-[9999] bg-white rounded-lg shadow-lg border border-gray-200 py-1 min-w-[140px]"
              style={{ top: dropdownPos.top, left: dropdownPos.left }}
            >
              {ALL_CATEGORIES.filter(cat => !currentTags.includes(cat)).map((cat) => {
                const colors = TAG_COLORS[cat];
                return (
                  <button
                    key={cat}
                    onClick={() => addTag(cat)}
                    className="w-full flex items-center gap-2 px-3 py-1.5 text-sm hover:bg-gray-50 text-left"
                  >
                    <span className={`w-2 h-2 rounded-full ${colors.dot}`} />
                    {cat}
                  </button>
                );
              })}
              {ALL_CATEGORIES.filter(cat => !currentTags.includes(cat)).length === 0 && (
                <p className="px-3 py-2 text-xs text-gray-400">All tags added</p>
              )}
            </div>
          </>,
          document.body
        )}
      </div>
    </div>
  );
}

function FileStatusBadge({ status }: { status: ProjectFile["status"] }) {
  switch (status) {
    case "completed":
      return (
        <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded text-xs font-medium bg-green-100 text-green-700">
          <CheckCircle className="w-3 h-3" />
          Processed
        </span>
      );
    case "processing":
      return (
        <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded text-xs font-medium bg-blue-100 text-blue-700">
          <Loader2 className="w-3 h-3 animate-spin" />
          Processing
        </span>
      );
    case "pending":
      return (
        <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded text-xs font-medium bg-yellow-100 text-yellow-700">
          <Clock className="w-3 h-3" />
          Pending
        </span>
      );
    case "failed":
      return (
        <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded text-xs font-medium bg-red-100 text-red-700">
          <AlertCircle className="w-3 h-3" />
          Failed
        </span>
      );
  }
}

// Notion-style table row for a file
function FileTableRow({
  file,
  projectId,
  onDelete,
  isDeleting,
  onCategoriesUpdate,
}: {
  file: ProjectFile;
  projectId: number;
  onDelete: (fileId: number) => void;
  isDeleting: boolean;
  onCategoriesUpdate: () => void;
}) {
  const [isUpdatingCategories, setIsUpdatingCategories] = useState(false);
  const [extracting, setExtracting] = useState(false);
  const [isEditingDate, setIsEditingDate] = useState(false);
  const [localDocDate, setLocalDocDate] = useState<string | null>(null);
  const dateInputRef = useRef<HTMLInputElement>(null);

  // Enable polling when file is processing OR when we just triggered extraction
  const shouldPoll = file.status === "pending" || file.status === "processing" || extracting;
  const { fileStatus, refetch: refetchStatus } = useFileStatus(
    projectId,
    file.id,
    shouldPoll
  );

  const currentStatus = fileStatus?.status ?? file.status;
  const currentFile = fileStatus ?? file;
  const categories = (fileStatus?.categories ?? file.categories ?? []) as DocumentCategory[];

  // Stop local extracting flag once backend confirms completed/failed
  useEffect(() => {
    if (extracting && currentStatus !== "processing" && currentStatus !== "pending") {
      setExtracting(false);
      onCategoriesUpdate(); // Refresh project data to pick up new insights
    }
  }, [extracting, currentStatus]);

  const handleUpdateCategories = async (newCategories: DocumentCategory[]) => {
    setIsUpdatingCategories(true);
    try {
      const result = await projectsApi.updateFileCategories(projectId, file.id, newCategories);
      if (result.status === "processing") {
        setExtracting(true);
      }
      onCategoriesUpdate();
    } catch (error) {
      console.error("Failed to update categories:", error);
    } finally {
      setIsUpdatingCategories(false);
    }
  };

  return (
    <tr className="border-b border-gray-100 hover:bg-gray-50/50 group">
      {/* File Name */}
      <td className="py-3 px-3">
        <div className="flex items-center gap-2">
          <FileText className="w-4 h-4 text-gray-400 flex-shrink-0" />
          <div className="min-w-0">
            <p className="font-medium text-sm text-gray-900 truncate">{currentFile.filename}</p>
            {isEditingDate ? (
              <input
                ref={dateInputRef}
                type="date"
                className="text-xs text-gray-500 border border-gray-300 rounded px-1 py-0.5 w-[130px] focus:outline-none focus:ring-1 focus:ring-blue-400"
                defaultValue={
                  (localDocDate || currentFile.document_date
                    ? new Date(localDocDate || currentFile.document_date!).toISOString().split("T")[0]
                    : new Date(currentFile.uploaded_at).toISOString().split("T")[0]
                  )
                }
                onBlur={async (e) => {
                  setIsEditingDate(false);
                  const val = e.target.value;
                  if (!val) return;
                  try {
                    await projectsApi.updateDocumentDate(projectId, file.id, new Date(val).toISOString());
                    setLocalDocDate(new Date(val).toISOString());
                  } catch (err) {
                    console.error("Failed to update document date:", err);
                  }
                }}
                onKeyDown={(e) => {
                  if (e.key === "Enter") (e.target as HTMLInputElement).blur();
                  if (e.key === "Escape") setIsEditingDate(false);
                }}
                autoFocus
              />
            ) : (
              <p
                className="text-xs text-gray-500 cursor-pointer hover:text-blue-600 hover:underline"
                title="Click to edit document date"
                onClick={() => setIsEditingDate(true)}
              >
                {localDocDate || currentFile.document_date
                  ? new Date(localDocDate || currentFile.document_date!).toLocaleDateString()
                  : new Date(currentFile.uploaded_at).toLocaleDateString()}
              </p>
            )}
          </div>
        </div>
      </td>

      {/* Status */}
      <td className="py-3 px-3 whitespace-nowrap">
        <FileStatusBadge status={currentStatus} />
        {currentFile.error_message && (
          <p className="text-xs text-red-500 mt-1 truncate max-w-[100px]" title={currentFile.error_message}>
            {currentFile.error_message}
          </p>
        )}
      </td>

      {/* Tags */}
      <td className="py-3 px-3">
        {currentStatus === "failed" ? (
          <span className="text-xs text-gray-400">—</span>
        ) : (
          <InlineTagSelector
            currentTags={categories}
            onUpdate={handleUpdateCategories}
            isUpdating={isUpdatingCategories}
          />
        )}
      </td>

      {/* Actions */}
      <td className="py-1 px-2">
        <div className="flex flex-col items-center gap-0.5">
          <Button
            variant="ghost"
            size="icon"
            className="h-7 w-7 opacity-0 group-hover:opacity-100 transition-opacity text-gray-400 hover:text-blue-500"
            onClick={async () => {
              try {
                await projectsApi.reprocessFile(projectId, file.id);
                setExtracting(true);
                onCategoriesUpdate();
              } catch (err) {
                console.error("Failed to reprocess file:", err);
              }
            }}
            disabled={currentStatus === "processing" || currentStatus === "pending"}
            title="Reprocess file"
          >
            <RefreshCw className="w-4 h-4" />
          </Button>
          <Button
            variant="ghost"
            size="icon"
            className="h-7 w-7 opacity-0 group-hover:opacity-100 transition-opacity text-gray-400 hover:text-red-500"
            onClick={() => onDelete(file.id)}
            disabled={isDeleting}
            title="Delete file"
          >
            {isDeleting ? (
              <Loader2 className="w-4 h-4 animate-spin" />
            ) : (
              <Trash2 className="w-4 h-4" />
            )}
          </Button>
        </div>
      </td>
    </tr>
  );
}

// Notion-style documents table
function DocumentsTable({
  files,
  uploadingFiles,
  projectId,
  onDelete,
  isDeleting,
  onRefresh,
  onCancelUpload,
}: {
  files: ProjectFile[];
  uploadingFiles: { id: string; filename: string }[];
  projectId: number;
  onDelete: (fileId: number) => void;
  isDeleting: boolean;
  onRefresh: () => void;
  onCancelUpload: (id: string) => void;
}) {
  return (
    <div className="-mx-4">
      <table className="w-full">
        <thead>
          <tr className="border-b border-gray-200">
            <th className="text-left py-2 px-3 text-xs font-medium text-gray-500 uppercase tracking-wider">
              Name
            </th>
            <th className="text-left py-2 px-3 text-xs font-medium text-gray-500 uppercase tracking-wider whitespace-nowrap">
              Status
            </th>
            <th className="text-left py-2 px-3 text-xs font-medium text-gray-500 uppercase tracking-wider">
              Tags
            </th>
            <th className="py-2 px-2 w-16"></th>
          </tr>
        </thead>
        <tbody>
          {uploadingFiles.map((file) => (
            <tr key={file.id} className="border-b border-gray-100 bg-gray-50/40">
              <td className="py-3 px-3">
                <div className="flex items-center gap-2">
                  <FileText className="w-4 h-4 text-gray-400 flex-shrink-0" />
                  <div className="min-w-0">
                    <p className="font-medium text-sm text-gray-900 truncate">{file.filename}</p>
                    <p className="text-xs text-gray-500">Uploading...</p>
                  </div>
                </div>
              </td>
              <td className="py-3 px-3 whitespace-nowrap">
                <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded text-xs font-medium bg-gray-100 text-gray-600">
                  <Loader2 className="w-3 h-3 animate-spin" />
                  Uploading
                </span>
              </td>
              <td className="py-3 px-3">
                <span className="text-xs text-gray-400">—</span>
              </td>
              <td className="py-1 px-2">
                <div className="flex flex-col items-center gap-0.5">
                  <Button
                    variant="ghost"
                    size="icon"
                    className="h-7 w-7 text-gray-400 hover:text-red-500"
                    onClick={() => onCancelUpload(file.id)}
                    title="Cancel upload"
                  >
                    <Trash2 className="w-4 h-4" />
                  </Button>
                </div>
              </td>
            </tr>
          ))}
          {files.map((file) => (
            <FileTableRow
              key={file.id}
              file={file}
              projectId={projectId}
              onDelete={onDelete}
              isDeleting={isDeleting}
              onCategoriesUpdate={onRefresh}
            />
          ))}
        </tbody>
      </table>
    </div>
  );
}

const SECTION_COLORS: Record<string, { bg: string; text: string; border: string }> = {
  clinical: { bg: "bg-purple-50", text: "text-purple-700", border: "border-purple-200" },
  regulatory: { bg: "bg-blue-50", text: "text-blue-700", border: "border-blue-200" },
  manufacturing: { bg: "bg-orange-50", text: "text-orange-700", border: "border-orange-200" },
  ip: { bg: "bg-cyan-50", text: "text-cyan-700", border: "border-cyan-200" },
  commercial: { bg: "bg-pink-50", text: "text-pink-700", border: "border-pink-200" },
  strategic: { bg: "bg-green-50", text: "text-green-700", border: "border-green-200" },
  risk: { bg: "bg-red-50", text: "text-red-700", border: "border-red-200" },
  benchmark: { bg: "bg-indigo-50", text: "text-indigo-700", border: "border-indigo-200" },
};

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
    <div className="space-y-3">
      {keyFindings.map((finding) => {
        const category = finding.category || "";
        const colors = SECTION_COLORS[category] || { bg: "bg-primary/5", text: "text-primary", border: "border-primary/20" };
        return (
          <div
            key={finding.id}
            className={`p-4 rounded-lg ${colors.bg} border ${colors.border}`}
          >
            <div className="flex items-start gap-3">
              <Lightbulb className={`w-5 h-5 ${colors.text} mt-0.5 flex-shrink-0`} />
              <div className="flex-1">
                {finding.section_heading && (
                  <span className={`inline-block text-xs font-semibold ${colors.text} px-2 py-0.5 rounded mb-1.5`}>
                    {finding.section_heading}
                  </span>
                )}
                <p className="text-sm text-gray-800">{finding.content}</p>
                <div className="flex items-center gap-3 mt-2 text-xs text-muted-foreground">
                  {finding.source && <span>Source: {finding.source}</span>}
                  {finding.page && <span>Page {finding.page}</span>}
                </div>
              </div>
            </div>
          </div>
        );
      })}
    </div>
  );
}

const PROCESSING_MESSAGES = [
  "Analyzing your documents... this may take a minute or two.",
  "Grab a coffee -- our AI is reading the fine print so you don't have to.",
  "Did you know? The average FDA review takes 12 months. We're a bit faster.",
  "Extracting insights... even our LLM needs a moment to digest 200-page PDFs.",
  "Still crunching... unlike clinical trials, this won't take years.",
  "Almost there... cross-referencing molecules, patents, and regulatory data.",
];

function ProcessingToast({ files }: { files: ProjectFile[] }) {
  const [messageIndex, setMessageIndex] = useState(0);
  const isProcessing = files.some(
    (f) => f.status === "pending" || f.status === "processing"
  );

  useEffect(() => {
    if (!isProcessing) return;
    // Pick a random starting message
    setMessageIndex(Math.floor(Math.random() * PROCESSING_MESSAGES.length));

    const interval = setInterval(() => {
      setMessageIndex((prev) => (prev + 1) % PROCESSING_MESSAGES.length);
    }, 30_000);

    return () => clearInterval(interval);
  }, [isProcessing]);

  if (!isProcessing) return null;

  return (
    <div className="fixed bottom-6 right-6 z-50 max-w-sm animate-slide-up">
      <div className="bg-white border border-gray-200 rounded-xl shadow-lg p-4 flex items-start gap-3">
        <div className="mt-0.5">
          <Loader2 className="w-5 h-5 animate-spin text-primary" />
        </div>
        <div className="flex-1 min-w-0">
          <p className="text-sm font-medium text-gray-900">Processing Documents</p>
          <p className="text-xs text-gray-500 mt-1 transition-all duration-500">
            {PROCESSING_MESSAGES[messageIndex]}
          </p>
        </div>
      </div>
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
  const [uploadingFiles, setUploadingFiles] = useState<
    { id: string; filename: string; controller: AbortController }[]
  >([]);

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
      const controller = new AbortController();
      const tempId = `${Date.now()}-${file.name}-${Math.random().toString(36).slice(2, 8)}`;
      setUploadingFiles((prev) => [...prev, { id: tempId, filename: file.name, controller }]);
      try {
        await uploadFile({ file, signal: controller.signal });
        setUploadingFiles((prev) => prev.filter((item) => item.id !== tempId));
        refetch();
      } catch (error) {
        if (!(error instanceof Error && error.name === "AbortError")) {
          console.error("Failed to upload file:", error);
        }
        setUploadingFiles((prev) => prev.filter((item) => item.id !== tempId));
      }
    }

    // Reset input
    if (fileInputRef.current) {
      fileInputRef.current.value = "";
    }
  };

  const handleCancelUpload = (id: string) => {
    setUploadingFiles((prev) => {
      const target = prev.find((item) => item.id === id);
      if (target) {
        target.controller.abort();
      }
      return prev.filter((item) => item.id !== id);
    });
  };

  if (isLoading) {
    return (
      <AppLayout projectName="Loading...">
        <div className="flex items-center justify-center py-16">
          <Loader2 className="w-8 h-8 animate-spin text-muted-foreground" />
        </div>
      </AppLayout>
    );
  }

  if (!project) {
    return (
      <AppLayout projectName="Not Found">
        <div className="text-center py-16">
          <h2 className="text-xl font-semibold mb-2">Project not found</h2>
          <Button onClick={() => navigate("/projects")} variant="outline">
            Back to Projects
          </Button>
        </div>
      </AppLayout>
    );
  }

  return (
    <AppLayout projectName={project.name} projectId={numericProjectId}>
      <div className="flex gap-8">
        <ProjectSidebar />

        <div className="flex-1 max-w-6xl">
          {/* Header */}
          <div className="mb-12 animate-slide-up">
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
              <div />
            </div>
          </div>

          <div className="flex flex-col gap-8">
            {/* Files Section */}
            <GlassCard className="soft-panel">
              <div className="flex items-center justify-between mb-4">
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
                <DocumentsTable
                  files={project.files}
                  uploadingFiles={uploadingFiles.map(({ id, filename }) => ({ id, filename }))}
                  projectId={numericProjectId}
                  onDelete={handleDelete}
                  isDeleting={isDeleting}
                  onRefresh={refetch}
                  onCancelUpload={handleCancelUpload}
                />
              )}
            </GlassCard>

            {/* Key Findings Section */}
            <GlassCard className="soft-panel">
              <div className="flex items-center gap-2 mb-6">
                <Lightbulb className="w-5 h-5 text-primary" />
                <h2 className="text-xl font-semibold">Key Findings</h2>
              </div>
              <KeyFindingsSection projectId={numericProjectId} />
            </GlassCard>
          </div>
        </div>
      </div>

      <ProcessingToast files={project.files} />
    </AppLayout>
  );
}

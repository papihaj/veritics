import { AppLayout } from "@/components/layout/AppLayout";
import { GlassCard } from "@/components/ui/GlassCard";
import { FileUpload } from "@/components/FileUpload";
import { useFiles } from "@/hooks/useFiles";
import { Loader2, FileText, File, Folder } from "lucide-react";

// Get file icon based on extension
const getFileIcon = (filename: string) => {
  const ext = filename.split('.').pop()?.toLowerCase();
  switch (ext) {
    case 'pdf':
      return <span className="flex items-center justify-center w-10 h-10 rounded-lg bg-red-500/10 text-red-600 text-xs font-bold">PDF</span>;
    case 'xlsx':
    case 'xls':
      return <span className="flex items-center justify-center w-10 h-10 rounded-lg bg-green-500/10 text-green-600 text-xs font-bold">XLS</span>;
    case 'docx':
    case 'doc':
      return <span className="flex items-center justify-center w-10 h-10 rounded-lg bg-blue-500/10 text-blue-600 text-xs font-bold">DOC</span>;
    case 'pptx':
    case 'ppt':
      return <span className="flex items-center justify-center w-10 h-10 rounded-lg bg-orange-500/10 text-orange-600 text-xs font-bold">PPT</span>;
    default:
      return <File className="w-5 h-5 text-muted-foreground" />;
  }
};

export default function MyFiles() {
  const { files, isLoading, invalidateFiles } = useFiles();

  return (
    <AppLayout>
      <div className="max-w-4xl space-y-8">
        {/* Header */}
        <div className="animate-slide-up">
          <h1 className="text-hero mb-4">My Files</h1>
          <p className="text-body-large text-muted-foreground">
            Upload and manage your documents. Files are securely stored and accessible only to you.
          </p>
        </div>

        {/* Upload Section */}
        <GlassCard className="animate-slide-up" style={{ animationDelay: '100ms' }}>
          <h2 className="text-lg font-semibold mb-4">Upload Documents</h2>
          <FileUpload onUploadComplete={invalidateFiles} />
        </GlassCard>

        {/* Files List */}
        <GlassCard className="animate-slide-up" style={{ animationDelay: '200ms' }}>
          <div className="flex items-center justify-between mb-6">
            <h2 className="text-lg font-semibold">Your Documents</h2>
            <span className="text-sm text-muted-foreground">
              {files.length} {files.length === 1 ? 'file' : 'files'}
            </span>
          </div>

          {isLoading ? (
            <div className="flex items-center justify-center py-12">
              <Loader2 className="w-6 h-6 animate-spin text-muted-foreground" />
            </div>
          ) : files.length === 0 ? (
            <div className="flex flex-col items-center justify-center py-12 text-center">
              <Folder className="w-12 h-12 text-muted-foreground/30 mb-4" />
              <p className="text-muted-foreground">No files uploaded yet</p>
              <p className="text-sm text-muted-foreground/70">
                Upload your first document using the form above
              </p>
            </div>
          ) : (
            <div className="border border-border/50 rounded-xl overflow-hidden">
              {/* Header */}
              <div className="flex items-center gap-4 px-4 py-3 bg-muted/20 border-b border-border/50 text-sm font-medium text-muted-foreground">
                <div className="flex-1">Name</div>
                <div className="w-32 text-right">Location</div>
              </div>
              {/* File Rows */}
              {files.map((file, i) => (
                <div
                  key={file.s3_key}
                  className={`flex items-center gap-4 px-4 py-3 hover:bg-muted/20 transition-colors ${
                    i !== files.length - 1 ? 'border-b border-border/30' : ''
                  }`}
                >
                  <div className="flex items-center gap-3 flex-1 min-w-0">
                    {getFileIcon(file.filename)}
                    <span className="font-medium truncate">{file.filename}</span>
                  </div>
                  <div className="w-32 text-right text-sm text-muted-foreground truncate">
                    Cloud Storage
                  </div>
                </div>
              ))}
            </div>
          )}
        </GlassCard>
      </div>
    </AppLayout>
  );
}

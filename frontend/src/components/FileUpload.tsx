import { useState, useRef, forwardRef, useImperativeHandle } from 'react';
import { Button } from '@/components/ui/button';
import { Progress } from '@/components/ui/progress';
import { Alert, AlertDescription } from '@/components/ui/alert';
import { Upload, File, CheckCircle2, AlertCircle, X } from 'lucide-react';
import { filesApi } from '@/lib/api';
import { cn } from '@/lib/utils';

interface FileUploadProps {
  onUploadComplete?: () => void;
  onUploadStart?: (file: File) => void;
  onUploadFinish?: () => void;
  onUploadCancel?: () => void;
  onUploadError?: () => void;
  className?: string;
}

export interface FileUploadHandle {
  cancelUpload: () => void;
}

export const FileUpload = forwardRef<FileUploadHandle, FileUploadProps>(function FileUpload(
  { onUploadComplete, onUploadStart, onUploadFinish, onUploadCancel, onUploadError, className },
  ref
) {
  const [isDragging, setIsDragging] = useState(false);
  const [isUploading, setIsUploading] = useState(false);
  const [uploadProgress, setUploadProgress] = useState(0);
  const [error, setError] = useState<string | null>(null);
  const [success, setSuccess] = useState<string | null>(null);
  const fileInputRef = useRef<HTMLInputElement>(null);
  const uploadAbortRef = useRef<AbortController | null>(null);
  const progressIntervalRef = useRef<number | null>(null);

  const handleDragOver = (e: React.DragEvent) => {
    e.preventDefault();
    setIsDragging(true);
  };

  const handleDragLeave = (e: React.DragEvent) => {
    e.preventDefault();
    setIsDragging(false);
  };

  const handleDrop = async (e: React.DragEvent) => {
    e.preventDefault();
    setIsDragging(false);

    const files = Array.from(e.dataTransfer.files);
    if (files.length > 0) {
      await uploadFile(files[0]);
    }
  };

  const handleFileSelect = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const files = e.target.files;
    if (files && files.length > 0) {
      await uploadFile(files[0]);
    }
  };

  const uploadFile = async (file: File) => {
    setError(null);
    setSuccess(null);
    setIsUploading(true);
    setUploadProgress(0);
    onUploadStart?.(file);

    if (uploadAbortRef.current) {
      uploadAbortRef.current.abort();
    }
    const abortController = new AbortController();
    uploadAbortRef.current = abortController;

    // Simulate progress (since we don't have real progress tracking)
    const progressInterval = window.setInterval(() => {
      setUploadProgress((prev) => Math.min(prev + 10, 90));
    }, 200);
    progressIntervalRef.current = progressInterval;

    try {
      const result = await filesApi.upload(file, { signal: abortController.signal });
      if (uploadAbortRef.current !== abortController) {
        return;
      }
      clearInterval(progressInterval);
      progressIntervalRef.current = null;
      setUploadProgress(100);
      uploadAbortRef.current = null;
      setSuccess(`Successfully uploaded: ${result.filename}`);
      onUploadFinish?.();

      // Reset after a delay
      setTimeout(() => {
        setUploadProgress(0);
        setIsUploading(false);
        setSuccess(null);
        onUploadComplete?.();
      }, 2000);
    } catch (err) {
      clearInterval(progressInterval);
      progressIntervalRef.current = null;
      if (uploadAbortRef.current !== abortController) {
        return;
      }
      uploadAbortRef.current = null;
      if (err instanceof Error && err.name === 'AbortError') {
        setError('Upload canceled');
        onUploadCancel?.();
      } else {
        setError(err instanceof Error ? err.message : 'Upload failed');
        onUploadError?.();
      }
      setIsUploading(false);
      setUploadProgress(0);
    }

    // Reset file input
    if (fileInputRef.current) {
      fileInputRef.current.value = '';
    }
  };

  const cancelUpload = () => {
    if (!isUploading) return;
    uploadAbortRef.current?.abort();
    uploadAbortRef.current = null;
    if (progressIntervalRef.current !== null) {
      clearInterval(progressIntervalRef.current);
      progressIntervalRef.current = null;
    }
    setIsUploading(false);
    setUploadProgress(0);
    setSuccess(null);
    onUploadCancel?.();
    if (fileInputRef.current) {
      fileInputRef.current.value = '';
    }
  };

  useImperativeHandle(ref, () => ({
    cancelUpload,
  }));

  return (
    <div className={cn("space-y-4", className)}>
      <div
        onDragOver={handleDragOver}
        onDragLeave={handleDragLeave}
        onDrop={handleDrop}
        onClick={() => fileInputRef.current?.click()}
        className={cn(
          "border-2 border-dashed rounded-xl p-8 text-center cursor-pointer transition-all",
          isDragging
            ? "border-primary bg-primary/5"
            : "border-border/50 hover:border-primary/50 hover:bg-muted/30",
          isUploading && "pointer-events-none opacity-70"
        )}
      >
        <input
          ref={fileInputRef}
          type="file"
          onChange={handleFileSelect}
          className="hidden"
          accept=".pdf,.doc,.docx,.xls,.xlsx,.ppt,.pptx,.txt,.csv"
        />

        <div className="flex flex-col items-center gap-3">
          <div className={cn(
            "w-12 h-12 rounded-full flex items-center justify-center",
            isDragging ? "bg-primary/10" : "bg-muted"
          )}>
            <Upload className={cn(
              "w-6 h-6",
              isDragging ? "text-primary" : "text-muted-foreground"
            )} />
          </div>

          <div>
            <p className="font-medium">
              {isDragging ? "Drop your file here" : "Drag and drop a file, or click to browse"}
            </p>
            <p className="text-sm text-muted-foreground mt-1">
              Supports PDF, DOC, XLS, PPT, and more
            </p>
          </div>
        </div>
      </div>

      {isUploading && (
        <div className="space-y-2">
          <div className="flex items-center justify-between gap-2">
            <div className="flex items-center gap-2">
              <File className="w-4 h-4 text-muted-foreground" />
              <span className="text-sm">Uploading...</span>
            </div>
            <Button
              type="button"
              variant="ghost"
              size="sm"
              className="h-auto p-0 hover:bg-transparent text-destructive"
              onClick={cancelUpload}
            >
              <X className="h-4 w-4" />
              <span className="sr-only">Cancel upload</span>
            </Button>
          </div>
          <Progress value={uploadProgress} className="h-2" />
        </div>
      )}

      {error && (
        <Alert variant="destructive">
          <AlertCircle className="h-4 w-4" />
          <AlertDescription className="flex items-center justify-between">
            {error}
            <Button
              variant="ghost"
              size="sm"
              className="h-auto p-0 hover:bg-transparent"
              onClick={() => setError(null)}
            >
              <X className="h-4 w-4" />
            </Button>
          </AlertDescription>
        </Alert>
      )}

      {success && (
        <Alert className="border-green-500/50 bg-green-500/10">
          <CheckCircle2 className="h-4 w-4 text-green-500" />
          <AlertDescription className="text-green-600">{success}</AlertDescription>
        </Alert>
      )}
    </div>
  );
});

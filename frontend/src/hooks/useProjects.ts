import React from 'react';
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import { projectsApi, Project, ProjectDetail, KeyFinding, MoleculeData, ClinicalHighlight, StrategicHighlight, Risk, CreateProjectRequest, AssetSection, CreateCommentRequest, BenchmarkData, DecisionMetrics, DecisionSupportData, DecisionSupportOverrides } from '@/lib/api';

export function useProjects() {
  const queryClient = useQueryClient();

  const { data, isLoading, error, refetch } = useQuery({
    queryKey: ['projects'],
    queryFn: async () => {
      const response = await projectsApi.list();
      return response.projects;
    },
  });

  const createMutation = useMutation({
    mutationFn: (data: CreateProjectRequest) => projectsApi.create(data),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['projects'] });
    },
  });

  const deleteMutation = useMutation({
    mutationFn: (projectId: number) => projectsApi.delete(projectId),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['projects'] });
    },
  });

  return {
    projects: data ?? [],
    isLoading,
    error,
    refetch,
    createProject: createMutation.mutateAsync,
    isCreating: createMutation.isPending,
    deleteProject: deleteMutation.mutateAsync,
    isDeleting: deleteMutation.isPending,
  };
}

export function useProject(projectId: number | null) {
  const queryClient = useQueryClient();
  const prevProcessingRef = React.useRef(false);

  const { data, isLoading, error, refetch } = useQuery({
    queryKey: ['project', projectId],
    queryFn: async () => {
      if (!projectId) return null;
      const response = await projectsApi.get(projectId);
      return response.project;
    },
    enabled: !!projectId,
    refetchInterval: (query) => {
      const project = query.state.data;
      if (!project) return false;
      const hasInflight = project.files?.some(
        (f: { status: string }) => f.status === 'pending' || f.status === 'processing'
      );
      return hasInflight ? 3000 : false;
    },
  });

  // When all files finish processing, invalidate related queries
  const hasInflight = data?.files?.some(
    (f: { status: string }) => f.status === 'pending' || f.status === 'processing'
  ) ?? false;

  React.useEffect(() => {
    if (prevProcessingRef.current && !hasInflight && projectId) {
      queryClient.invalidateQueries({ queryKey: ['keyFindings', projectId] });
      queryClient.invalidateQueries({ queryKey: ['assets', projectId] });
      queryClient.invalidateQueries({ queryKey: ['moleculeData', projectId] });
      queryClient.invalidateQueries({ queryKey: ['clinicalHighlights', projectId] });
      queryClient.invalidateQueries({ queryKey: ['strategicHighlights', projectId] });
      queryClient.invalidateQueries({ queryKey: ['risks', projectId] });
      queryClient.invalidateQueries({ queryKey: ['decisionMetrics', projectId] });
      queryClient.invalidateQueries({ queryKey: ['decisionSupport', projectId] });
      queryClient.invalidateQueries({ queryKey: ['benchmarks', projectId] });
    }
    prevProcessingRef.current = hasInflight;
  }, [hasInflight, projectId, queryClient]);

  return {
    project: data,
    isLoading,
    error,
    refetch,
  };
}

export function useKeyFindings(projectId: number | null) {
  const { data, isLoading, error, refetch } = useQuery({
    queryKey: ['keyFindings', projectId],
    queryFn: async () => {
      if (!projectId) return [];
      const response = await projectsApi.getKeyFindings(projectId);
      return response.key_findings;
    },
    enabled: !!projectId,
  });

  return {
    keyFindings: data ?? [],
    isLoading,
    error,
    refetch,
  };
}

export function useFileUpload(projectId: number) {
  const queryClient = useQueryClient();

  const uploadMutation = useMutation({
    mutationFn: (input: { file: File; signal?: AbortSignal }) =>
      projectsApi.uploadFile(projectId, input.file, { signal: input.signal }),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['project', projectId] });
      queryClient.invalidateQueries({ queryKey: ['projects'] });
    },
  });

  return {
    uploadFile: uploadMutation.mutateAsync,
    isUploading: uploadMutation.isPending,
    uploadError: uploadMutation.error,
  };
}

export function useFileDelete(projectId: number) {
  const queryClient = useQueryClient();

  const deleteMutation = useMutation({
    mutationFn: (fileId: number) => projectsApi.deleteFile(projectId, fileId),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['project', projectId] });
      queryClient.invalidateQueries({ queryKey: ['projects'] });
      queryClient.invalidateQueries({ queryKey: ['keyFindings', projectId] });
      queryClient.invalidateQueries({ queryKey: ['assets', projectId] });
    },
  });

  return {
    deleteFile: deleteMutation.mutateAsync,
    isDeleting: deleteMutation.isPending,
    deleteError: deleteMutation.error,
  };
}

export function useFileStatus(projectId: number, fileId: number | null, enabled = true) {
  const startTimeRef = React.useRef<number>(Date.now());
  const MAX_POLL_DURATION_MS = 5 * 60 * 1000; // 5 minutes max polling time

  const { data, isLoading, error, refetch } = useQuery({
    queryKey: ['fileStatus', projectId, fileId],
    queryFn: async () => {
      if (!fileId) return null;
      return projectsApi.getFileStatus(projectId, fileId);
    },
    enabled: enabled && !!fileId,
    refetchInterval: (query) => {
      // Poll every 2 seconds if file is still processing
      const status = query.state.data?.status;
      if (status === 'pending' || status === 'processing') {
        // Stop polling after max duration to prevent infinite loops
        const elapsed = Date.now() - startTimeRef.current;
        if (elapsed > MAX_POLL_DURATION_MS) {
          console.warn(`File ${fileId} polling timeout after ${MAX_POLL_DURATION_MS / 1000}s`);
          return false;
        }
        return 2000;
      }
      return false;
    },
  });

  // Reset start time when fileId changes or when polling resumes
  const currentStatus = data?.status;
  React.useEffect(() => {
    startTimeRef.current = Date.now();
  }, [fileId]);

  // Reset the polling timer when status transitions back to processing
  React.useEffect(() => {
    if (currentStatus === 'pending' || currentStatus === 'processing') {
      startTimeRef.current = Date.now();
    }
  }, [currentStatus]);

  return {
    fileStatus: data,
    isLoading,
    error,
    refetch,
  };
}

export function useMoleculeData(projectId: number | null) {
  const { data, isLoading, error, refetch } = useQuery({
    queryKey: ['moleculeData', projectId],
    queryFn: async () => {
      if (!projectId) return null;
      const response = await projectsApi.getMoleculeData(projectId);
      return response.molecule;
    },
    enabled: !!projectId,
  });

  return {
    moleculeData: data,
    isLoading,
    error,
    refetch,
  };
}

export function useClinicalHighlights(projectId: number | null) {
  const { data, isLoading, error, refetch } = useQuery({
    queryKey: ['clinicalHighlights', projectId],
    queryFn: async () => {
      if (!projectId) return [];
      const response = await projectsApi.getClinicalHighlights(projectId);
      return response.clinical_highlights;
    },
    enabled: !!projectId,
  });

  return {
    clinicalHighlights: data ?? [],
    isLoading,
    error,
    refetch,
  };
}

export function useStrategicHighlights(projectId: number | null) {
  const { data, isLoading, error, refetch } = useQuery({
    queryKey: ['strategicHighlights', projectId],
    queryFn: async () => {
      if (!projectId) return [];
      const response = await projectsApi.getStrategicHighlights(projectId);
      return response.strategic_highlights;
    },
    enabled: !!projectId,
  });

  return {
    strategicHighlights: data ?? [],
    isLoading,
    error,
    refetch,
  };
}

export function useRisks(projectId: number | null) {
  const { data, isLoading, error, refetch } = useQuery({
    queryKey: ['risks', projectId],
    queryFn: async () => {
      if (!projectId) return [];
      const response = await projectsApi.getRisks(projectId);
      return response.risks;
    },
    enabled: !!projectId,
  });

  return {
    risks: data ?? [],
    isLoading,
    error,
    refetch,
  };
}

export function useAssets(projectId: number | null) {
  const { data, isLoading, error, refetch } = useQuery({
    queryKey: ['assets', projectId],
    queryFn: async () => {
      if (!projectId) return [];
      const response = await projectsApi.getAssets(projectId);
      return response.assets;
    },
    enabled: !!projectId,
  });

  return {
    assets: data ?? [],
    isLoading,
    error,
    refetch,
  };
}

export function useComments(projectId: number | null, category?: string, fileId?: number) {
  const { data, isLoading, error, refetch } = useQuery({
    queryKey: ['comments', projectId, category, fileId],
    queryFn: async () => {
      if (!projectId) return [];
      const response = await projectsApi.getComments(projectId, category, fileId);
      return response.comments;
    },
    enabled: !!projectId,
  });

  return {
    comments: data ?? [],
    isLoading,
    error,
    refetch,
  };
}

export function useCommentCounts(projectId: number | null) {
  const { data, isLoading, error, refetch } = useQuery({
    queryKey: ['commentCounts', projectId],
    queryFn: async () => {
      if (!projectId) return {};
      const response = await projectsApi.getCommentCounts(projectId);
      return response.counts;
    },
    enabled: !!projectId,
  });

  return {
    commentCounts: data ?? {},
    isLoading,
    error,
    refetch,
  };
}

export function useCreateComment(projectId: number) {
  const queryClient = useQueryClient();

  const mutation = useMutation({
    mutationFn: (data: CreateCommentRequest) => projectsApi.createComment(projectId, data),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['comments', projectId] });
      queryClient.invalidateQueries({ queryKey: ['commentCounts', projectId] });
    },
  });

  return {
    createComment: mutation.mutateAsync,
    isCreating: mutation.isPending,
  };
}

export function useBenchmarks(projectId: number | null) {
  const { data, isLoading, error, refetch } = useQuery({
    queryKey: ['benchmarks', projectId],
    queryFn: async () => {
      if (!projectId) return null;
      return projectsApi.getBenchmarks(projectId);
    },
    enabled: !!projectId,
  });

  return {
    benchmarks: data,
    isLoading,
    error,
    refetch,
  };
}

export function useDecisionMetrics(projectId: number | null) {
  const { data, isLoading, error, refetch } = useQuery({
    queryKey: ['decisionMetrics', projectId],
    queryFn: async () => {
      if (!projectId) return null;
      return projectsApi.getDecisionMetrics(projectId);
    },
    enabled: !!projectId,
  });

  return {
    metrics: data,
    isLoading,
    error,
    refetch,
  };
}

export function useDecisionSupport(projectId: number | null, overrides?: DecisionSupportOverrides) {
  const { data, isLoading, error, refetch } = useQuery({
    queryKey: ['decisionSupport', projectId, overrides],
    queryFn: async () => {
      if (!projectId) return null;
      return projectsApi.getDecisionSupport(projectId, overrides);
    },
    enabled: !!projectId,
  });

  return {
    decisionSupport: data,
    isLoading,
    error,
    refetch,
  };
}

export function useDeleteComment(projectId: number) {
  const queryClient = useQueryClient();

  const mutation = useMutation({
    mutationFn: (commentId: number) => projectsApi.deleteComment(projectId, commentId),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['comments', projectId] });
      queryClient.invalidateQueries({ queryKey: ['commentCounts', projectId] });
    },
  });

  return {
    deleteComment: mutation.mutateAsync,
    isDeleting: mutation.isPending,
  };
}

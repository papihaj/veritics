import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import { projectsApi, Project, ProjectDetail, KeyFinding, CreateProjectRequest } from '@/lib/api';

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

  return {
    projects: data ?? [],
    isLoading,
    error,
    refetch,
    createProject: createMutation.mutateAsync,
    isCreating: createMutation.isPending,
  };
}

export function useProject(projectId: number | null) {
  const { data, isLoading, error, refetch } = useQuery({
    queryKey: ['project', projectId],
    queryFn: async () => {
      if (!projectId) return null;
      const response = await projectsApi.get(projectId);
      return response.project;
    },
    enabled: !!projectId,
  });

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
    mutationFn: (file: File) => projectsApi.uploadFile(projectId, file),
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

export function useFileStatus(projectId: number, fileId: number | null, enabled = true) {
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
        return 2000;
      }
      return false;
    },
  });

  return {
    fileStatus: data,
    isLoading,
    error,
    refetch,
  };
}

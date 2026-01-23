import { useQuery, useQueryClient } from '@tanstack/react-query';
import { filesApi, FileInfo } from '@/lib/api';

export function useFiles() {
  const queryClient = useQueryClient();

  const { data, isLoading, error, refetch } = useQuery({
    queryKey: ['files'],
    queryFn: async () => {
      const response = await filesApi.list();
      return response.files;
    },
  });

  const invalidateFiles = () => {
    queryClient.invalidateQueries({ queryKey: ['files'] });
  };

  return {
    files: data ?? [],
    isLoading,
    error,
    refetch,
    invalidateFiles,
  };
}

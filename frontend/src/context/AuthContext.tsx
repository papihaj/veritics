import { createContext, useContext, useState, useEffect, ReactNode } from 'react';
import { authApi, getToken, removeToken } from '@/lib/api';

interface User {
  email: string;
}

interface AuthContextType {
  user: User | null;
  isAuthenticated: boolean;
  isLoading: boolean;
  login: (email: string, password: string) => Promise<void>;
  signup: (email: string, password: string) => Promise<void>;
  logout: () => void;
}

const AuthContext = createContext<AuthContextType | undefined>(undefined);

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<User | null>(null);
  const [isLoading, setIsLoading] = useState(true);

  // Check for existing token on mount
  useEffect(() => {
    const token = getToken();
    if (token) {
      // For now, we just check if token exists
      // In production, you'd validate the token with the backend
      const storedEmail = localStorage.getItem('user_email');
      if (storedEmail) {
        setUser({ email: storedEmail });
      }
    }
    setIsLoading(false);
  }, []);

  const login = async (email: string, password: string) => {
    const response = await authApi.login({ email, password });
    if (response.access_token) {
      localStorage.setItem('user_email', email);
      setUser({ email });
    }
  };

  const signup = async (email: string, password: string) => {
    await authApi.signup({ email, password });
    // After signup, automatically log in
    await login(email, password);
  };

  const logout = () => {
    authApi.logout();
    localStorage.removeItem('user_email');
    setUser(null);
  };

  return (
    <AuthContext.Provider
      value={{
        user,
        isAuthenticated: !!user,
        isLoading,
        login,
        signup,
        logout,
      }}
    >
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  const context = useContext(AuthContext);
  if (context === undefined) {
    throw new Error('useAuth must be used within an AuthProvider');
  }
  return context;
}

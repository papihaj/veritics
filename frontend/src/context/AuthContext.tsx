import { createContext, useContext, useState, useEffect, ReactNode } from 'react';
import { API_BASE_URL, authApi, getToken, removeToken, setToken } from '@/lib/api';

interface User {
  email: string;
}

interface AuthContextType {
  user: User | null;
  isAuthenticated: boolean;
  isLoading: boolean;
  login: (email: string, password: string) => Promise<void>;
  demoLogin: () => Promise<void>;
  signup: (email: string, password: string) => Promise<void>;
  logout: () => void;
}

const AuthContext = createContext<AuthContextType | undefined>(undefined);

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<User | null>(null);
  const [isLoading, setIsLoading] = useState(true);

  useEffect(() => {
    const token = getToken();
    if (token) {
      const storedEmail = localStorage.getItem('user_email');
      if (storedEmail) setUser({ email: storedEmail });
      setIsLoading(false);
    } else {
      // Auto-login with the shared demo account
      fetch(`${API_BASE_URL}/demo-login`)
        .then(r => r.json())
        .then(data => {
          if (data.access_token) {
            setToken(data.access_token);
            localStorage.setItem('user_email', 'demo@veritics.app');
            setUser({ email: 'demo@veritics.app' });
          }
        })
        .catch(() => {/* backend not ready yet — user will see login page */})
        .finally(() => setIsLoading(false));
    }
  }, []);

  const login = async (email: string, password: string) => {
    const response = await authApi.login({ email, password });
    if (response.access_token) {
      localStorage.setItem('user_email', email);
      setUser({ email });
    }
  };

  const demoLogin = async () => {
    const controller = new AbortController();
    const timeout = setTimeout(() => controller.abort(), 10_000);
    try {
      const response = await fetch(`${API_BASE_URL}/demo-login`, { signal: controller.signal });
      if (!response.ok) throw new Error("Demo login failed");
      const data = await response.json();
      if (data.access_token) {
        setToken(data.access_token);
        localStorage.setItem('user_email', 'demo@veritics.app');
        setUser({ email: 'demo@veritics.app' });
      }
    } finally {
      clearTimeout(timeout);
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
        demoLogin,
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

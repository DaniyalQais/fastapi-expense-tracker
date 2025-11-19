import { createContext, useContext, ReactNode, useState, useEffect, useCallback } from 'react';

type User = {
  id: string;
  email: string;
  fullName: string;
};

type AuthContextType = {
  user: User | null;
  login: (email: string, password: string, onSuccess: () => void, onError: (error: string) => void) => Promise<void>;
  register: (email: string, password: string, fullName: string, onSuccess: () => void, onError: (error: string) => void) => Promise<void>;
  logout: (onSuccess: () => void) => void;
  loading: boolean;
};

const AuthContext = createContext<AuthContextType | null>(null);

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<User | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    // Check if user is logged in on initial load
    const checkAuth = async () => {
      try {
        // TODO: Implement token verification with your backend
        const token = localStorage.getItem('token');
        if (token) {
          // Verify token with backend
          // const response = await fetch('/api/auth/me', {
          //   headers: { 'Authorization': `Bearer ${token}` }
          // });
          // if (response.ok) {
          //   const userData = await response.json();
          //   setUser(userData);
          // }
        }
      } catch (error) {
        console.error('Auth check failed:', error);
      } finally {
        setLoading(false);
      }
    };

    checkAuth();
  }, []);

  const login = useCallback(async (email: string, password: string, onSuccess: () => void, onError: (error: string) => void) => {
    try {
      // TODO: Implement actual login with your backend
      const response = await fetch('/api/auth/login', {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
        },
        body: JSON.stringify({ email, password }),
      });

      if (!response.ok) {
        throw new Error('Login failed');
      }

      const data = await response.json();
      const userData = { id: data.userId, email, fullName: data.fullName || 'User' };
      
      localStorage.setItem('token', data.token);
      setUser(userData);
      onSuccess();
    } catch (error) {
      console.error('Login failed:', error);
      throw error;
    }
  }, []);

  const register = useCallback(async (email: string, password: string, fullName: string, onSuccess: () => void, onError: (error: string) => void) => {
    try {
      // TODO: Implement actual registration with your backend
      const response = await fetch('/api/auth/register', {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
        },
        body: JSON.stringify({ email, password, fullName }),
      });

      if (!response.ok) {
        throw new Error('Registration failed');
      }

      const data = await response.json();
      const userData = { id: data.userId, email, fullName };
      
      localStorage.setItem('token', data.token);
      setUser(userData);
      onSuccess();
    } catch (error) {
      console.error('Registration failed:', error);
      throw error;
    }
  }, []);

  const logout = useCallback((onSuccess: () => void) => {
    localStorage.removeItem('token');
    setUser(null);
    onSuccess();
  }, []);

  const contextValue = useMemo(() => ({
    user,
    login: async (email: string, password: string, onSuccess: () => void, onError: (error: string) => void) => {
      try {
        await login(email, password, onSuccess, onError);
      } catch (error) {
        onError(error instanceof Error ? error.message : 'An unknown error occurred');
      }
    },
    register: async (email: string, password: string, fullName: string, onSuccess: () => void, onError: (error: string) => void) => {
      try {
        await register(email, password, fullName, onSuccess, onError);
      } catch (error) {
        onError(error instanceof Error ? error.message : 'An unknown error occurred');
      }
    },
    logout: (onSuccess: () => void) => {
      logout(onSuccess);
    },
    loading
  }), [user, login, register, logout, loading]);

  return (
    <AuthContext.Provider value={contextValue}>
      {!loading && children}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  const context = useContext(AuthContext);
  if (!context) {
    throw new Error('useAuth must be used within an AuthProvider');
  }
  return context;
}

import React, { createContext, useContext, useState, useEffect } from 'react';
import { authApi } from '../services/api';

interface AuthUser {
  id: number;
  username: string;
  email: string;
  full_name?: string;
  role: string;
  is_active: boolean;
  created_at: string;
}

interface AuthContextType {
  user: AuthUser | null;
  token: string | null;
  login: (username: string, password: string) => Promise<void>;
  register: (data: { username: string; email: string; password: string; full_name?: string; role?: 'student' | 'teacher' | 'parent' }) => Promise<void>;
  logout: () => void;
  loading: boolean;
}

const AuthContext = createContext<AuthContextType | null>(null);

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const [user, setUser] = useState<AuthUser | null>(null);
  const [token, setToken] = useState<string | null>(localStorage.getItem('access_token'));
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    if (!token) {
      setLoading(false);
      return;
    }
    authApi.me()
      .then((me) => {
        setUser(me);
        localStorage.setItem('user_id', String(me.id));
        localStorage.setItem('user_role', me.role);
      })
      .catch(() => {
        localStorage.removeItem('access_token');
        localStorage.removeItem('user_id');
        localStorage.removeItem('user_role');
        setToken(null);
      })
      .finally(() => setLoading(false));
  }, [token]);

  const login = async (username: string, password: string) => {
    const data = await authApi.login(username, password);
    localStorage.setItem('access_token', data.access_token);
    localStorage.setItem('user_id', String(data.user_id));
    localStorage.setItem('user_role', data.role);
    setToken(data.access_token);
    setUser({ id: data.user_id, username, email: '', role: data.role, is_active: true, created_at: '' });
  };

  const register = async (data: { username: string; email: string; password: string; full_name?: string; role?: 'student' | 'teacher' | 'parent' }) => {
    const result = await authApi.register(data);
    localStorage.setItem('access_token', result.access_token);
    localStorage.setItem('user_id', String(result.user_id));
    localStorage.setItem('user_role', result.role);
    setToken(result.access_token);
    setUser({ id: result.user_id, username: data.username, email: data.email, role: data.role || 'student', is_active: true, created_at: '' });
  };

  const logout = () => {
    localStorage.removeItem('access_token');
    localStorage.removeItem('user_id');
    localStorage.removeItem('user_role');
    setToken(null);
    setUser(null);
  };

  return (
    <AuthContext.Provider value={{ user, token, login, register, logout, loading }}>
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error('useAuth must be used inside AuthProvider');
  return ctx;
}
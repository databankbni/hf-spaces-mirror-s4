import { createContext, useContext, useState, useCallback } from 'react';
import api from '../api/axios';

const AuthContext = createContext(null);

export function AuthProvider({ children }) {
  const [user, setUser] = useState(() => {
    try { return JSON.parse(localStorage.getItem('bl_user')); } catch { return null; }
  });

  const signin = useCallback(async (email, password) => {
    const { data } = await api.post('/auth/signin', { email, password });
    localStorage.setItem('bl_token', data.token);
    localStorage.setItem('bl_user', JSON.stringify(data.user));
    setUser(data.user);
    return data.user;
  }, []);

  const signup = useCallback(async (email, password) => {
    const { data } = await api.post('/auth/signup', { email, password });
    return data;
  }, []);

  const signout = useCallback(() => {
    localStorage.removeItem('bl_token');
    localStorage.removeItem('bl_user');
    setUser(null);
  }, []);

  return (
    <AuthContext.Provider value={{ user, signin, signup, signout, isAdmin: user?.role === 'admin' }}>
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error('useAuth must be used inside AuthProvider');
  return ctx;
}

import { createContext, useContext, useState, useEffect } from 'react';
import api from '../api/axios';

const AuthContext = createContext();

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null);
  const [isAdmin, setIsAdmin] = useState(false);
  const [loading, setLoading] = useState(true);

  // Load user from localStorage on init
  useEffect(() => {
    const loadUser = () => {
      try {
        const storedUser = localStorage.getItem('user');
        const storedToken = localStorage.getItem('token');
        if (storedUser && storedToken) {
          const parsed = JSON.parse(storedUser);
          setUser(parsed);
          setIsAdmin(parsed?.isAdmin === true);
          // Set default auth header for future axios requests
          api.defaults.headers.common['Authorization'] = `Bearer ${storedToken}`;
        }
      } catch (err) {
        console.error('Error loading user', err);
      } finally {
        setLoading(false);
      }
    };
    loadUser();
  }, []);

  const signin = async (email, password) => {
    // Call the real backend endpoint
    const response = await api.post('/auth/login', { email, password });
    
    // The backend should return { token, user: { ... } }
    const { token, user: userData } = response.data;

    setUser(userData);
    setIsAdmin(userData?.isAdmin === true);
    
    // Store in localStorage
    localStorage.setItem('user', JSON.stringify(userData));
    localStorage.setItem('token', token);

    // Set axios header
    api.defaults.headers.common['Authorization'] = `Bearer ${token}`;
  };

  const signup = async ({ name, email, password }) => {
    const response = await api.post('/auth/register', { name, username: name, email, password });
    const { token, user: userData } = response.data;

    setUser(userData);
    setIsAdmin(userData?.isAdmin === true);
    localStorage.setItem('user', JSON.stringify(userData));
    localStorage.setItem('token', token);
    api.defaults.headers.common['Authorization'] = `Bearer ${token}`;
  };

  const signout = async () => {
    setUser(null);
    setIsAdmin(false);
    localStorage.removeItem('user');
    localStorage.removeItem('token');
    delete api.defaults.headers.common['Authorization'];
  };

  return (
    <AuthContext.Provider value={{ user, isAdmin, loading, signin, signup, signout }}>
      {!loading && children}
    </AuthContext.Provider>
  );
}

export const useAuth = () => useContext(AuthContext);

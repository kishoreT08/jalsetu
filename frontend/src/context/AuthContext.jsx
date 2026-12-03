import React, { createContext, useContext, useState, useEffect, useRef } from 'react';
import axios from 'axios';

const AuthContext = createContext();

import { API_BASE } from '../config';

export const AuthProvider = ({ children }) => {
  const [user, setUser] = useState(null);
  const [token, setToken] = useState(() => localStorage.getItem('jalsetu_token') || null);
  const [demoUsers, setDemoUsers] = useState([]);
  const [loading, setLoading] = useState(true);
  const manualAuthRef = useRef(false);

  // Configure default axios authorization header
  useEffect(() => {
    if (token) {
      axios.defaults.headers.common['Authorization'] = `Bearer ${token}`;
      localStorage.setItem('jalsetu_token', token);
    } else {
      delete axios.defaults.headers.common['Authorization'];
      localStorage.removeItem('jalsetu_token');
    }
  }, [token]);

  // Fetch demo users
  useEffect(() => {
    const fetchDemoUsers = async () => {
      try {
        const res = await axios.get(`${API_BASE}/auth/demo-users`);
        setDemoUsers(res.data);
      } catch (err) {
        console.error('Failed to load demo users', err);
      }
    };
    fetchDemoUsers();
  }, []);

  // Fetch current user or auto-login with resident role by default
  useEffect(() => {
    const initializeAuth = async () => {
      setLoading(true);
      try {
        if (token) {
          const res = await axios.get(`${API_BASE}/auth/me`, {
            headers: { Authorization: `Bearer ${token}` }
          });
          if (!manualAuthRef.current) setUser(res.data);
        } else {
          // Default to resident demo login for immediate seamless browsing
          const res = await axios.post(`${API_BASE}/auth/login`, {
            username: 'resident_karasangal',
            password: 'password123'
          });
          if (!manualAuthRef.current) {
            setToken(res.data.access_token);
            setUser(res.data.user);
          }
        }
      } catch (err) {
        console.warn('Auto auth initialization error, running in public mode', err);
      } finally {
        setLoading(false);
      }
    };
    initializeAuth();
  }, []);

  const login = async (username, password) => {
    manualAuthRef.current = true;
    try {
      const res = await axios.post(`${API_BASE}/auth/login`, { username, password });
      axios.defaults.headers.common['Authorization'] = `Bearer ${res.data.access_token}`;
      setToken(res.data.access_token);
      setUser(res.data.user);
      return res.data.user;
    } catch (err) {
      console.error('Login failed', err);
      throw err;
    }
  };

  const loginAsRole = async (roleName) => {
    manualAuthRef.current = true;
    const targetUser = demoUsers.find(u => u.role === roleName);
    if (!targetUser) return;
    try {
      const res = await axios.post(`${API_BASE}/auth/login`, {
        username: targetUser.username,
        password: targetUser.password
      });
      axios.defaults.headers.common['Authorization'] = `Bearer ${res.data.access_token}`;
      setToken(res.data.access_token);
      setUser(res.data.user);
      return res.data.user;
    } catch (err) {
      console.error('Failed to switch role', err);
      throw err;
    }
  };

  const logout = () => {
    setToken(null);
    setUser(null);
  };

  const isOfficerOrAdmin = user && (user.role === 'panchayat_officer' || user.role === 'admin');
  const isFieldWorker = user && user.role === 'field_worker';
  const isResident = user && user.role === 'resident';
  const canEnterData = user && ['field_worker', 'panchayat_officer', 'admin'].includes(user.role);
  const canUploadEvidence = user && ['field_worker', 'panchayat_officer', 'admin'].includes(user.role);
  const canVerifyEvidence = user && ['panchayat_officer', 'admin'].includes(user.role);

  return (
    <AuthContext.Provider value={{
      user,
      token,
      demoUsers,
      loading,
      login,
      loginAsRole,
      logout,
      isOfficerOrAdmin,
      isFieldWorker,
      isResident,
      canEnterData,
      canUploadEvidence,
      canVerifyEvidence
    }}>
      {children}
    </AuthContext.Provider>
  );
};

export const useAuth = () => useContext(AuthContext);

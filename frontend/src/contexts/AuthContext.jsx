import React, { createContext, useCallback, useContext, useEffect, useState } from 'react';
import { api, apiClient, tokens, setSessionExpiredHandler } from '../api/client';

const AuthContext = createContext(null);

export const homePathFor = (role) =>
  role === 'ADMIN' ? '/admin/overview' : role === 'SUPPLIER' ? '/supplier/overview' : '/buyer/overview';

export const AuthProvider = ({ children }) => {
  const [user, setUser] = useState(null);
  const [profile, setProfile] = useState(null);
  const [loading, setLoading] = useState(true);

  const clearSession = useCallback(() => {
    tokens.clear();
    setUser(null);
    setProfile(null);
  }, []);

  const loadMe = useCallback(async () => {
    const res = await api.get('/users/me');
    setUser(res.data.user);
    setProfile(res.data.profile);
    return res.data.user;
  }, []);

  useEffect(() => {
    setSessionExpiredHandler(() => { setUser(null); setProfile(null); });
    if (!tokens.access) { setLoading(false); return; }
    loadMe().catch(clearSession).finally(() => setLoading(false));
  }, [loadMe, clearSession]);

  const startSession = async (data) => {
    tokens.set(data);
    setUser(data.user);
    await loadMe().catch(() => {});
    return data.user;
  };

  /** identifier is a phone number (07.., +254..) or an email. */
  const login = async (identifier, password) => {
    const isEmail = identifier.includes('@');
    const res = await apiClient('/auth/login', {
      method: 'POST', auth: false,
      body: isEmail ? { email: identifier.trim(), password } : { phoneNumber: identifier.trim(), password },
    });
    return startSession(res.data);
  };

  const register = async (form) => {
    const res = await apiClient('/auth/register', { method: 'POST', auth: false, body: form });
    return startSession(res.data);
  };

  const logout = async () => {
    const refreshToken = tokens.refresh;
    try { if (tokens.access) await api.post('/auth/logout', { refreshToken }); } catch { /* best effort */ }
    clearSession();
  };

  const updateMe = async (changes) => {
    const res = await api.put('/users/me', changes);
    setUser(res.data.user);
    setProfile(res.data.profile);
    return res.data;
  };

  return (
    <AuthContext.Provider value={{ user, profile, loading, login, register, logout, updateMe, reloadMe: loadMe }}>
      {children}
    </AuthContext.Provider>
  );
};

export const useAuth = () => useContext(AuthContext);

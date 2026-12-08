import React, { createContext, useContext, useState, useEffect, useRef, useCallback } from 'react';
import axios from 'axios';
import i18n, { applyTranslationOverrides } from '../i18n';
import { API_BASE } from '../config';

const AuthContext = createContext();

const DEFAULT_PILOT_GP = {
  id: 1,
  lgd_code: '224150',
  gp_code: 'KAR',
  name: 'Karasangal Gram Panchayat',
  block_name: 'Kundrathur',
  district_name: 'Kancheepuram',
  state_name: 'Tamil Nadu',
  total_wards: 6,
  total_population: 4200,
  total_households: 950,
  latitude: 12.9157,
  longitude: 80.0463,
  languages: ['en', 'ta', 'hi'],
  status: 'approved',
  is_pilot: true,
};

function parseRouteLgdCode() {
  if (typeof window === 'undefined') return null;
  const m = window.location.pathname.match(/^\/gp\/([A-Za-z0-9_-]+)/i);
  return m ? m[1] : null;
}

export const AuthProvider = ({ children }) => {
  const [user, setUser] = useState(null);
  const [token, setToken] = useState(() => localStorage.getItem('jalsetu_token') || null);
  const [demoUsers, setDemoUsers] = useState([]);
  const [loading, setLoading] = useState(true);

  // Multi-GP Tenant & Routing State
  const [activeGp, setActiveGp] = useState(DEFAULT_PILOT_GP);
  const [allowedGps, setAllowedGps] = useState([]);
  const [publicGps, setPublicGps] = useState([]);
  const [routeLgdCode, setRouteLgdCode] = useState(() => parseRouteLgdCode());
  const [publicGpData, setPublicGpData] = useState(null);
  const [publicGpError, setPublicGpError] = useState('');
  const [gpVersion, setGpVersion] = useState(0);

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

  const fetchPublicGps = useCallback(async () => {
    try {
      const res = await axios.get(`${API_BASE}/gps`);
      if (Array.isArray(res.data)) {
        setPublicGps(res.data);
        return res.data;
      }
    } catch (err) {
      console.warn('Could not fetch public GP list', err);
    }
    return [];
  }, []);

  const fetchMyGps = useCallback(async (authToken = token) => {
    if (!authToken) {
      setAllowedGps([]);
      return [];
    }
    try {
      const res = await axios.get(`${API_BASE}/auth/my-gps`, {
        headers: { Authorization: `Bearer ${authToken}` },
      });
      if (Array.isArray(res.data)) {
        setAllowedGps(res.data);
        return res.data;
      }
    } catch (err) {
      console.warn('Could not fetch allowed GPs', err);
    }
    return [];
  }, [token]);

  const loadPublicGpByLgd = useCallback(async (lgdCode) => {
    if (!lgdCode) {
      setPublicGpData(null);
      setPublicGpError('');
      return null;
    }
    try {
      setPublicGpError('');
      const [profileRes, scRes, hhRes, assetsRes, tasksRes, decRes] = await Promise.all([
        axios.get(`${API_BASE}/gp/${lgdCode}`),
        axios.get(`${API_BASE}/gp/${lgdCode}/scorecard`),
        axios.get(`${API_BASE}/gp/${lgdCode}/households`).catch(() => ({ data: [] })),
        axios.get(`${API_BASE}/gp/${lgdCode}/water-assets`),
        axios.get(`${API_BASE}/gp/${lgdCode}/tasks`),
        axios.get(`${API_BASE}/gp/${lgdCode}/decisions`),
      ]);
      const bundle = {
        profile: profileRes.data,
        scorecard: scRes.data,
        households: hhRes.data,
        waterAssets: assetsRes.data,
        tasks: tasksRes.data,
        decisions: decRes.data,
      };
      setPublicGpData(bundle);
      setActiveGp(profileRes.data);
      return bundle;
    } catch (err) {
      setPublicGpData(null);
      setPublicGpError(err.response?.data?.detail || `Gram Panchayat '${lgdCode}' not found or inactive.`);
      return null;
    }
  }, []);

  // Listen to browser back/forward navigation on /gp/:lgdCode
  useEffect(() => {
    const onPopState = () => {
      const lgd = parseRouteLgdCode();
      setRouteLgdCode(lgd);
      if (lgd) {
        loadPublicGpByLgd(lgd);
      } else {
        setPublicGpData(null);
        setPublicGpError('');
      }
    };
    window.addEventListener('popstate', onPopState);
    return () => window.removeEventListener('popstate', onPopState);
  }, [loadPublicGpByLgd]);

  // Fetch demo users + public GPs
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
    fetchPublicGps();
  }, [fetchPublicGps]);

  const applySessionFromAuthResponse = useCallback((userData, accessToken) => {
    axios.defaults.headers.common['Authorization'] = `Bearer ${accessToken}`;
    setToken(accessToken);
    setUser(userData);
    if (userData?.active_gp) {
      setActiveGp(userData.active_gp);
    }
    if (Array.isArray(userData?.allowed_gps)) {
      setAllowedGps(userData.allowed_gps);
    }
    setGpVersion((v) => v + 1);
  }, []);

  // Fetch current user or initialize public/resident session
  useEffect(() => {
    const initializeAuth = async () => {
      setLoading(true);
      const initialLgd = parseRouteLgdCode();
      try {
        if (initialLgd) {
          await loadPublicGpByLgd(initialLgd);
        }

        if (token) {
          const res = await axios.get(`${API_BASE}/auth/me`, {
            headers: { Authorization: `Bearer ${token}` },
          });
          if (!manualAuthRef.current) {
            setUser(res.data);
            if (res.data?.active_gp && !initialLgd) {
              setActiveGp(res.data.active_gp);
            }
            const gps = Array.isArray(res.data?.allowed_gps) ? res.data.allowed_gps : await fetchMyGps(token);
            setAllowedGps(gps);

            // If user opened /gp/:lgdCode and is authorized for that GP, switch authenticated JWT to it
            if (initialLgd && gps.length > 0) {
              const matched = gps.find((g) => g.lgd_code === initialLgd);
              if (matched && matched.id !== res.data?.active_gp?.id) {
                const sw = await axios.post(
                  `${API_BASE}/auth/switch-gp`,
                  { gp_id: matched.id },
                  { headers: { Authorization: `Bearer ${token}` } }
                );
                applySessionFromAuthResponse(sw.data.user, sw.data.access_token);
              }
            }
          }
        } else if (!initialLgd) {
          // Default to pilot resident demo login when visiting root /
          const res = await axios.post(`${API_BASE}/auth/login`, {
            username: 'resident_karasangal',
            password: 'password123',
          });
          if (!manualAuthRef.current) {
            applySessionFromAuthResponse(res.data.user, res.data.access_token);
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
      applySessionFromAuthResponse(res.data.user, res.data.access_token);
      setRouteLgdCode(null);
      setPublicGpData(null);
      if (window.location.pathname.startsWith('/gp/')) {
        window.history.pushState({}, '', '/');
      }
      await fetchPublicGps();
      return res.data.user;
    } catch (err) {
      console.error('Login failed', err);
      throw err;
    }
  };

  const loginAsRole = async (roleName) => {
    manualAuthRef.current = true;
    const targetUser = demoUsers.find((u) => u.role === roleName);
    if (!targetUser) return;
    return login(targetUser.username, targetUser.password);
  };

  const switchActiveGp = async (gpIdOrLgd) => {
    const target =
      allowedGps.find((g) => g.id === gpIdOrLgd || g.lgd_code === String(gpIdOrLgd)) ||
      publicGps.find((g) => g.id === gpIdOrLgd || g.lgd_code === String(gpIdOrLgd));

    if (!target) return null;

    // If user is authenticated and authorized for this GP, issue new GP-scoped JWT
    if (token && allowedGps.some((g) => g.id === target.id)) {
      const res = await axios.post(
        `${API_BASE}/auth/switch-gp`,
        { gp_id: target.id },
        { headers: { Authorization: `Bearer ${token}` } }
      );
      applySessionFromAuthResponse(res.data.user, res.data.access_token);
      setRouteLgdCode(null);
      setPublicGpData(null);
      if (window.location.pathname.startsWith('/gp/')) {
        window.history.pushState({}, '', `/gp/${target.lgd_code}`);
      }
      return res.data.user;
    }

    // Otherwise open public GP page /gp/{lgd_code}
    return navigateToPublicGp(target.lgd_code);
  };

  const navigateToPublicGp = async (lgdCode) => {
    const clean = String(lgdCode).trim();
    window.history.pushState({}, '', `/gp/${clean}`);
    setRouteLgdCode(clean);
    return loadPublicGpByLgd(clean);
  };

  const exitPublicGpRoute = () => {
    window.history.pushState({}, '', '/');
    setRouteLgdCode(null);
    setPublicGpData(null);
    setPublicGpError('');
    if (user?.active_gp) {
      setActiveGp(user.active_gp);
    } else {
      setActiveGp(DEFAULT_PILOT_GP);
    }
    setGpVersion((v) => v + 1);
  };

  const refreshGpDirectory = async () => {
    await fetchPublicGps();
    if (token) await fetchMyGps(token);
  };

  const logout = () => {
    setToken(null);
    setUser(null);
    setAllowedGps([]);
    setActiveGp(DEFAULT_PILOT_GP);
    setGpVersion((v) => v + 1);
  };

  const isHigherRole = Boolean(
    user && ['block_officer', 'district_officer', 'state_admin', 'super_admin'].includes(user.role)
  );
  const isOversightUser = Boolean(
    user && ['block_officer', 'district_officer', 'state_admin', 'super_admin', 'admin'].includes(user.role)
  );
  const isOfficerOrAdmin = Boolean(
    user && ['panchayat_officer', 'gp_officer', 'admin', 'super_admin'].includes(user.role)
  );
  const isFieldWorker = Boolean(user && user.role === 'field_worker');
  const isResident = Boolean(user && user.role === 'resident');

  // Sync effective state/GP settings (default language & admin translation overrides)
  useEffect(() => {
    if (!activeGp?.id || activeGp?.status === 'pending') return;
    let cancelled = false;
    (async () => {
      try {
        const [effRes, ovrRes] = await Promise.all([
          axios.get(`${API_BASE}/settings/effective`).catch(() => null),
          axios.get(`${API_BASE}/settings/languages/overrides`).catch(() => null),
        ]);
        if (cancelled) return;
        if (ovrRes?.data?.merged_by_language) {
          applyTranslationOverrides(ovrRes.data.merged_by_language);
        }
        const defLang = effRes?.data?.effective?.default_language;
        const manualLang = (() => { try { return sessionStorage.getItem('jalsetu_manual_lang'); } catch (_) { return null; } })();
        if (defLang && !manualLang && i18n.hasResourceBundle(defLang, 'translation')) {
          i18n.changeLanguage(defLang);
        }
      } catch (_) {}
    })();
    return () => { cancelled = true; };
  }, [activeGp?.id, activeGp?.status, gpVersion]);
  const canEnterData = Boolean(
    user && ['field_worker', 'panchayat_officer', 'gp_officer', 'admin', 'super_admin'].includes(user.role)
  );
  const canEnterIndicatorData = Boolean(
    user && ['panchayat_officer', 'gp_officer', 'admin', 'super_admin'].includes(user.role)
  );
  const canUploadEvidence = Boolean(
    user && ['field_worker', 'panchayat_officer', 'gp_officer', 'admin'].includes(user.role)
  );
  const canVerifyEvidence = Boolean(
    user && ['panchayat_officer', 'gp_officer', 'admin'].includes(user.role)
  );

  return (
    <AuthContext.Provider
      value={{
        user,
        token,
        demoUsers,
        loading,
        activeGp,
        allowedGps,
        publicGps,
        routeLgdCode,
        publicGpData,
        publicGpError,
        gpVersion,
        login,
        loginAsRole,
        applySessionFromAuthResponse,
        switchActiveGp,
        navigateToPublicGp,
        exitPublicGpRoute,
        refreshGpDirectory,
        logout,
        isHigherRole,
        isOversightUser,
        isOfficerOrAdmin,
        isFieldWorker,
        isResident,
        canEnterData,
        canEnterIndicatorData,
        canUploadEvidence,
        canVerifyEvidence,
      }}
    >
      {children}
    </AuthContext.Provider>
  );
};

export const useAuth = () => useContext(AuthContext);

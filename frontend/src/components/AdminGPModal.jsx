import React, { useState, useEffect } from 'react';
import axios from 'axios';
import { useAuth } from '../context/AuthContext';
import { API_BASE } from '../config';
import {
  X, Building2, Plus, Users, CheckCircle2, AlertCircle, PauseCircle, ExternalLink, MapPin
} from 'lucide-react';

export default function AdminGPModal({ isOpen, onClose }) {
  const { token, activeGp, switchActiveGp, navigateToPublicGp, refreshGpDirectory } = useAuth();
  const [tab, setTab] = useState('gps'); // 'gps' | 'create' | 'users'
  const [hierarchy, setHierarchy] = useState({ states: [], districts: [], blocks: [], gram_panchayats: [] });
  const [gps, setGps] = useState([]);
  const [users, setUsers] = useState([]);
  const [loading, setLoading] = useState(false);
  const [statusMsg, setStatusMsg] = useState('');
  const [errorMsg, setErrorMsg] = useState('');

  // Create GP form
  const [gpForm, setGpForm] = useState({
    block_id: '',
    lgd_code: '',
    gp_code: '',
    name: '',
    pincode: '600001',
    total_wards: 6,
    total_population: 0,
    total_households: 0,
    latitude: 12.90,
    longitude: 80.05,
    languages: ['en', 'ta'],
    status: 'approved',
  });

  // Assign user form
  const [assignForm, setAssignForm] = useState({
    mode: 'existing', // 'existing' | 'new'
    user_id: '',
    username: '',
    full_name: '',
    password: '',
    role: 'panchayat_officer',
    gp_ids: [],
    default_gp_id: '',
  });

  if (!isOpen) return null;

  const authHeaders = token ? { headers: { Authorization: `Bearer ${token}` } } : {};

  const loadAdminData = async () => {
    setLoading(true);
    setErrorMsg('');
    try {
      const [hRes, gRes, uRes] = await Promise.all([
        axios.get(`${API_BASE}/admin/hierarchy`, authHeaders),
        axios.get(`${API_BASE}/admin/gps`, authHeaders),
        axios.get(`${API_BASE}/admin/users`, authHeaders),
      ]);
      setHierarchy(hRes.data);
      setGps(gRes.data);
      setUsers(uRes.data);
      if (hRes.data.blocks?.length && !gpForm.block_id) {
        setGpForm((f) => ({ ...f, block_id: String(hRes.data.blocks[0].id) }));
      }
      if (uRes.data?.length && !assignForm.user_id) {
        const firstU = uRes.data[0];
        setAssignForm((f) => ({
          ...f,
          user_id: String(firstU.id),
          gp_ids: (firstU.allowed_gps || []).map((g) => g.id),
          default_gp_id: String(firstU.default_gp_id || (firstU.allowed_gps?.[0]?.id ?? '')),
        }));
      }
    } catch (err) {
      setErrorMsg(err.response?.data?.detail || 'Failed to load Admin Multi-GP console.');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    if (isOpen) {
      loadAdminData();
    }
  }, [isOpen]);

  const handleToggleStatus = async (gp, newStatus) => {
    setErrorMsg('');
    setStatusMsg('');
    try {
      await axios.put(`${API_BASE}/admin/gps/${gp.id}/status`, { status: newStatus }, authHeaders);
      setStatusMsg(`Updated '${gp.name}' status to ${newStatus.toUpperCase()}.`);
      await loadAdminData();
      await refreshGpDirectory();
    } catch (err) {
      setErrorMsg(err.response?.data?.detail || 'Failed to update GP status.');
    }
  };

  const handleCreateGp = async (e) => {
    e.preventDefault();
    setErrorMsg('');
    setStatusMsg('');
    try {
      const payload = {
        block_id: gpForm.block_id ? Number(gpForm.block_id) : null,
        lgd_code: gpForm.lgd_code.trim(),
        gp_code: gpForm.gp_code.trim().toUpperCase(),
        name: gpForm.name.trim(),
        pincode: gpForm.pincode.trim(),
        total_wards: Number(gpForm.total_wards) || 6,
        total_population: Number(gpForm.total_population) || 0,
        total_households: Number(gpForm.total_households) || 0,
        latitude: Number(gpForm.latitude) || 12.9,
        longitude: Number(gpForm.longitude) || 80.05,
        languages: gpForm.languages,
        status: gpForm.status,
      };
      const res = await axios.post(`${API_BASE}/admin/gps`, payload, authHeaders);
      setStatusMsg(
        `Created '${res.data.name}' (LGD ${res.data.lgd_code}, Prefix ${res.data.gp_code}). Starts completely empty (0 village records).`
      );
      setGpForm((f) => ({ ...f, lgd_code: '', gp_code: '', name: '' }));
      setTab('gps');
      await loadAdminData();
      await refreshGpDirectory();
    } catch (err) {
      setErrorMsg(err.response?.data?.detail || 'Failed to create Gram Panchayat.');
    }
  };

  const handleAssignUser = async (e) => {
    e.preventDefault();
    setErrorMsg('');
    setStatusMsg('');
    if (!assignForm.gp_ids.length) {
      setErrorMsg('Select at least one Gram Panchayat.');
      return;
    }
    try {
      const payload = {
        gp_ids: assignForm.gp_ids.map(Number),
        default_gp_id: assignForm.default_gp_id ? Number(assignForm.default_gp_id) : Number(assignForm.gp_ids[0]),
        role: assignForm.role,
      };
      if (assignForm.mode === 'existing') {
        payload.user_id = Number(assignForm.user_id);
      } else {
        payload.username = assignForm.username.trim();
        payload.full_name = assignForm.full_name.trim() || assignForm.username.trim();
        payload.password = assignForm.password;
      }
      const res = await axios.post(`${API_BASE}/admin/users/assign-gp`, payload, authHeaders);
      setStatusMsg(
        `Assigned '${res.data.username}' access to ${res.data.assigned_gp_ids.length} Gram Panchayat(s).`
      );
      await loadAdminData();
      await refreshGpDirectory();
    } catch (err) {
      setErrorMsg(err.response?.data?.detail || 'Failed to assign user GP access.');
    }
  };

  const toggleUserGpCheckbox = (gid) => {
    setAssignForm((prev) => {
      const exists = prev.gp_ids.includes(gid);
      const nextIds = exists ? prev.gp_ids.filter((id) => id !== gid) : [...prev.gp_ids, gid];
      const nextDefault = nextIds.includes(Number(prev.default_gp_id))
        ? prev.default_gp_id
        : String(nextIds[0] || '');
      return { ...prev, gp_ids: nextIds, default_gp_id: nextDefault };
    });
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-slate-900/70 backdrop-blur-sm overflow-y-auto">
      <div className="bg-white dark:bg-slate-800 rounded-3xl max-w-4xl w-full shadow-2xl border border-slate-200 dark:border-slate-700 overflow-hidden my-8">
        <div className="flex items-center justify-between px-6 py-4 border-b border-slate-100 dark:border-slate-700 bg-slate-50 dark:bg-slate-900/50">
          <div className="flex items-center space-x-2.5">
            <Building2 className="w-5 h-5 text-jjm-600 dark:text-sky-400" />
            <div>
              <h2 className="text-lg font-black text-slate-900 dark:text-white">
                Multi-Panchayat Admin Console
              </h2>
              <p className="text-xs text-slate-500 dark:text-slate-400">
                Hierarchy, GP onboarding (empty baseline), status control & multi-GP user assignment
              </p>
            </div>
          </div>
          <button
            onClick={onClose}
            className="p-1.5 rounded-lg text-slate-400 hover:text-slate-600 dark:hover:text-slate-200"
          >
            <X className="w-5 h-5" />
          </button>
        </div>

        {/* Navigation Tabs */}
        <div className="flex border-b border-slate-200 dark:border-slate-700 px-6 bg-white dark:bg-slate-800">
          {[
            { id: 'gps', label: `Gram Panchayats (${gps.length})`, icon: Building2 },
            { id: 'create', label: 'Create Empty GP', icon: Plus },
            { id: 'users', label: 'Assign User GPs', icon: Users },
          ].map((item) => {
            const Icon = item.icon;
            return (
              <button
                key={item.id}
                onClick={() => setTab(item.id)}
                className={`flex items-center space-x-1.5 px-4 py-3 text-xs font-bold border-b-2 transition-colors ${
                  tab === item.id
                    ? 'border-jjm-600 text-jjm-700 dark:text-sky-400'
                    : 'border-transparent text-slate-500 hover:text-slate-800 dark:hover:text-slate-200'
                }`}
              >
                <Icon className="w-4 h-4" />
                <span>{item.label}</span>
              </button>
            );
          })}
        </div>

        <div className="p-6 max-h-[70vh] overflow-y-auto space-y-4">
          {statusMsg && (
            <div className="p-3 rounded-xl bg-emerald-50 dark:bg-emerald-950/40 border border-emerald-200 dark:border-emerald-800 text-emerald-800 dark:text-emerald-200 text-xs flex items-center space-x-2">
              <CheckCircle2 className="w-4 h-4 shrink-0" />
              <span>{statusMsg}</span>
            </div>
          )}
          {errorMsg && (
            <div className="p-3 rounded-xl bg-rose-50 dark:bg-rose-950/40 border border-rose-200 dark:border-rose-800 text-rose-700 dark:text-rose-200 text-xs flex items-center space-x-2">
              <AlertCircle className="w-4 h-4 shrink-0" />
              <span>{errorMsg}</span>
            </div>
          )}

          {loading ? (
            <div className="py-10 text-center text-sm text-slate-400">Loading hierarchy...</div>
          ) : tab === 'gps' ? (
            <div className="space-y-3">
              {gps.map((g) => (
                <div
                  key={g.id}
                  className={`p-4 rounded-2xl border flex flex-col sm:flex-row sm:items-center justify-between gap-3 ${
                    activeGp?.id === g.id
                      ? 'border-jjm-500 bg-sky-50/40 dark:bg-sky-950/20'
                      : 'border-slate-200 dark:border-slate-700 bg-slate-50/50 dark:bg-slate-900/30'
                  }`}
                >
                  <div>
                    <div className="flex flex-wrap items-center gap-2">
                      <span className="font-black text-sm text-slate-900 dark:text-white">{g.name}</span>
                      <span className="px-2 py-0.5 rounded bg-slate-200 dark:bg-slate-700 text-[11px] font-mono font-bold">
                        LGD {g.lgd_code} • {g.gp_code}
                      </span>
                      <span
                        className={`px-2 py-0.5 rounded-full text-[10px] font-bold uppercase ${
                          g.status === 'approved'
                            ? 'bg-emerald-100 text-emerald-800 dark:bg-emerald-950 dark:text-emerald-300'
                            : g.status === 'suspended'
                            ? 'bg-rose-100 text-rose-800 dark:bg-rose-950 dark:text-rose-300'
                            : 'bg-amber-100 text-amber-800 dark:bg-amber-950 dark:text-amber-300'
                        }`}
                      >
                        {g.status}
                      </span>
                    </div>
                    <p className="text-xs text-slate-500 dark:text-slate-400 mt-1">
                      {g.block_name} Block • {g.district_name} • {g.total_wards} Wards • Households:{' '}
                      {g.record_counts?.households ?? 0}, Sources: {g.record_counts?.water_sources ?? 0}, Tasks:{' '}
                      {g.record_counts?.tasks ?? 0}
                    </p>
                  </div>

                  <div className="flex flex-wrap items-center gap-2">
                    <button
                      onClick={async () => {
                        await switchActiveGp(g.id);
                        onClose();
                      }}
                      className="px-3 py-1.5 rounded-xl bg-jjm-600 hover:bg-jjm-700 text-white text-xs font-bold"
                    >
                      Open GP
                    </button>
                    <button
                      onClick={() => {
                        navigateToPublicGp(g.lgd_code);
                        onClose();
                      }}
                      className="px-2.5 py-1.5 rounded-xl bg-slate-100 dark:bg-slate-700 text-xs font-bold flex items-center space-x-1"
                    >
                      <ExternalLink className="w-3.5 h-3.5" />
                      <span>/gp/{g.lgd_code}</span>
                    </button>
                    {g.status !== 'approved' && (
                      <button
                        onClick={() => handleToggleStatus(g, 'approved')}
                        className="px-2.5 py-1.5 rounded-xl bg-emerald-100 text-emerald-800 text-xs font-bold"
                      >
                        Approve
                      </button>
                    )}
                    {g.status !== 'suspended' && g.lgd_code !== '224150' && (
                      <button
                        onClick={() => handleToggleStatus(g, 'suspended')}
                        className="px-2.5 py-1.5 rounded-xl bg-rose-100 text-rose-800 text-xs font-bold flex items-center space-x-1"
                      >
                        <PauseCircle className="w-3.5 h-3.5" />
                        <span>Suspend</span>
                      </button>
                    )}
                  </div>
                </div>
              ))}
            </div>
          ) : tab === 'create' ? (
            <form onSubmit={handleCreateGp} className="space-y-4">
              <div className="p-3 rounded-xl bg-sky-50 dark:bg-sky-950/30 border border-sky-200 dark:border-sky-800 text-xs text-sky-900 dark:text-sky-200">
                Newly created Gram Panchayats start <strong>completely empty</strong> (0 households, 0 water sources, 0 tasks, 0 bills).
              </div>
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                <div>
                  <label className="block text-xs font-bold mb-1">Block (Hierarchy Parent)</label>
                  <select
                    value={gpForm.block_id}
                    onChange={(e) => setGpForm({ ...gpForm, block_id: e.target.value })}
                    className="w-full px-3 py-2 text-xs rounded-xl border border-slate-300 dark:border-slate-600 bg-white dark:bg-slate-900"
                  >
                    {hierarchy.blocks.map((b) => (
                      <option key={b.id} value={b.id}>
                        {b.name} (LGD {b.lgd_code})
                      </option>
                    ))}
                  </select>
                </div>
                <div>
                  <label className="block text-xs font-bold mb-1">Gram Panchayat Name *</label>
                  <input
                    required
                    value={gpForm.name}
                    onChange={(e) => setGpForm({ ...gpForm, name: e.target.value })}
                    placeholder="e.g. Somangalam Gram Panchayat"
                    className="w-full px-3 py-2 text-xs rounded-xl border border-slate-300 dark:border-slate-600 bg-white dark:bg-slate-900"
                  />
                </div>
                <div>
                  <label className="block text-xs font-bold mb-1">Official LGD Code *</label>
                  <input
                    required
                    value={gpForm.lgd_code}
                    onChange={(e) => setGpForm({ ...gpForm, lgd_code: e.target.value })}
                    placeholder="e.g. 224160"
                    className="w-full px-3 py-2 text-xs rounded-xl border border-slate-300 dark:border-slate-600 bg-white dark:bg-slate-900"
                  />
                </div>
                <div>
                  <label className="block text-xs font-bold mb-1">Short GP Code Prefix (2-12 chars) *</label>
                  <input
                    required
                    value={gpForm.gp_code}
                    onChange={(e) => setGpForm({ ...gpForm, gp_code: e.target.value.toUpperCase() })}
                    placeholder="e.g. SOM (House IDs: SOM-W01-H001)"
                    className="w-full px-3 py-2 text-xs rounded-xl border border-slate-300 dark:border-slate-600 bg-white dark:bg-slate-900 uppercase"
                  />
                </div>
                <div>
                  <label className="block text-xs font-bold mb-1">Total Wards</label>
                  <input
                    type="number"
                    min="1"
                    max="50"
                    value={gpForm.total_wards}
                    onChange={(e) => setGpForm({ ...gpForm, total_wards: e.target.value })}
                    className="w-full px-3 py-2 text-xs rounded-xl border border-slate-300 dark:border-slate-600 bg-white dark:bg-slate-900"
                  />
                </div>
                <div>
                  <label className="block text-xs font-bold mb-1">Initial Status</label>
                  <select
                    value={gpForm.status}
                    onChange={(e) => setGpForm({ ...gpForm, status: e.target.value })}
                    className="w-full px-3 py-2 text-xs rounded-xl border border-slate-300 dark:border-slate-600 bg-white dark:bg-slate-900"
                  >
                    <option value="approved">Approved</option>
                    <option value="pending">Pending</option>
                  </select>
                </div>
              </div>
              <div className="flex justify-end">
                <button
                  type="submit"
                  className="px-5 py-2.5 rounded-xl bg-jjm-600 hover:bg-jjm-700 text-white text-xs font-bold"
                >
                  Create Empty Gram Panchayat
                </button>
              </div>
            </form>
          ) : (
            <form onSubmit={handleAssignUser} className="space-y-4">
              <div className="flex space-x-2">
                <button
                  type="button"
                  onClick={() => setAssignForm((f) => ({ ...f, mode: 'existing' }))}
                  className={`px-3 py-1.5 rounded-xl text-xs font-bold ${
                    assignForm.mode === 'existing' ? 'bg-jjm-600 text-white' : 'bg-slate-100 dark:bg-slate-700'
                  }`}
                >
                  Existing User
                </button>
                <button
                  type="button"
                  onClick={() => setAssignForm((f) => ({ ...f, mode: 'new', gp_ids: activeGp ? [activeGp.id] : [] }))}
                  className={`px-3 py-1.5 rounded-xl text-xs font-bold ${
                    assignForm.mode === 'new' ? 'bg-jjm-600 text-white' : 'bg-slate-100 dark:bg-slate-700'
                  }`}
                >
                  New User Account
                </button>
              </div>

              {assignForm.mode === 'existing' ? (
                <div>
                  <label className="block text-xs font-bold mb-1">Select User</label>
                  <select
                    value={assignForm.user_id}
                    onChange={(e) => {
                      const u = users.find((x) => String(x.id) === e.target.value);
                      setAssignForm((f) => ({
                        ...f,
                        user_id: e.target.value,
                        role: u?.role || f.role,
                        gp_ids: (u?.allowed_gps || []).map((g) => g.id),
                        default_gp_id: String(u?.default_gp_id || ''),
                      }));
                    }}
                    className="w-full px-3 py-2 text-xs rounded-xl border border-slate-300 dark:border-slate-600 bg-white dark:bg-slate-900"
                  >
                    {users.map((u) => (
                      <option key={u.id} value={u.id}>
                        {u.username} ({u.role}) — {(u.allowed_gps || []).map((g) => g.gp_code).join(', ')}
                      </option>
                    ))}
                  </select>
                </div>
              ) : (
                <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                  <input
                    required
                    placeholder="Username"
                    value={assignForm.username}
                    onChange={(e) => setAssignForm({ ...assignForm, username: e.target.value })}
                    className="px-3 py-2 text-xs rounded-xl border border-slate-300 dark:border-slate-600 bg-white dark:bg-slate-900"
                  />
                  <input
                    required
                    type="password"
                    placeholder="Password"
                    value={assignForm.password}
                    onChange={(e) => setAssignForm({ ...assignForm, password: e.target.value })}
                    className="px-3 py-2 text-xs rounded-xl border border-slate-300 dark:border-slate-600 bg-white dark:bg-slate-900"
                  />
                  <input
                    placeholder="Full Name"
                    value={assignForm.full_name}
                    onChange={(e) => setAssignForm({ ...assignForm, full_name: e.target.value })}
                    className="px-3 py-2 text-xs rounded-xl border border-slate-300 dark:border-slate-600 bg-white dark:bg-slate-900"
                  />
                  <select
                    value={assignForm.role}
                    onChange={(e) => setAssignForm({ ...assignForm, role: e.target.value })}
                    className="px-3 py-2 text-xs rounded-xl border border-slate-300 dark:border-slate-600 bg-white dark:bg-slate-900"
                  >
                    <option value="resident">Resident</option>
                    <option value="field_worker">Field Worker</option>
                    <option value="panchayat_officer">Panchayat Officer</option>
                    <option value="admin">Admin</option>
                  </select>
                </div>
              )}

              <div>
                <label className="block text-xs font-bold mb-2">Allowed Gram Panchayats</label>
                <div className="grid grid-cols-1 sm:grid-cols-2 gap-2">
                  {gps.map((g) => (
                    <label
                      key={g.id}
                      className="flex items-center space-x-2 p-2.5 rounded-xl border border-slate-200 dark:border-slate-700 text-xs cursor-pointer"
                    >
                      <input
                        type="checkbox"
                        checked={assignForm.gp_ids.includes(g.id)}
                        onChange={() => toggleUserGpCheckbox(g.id)}
                      />
                      <span className="font-bold">{g.name}</span>
                      <span className="font-mono text-slate-400">({g.gp_code})</span>
                    </label>
                  ))}
                </div>
              </div>

              <div className="flex justify-end">
                <button
                  type="submit"
                  className="px-5 py-2.5 rounded-xl bg-jjm-600 hover:bg-jjm-700 text-white text-xs font-bold"
                >
                  Save GP Assignment
                </button>
              </div>
            </form>
          )}
        </div>
      </div>
    </div>
  );
}

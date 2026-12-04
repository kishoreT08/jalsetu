import React, { useState } from 'react';
import { useTranslation } from 'react-i18next';
import { useAuth } from '../context/AuthContext';
import { X, ShieldCheck, UserCheck, Wrench, Building, Lock, CheckCircle2, Layers, Landmark, Globe } from 'lucide-react';

export default function LoginModal({ onClose }) {
  const { t } = useTranslation();
  const { user, demoUsers, login, loginAsRole } = useAuth();
  
  const [username, setUsername] = useState('');
  const [password, setPassword] = useState('');
  const [loading, setLoading] = useState(false);
  const [errorMsg, setErrorMsg] = useState('');
  const [activeTab, setActiveTab] = useState('quick'); // 'quick' or 'manual'

  const roleIcons = {
    resident: UserCheck,
    field_worker: Wrench,
    panchayat_officer: Building,
    gp_officer: Building,
    block_officer: Layers,
    district_officer: Landmark,
    state_admin: Globe,
    super_admin: ShieldCheck,
    admin: ShieldCheck
  };

  const roleColors = {
    resident: 'border-sky-500 bg-sky-50 dark:bg-sky-950/30 text-sky-700 dark:text-sky-300',
    field_worker: 'border-amber-500 bg-amber-50 dark:bg-amber-950/30 text-amber-700 dark:text-amber-300',
    panchayat_officer: 'border-emerald-500 bg-emerald-50 dark:bg-emerald-950/30 text-emerald-700 dark:text-emerald-300',
    gp_officer: 'border-emerald-500 bg-emerald-50 dark:bg-emerald-950/30 text-emerald-700 dark:text-emerald-300',
    block_officer: 'border-teal-500 bg-teal-50 dark:bg-teal-950/30 text-teal-700 dark:text-teal-300',
    district_officer: 'border-indigo-500 bg-indigo-50 dark:bg-indigo-950/30 text-indigo-700 dark:text-indigo-300',
    state_admin: 'border-cyan-600 bg-cyan-50 dark:bg-cyan-950/30 text-cyan-800 dark:text-cyan-300',
    super_admin: 'border-purple-600 bg-purple-50 dark:bg-purple-950/30 text-purple-800 dark:text-purple-300',
    admin: 'border-purple-500 bg-purple-50 dark:bg-purple-950/30 text-purple-700 dark:text-purple-300'
  };

  const rolePermissions = {
    resident: [
      "View village water transparency scorecard",
      "Privacy shield: Masked personal names"
    ],
    field_worker: [
      "Record indicator field data & FTK water tests",
      "Upload geotagged photographic evidence"
    ],
    panchayat_officer: [
      "Full authority over 10 PAI Theme 4 indicators",
      "Verify evidence & manage Gram Sabha decisions"
    ],
    gp_officer: [
      "Full authority over 10 PAI Theme 4 indicators",
      "Verify evidence & manage Gram Sabha decisions"
    ],
    block_officer: [
      "Read-only Block roll-up & GP heatmap",
      "Strict zero household PII privacy mode"
    ],
    district_officer: [
      "Read-only District & Block comparisons",
      "Export Theme 4 PDF & Excel roll-ups"
    ],
    state_admin: [
      "State-wide District & Block performance tracking",
      "Strict zero household PII privacy mode"
    ],
    super_admin: [
      "Global oversight across all states & GPs",
      "Manage GPs, hierarchy & scoring rules"
    ],
    admin: [
      "System oversight & custom scoring weights",
      "Manage GPs & inspect immutable audit trails"
    ]
  };

  const handleQuickLogin = async (roleName) => {
    setLoading(true);
    setErrorMsg('');
    try {
      await loginAsRole(roleName);
      onClose();
    } catch (err) {
      setErrorMsg('Failed to login with selected role');
    } finally {
      setLoading(false);
    }
  };

  const handleManualLogin = async (e) => {
    e.preventDefault();
    if (!username || !password) {
      setErrorMsg('Please enter both username and password');
      return;
    }
    setLoading(true);
    setErrorMsg('');
    try {
      await login(username, password);
      onClose();
    } catch (err) {
      setErrorMsg(err.response?.data?.detail || 'Invalid username or password');
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-slate-900/70 backdrop-blur-sm animate-fade-in">
      <div className="relative w-full max-w-xl bg-white dark:bg-slate-800 rounded-3xl shadow-2xl border border-slate-200 dark:border-slate-700 overflow-hidden">
        
        {/* Header */}
        <div className="flex items-center justify-between px-6 py-4 border-b border-slate-100 dark:border-slate-700 bg-slate-50/50 dark:bg-slate-800/50">
          <div className="flex items-center space-x-2.5">
            <div className="p-2 bg-jjm-50 dark:bg-sky-950/50 text-jjm-600 dark:text-sky-400 rounded-xl">
              <Lock className="w-5 h-5" />
            </div>
            <div>
              <h3 className="font-black text-slate-900 dark:text-white text-base">
                {t('loginModalTitle')}
              </h3>
              <p className="text-xs text-slate-500 dark:text-slate-400">
                Switch between GP & Higher-Level Oversight roles (Block / District / State)
              </p>
            </div>
          </div>
          <button
            onClick={onClose}
            className="p-2 text-slate-400 hover:text-slate-600 dark:hover:text-slate-200 rounded-xl hover:bg-slate-100 dark:hover:bg-slate-700 transition-colors"
          >
            <X className="w-5 h-5" />
          </button>
        </div>

        {/* Tab switch */}
        <div className="flex border-b border-slate-200 dark:border-slate-700 px-6 pt-2">
          <button
            onClick={() => setActiveTab('quick')}
            className={`pb-3 px-4 font-bold text-xs uppercase tracking-wider border-b-2 transition-all ${
              activeTab === 'quick'
                ? 'border-jjm-600 text-jjm-600 dark:border-sky-400 dark:text-sky-400'
                : 'border-transparent text-slate-400 hover:text-slate-600'
            }`}
          >
            1-Click Role Switcher (4 Roles)
          </button>
          <button
            onClick={() => setActiveTab('manual')}
            className={`pb-3 px-4 font-bold text-xs uppercase tracking-wider border-b-2 transition-all ${
              activeTab === 'manual'
                ? 'border-jjm-600 text-jjm-600 dark:border-sky-400 dark:text-sky-400'
                : 'border-transparent text-slate-400 hover:text-slate-600'
            }`}
          >
            Credentials Login (JWT)
          </button>
        </div>

        <div className="p-6 max-h-[75vh] overflow-y-auto">
          {errorMsg && (
            <div className="mb-4 p-3 bg-rose-50 dark:bg-rose-950/40 border border-rose-200 dark:border-rose-800 text-rose-700 dark:text-rose-300 text-xs rounded-xl font-medium">
              {errorMsg}
            </div>
          )}

          {activeTab === 'quick' ? (
            <div className="space-y-4">
              <p className="text-xs text-slate-500 dark:text-slate-400 font-medium">
                Select any verified demo user to inspect their customized view and RBAC capabilities:
              </p>
              
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                {demoUsers.map((u) => {
                  const Icon = roleIcons[u.role] || UserCheck;
                  const isCurrent = user?.role === u.role;
                  return (
                    <button
                      key={u.role}
                      type="button"
                      disabled={loading}
                      onClick={() => handleQuickLogin(u.role)}
                      className={`p-4 rounded-2xl border-2 text-left transition-all relative overflow-hidden group ${
                        isCurrent
                          ? 'border-jjm-600 dark:border-sky-500 bg-sky-50/50 dark:bg-sky-950/40 shadow-md ring-2 ring-jjm-500/20'
                          : 'border-slate-200 dark:border-slate-700 hover:border-slate-300 dark:hover:border-slate-600 bg-white dark:bg-slate-800'
                      }`}
                    >
                      {isCurrent && (
                        <div className="absolute top-2 right-2 flex items-center space-x-1 bg-jjm-600 text-white px-2 py-0.5 rounded-full text-[10px] font-bold">
                          <CheckCircle2 className="w-3 h-3" />
                          <span>Active</span>
                        </div>
                      )}
                      <div className="flex items-center space-x-3 mb-2">
                        <div className={`p-2 rounded-xl border ${roleColors[u.role]}`}>
                          <Icon className="w-4 h-4" />
                        </div>
                        <div>
                          <h4 className="font-bold text-xs text-slate-900 dark:text-white">
                            {t(`roles.${u.role}`)}
                          </h4>
                          <span className="text-[10px] text-slate-400 font-mono">
                            @{u.username}
                          </span>
                        </div>
                      </div>

                      <div className="mt-2 text-[11px] text-slate-600 dark:text-slate-300 font-medium">
                        {u.full_name}
                      </div>

                      <div className="mt-2.5 pt-2 border-t border-slate-100 dark:border-slate-700/60">
                        <ul className="text-[10px] text-slate-500 dark:text-slate-400 space-y-0.5">
                          {rolePermissions[u.role]?.slice(0, 2).map((p, idx) => (
                            <li key={idx} className="flex items-center space-x-1">
                              <span className="text-jjm-600 dark:text-sky-400 font-bold">•</span>
                              <span className="truncate">{p}</span>
                            </li>
                          ))}
                        </ul>
                      </div>
                    </button>
                  );
                })}
              </div>
            </div>
          ) : (
            <form onSubmit={handleManualLogin} className="space-y-4">
              <div>
                <label className="block text-xs font-bold text-slate-700 dark:text-slate-300 mb-1">
                  Username
                </label>
                <input
                  type="text"
                  value={username}
                  onChange={(e) => setUsername(e.target.value)}
                  placeholder="e.g. worker_karasangal or officer_karasangal"
                  className="w-full px-3.5 py-2.5 text-xs bg-slate-50 dark:bg-slate-900 border border-slate-200 dark:border-slate-700 rounded-xl focus:ring-2 focus:ring-jjm-500 font-mono"
                />
              </div>

              <div>
                <label className="block text-xs font-bold text-slate-700 dark:text-slate-300 mb-1">
                  Password
                </label>
                <input
                  type="password"
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  placeholder="••••••••"
                  className="w-full px-3.5 py-2.5 text-xs bg-slate-50 dark:bg-slate-900 border border-slate-200 dark:border-slate-700 rounded-xl focus:ring-2 focus:ring-jjm-500"
                />
              </div>

              <div className="p-3 bg-slate-50 dark:bg-slate-900/60 rounded-xl border border-slate-200 dark:border-slate-800 text-[11px] text-slate-500 space-y-1">
                <div className="font-bold text-slate-700 dark:text-slate-300">Available Demo Credentials:</div>
                <div>• Pilot Resident / Worker / Officer: <code className="text-jjm-600 font-mono">resident_karasangal</code>, <code className="text-amber-600 font-mono">worker_karasangal</code>, <code className="text-emerald-600 font-mono">officer_karasangal</code></div>
                <div>• Multi-GP Block Officer / District Officer: <code className="text-teal-600 font-mono">block_kundrathur</code>, <code className="text-indigo-600 font-mono">district_kancheepuram</code></div>
                <div>• State Admin / Super Admin: <code className="text-cyan-600 font-mono">state_tamilnadu</code>, <code className="text-purple-600 font-mono">superadmin_jalsetu</code>, <code className="text-purple-600 font-mono">admin_karasangal</code></div>
                <div>• Sample GP Officers: <code className="text-teal-600 font-mono">officer_adp</code>, <code className="text-teal-600 font-mono">officer_mud</code>, <code className="text-teal-600 font-mono">officer_vdl</code> (password: <code className="font-mono">password123</code>)</div>
              </div>

              <button
                type="submit"
                disabled={loading}
                className="w-full py-3 bg-jjm-600 hover:bg-jjm-700 text-white font-bold text-xs rounded-xl shadow-md transition-all disabled:opacity-50"
              >
                {loading ? 'Authenticating...' : 'Sign In with JWT'}
              </button>
            </form>
          )}

        </div>

      </div>
    </div>
  );
}

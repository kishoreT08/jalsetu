import React, { useState, useEffect, useCallback } from 'react';
import axios from 'axios';
import { useTranslation } from 'react-i18next';
import { useAuth } from '../context/AuthContext';
import { AVAILABLE_LANGUAGES, applyTranslationOverrides } from '../i18n';
import { API_BASE } from '../config';
import {
  Sliders, Download, FileSpreadsheet, Globe, History, CheckCircle2,
  AlertTriangle, RefreshCw, Save, Languages, PlugZap
} from 'lucide-react';

export default function SettingsAdminView({ onSettingsUpdated }) {
  const { t } = useTranslation();
  const { user, token, activeGp, isHigherRole } = useAuth();

  const canEditGlobal = user?.role === 'admin' || user?.role === 'super_admin';
  const canEditState = canEditGlobal || user?.role === 'state_admin';
  const canEditGp = !isHigherRole || canEditGlobal;

  const [scopeLevel, setScopeLevel] = useState(canEditGlobal ? 'gp' : (user?.role === 'state_admin' ? 'state' : 'gp'));
  const [scopeId, setScopeId] = useState(activeGp?.id || 1);
  const [activeTab, setActiveTab] = useState('rules'); // 'rules' | 'pai' | 'languages' | 'history' | 'stubs'

  const [effectiveBundle, setEffectiveBundle] = useState(null);
  const [historyList, setHistoryList] = useState([]);
  const [overridesBundle, setOverridesBundle] = useState({ items: [] });
  const [stubs, setStubs] = useState([]);
  const [stubDryRunResult, setStubDryRunResult] = useState(null);

  // Editable Rules Form State
  const [defaultLang, setDefaultLang] = useState('en');
  const [financialYear, setFinancialYear] = useState('2024-2025');
  const [lpcdNorm, setLpcdNorm] = useState(55);
  const [rainfallMm, setRainfallMm] = useState(1100);
  const [houseIdFmt, setHouseIdFmt] = useState('{GPCODE}-W{WARD:02d}-H{SEQ:03d}');
  const [tierAMax, setTierAMax] = useState(60);
  const [tierBMax, setTierBMax] = useState(85);
  const [domesticTariff, setDomesticTariff] = useState(60);
  const [commercialTariff, setCommercialTariff] = useState(150);
  const [dueDays, setDueDays] = useState(15);
  const [weightsMap, setWeightsMap] = useState({});
  const [targetsMap, setTargetsMap] = useState({});
  const [changeReason, setChangeReason] = useState('');

  // Language Override Form
  const [ovrLang, setOvrLang] = useState('ta');
  const [ovrKey, setOvrKey] = useState('scoreCard');
  const [ovrText, setOvrText] = useState('');
  const [ovrMachine, setOvrMachine] = useState(false);

  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [statusMsg, setStatusMsg] = useState('');
  const [errorMsg, setErrorMsg] = useState('');

  useEffect(() => {
    if (scopeLevel === 'global') setScopeId(0);
    else if (scopeLevel === 'state') setScopeId(user?.scope_level === 'state' && user?.scope_id ? user.scope_id : 1);
    else setScopeId(activeGp?.id || 1);
  }, [scopeLevel, activeGp?.id, user]);

  const loadSettingsData = useCallback(async () => {
    if (!token) return;
    try {
      setLoading(true);
      setErrorMsg('');
      const headers = { Authorization: `Bearer ${token}` };
      const [scopeRes, histRes, ovrRes, stubRes] = await Promise.all([
        axios.get(`${API_BASE}/settings/scope`, { params: { scope_level: scopeLevel, scope_id: scopeId }, headers }),
        axios.get(`${API_BASE}/settings/history`, { params: { scope_level: scopeLevel, scope_id: scopeId }, headers }),
        axios.get(`${API_BASE}/settings/languages/overrides`, { headers }),
        axios.get(`${API_BASE}/settings/integrations/status`, { headers }),
      ]);
      const eff = scopeRes.data.effective;
      setEffectiveBundle(scopeRes.data);
      setDefaultLang(eff.default_language || 'en');
      setFinancialYear(eff.financial_year || '2024-2025');
      setLpcdNorm(eff.lpcd_norm ?? 55);
      setRainfallMm(eff.rainfall_default_mm ?? 1100);
      setHouseIdFmt(eff.house_id_format || '{GPCODE}-W{WARD:02d}-H{SEQ:03d}');
      setTierAMax(eff.gap_tiers?.tier_a_max_exclusive ?? 60);
      setTierBMax(eff.gap_tiers?.tier_b_max_exclusive ?? 85);
      setDomesticTariff(eff.water_tariff?.monthly_domestic ?? 60);
      setCommercialTariff(eff.water_tariff?.monthly_commercial ?? 150);
      setDueDays(eff.water_tariff?.due_days ?? 15);
      setWeightsMap(eff.indicator_weights || {});
      setTargetsMap(eff.indicator_targets || {});

      setHistoryList(histRes.data || []);
      setOverridesBundle(ovrRes.data || { items: [] });
      setStubs(stubRes.data?.adapters || []);
    } catch (err) {
      setErrorMsg(err.response?.data?.detail || 'Could not load settings.');
    } finally {
      setLoading(false);
    }
  }, [token, scopeLevel, scopeId]);

  useEffect(() => {
    loadSettingsData();
  }, [loadSettingsData]);

  const handleSaveRules = async (e) => {
    e.preventDefault();
    if (Number(tierAMax) >= Number(tierBMax)) {
      setErrorMsg('Priority A max threshold must be strictly less than Priority B max threshold.');
      return;
    }
    setErrorMsg('');
    setStatusMsg('');
    try {
      setSaving(true);
      const res = await axios.put(
        `${API_BASE}/settings/scope`,
        {
          scope_level: scopeLevel,
          scope_id: scopeId,
          change_reason: changeReason.trim() || `Updated ${scopeLevel} configuration rules`,
          settings_patch: {
            default_language: defaultLang,
            financial_year: financialYear,
            lpcd_norm: Number(lpcdNorm),
            rainfall_default_mm: Number(rainfallMm),
            house_id_format: houseIdFmt,
            gap_tiers: {
              tier_a_max_exclusive: Number(tierAMax),
              tier_b_max_exclusive: Number(tierBMax),
            },
            water_tariff: {
              monthly_domestic: Number(domesticTariff),
              monthly_commercial: Number(commercialTariff),
              due_days: Number(dueDays),
            },
            indicator_weights: Object.fromEntries(Object.entries(weightsMap).map(([k, v]) => [k, Number(v)])),
            indicator_targets: Object.fromEntries(Object.entries(targetsMap).map(([k, v]) => [k, Number(v)])),
          },
        },
        { headers: { Authorization: `Bearer ${token}` } }
      );
      setStatusMsg(`Saved ${scopeLevel.toUpperCase()} Settings v${res.data.version} and recorded Audit Log.`);
      setChangeReason('');
      await loadSettingsData();
      if (onSettingsUpdated) onSettingsUpdated();
    } catch (err) {
      setErrorMsg(err.response?.data?.detail || 'Failed to save settings.');
    } finally {
      setSaving(false);
    }
  };

  const handleSaveOverride = async (e) => {
    e.preventDefault();
    setErrorMsg('');
    setStatusMsg('');
    try {
      await axios.put(
        `${API_BASE}/settings/languages/overrides`,
        {
          language_code: ovrLang,
          scope_level: scopeLevel,
          scope_id: scopeId,
          translation_key: ovrKey,
          translated_text: ovrText,
          is_machine_generated: ovrMachine,
        },
        { headers: { Authorization: `Bearer ${token}` } }
      );
      applyTranslationOverrides({ [ovrLang]: { [ovrKey]: ovrText } });
      setStatusMsg(`Saved translation override for '${ovrLang}.${ovrKey}'.`);
      setOvrText('');
      await loadSettingsData();
    } catch (err) {
      setErrorMsg(err.response?.data?.detail || 'Failed to save translation override.');
    }
  };

  const handleApproveReview = async (id) => {
    try {
      await axios.post(
        `${API_BASE}/settings/languages/overrides/${id}/review`,
        {},
        { headers: { Authorization: `Bearer ${token}` } }
      );
      await loadSettingsData();
    } catch (err) {
      setErrorMsg('Failed to mark translation as reviewed.');
    }
  };

  const handlePaiDownload = async (fmt) => {
    try {
      const res = await axios.get(`${API_BASE}/settings/pai-export/${fmt}`, {
        headers: { Authorization: `Bearer ${token}` },
        responseType: 'blob',
      });
      const url = window.URL.createObjectURL(new Blob([res.data]));
      const a = document.createElement('a');
      a.href = url;
      a.setAttribute('download', `JalSetu_PAI_Theme4_Export_${activeGp?.gp_code || 'GP'}.${fmt === 'excel' ? 'xlsx' : 'csv'}`);
      document.body.appendChild(a);
      a.click();
      a.remove();
      window.URL.revokeObjectURL(url);
    } catch (err) {
      setErrorMsg('PAI Export download failed.');
    }
  };

  const handleStubDryRun = async (providerId) => {
    try {
      const res = await axios.post(
        `${API_BASE}/settings/integrations/${providerId}/dry-run`,
        {},
        { headers: { Authorization: `Bearer ${token}` } }
      );
      setStubDryRunResult(res.data);
    } catch (err) {
      setErrorMsg(err.response?.data?.detail || 'Integration dry-run failed.');
    }
  };

  const handleReloadJsonCatalog = async () => {
    try {
      const res = await axios.post(
        `${API_BASE}/settings/indicators/reload`,
        null,
        { headers: { Authorization: `Bearer ${token}` } }
      );
      setStatusMsg(`Reloaded PAI Theme 4 catalog (${res.data.pai_version}): ${res.data.total} indicators synced.`);
      await loadSettingsData();
    } catch (err) {
      setErrorMsg(err.response?.data?.detail || 'Failed to reload indicator catalog.');
    }
  };

  if (loading && !effectiveBundle) {
    return <div className="p-10 text-center text-xs text-slate-400">Loading settings console...</div>;
  }

  const provenance = effectiveBundle?.provenance || {};

  return (
    <div className="space-y-6" data-testid="settings-admin-view">
      {/* Banner & Scope Selector */}
      <div className="bg-gradient-to-r from-jjm-900 via-jjm-800 to-water-dark rounded-3xl p-5 sm:p-6 text-white shadow-xl">
        <div className="flex flex-col md:flex-row md:items-center justify-between gap-4">
          <div>
            <span className="inline-flex items-center space-x-1.5 px-2.5 py-0.5 rounded-full bg-amber-400/20 text-amber-200 text-[11px] font-bold">
              <AlertTriangle className="w-3.5 h-3.5" />
              <span>{t('settings.verificationDisclaimer')}</span>
            </span>
            <h1 className="text-2xl font-black mt-2">{t('settings.title')}</h1>
            <p className="text-xs text-sky-100 mt-1">{t('settings.subtitle')}</p>
          </div>

          <div className="flex flex-wrap items-center gap-2 text-xs">
            <span className="font-bold text-sky-200">{t('settings.editScopeLabel')}:</span>
            {canEditGlobal && (
              <button
                type="button"
                onClick={() => setScopeLevel('global')}
                data-testid="scope-btn-global"
                className={`px-3 py-1.5 rounded-xl font-bold ${
                  scopeLevel === 'global' ? 'bg-white text-jjm-900' : 'bg-white/15 hover:bg-white/25 text-white'
                }`}
              >
                {t('settings.scopeGlobal')}
              </button>
            )}
            {canEditState && (
              <button
                type="button"
                onClick={() => setScopeLevel('state')}
                data-testid="scope-btn-state"
                className={`px-3 py-1.5 rounded-xl font-bold ${
                  scopeLevel === 'state' ? 'bg-white text-jjm-900' : 'bg-white/15 hover:bg-white/25 text-white'
                }`}
              >
                {t('settings.scopeState')}
              </button>
            )}
            {canEditGp && (
              <button
                type="button"
                onClick={() => setScopeLevel('gp')}
                data-testid="scope-btn-gp"
                className={`px-3 py-1.5 rounded-xl font-bold ${
                  scopeLevel === 'gp' ? 'bg-white text-jjm-900' : 'bg-white/15 hover:bg-white/25 text-white'
                }`}
              >
                {activeGp?.gp_code || 'GP'} ({t('settings.scopeGp')})
              </button>
            )}
          </div>
        </div>
      </div>

      {/* Section Tabs */}
      <div className="flex flex-wrap gap-2">
        {[
          { id: 'rules', label: t('settings.tabRules'), icon: Sliders },
          { id: 'pai', label: t('settings.tabPaiExport'), icon: FileSpreadsheet },
          { id: 'languages', label: t('settings.tabLanguages'), icon: Languages },
          { id: 'history', label: t('settings.tabHistory'), icon: History },
          { id: 'stubs', label: t('settings.tabStubs'), icon: PlugZap },
        ].map((tab) => {
          const Icon = tab.icon;
          return (
            <button
              key={tab.id}
              type="button"
              onClick={() => setActiveTab(tab.id)}
              data-testid={`settings-tab-${tab.id}`}
              className={`px-4 py-2 rounded-xl text-xs font-bold inline-flex items-center space-x-1.5 border ${
                activeTab === tab.id
                  ? 'bg-jjm-600 text-white border-jjm-600'
                  : 'bg-white dark:bg-slate-800 text-slate-700 dark:text-slate-300 border-slate-200 dark:border-slate-700'
              }`}
            >
              <Icon className="w-3.5 h-3.5" />
              <span>{tab.label}</span>
            </button>
          );
        })}
      </div>

      {statusMsg && (
        <div className="p-3 rounded-2xl bg-emerald-50 dark:bg-emerald-950/40 border border-emerald-200 dark:border-emerald-800 text-xs font-bold text-emerald-700 dark:text-emerald-300">
          {statusMsg}
        </div>
      )}
      {errorMsg && (
        <div className="p-3 rounded-2xl bg-rose-50 dark:bg-rose-950/40 border border-rose-200 dark:border-rose-800 text-xs font-bold text-rose-700 dark:text-rose-300">
          {errorMsg}
        </div>
      )}

      {/* TAB 1: HIERARCHICAL RULES & INDICATORS */}
      {activeTab === 'rules' && (
        <form onSubmit={handleSaveRules} className="space-y-5 text-xs">
          <div className="p-5 rounded-2xl bg-white dark:bg-slate-800 border border-slate-200 dark:border-slate-700 grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4">
            <div>
              <label className="font-bold flex items-center justify-between mb-1">
                <span>{t('settings.defaultLangLabel')}</span>
                <span className="text-[10px] font-mono text-sky-600">[{provenance.default_language || 'default'}]</span>
              </label>
              <select
                value={defaultLang}
                onChange={(e) => setDefaultLang(e.target.value)}
                data-testid="setting-default-lang"
                className="w-full px-3 py-2 rounded-xl border bg-slate-50 dark:bg-slate-900"
              >
                {AVAILABLE_LANGUAGES.map((l) => (
                  <option key={l.code} value={l.code}>{l.nativeName} ({l.code})</option>
                ))}
              </select>
            </div>

            <div>
              <label className="font-bold flex items-center justify-between mb-1">
                <span>{t('settings.fyLabel')}</span>
                <span className="text-[10px] font-mono text-sky-600">[{provenance.financial_year || 'default'}]</span>
              </label>
              <input type="text" value={financialYear} onChange={(e) => setFinancialYear(e.target.value)} className="w-full px-3 py-2 rounded-xl border bg-slate-50 dark:bg-slate-900" />
            </div>

            <div>
              <label className="font-bold flex items-center justify-between mb-1">
                <span>{t('settings.lpcdLabel')}</span>
                <span className="text-[10px] font-mono text-sky-600">[{provenance.lpcd_norm || 'default'}]</span>
              </label>
              <input type="number" min={1} max={500} value={lpcdNorm} onChange={(e) => setLpcdNorm(e.target.value)} className="w-full px-3 py-2 rounded-xl border bg-slate-50 dark:bg-slate-900" />
            </div>

            <div>
              <label className="font-bold flex items-center justify-between mb-1">
                <span>{t('settings.rainfallLabel')}</span>
                <span className="text-[10px] font-mono text-sky-600">[{provenance.rainfall_default_mm || 'default'}]</span>
              </label>
              <input type="number" min={1} max={15000} value={rainfallMm} onChange={(e) => setRainfallMm(e.target.value)} className="w-full px-3 py-2 rounded-xl border bg-slate-50 dark:bg-slate-900" />
            </div>

            <div>
              <label className="font-bold flex items-center justify-between mb-1">
                <span>{t('settings.houseIdFmtLabel')}</span>
                <span className="text-[10px] font-mono text-sky-600">[{provenance.house_id_format || 'default'}]</span>
              </label>
              <input type="text" value={houseIdFmt} onChange={(e) => setHouseIdFmt(e.target.value)} className="w-full px-3 py-2 rounded-xl border bg-slate-50 dark:bg-slate-900 font-mono" />
            </div>

            <div className="grid grid-cols-2 gap-2">
              <div>
                <label className="block font-bold mb-1">Pri-A &lt; (%)</label>
                <input
                  type="number"
                  min={1}
                  max={99}
                  value={tierAMax}
                  onChange={(e) => setTierAMax(e.target.value)}
                  data-testid="setting-tier-a"
                  className="w-full px-3 py-2 rounded-xl border bg-slate-50 dark:bg-slate-900"
                />
              </div>
              <div>
                <label className="block font-bold mb-1">Pri-B &lt; (%)</label>
                <input
                  type="number"
                  min={2}
                  max={100}
                  value={tierBMax}
                  onChange={(e) => setTierBMax(e.target.value)}
                  data-testid="setting-tier-b"
                  className="w-full px-3 py-2 rounded-xl border bg-slate-50 dark:bg-slate-900"
                />
              </div>
            </div>

            <div>
              <label className="font-bold flex items-center justify-between mb-1">
                <span>{t('settings.domesticTariffLabel')}</span>
                <span className="text-[10px] font-mono text-sky-600">[{provenance['water_tariff.monthly_domestic'] || 'default'}]</span>
              </label>
              <input
                type="number"
                min={0}
                value={domesticTariff}
                onChange={(e) => setDomesticTariff(e.target.value)}
                data-testid="setting-domestic-tariff"
                className="w-full px-3 py-2 rounded-xl border bg-slate-50 dark:bg-slate-900"
              />
            </div>

            <div>
              <label className="block font-bold mb-1">{t('settings.commercialTariffLabel')}</label>
              <input type="number" min={0} value={commercialTariff} onChange={(e) => setCommercialTariff(e.target.value)} className="w-full px-3 py-2 rounded-xl border bg-slate-50 dark:bg-slate-900" />
            </div>

            <div>
              <label className="block font-bold mb-1">Bill Due Days</label>
              <input type="number" min={1} max={60} value={dueDays} onChange={(e) => setDueDays(e.target.value)} className="w-full px-3 py-2 rounded-xl border bg-slate-50 dark:bg-slate-900" />
            </div>
          </div>

          {/* Indicator Targets & Unverified Portal Weights Table */}
          <div className="p-5 rounded-2xl bg-white dark:bg-slate-800 border border-slate-200 dark:border-slate-700 space-y-3">
            <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2">
              <div>
                <h3 className="font-black text-sm">{t('settings.indicatorWeightsTitle')}</h3>
                <p className="text-[11px] text-amber-700 dark:text-amber-300 font-semibold">
                  {t('settings.verificationDisclaimer')}
                </p>
              </div>
              {canEditState && (
                <button
                  type="button"
                  onClick={handleReloadJsonCatalog}
                  className="px-3 py-1.5 rounded-xl bg-sky-50 hover:bg-sky-100 text-jjm-700 border border-sky-200 font-bold inline-flex items-center space-x-1"
                >
                  <RefreshCw className="w-3.5 h-3.5" />
                  <span>{t('settings.reloadJsonBtn')}</span>
                </button>
              )}
            </div>

            <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
              {Object.keys(weightsMap).sort().map((code) => (
                <div key={code} className="p-2.5 rounded-xl bg-slate-50 dark:bg-slate-900/60 border border-slate-200 dark:border-slate-700 flex items-center justify-between gap-2">
                  <span className="font-mono font-bold text-jjm-700 dark:text-sky-300">{code}</span>
                  <div className="flex items-center space-x-2">
                    <label className="text-[10px] text-slate-500">Target:</label>
                    <input
                      type="number"
                      step="0.5"
                      min={1}
                      max={100}
                      value={targetsMap[code] ?? 100}
                      onChange={(e) => setTargetsMap((p) => ({ ...p, [code]: e.target.value }))}
                      className="w-16 px-2 py-1 rounded-lg border bg-white dark:bg-slate-800 text-center"
                    />
                    <label className="text-[10px] text-slate-500">Wt:</label>
                    <input
                      type="number"
                      step="0.5"
                      min={0}
                      max={100}
                      value={weightsMap[code] ?? 10}
                      onChange={(e) => setWeightsMap((p) => ({ ...p, [code]: e.target.value }))}
                      className="w-16 px-2 py-1 rounded-lg border bg-white dark:bg-slate-800 text-center"
                    />
                  </div>
                </div>
              ))}
            </div>
          </div>

          <div className="p-4 rounded-2xl bg-white dark:bg-slate-800 border border-slate-200 dark:border-slate-700 flex flex-col sm:flex-row items-stretch sm:items-center gap-3">
            <input
              type="text"
              value={changeReason}
              onChange={(e) => setChangeReason(e.target.value)}
              placeholder={t('settings.reasonPlaceholder')}
              data-testid="setting-change-reason"
              className="flex-1 px-3 py-2 rounded-xl border bg-slate-50 dark:bg-slate-900"
            />
            <button
              type="submit"
              disabled={saving}
              data-testid="save-settings-btn"
              className="px-5 py-2.5 rounded-xl bg-emerald-600 hover:bg-emerald-700 text-white font-black inline-flex items-center justify-center space-x-1.5 disabled:opacity-40"
            >
              <Save className="w-4 h-4" />
              <span>{t('settings.saveVersionBtn')}</span>
            </button>
          </div>
        </form>
      )}

      {/* TAB 2: OFFICIAL PAI PORTAL EXPORT */}
      {activeTab === 'pai' && (
        <div className="p-5 rounded-2xl bg-white dark:bg-slate-800 border border-slate-200 dark:border-slate-700 space-y-4 text-xs">
          <div className="flex flex-col md:flex-row md:items-center justify-between gap-3">
            <div>
              <h2 className="font-black text-base">{t('settings.paiExportTitle')} ({activeGp?.name})</h2>
              <p className="text-slate-500 mt-0.5">{t('settings.paiExportSub')}</p>
            </div>
            <div className="flex flex-wrap gap-2">
              <button
                type="button"
                onClick={() => handlePaiDownload('excel')}
                data-testid="pai-export-excel-btn"
                className="px-4 py-2 rounded-xl bg-emerald-600 hover:bg-emerald-700 text-white font-bold inline-flex items-center space-x-1.5"
              >
                <FileSpreadsheet className="w-4 h-4" />
                <span>{t('settings.downloadPaiExcel')}</span>
              </button>
              <button
                type="button"
                onClick={() => handlePaiDownload('csv')}
                data-testid="pai-export-csv-btn"
                className="px-4 py-2 rounded-xl bg-jjm-600 hover:bg-jjm-700 text-white font-bold inline-flex items-center space-x-1.5"
              >
                <Download className="w-4 h-4" />
                <span>{t('settings.downloadPaiCsv')}</span>
              </button>
            </div>
          </div>

          <div className="p-3 rounded-xl bg-amber-50 dark:bg-amber-950/30 border border-amber-200 dark:border-amber-800 text-[11px] text-amber-800 dark:text-amber-200">
            <strong>Disclaimer:</strong> {effectiveBundle?.effective?.pai_export_mapping?.disclaimer}
          </div>

          <div>
            <h3 className="font-bold mb-2">Configured PAI Column Layout ({effectiveBundle?.effective?.pai_export_mapping?.mapping_version}):</h3>
            <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-2">
              {(effectiveBundle?.effective?.pai_export_mapping?.columns || []).map((col, idx) => (
                <div key={idx} className="px-3 py-2 rounded-xl bg-slate-50 dark:bg-slate-900 border border-slate-200 dark:border-slate-700 flex items-center justify-between">
                  <span className="font-bold">{col.header}</span>
                  <span className="font-mono text-[10px] text-slate-400">{col.source}</span>
                </div>
              ))}
            </div>
          </div>
        </div>
      )}

      {/* TAB 3: LANGUAGE PLUGINS & TRANSLATION OVERRIDES */}
      {activeTab === 'languages' && (
        <div className="space-y-5 text-xs">
          <div className="p-5 rounded-2xl bg-white dark:bg-slate-800 border border-slate-200 dark:border-slate-700 space-y-3">
            <h2 className="font-black text-sm flex items-center space-x-2">
              <Globe className="w-4 h-4 text-jjm-600" />
              <span>{t('settings.discoveredLangsTitle')}</span>
            </h2>
            <p className="text-slate-500 text-[11px]">{t('settings.discoveredLangsSub')}</p>
            <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
              {AVAILABLE_LANGUAGES.map((lng) => (
                <div key={lng.code} className="p-3 rounded-xl bg-slate-50 dark:bg-slate-900 border border-slate-200 dark:border-slate-700 flex items-center justify-between">
                  <div>
                    <div className="font-bold">{lng.nativeName}</div>
                    <div className="font-mono text-[10px] text-slate-400">locales/{lng.code}.json</div>
                  </div>
                  {lng.needsReview ? (
                    <span className="px-2 py-0.5 rounded bg-amber-100 text-amber-800 font-bold text-[10px]">
                      Needs Review
                    </span>
                  ) : (
                    <span className="px-2 py-0.5 rounded bg-emerald-100 text-emerald-800 font-bold text-[10px]">
                      Verified
                    </span>
                  )}
                </div>
              ))}
            </div>
          </div>

          <form onSubmit={handleSaveOverride} className="p-5 rounded-2xl bg-white dark:bg-slate-800 border border-slate-200 dark:border-slate-700 grid grid-cols-1 sm:grid-cols-4 gap-3 items-end">
            <div>
              <label className="block font-bold mb-1">Language</label>
              <select value={ovrLang} onChange={(e) => setOvrLang(e.target.value)} className="w-full px-3 py-2 rounded-xl border bg-slate-50 dark:bg-slate-900">
                {AVAILABLE_LANGUAGES.map((l) => (
                  <option key={l.code} value={l.code}>{l.nativeName}</option>
                ))}
              </select>
            </div>
            <div>
              <label className="block font-bold mb-1">Translation Key</label>
              <input type="text" value={ovrKey} onChange={(e) => setOvrKey(e.target.value)} placeholder="e.g. scoreCard" className="w-full px-3 py-2 rounded-xl border bg-slate-50 dark:bg-slate-900 font-mono" />
            </div>
            <div>
              <label className="block font-bold mb-1">Custom Text</label>
              <input type="text" required value={ovrText} onChange={(e) => setOvrText(e.target.value)} className="w-full px-3 py-2 rounded-xl border bg-slate-50 dark:bg-slate-900" />
            </div>
            <div className="flex items-center justify-between gap-2">
              <label className="flex items-center space-x-1.5 text-[11px]">
                <input type="checkbox" checked={ovrMachine} onChange={(e) => setOvrMachine(e.target.checked)} />
                <span>Machine translated</span>
              </label>
              <button type="submit" className="px-4 py-2 rounded-xl bg-jjm-600 text-white font-bold">
                Save Override
              </button>
            </div>
          </form>

          {overridesBundle.items?.length > 0 && (
            <div className="p-5 rounded-2xl bg-white dark:bg-slate-800 border border-slate-200 dark:border-slate-700 space-y-2">
              <h3 className="font-bold">Saved Overrides</h3>
              <div className="divide-y divide-slate-100 dark:divide-slate-700">
                {overridesBundle.items.map((item) => (
                  <div key={item.id} className="py-2 flex items-center justify-between gap-2">
                    <div>
                      <span className="font-mono font-bold text-jjm-600">[{item.language_code}] {item.translation_key}</span>
                      <span className="ml-2">{item.translated_text}</span>
                    </div>
                    {item.needs_review ? (
                      <button
                        type="button"
                        onClick={() => handleApproveReview(item.id)}
                        className="px-2.5 py-1 rounded-lg bg-amber-100 text-amber-800 font-bold text-[11px]"
                      >
                        Machine Translated — Approve Review
                      </button>
                    ) : (
                      <span className="inline-flex items-center space-x-1 text-emerald-600 font-bold text-[11px]">
                        <CheckCircle2 className="w-3.5 h-3.5" />
                        <span>Reviewed</span>
                      </span>
                    )}
                  </div>
                ))}
              </div>
            </div>
          )}
        </div>
      )}

      {/* TAB 4: VERSION HISTORY & AUDIT TRAIL */}
      {activeTab === 'history' && (
        <div className="p-5 rounded-2xl bg-white dark:bg-slate-800 border border-slate-200 dark:border-slate-700 space-y-3 text-xs" data-testid="settings-history-list">
          <h2 className="font-black text-sm">{t('settings.historyTitle')} ({scopeLevel.toUpperCase()})</h2>
          {historyList.length === 0 ? (
            <div className="py-6 text-center text-slate-400">No overrides saved at this scope level yet.</div>
          ) : (
            <div className="divide-y divide-slate-100 dark:divide-slate-700">
              {historyList.map((h) => (
                <div key={h.id} className="py-3 space-y-1">
                  <div className="flex items-center justify-between">
                    <span className="font-black text-jjm-700 dark:text-sky-300">
                      Version v{h.version} {h.is_active ? '(Active)' : '(Superseded)'}
                    </span>
                    <span className="font-mono text-[11px] text-slate-400">
                      Effective: {h.effective_from?.slice(0, 19)} • By @{h.updated_by}
                    </span>
                  </div>
                  <div className="text-slate-600 dark:text-slate-300">{h.change_reason}</div>
                </div>
              ))}
            </div>
          )}
        </div>
      )}

      {/* TAB 5: FUTURE INTEGRATION INTERFACES (STUBS ONLY) */}
      {activeTab === 'stubs' && (
        <div className="space-y-4 text-xs" data-testid="settings-stubs-panel">
          <div className="p-3 rounded-2xl bg-amber-50 dark:bg-amber-950/30 border border-amber-200 dark:border-amber-800 text-amber-800 dark:text-amber-200 font-semibold">
            {t('settings.stubsNotice')}
          </div>
          <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
            {stubs.map((st) => (
              <div key={st.provider_id} className="p-4 rounded-2xl bg-white dark:bg-slate-800 border border-slate-200 dark:border-slate-700 space-y-2">
                <span className="px-2 py-0.5 rounded bg-slate-100 dark:bg-slate-700 font-mono text-[10px] font-bold">
                  STUB ONLY (is_live: false)
                </span>
                <h3 className="font-black text-sm">{st.display_name}</h3>
                <p className="text-[11px] text-slate-500">{st.notice}</p>
                <button
                  type="button"
                  onClick={() => handleStubDryRun(st.provider_id)}
                  className="w-full mt-2 py-2 rounded-xl bg-sky-50 hover:bg-sky-100 text-jjm-700 border border-sky-200 font-bold"
                >
                  Run Stub Payload Check
                </button>
              </div>
            ))}
          </div>
          {stubDryRunResult && (
            <pre className="p-4 rounded-2xl bg-slate-900 text-emerald-300 text-[11px] overflow-x-auto">
              {JSON.stringify(stubDryRunResult, null, 2)}
            </pre>
          )}
        </div>
      )}
    </div>
  );
}

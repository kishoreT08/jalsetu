import React, { useState, useEffect, useCallback } from 'react';
import axios from 'axios';
import { useTranslation } from 'react-i18next';
import { useAuth } from '../context/AuthContext';
import { API_BASE } from '../config';
import {
  CheckCircle2, Upload, Download, AlertTriangle, RotateCcw, Users,
  Building2, Droplets, IndianRupee, BarChart3, Shield, FileSpreadsheet, History
} from 'lucide-react';

const IMPORT_ENTITIES = [
  { id: 'households', labelKey: 'entityHouseholds' },
  { id: 'water_sources', labelKey: 'entitySources' },
  { id: 'water_bodies', labelKey: 'entityBodies' },
  { id: 'public_buildings', labelKey: 'entityBuildings' },
  { id: 'opening_bills', labelKey: 'entityBills' },
];

export default function OnboardingWizardView({ onDataChanged }) {
  const { t } = useTranslation();
  const { token, activeGp } = useAuth();

  const [wizardStatus, setWizardStatus] = useState(null);
  const [activeSection, setActiveSection] = useState('import'); // 'profile' | 'import' | 'indicators' | 'tariff' | 'staff'
  const [loading, setLoading] = useState(true);
  const [statusMsg, setStatusMsg] = useState('');
  const [errorMsg, setErrorMsg] = useState('');

  // Profile & Wards State
  const [totalWards, setTotalWards] = useState(6);
  const [totalPopulation, setTotalPopulation] = useState(0);
  const [totalHouseholds, setTotalHouseholds] = useState(0);
  const [pincode, setPincode] = useState('');

  // Bulk Import State
  const [entityType, setEntityType] = useState('households');
  const [conflictMode, setConflictMode] = useState('skip');
  const [selectedFile, setSelectedFile] = useState(null);
  const [previewBatch, setPreviewBatch] = useState(null);
  const [batches, setBatches] = useState([]);
  const [importing, setImporting] = useState(false);

  // Tariff State
  const [tariffName, setTariffName] = useState('Standard Domestic Water Tariff');
  const [monthlyRate, setMonthlyRate] = useState(60);

  // Baseline Indicator Quick State
  const [indCode, setIndCode] = useState('IND_01');
  const [indNum, setIndNum] = useState('');
  const [indDen, setIndDen] = useState('');

  // Staff Invite State
  const [staffUsername, setStaffUsername] = useState('');
  const [staffName, setStaffName] = useState('');
  const [staffEmail, setStaffEmail] = useState('');
  const [staffRole, setStaffRole] = useState('field_worker');
  const [staffWard, setStaffWard] = useState(1);
  const [staffPassword, setStaffPassword] = useState('password123');

  const fetchWizardAndHistory = useCallback(async () => {
    if (!token) return;
    try {
      setLoading(true);
      const headers = { Authorization: `Bearer ${token}` };
      const [wRes, bRes] = await Promise.all([
        axios.get(`${API_BASE}/onboarding/wizard/status`, { headers }),
        axios.get(`${API_BASE}/import/batches`, { headers }),
      ]);
      setWizardStatus(wRes.data);
      setTotalWards(wRes.data.gp.total_wards || 6);
      setTotalPopulation(wRes.data.gp.total_population || 0);
      setTotalHouseholds(wRes.data.gp.total_households || 0);
      setPincode(wRes.data.gp.pincode || '');
      setBatches(bRes.data || []);
    } catch (err) {
      setErrorMsg(err.response?.data?.detail || 'Could not load onboarding workspace.');
    } finally {
      setLoading(false);
    }
  }, [token]);

  useEffect(() => {
    fetchWizardAndHistory();
  }, [fetchWizardAndHistory]);

  const handleSaveProfileWards = async (e) => {
    e.preventDefault();
    setErrorMsg('');
    setStatusMsg('');
    try {
      await axios.put(
        `${API_BASE}/onboarding/wizard/profile-wards`,
        {
          total_wards: Number(totalWards),
          total_population: Number(totalPopulation),
          total_households: Number(totalHouseholds),
          pincode,
        },
        { headers: { Authorization: `Bearer ${token}` } }
      );
      setStatusMsg('GP Profile & Ward configuration saved.');
      await fetchWizardAndHistory();
    } catch (err) {
      setErrorMsg(err.response?.data?.detail || 'Failed to save GP profile.');
    }
  };

  const handleDownloadTemplate = async (fmt) => {
    try {
      const res = await axios.get(`${API_BASE}/import/templates/${entityType}`, {
        params: { format: fmt },
        responseType: 'blob',
      });
      const url = window.URL.createObjectURL(new Blob([res.data]));
      const a = document.createElement('a');
      a.href = url;
      a.setAttribute('download', `JalSetu_Template_${entityType}.${fmt}`);
      document.body.appendChild(a);
      a.click();
      a.remove();
      window.URL.revokeObjectURL(url);
    } catch (err) {
      setErrorMsg('Template download failed.');
    }
  };

  const handlePreviewUpload = async (e) => {
    e.preventDefault();
    if (!selectedFile) {
      setErrorMsg('Choose a UTF-8 CSV or Excel (.xlsx) file first.');
      return;
    }
    setErrorMsg('');
    setStatusMsg('');
    try {
      setImporting(true);
      const fd = new FormData();
      fd.append('entity_type', entityType);
      fd.append('conflict_mode', conflictMode);
      fd.append('file', selectedFile);
      const res = await axios.post(`${API_BASE}/import/preview`, fd, {
        headers: {
          Authorization: `Bearer ${token}`,
          'Content-Type': 'multipart/form-data',
        },
      });
      setPreviewBatch(res.data);
      await fetchWizardAndHistory();
    } catch (err) {
      setErrorMsg(err.response?.data?.detail || 'Dry-run validation failed.');
    } finally {
      setImporting(false);
    }
  };

  const handleCommitBatch = async () => {
    if (!previewBatch) return;
    setErrorMsg('');
    setStatusMsg('');
    try {
      setImporting(true);
      const res = await axios.post(
        `${API_BASE}/import/commit`,
        { batch_id: previewBatch.batch_id, conflict_mode: conflictMode },
        { headers: { Authorization: `Bearer ${token}` } }
      );
      setPreviewBatch(res.data);
      setStatusMsg(
        `Committed batch #${res.data.batch_id}: ${res.data.inserted_count} inserted, ${res.data.updated_count} updated, ${res.data.skipped_count} skipped.`
      );
      await fetchWizardAndHistory();
      if (onDataChanged) onDataChanged();
    } catch (err) {
      setErrorMsg(err.response?.data?.detail || 'Commit failed.');
    } finally {
      setImporting(false);
    }
  };

  const handleRollbackBatch = async (batchId) => {
    setErrorMsg('');
    setStatusMsg('');
    try {
      setImporting(true);
      const res = await axios.post(
        `${API_BASE}/import/batches/${batchId}/rollback`,
        {},
        { headers: { Authorization: `Bearer ${token}` } }
      );
      setStatusMsg(`Batch #${batchId} rolled back cleanly.`);
      if (previewBatch?.batch_id === batchId) {
        setPreviewBatch(res.data);
      }
      await fetchWizardAndHistory();
      if (onDataChanged) onDataChanged();
    } catch (err) {
      setErrorMsg(err.response?.data?.detail || 'Rollback failed.');
    } finally {
      setImporting(false);
    }
  };

  const handleSaveBaselineIndicator = async (e) => {
    e.preventDefault();
    setErrorMsg('');
    setStatusMsg('');
    try {
      await axios.post(
        `${API_BASE}/onboarding/wizard/baseline-indicators`,
        {
          items: [
            {
              indicator_code: indCode,
              numerator_value: indNum !== '' ? Number(indNum) : null,
              denominator_value: indDen !== '' ? Number(indDen) : null,
            },
          ],
        },
        { headers: { Authorization: `Bearer ${token}` } }
      );
      setStatusMsg(`Baseline ${indCode} saved.`);
      await fetchWizardAndHistory();
      if (onDataChanged) onDataChanged();
    } catch (err) {
      setErrorMsg(err.response?.data?.detail || 'Failed to save indicator.');
    }
  };

  const handleSaveTariff = async (e) => {
    e.preventDefault();
    setErrorMsg('');
    setStatusMsg('');
    try {
      await axios.post(
        `${API_BASE}/onboarding/wizard/tariff`,
        { tariff_name: tariffName, monthly_rate: Number(monthlyRate) },
        { headers: { Authorization: `Bearer ${token}` } }
      );
      setStatusMsg('Water tariff configuration saved.');
      await fetchWizardAndHistory();
    } catch (err) {
      setErrorMsg(err.response?.data?.detail || 'Failed to save tariff.');
    }
  };

  const handleInviteStaff = async (e) => {
    e.preventDefault();
    setErrorMsg('');
    setStatusMsg('');
    try {
      await axios.post(
        `${API_BASE}/onboarding/wizard/invite-staff`,
        {
          username: staffUsername,
          full_name: staffName,
          email: staffEmail,
          role: staffRole,
          ward_no: Number(staffWard),
          password: staffPassword,
        },
        { headers: { Authorization: `Bearer ${token}` } }
      );
      setStatusMsg(`Staff user @${staffUsername} created inside ${activeGp?.name}.`);
      setStaffUsername('');
      setStaffName('');
      setStaffEmail('');
      await fetchWizardAndHistory();
    } catch (err) {
      setErrorMsg(err.response?.data?.detail || 'Failed to invite staff.');
    }
  };

  if (loading && !wizardStatus) {
    return <div className="p-10 text-center text-xs text-slate-400">Loading onboarding wizard...</div>;
  }

  const steps = wizardStatus?.steps || {};
  const checklist = [
    { key: 'profile', label: t('onboarding.stepProfile'), target: 'profile' },
    { key: 'wards_population', label: t('onboarding.stepWards'), target: 'profile' },
    { key: 'households', label: t('onboarding.stepHouseholds'), target: 'import' },
    { key: 'water_assets', label: t('onboarding.stepAssets'), target: 'import' },
    { key: 'public_buildings', label: t('onboarding.stepBuildings'), target: 'import' },
    { key: 'baseline_indicators', label: t('onboarding.stepIndicators'), target: 'indicators' },
    { key: 'water_tariff', label: t('onboarding.stepTariff'), target: 'tariff' },
    { key: 'staff_invited', label: t('onboarding.stepStaff'), target: 'staff' },
  ];

  return (
    <div className="space-y-6" data-testid="onboarding-wizard-view">
      {/* Header Banner + Privacy Reminder */}
      <div className="bg-gradient-to-r from-jjm-900 via-jjm-800 to-water-dark rounded-3xl p-5 sm:p-6 text-white shadow-xl">
        <div className="flex flex-col md:flex-row md:items-center justify-between gap-4">
          <div>
            <span className="inline-flex items-center space-x-1.5 px-2.5 py-0.5 rounded-full bg-emerald-400/20 text-emerald-200 text-[11px] font-bold">
              <Shield className="w-3.5 h-3.5" />
              <span>{t('onboarding.privacyBannerShort')}</span>
            </span>
            <h1 className="text-2xl font-black mt-2">{t('onboarding.wizardTitle')} — {activeGp?.name}</h1>
            <p className="text-xs text-sky-100 mt-1">
              {t('onboarding.progressLabel')}: <strong>{wizardStatus?.completed_steps || 0} / {wizardStatus?.total_steps || 8}</strong>
            </p>
          </div>
          <div className="grid grid-cols-2 sm:grid-cols-4 gap-2 text-center">
            <div className="bg-white/10 rounded-xl px-3 py-2">
              <div className="text-[10px] text-sky-200 uppercase">Households</div>
              <div className="text-lg font-black">{wizardStatus?.counts?.households || 0}</div>
            </div>
            <div className="bg-white/10 rounded-xl px-3 py-2">
              <div className="text-[10px] text-sky-200 uppercase">Sources</div>
              <div className="text-lg font-black">{wizardStatus?.counts?.water_sources || 0}</div>
            </div>
            <div className="bg-white/10 rounded-xl px-3 py-2">
              <div className="text-[10px] text-sky-200 uppercase">Buildings</div>
              <div className="text-lg font-black">{wizardStatus?.counts?.public_buildings || 0}</div>
            </div>
            <div className="bg-white/10 rounded-xl px-3 py-2">
              <div className="text-[10px] text-sky-200 uppercase">Staff</div>
              <div className="text-lg font-black">{wizardStatus?.counts?.staff_users || 0}</div>
            </div>
          </div>
        </div>
      </div>

      {/* Checklist Bar */}
      <div className="grid grid-cols-2 sm:grid-cols-4 lg:grid-cols-8 gap-2">
        {checklist.map((item) => {
          const done = Boolean(steps[item.key]);
          return (
            <button
              key={item.key}
              type="button"
              onClick={() => setActiveSection(item.target)}
              className={`p-2.5 rounded-2xl border text-left text-[11px] font-bold transition-all ${
                done
                  ? 'bg-emerald-50 dark:bg-emerald-950/40 border-emerald-200 dark:border-emerald-800 text-emerald-800 dark:text-emerald-200'
                  : 'bg-white dark:bg-slate-800 border-slate-200 dark:border-slate-700 text-slate-600 dark:text-slate-300'
              }`}
            >
              <div className="flex items-center justify-between mb-1">
                <CheckCircle2 className={`w-3.5 h-3.5 ${done ? 'text-emerald-600' : 'text-slate-300'}`} />
              </div>
              <div className="line-clamp-2">{item.label}</div>
            </button>
          );
        })}
      </div>

      {/* Section Tabs */}
      <div className="flex flex-wrap gap-2">
        {[
          { id: 'import', label: t('onboarding.tabBulkImport'), icon: Upload },
          { id: 'profile', label: t('onboarding.tabProfile'), icon: Building2 },
          { id: 'indicators', label: t('onboarding.tabIndicators'), icon: BarChart3 },
          { id: 'tariff', label: t('onboarding.tabTariff'), icon: IndianRupee },
          { id: 'staff', label: t('onboarding.tabStaff'), icon: Users },
        ].map((tab) => {
          const Icon = tab.icon;
          return (
            <button
              key={tab.id}
              type="button"
              onClick={() => setActiveSection(tab.id)}
              className={`px-4 py-2 rounded-xl text-xs font-bold inline-flex items-center space-x-1.5 border ${
                activeSection === tab.id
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

      {/* SECTION 1: BULK IMPORT ENGINE + TEMPLATES + QUALITY + ROLLBACK */}
      {activeSection === 'import' && (
        <div className="space-y-6">
          <div className="p-5 rounded-2xl bg-white dark:bg-slate-800 border border-slate-200 dark:border-slate-700 space-y-4">
            <div className="flex flex-col md:flex-row md:items-center justify-between gap-3">
              <div>
                <h2 className="font-black text-base text-slate-900 dark:text-white">{t('onboarding.bulkImportHeading')}</h2>
                <p className="text-xs text-slate-500">{t('onboarding.bulkImportSub')}</p>
              </div>
              <div className="flex flex-wrap gap-2">
                <button
                  type="button"
                  onClick={() => handleDownloadTemplate('csv')}
                  data-testid="download-template-csv"
                  className="px-3 py-1.5 rounded-xl bg-sky-50 hover:bg-sky-100 text-jjm-700 dark:bg-sky-950/50 dark:text-sky-300 border border-sky-200 dark:border-sky-800 text-xs font-bold inline-flex items-center space-x-1"
                >
                  <Download className="w-3.5 h-3.5" />
                  <span>{t('onboarding.downloadCsvTpl')}</span>
                </button>
                <button
                  type="button"
                  onClick={() => handleDownloadTemplate('xlsx')}
                  data-testid="download-template-xlsx"
                  className="px-3 py-1.5 rounded-xl bg-emerald-50 hover:bg-emerald-100 text-emerald-700 dark:bg-emerald-950/50 dark:text-emerald-300 border border-emerald-200 dark:border-emerald-800 text-xs font-bold inline-flex items-center space-x-1"
                >
                  <FileSpreadsheet className="w-3.5 h-3.5" />
                  <span>{t('onboarding.downloadXlsxTpl')}</span>
                </button>
              </div>
            </div>

            <form onSubmit={handlePreviewUpload} className="grid grid-cols-1 md:grid-cols-4 gap-3 items-end text-xs">
              <div>
                <label className="block font-bold mb-1">{t('onboarding.datasetLabel')}</label>
                <select
                  value={entityType}
                  onChange={(e) => { setEntityType(e.target.value); setPreviewBatch(null); }}
                  data-testid="import-entity-select"
                  className="w-full px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-900 font-semibold"
                >
                  {IMPORT_ENTITIES.map((ent) => (
                    <option key={ent.id} value={ent.id}>{t(`onboarding.${ent.labelKey}`)}</option>
                  ))}
                </select>
              </div>

              <div>
                <label className="block font-bold mb-1">{t('onboarding.conflictModeLabel')}</label>
                <select
                  value={conflictMode}
                  onChange={(e) => setConflictMode(e.target.value)}
                  data-testid="import-conflict-select"
                  className="w-full px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-900 font-semibold"
                >
                  <option value="skip">{t('onboarding.modeSkip')}</option>
                  <option value="update">{t('onboarding.modeUpdate')}</option>
                </select>
              </div>

              <div>
                <label className="block font-bold mb-1">{t('onboarding.fileUploadLabel')}</label>
                <input
                  type="file"
                  accept=".csv,.xlsx"
                  onChange={(e) => setSelectedFile(e.target.files?.[0] || null)}
                  data-testid="import-file-input"
                  className="w-full px-2.5 py-1.5 rounded-xl border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-900 text-xs"
                />
              </div>

              <button
                type="submit"
                disabled={importing}
                data-testid="import-preview-btn"
                className="px-4 py-2.5 rounded-xl bg-jjm-600 hover:bg-jjm-700 text-white font-black inline-flex items-center justify-center space-x-1.5 disabled:opacity-40"
              >
                <Upload className="w-3.5 h-3.5" />
                <span>{t('onboarding.validatePreviewBtn')}</span>
              </button>
            </form>
          </div>

          {/* Dry-Run Preview, Row Errors & Data Quality Report */}
          {previewBatch && (
            <div
              data-testid="import-preview-card"
              className="p-5 rounded-2xl bg-white dark:bg-slate-800 border border-slate-200 dark:border-slate-700 space-y-4 text-xs"
            >
              <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
                <div>
                  <h3 className="font-black text-sm">
                    Batch #{previewBatch.batch_id} — {previewBatch.filename} ({previewBatch.status.toUpperCase()})
                  </h3>
                  <p className="text-slate-500">
                    Total Rows: <strong>{previewBatch.total_rows}</strong> • Valid: <strong className="text-emerald-600">{previewBatch.valid_rows}</strong> • Errors: <strong className={previewBatch.error_rows > 0 ? 'text-rose-600' : 'text-emerald-600'}>{previewBatch.error_rows}</strong>
                  </p>
                </div>
                {previewBatch.can_commit && (
                  <button
                    type="button"
                    disabled={importing}
                    onClick={handleCommitBatch}
                    data-testid="import-commit-btn"
                    className="px-5 py-2.5 rounded-xl bg-emerald-600 hover:bg-emerald-700 text-white font-black"
                  >
                    {t('onboarding.commitImportBtn')}
                  </button>
                )}
              </div>

              {/* Row-Level Errors */}
              {previewBatch.errors?.length > 0 && (
                <div className="p-3.5 rounded-2xl bg-rose-50 dark:bg-rose-950/40 border border-rose-200 dark:border-rose-800 space-y-2" data-testid="import-errors-panel">
                  <div className="font-black text-rose-700 dark:text-rose-300 flex items-center space-x-1.5">
                    <AlertTriangle className="w-4 h-4" />
                    <span>{t('onboarding.errorsHeader')} ({previewBatch.errors.length})</span>
                  </div>
                  <div className="max-h-48 overflow-y-auto divide-y divide-rose-200/50">
                    {previewBatch.errors.map((err, idx) => (
                      <div key={idx} className="py-1.5 flex flex-wrap gap-2 text-[11px]">
                        <span className="font-mono font-black text-rose-700">Line {err.line_number}</span>
                        <span className="font-mono text-slate-600 dark:text-slate-300">[{err.field}]</span>
                        <span>{err.message}</span>
                      </div>
                    ))}
                  </div>
                </div>
              )}

              {/* Data Quality Report */}
              <div className="p-3.5 rounded-2xl bg-slate-50 dark:bg-slate-900/60 border border-slate-200 dark:border-slate-700 grid grid-cols-2 sm:grid-cols-4 gap-3" data-testid="import-quality-report">
                <div>
                  <div className="text-[10px] font-bold uppercase text-slate-400">{t('onboarding.qrMissingWards')}</div>
                  <div className="font-black text-sm mt-0.5">
                    {(previewBatch.quality_report?.missing_wards || []).length === 0
                      ? 'None'
                      : previewBatch.quality_report.missing_wards.join(', ')}
                  </div>
                </div>
                <div>
                  <div className="text-[10px] font-bold uppercase text-slate-400">{t('onboarding.qrDupHouseIds')}</div>
                  <div className="font-black text-sm mt-0.5">
                    {(previewBatch.quality_report?.duplicate_house_ids || []).length}
                  </div>
                </div>
                <div>
                  <div className="text-[10px] font-bold uppercase text-slate-400">{t('onboarding.qrImpossible')}</div>
                  <div className="font-black text-sm mt-0.5">
                    {(previewBatch.quality_report?.impossible_values || []).length}
                  </div>
                </div>
                <div>
                  <div className="text-[10px] font-bold uppercase text-slate-400">{t('onboarding.qrNoWard')}</div>
                  <div className="font-black text-sm mt-0.5">
                    {(previewBatch.quality_report?.households_without_ward || []).length}
                  </div>
                </div>
              </div>

              {/* Sample Preview Table (Unicode Tamil/Devanagari safe) */}
              {previewBatch.preview_rows?.length > 0 && (
                <div className="overflow-x-auto border border-slate-200 dark:border-slate-700 rounded-xl">
                  <table className="w-full text-left text-[11px]">
                    <thead className="bg-slate-50 dark:bg-slate-900/80 border-b border-slate-200 dark:border-slate-700">
                      <tr>
                        <th className="p-2">Line</th>
                        <th className="p-2">Action</th>
                        <th className="p-2">External Key</th>
                        <th className="p-2">Name / Details</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-100 dark:divide-slate-700">
                      {previewBatch.preview_rows.slice(0, 8).map((r, i) => (
                        <tr key={i}>
                          <td className="p-2 font-mono">{r.line_number}</td>
                          <td className="p-2 font-bold uppercase">{r.action}</td>
                          <td className="p-2 font-mono">{r.external_key}</td>
                          <td className="p-2">{r.resident_name || r.name || r.bill_number} {r.house_id ? `(${r.house_id})` : ''}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </div>
          )}

          {/* Import History & Batch Rollback */}
          <div className="p-5 rounded-2xl bg-white dark:bg-slate-800 border border-slate-200 dark:border-slate-700 space-y-3 text-xs">
            <h3 className="font-black text-sm flex items-center space-x-2">
              <History className="w-4 h-4 text-jjm-600" />
              <span>{t('onboarding.importHistoryTitle')}</span>
            </h3>
            {batches.length === 0 ? (
              <div className="py-6 text-center text-slate-400">{t('onboarding.noImportHistory')}</div>
            ) : (
              <div className="divide-y divide-slate-100 dark:divide-slate-700">
                {batches.map((b) => (
                  <div key={b.batch_id} data-testid={`import-batch-${b.batch_id}`} className="py-3 flex flex-col sm:flex-row sm:items-center justify-between gap-2">
                    <div>
                      <div className="font-bold">
                        #{b.batch_id} • {b.entity_type} — <span className="font-mono">{b.filename}</span>
                      </div>
                      <div className="text-[11px] text-slate-500">
                        Status: <strong>{b.status}</strong> • Inserted: {b.inserted_count} • Updated: {b.updated_count} • Skipped: {b.skipped_count}
                      </div>
                    </div>
                    {b.can_rollback && (
                      <button
                        type="button"
                        disabled={importing}
                        onClick={() => handleRollbackBatch(b.batch_id)}
                        data-testid={`rollback-batch-${b.batch_id}`}
                        className="px-3 py-1.5 rounded-xl bg-rose-50 hover:bg-rose-100 text-rose-700 dark:bg-rose-950/50 dark:text-rose-200 border border-rose-200 dark:border-rose-800 font-bold inline-flex items-center space-x-1"
                      >
                        <RotateCcw className="w-3.5 h-3.5" />
                        <span>{t('onboarding.rollbackBtn')}</span>
                      </button>
                    )}
                  </div>
                ))}
              </div>
            )}
          </div>
        </div>
      )}

      {/* SECTION 2: GP PROFILE & WARDS */}
      {activeSection === 'profile' && (
        <form onSubmit={handleSaveProfileWards} className="p-5 rounded-2xl bg-white dark:bg-slate-800 border border-slate-200 dark:border-slate-700 grid grid-cols-1 sm:grid-cols-2 gap-4 text-xs">
          <div>
            <label className="block font-bold mb-1">{t('onboarding.totalWards')}</label>
            <input type="number" min={1} max={50} value={totalWards} onChange={(e) => setTotalWards(e.target.value)} className="w-full px-3 py-2 rounded-xl border bg-slate-50 dark:bg-slate-900" />
          </div>
          <div>
            <label className="block font-bold mb-1">{t('onboarding.population')}</label>
            <input type="number" min={0} value={totalPopulation} onChange={(e) => setTotalPopulation(e.target.value)} className="w-full px-3 py-2 rounded-xl border bg-slate-50 dark:bg-slate-900" />
          </div>
          <div>
            <label className="block font-bold mb-1">{t('onboarding.householdsEst')}</label>
            <input type="number" min={0} value={totalHouseholds} onChange={(e) => setTotalHouseholds(e.target.value)} className="w-full px-3 py-2 rounded-xl border bg-slate-50 dark:bg-slate-900" />
          </div>
          <div>
            <label className="block font-bold mb-1">Pincode</label>
            <input type="text" value={pincode} onChange={(e) => setPincode(e.target.value)} className="w-full px-3 py-2 rounded-xl border bg-slate-50 dark:bg-slate-900" />
          </div>
          <div className="sm:col-span-2 flex justify-end">
            <button type="submit" className="px-5 py-2 rounded-xl bg-jjm-600 text-white font-bold">{t('onboarding.saveStep')}</button>
          </div>
        </form>
      )}

      {/* SECTION 3: BASELINE INDICATORS */}
      {activeSection === 'indicators' && (
        <form onSubmit={handleSaveBaselineIndicator} className="p-5 rounded-2xl bg-white dark:bg-slate-800 border border-slate-200 dark:border-slate-700 grid grid-cols-1 sm:grid-cols-3 gap-4 text-xs items-end">
          <div>
            <label className="block font-bold mb-1">Indicator Code</label>
            <select value={indCode} onChange={(e) => setIndCode(e.target.value)} className="w-full px-3 py-2 rounded-xl border bg-slate-50 dark:bg-slate-900">
              {['IND_01','IND_02','IND_03','IND_04','IND_05','IND_06','IND_07','IND_08','IND_09','IND_10'].map((c) => (
                <option key={c} value={c}>{c}</option>
              ))}
            </select>
          </div>
          <div>
            <label className="block font-bold mb-1">Numerator Value</label>
            <input type="number" step="0.01" value={indNum} onChange={(e) => setIndNum(e.target.value)} className="w-full px-3 py-2 rounded-xl border bg-slate-50 dark:bg-slate-900" />
          </div>
          <div>
            <label className="block font-bold mb-1">Denominator Value</label>
            <input type="number" step="0.01" value={indDen} onChange={(e) => setIndDen(e.target.value)} className="w-full px-3 py-2 rounded-xl border bg-slate-50 dark:bg-slate-900" />
          </div>
          <div className="sm:col-span-3 flex justify-end">
            <button type="submit" className="px-5 py-2 rounded-xl bg-jjm-600 text-white font-bold">{t('onboarding.saveStep')}</button>
          </div>
        </form>
      )}

      {/* SECTION 4: WATER TARIFF */}
      {activeSection === 'tariff' && (
        <form onSubmit={handleSaveTariff} className="p-5 rounded-2xl bg-white dark:bg-slate-800 border border-slate-200 dark:border-slate-700 grid grid-cols-1 sm:grid-cols-2 gap-4 text-xs items-end">
          <div>
            <label className="block font-bold mb-1">Tariff Name</label>
            <input type="text" value={tariffName} onChange={(e) => setTariffName(e.target.value)} className="w-full px-3 py-2 rounded-xl border bg-slate-50 dark:bg-slate-900" />
          </div>
          <div>
            <label className="block font-bold mb-1">Monthly Domestic Tariff (Rs.)</label>
            <input type="number" min={0} value={monthlyRate} onChange={(e) => setMonthlyRate(e.target.value)} className="w-full px-3 py-2 rounded-xl border bg-slate-50 dark:bg-slate-900" />
          </div>
          <div className="sm:col-span-2 flex justify-end">
            <button type="submit" className="px-5 py-2 rounded-xl bg-jjm-600 text-white font-bold">{t('onboarding.saveStep')}</button>
          </div>
        </form>
      )}

      {/* SECTION 5: INVITE STAFF */}
      {activeSection === 'staff' && (
        <form onSubmit={handleInviteStaff} className="p-5 rounded-2xl bg-white dark:bg-slate-800 border border-slate-200 dark:border-slate-700 grid grid-cols-1 sm:grid-cols-3 gap-4 text-xs">
          <div>
            <label className="block font-bold mb-1">Staff Full Name</label>
            <input type="text" required value={staffName} onChange={(e) => setStaffName(e.target.value)} className="w-full px-3 py-2 rounded-xl border bg-slate-50 dark:bg-slate-900" />
          </div>
          <div>
            <label className="block font-bold mb-1">Username</label>
            <input type="text" required value={staffUsername} onChange={(e) => setStaffUsername(e.target.value)} className="w-full px-3 py-2 rounded-xl border bg-slate-50 dark:bg-slate-900 font-mono" />
          </div>
          <div>
            <label className="block font-bold mb-1">Email</label>
            <input type="email" required value={staffEmail} onChange={(e) => setStaffEmail(e.target.value)} className="w-full px-3 py-2 rounded-xl border bg-slate-50 dark:bg-slate-900" />
          </div>
          <div>
            <label className="block font-bold mb-1">Role</label>
            <select value={staffRole} onChange={(e) => setStaffRole(e.target.value)} className="w-full px-3 py-2 rounded-xl border bg-slate-50 dark:bg-slate-900">
              <option value="field_worker">Field Worker</option>
              <option value="panchayat_officer">GP Officer</option>
              <option value="resident">Resident</option>
            </select>
          </div>
          <div>
            <label className="block font-bold mb-1">Ward No</label>
            <input type="number" min={1} max={50} value={staffWard} onChange={(e) => setStaffWard(e.target.value)} className="w-full px-3 py-2 rounded-xl border bg-slate-50 dark:bg-slate-900" />
          </div>
          <div>
            <label className="block font-bold mb-1">Temporary Password</label>
            <input type="password" required value={staffPassword} onChange={(e) => setStaffPassword(e.target.value)} className="w-full px-3 py-2 rounded-xl border bg-slate-50 dark:bg-slate-900" />
          </div>
          <div className="sm:col-span-3 flex justify-end">
            <button type="submit" className="px-5 py-2 rounded-xl bg-emerald-600 text-white font-bold">{t('onboarding.inviteBtn')}</button>
          </div>
        </form>
      )}
    </div>
  );
}

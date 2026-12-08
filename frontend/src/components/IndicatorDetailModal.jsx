import React, { useState, useEffect } from 'react';
import axios from 'axios';
import { useTranslation } from 'react-i18next';
import { useAuth } from '../context/AuthContext';
import { 
  X, CheckCircle, Clock, Calendar, TrendingUp, Save, 
  ShieldAlert, Sparkles, AlertCircle, Camera, MapPin, ExternalLink
} from 'lucide-react';

import { API_BASE } from '../config';

export default function IndicatorDetailModal({ metric, onClose, onMetricUpdated, onOpenEvidenceUpload, onAskAI }) {
  const { t } = useTranslation();
  const { isOfficerOrAdmin, canEnterIndicatorData, canUploadEvidence, user } = useAuth();
  const [modalTab, setModalTab] = useState('overview'); // overview | ai
  const [aiAdvice, setAiAdvice] = useState(null);
  const [loadingAdvice, setLoadingAdvice] = useState(false);
  const [adviceError, setAdviceError] = useState('');
  const [history, setHistory] = useState([]);
  const [loadingHistory, setLoadingHistory] = useState(true);
  const [evidenceList, setEvidenceList] = useState([]);
  const [loadingEvidence, setLoadingEvidence] = useState(true);

  // Edit form state
  const [numerator, setNumerator] = useState(metric.numerator || 0);
  const [denominator, setDenominator] = useState(metric.denominator || 100);
  const [booleanValue, setBooleanValue] = useState(metric.boolean_value || false);
  const [remarks, setRemarks] = useState(metric.qualitative_remarks || '');
  const [saving, setSaving] = useState(false);
  const [errorMsg, setErrorMsg] = useState('');

  useEffect(() => {
    const fetchHistory = async () => {
      try {
        setLoadingHistory(true);
        const res = await axios.get(`${API_BASE}/indicators/history/${metric.indicator_code}`);
        setHistory(res.data);
      } catch (err) {
        console.error('Failed to load history', err);
      } finally {
        setLoadingHistory(false);
      }
    };

    const fetchEvidence = async () => {
      try {
        setLoadingEvidence(true);
        const res = await axios.get(`${API_BASE}/evidence?indicator_code=${metric.indicator_code}`);
        setEvidenceList(res.data || []);
      } catch (err) {
        console.error('Failed to load evidence', err);
      } finally {
        setLoadingEvidence(false);
      }
    };

    fetchHistory();
    fetchEvidence();
  }, [metric.indicator_code]);

  const handleSave = async (e) => {
    e.preventDefault();
    setSaving(true);
    setErrorMsg('');
    try {
      const payload = {
        numerator: metric.indicator_type === 'ratio' ? parseFloat(numerator) : null,
        denominator: metric.indicator_type === 'ratio' ? parseFloat(denominator) : null,
        boolean_value: metric.indicator_type === 'boolean' ? booleanValue : null,
        qualitative_remarks: remarks
      };

      const res = await axios.put(`${API_BASE}/indicators/metrics/${metric.id}`, payload);
      if (onMetricUpdated) onMetricUpdated(res.data);
      onClose();
    } catch (err) {
      setErrorMsg(err.response?.data?.detail || 'Failed to update metric');
    } finally {
      setSaving(false);
    }
  };

  const indKey = metric.indicator_code.toLowerCase();
  const title = t(`indicators.${indKey}`) || metric.indicator_title;

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-slate-900/60 backdrop-blur-sm overflow-y-auto">
      <div className="bg-white dark:bg-slate-800 rounded-3xl max-w-2xl w-full p-6 sm:p-8 shadow-2xl border border-slate-200 dark:border-slate-700 my-8">
        
        {/* Modal Header */}
        <div className="flex items-start justify-between pb-4 border-b border-slate-100 dark:border-slate-700">
          <div>
            <span className="text-xs font-bold uppercase tracking-wider text-jjm-600 dark:text-sky-400 font-mono">
              {metric.indicator_code} • {metric.indicator_category}
            </span>
            <h2 className="text-xl sm:text-2xl font-black text-slate-900 dark:text-white mt-1">
              {title}
            </h2>
          </div>
          <button
            onClick={onClose}
            aria-label="Close modal"
            className="p-1.5 rounded-lg text-slate-400 hover:text-slate-600 dark:hover:text-slate-200 hover:bg-slate-100 dark:hover:bg-slate-700"
          >
            <X className="w-5 h-5" />
          </button>
        </div>

        {/* Modal Tab Switcher */}
        <div className="flex items-center space-x-2 mt-4">
          <button
            type="button"
            onClick={() => setModalTab('overview')}
            className={`px-3.5 py-2 rounded-xl text-xs font-bold transition-colors ${
              modalTab === 'overview'
                ? 'bg-jjm-600 text-white shadow-xs'
                : 'bg-slate-100 dark:bg-slate-700 text-slate-700 dark:text-slate-200 hover:bg-slate-200 dark:hover:bg-slate-600'
            }`}
          >
            Overview & Data Entry
          </button>
          <button
            type="button"
            data-testid="indicator-ai-suggestions-tab"
            onClick={async () => {
              setModalTab('ai');
              if (!aiAdvice && !loadingAdvice) {
                try {
                  setLoadingAdvice(true);
                  setAdviceError('');
                  const res = await axios.get(`${API_BASE}/insights/indicator-advisor/${metric.indicator_code}`);
                  setAiAdvice(res.data);
                } catch (err) {
                  setAdviceError(err.response?.data?.detail || 'Could not load AI suggestions.');
                } finally {
                  setLoadingAdvice(false);
                }
              }
            }}
            className={`inline-flex items-center space-x-1.5 px-3.5 py-2 rounded-xl text-xs font-bold transition-colors ${
              modalTab === 'ai'
                ? 'bg-teal-600 text-white shadow-xs'
                : 'bg-teal-50 dark:bg-teal-950/40 text-teal-800 dark:text-teal-200 border border-teal-200 dark:border-teal-800 hover:bg-teal-100 dark:hover:bg-teal-900/50'
            }`}
          >
            <Sparkles className="w-3.5 h-3.5" />
            <span>AI Suggestions</span>
          </button>
        </div>

        {modalTab === 'ai' ? (
          <div className="my-5 space-y-4">
            <div className="flex items-center justify-between gap-2 flex-wrap">
              <span className="inline-flex items-center space-x-1 px-2.5 py-1 rounded-full text-[11px] font-bold bg-amber-100 text-amber-900 dark:bg-amber-950/60 dark:text-amber-200 border border-amber-300 dark:border-amber-700">
                <ShieldAlert className="w-3.5 h-3.5" />
                <span>AI suggestion, please verify</span>
              </span>
              {onAskAI && (
                <button
                  type="button"
                  onClick={() => {
                    onClose();
                    onAskAI(metric);
                  }}
                  className="inline-flex items-center space-x-1.5 px-3 py-1.5 rounded-xl bg-teal-600 hover:bg-teal-700 text-white text-xs font-bold shadow-xs"
                >
                  <Sparkles className="w-3.5 h-3.5" />
                  <span>Open in AI Chat</span>
                </button>
              )}
            </div>

            {loadingAdvice && (
              <div className="p-6 text-center text-xs text-slate-500 dark:text-slate-400">
                Loading deterministic indicator guidance...
              </div>
            )}
            {adviceError && (
              <div className="p-3 rounded-xl bg-rose-50 dark:bg-rose-950/40 border border-rose-200 dark:border-rose-800 text-xs text-rose-700 dark:text-rose-200">
                {adviceError}
              </div>
            )}
            {aiAdvice && (
              <div className="space-y-3 text-xs">
                <div className="p-3.5 rounded-xl bg-teal-50/70 dark:bg-teal-950/30 border border-teal-200 dark:border-teal-800">
                  <div className="font-bold text-teal-900 dark:text-teal-200 mb-1">
                    Summary (Tier {aiAdvice.gap_tier || aiAdvice.tier} • Confidence: {aiAdvice.confidence})
                  </div>
                  <p className="text-slate-700 dark:text-slate-200 leading-relaxed">{aiAdvice.summary}</p>
                </div>

                {aiAdvice.causes?.length > 0 && (
                  <div className="p-3 rounded-xl bg-slate-50 dark:bg-slate-700/40 border border-slate-200 dark:border-slate-700">
                    <div className="font-bold text-slate-800 dark:text-slate-200 mb-1.5">Common Root Causes</div>
                    <ul className="list-disc pl-4 space-y-1 text-slate-600 dark:text-slate-300">
                      {aiAdvice.causes.map((c, idx) => <li key={idx}>{c}</li>)}
                    </ul>
                  </div>
                )}

                {aiAdvice.actions?.length > 0 && (
                  <div className="p-3 rounded-xl bg-white dark:bg-slate-800 border border-slate-200 dark:border-slate-700">
                    <div className="font-bold text-slate-800 dark:text-slate-200 mb-2">Recommended Actions</div>
                    <div className="space-y-2">
                      {aiAdvice.actions.map((act, idx) => (
                        <div key={idx} className="p-2.5 rounded-lg bg-slate-50 dark:bg-slate-900/50 border border-slate-100 dark:border-slate-700">
                          <div className="font-bold text-slate-800 dark:text-slate-100">{act.title}</div>
                          <div className="text-[11px] text-slate-500 dark:text-slate-400 mt-0.5">
                            Owner: {act.owner_role} • Timeline: {act.due_in_days} days
                          </div>
                        </div>
                      ))}
                    </div>
                  </div>
                )}

                {aiAdvice.data_used?.length > 0 && (
                  <details className="p-3 rounded-xl bg-slate-50 dark:bg-slate-900/50 border border-slate-200 dark:border-slate-700">
                    <summary className="font-bold cursor-pointer text-slate-700 dark:text-slate-200">
                      Data used ({aiAdvice.data_used.length})
                    </summary>
                    <ul className="list-disc pl-4 mt-2 space-y-1 text-slate-600 dark:text-slate-300">
                      {aiAdvice.data_used.map((d, idx) => <li key={idx}>{d}</li>)}
                    </ul>
                  </details>
                )}
              </div>
            )}
          </div>
        ) : (
          <>

        {/* Current Status Overview */}
        <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 my-5">
          <div className="p-3 rounded-xl bg-slate-50 dark:bg-slate-700/50">
            <span className="text-[11px] font-semibold text-slate-500">Achievement</span>
            <p className="text-xl font-black text-slate-900 dark:text-white mt-0.5">
              {metric.achievement_percentage}%
            </p>
          </div>
          <div className="p-3 rounded-xl bg-slate-50 dark:bg-slate-700/50">
            <span className="text-[11px] font-semibold text-slate-500">Weight Assigned</span>
            <p className="text-xl font-black text-jjm-600 dark:text-sky-400 mt-0.5">
              {metric.weight} pts
            </p>
          </div>
          <div className="p-3 rounded-xl bg-slate-50 dark:bg-slate-700/50">
            <span className="text-[11px] font-semibold text-slate-500">Weighted Score</span>
            <p className="text-xl font-black text-emerald-600 dark:text-emerald-400 mt-0.5">
              {metric.weighted_score}
            </p>
          </div>
          <div className="p-3 rounded-xl bg-slate-50 dark:bg-slate-700/50">
            <span className="text-[11px] font-semibold text-slate-500">Verification</span>
            <p className="text-xs font-bold text-slate-700 dark:text-slate-200 mt-1 truncate">
              {metric.verifier_name || 'System Auto-calculated'}
            </p>
          </div>
        </div>

        {/* Geotagged Evidence Section */}
        <div className="my-5 p-4 rounded-2xl bg-sky-50/50 dark:bg-sky-950/20 border border-sky-100 dark:border-sky-900/50">
          <div className="flex items-center justify-between mb-3">
            <div className="flex items-center space-x-2 text-sky-800 dark:text-sky-300">
              <Camera className="w-4 h-4" />
              <h4 className="text-xs sm:text-sm font-bold">
                Linked Geotagged Field Evidence ({evidenceList.length})
              </h4>
            </div>
            {canUploadEvidence && onOpenEvidenceUpload && (
              <button
                type="button"
                onClick={() => onOpenEvidenceUpload(metric)}
                className="inline-flex items-center space-x-1 px-2.5 py-1 text-xs font-bold rounded-lg bg-sky-600 hover:bg-sky-700 text-white shadow-xs"
              >
                <span>+ Upload Evidence</span>
              </button>
            )}
          </div>

          {loadingEvidence ? (
            <div className="text-xs text-slate-400 py-2">Loading evidence records...</div>
          ) : evidenceList.length === 0 ? (
            <div className="text-xs text-slate-500 dark:text-slate-400 italic py-1">
              No photographic or document evidence uploaded for this indicator yet.
            </div>
          ) : (
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-2.5 max-h-40 overflow-y-auto pr-1">
              {evidenceList.map((ev) => (
                <div key={ev.id} className="p-2.5 bg-white dark:bg-slate-800 rounded-xl border border-sky-200/60 dark:border-slate-700 text-xs">
                  <div className="flex items-center justify-between mb-1">
                    <span className="font-bold text-slate-800 dark:text-slate-200 truncate">{ev.title}</span>
                    <span className={`text-[10px] px-1.5 py-0.2 rounded font-bold ${ev.verified ? 'bg-emerald-100 text-emerald-800' : 'bg-amber-100 text-amber-800'}`}>
                      {ev.verified ? 'Verified' : 'Pending'}
                    </span>
                  </div>
                  {ev.latitude && ev.longitude && (
                    <div className="flex items-center space-x-1 text-[11px] text-sky-700 dark:text-sky-300 font-mono">
                      <MapPin className="w-3 h-3 shrink-0" />
                      <span>{ev.latitude.toFixed(4)}, {ev.longitude.toFixed(4)}</span>
                    </div>
                  )}
                  <div className="text-[10px] text-slate-400 mt-1">
                    {ev.created_at ? new Date(ev.created_at).toLocaleString() : ''}
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>

        {/* Historical Trend Timeline */}
        <div className="my-5">
          <div className="flex items-center space-x-2 mb-3">
            <TrendingUp className="w-4 h-4 text-jjm-600 dark:text-sky-400" />
            <h4 className="text-sm font-bold text-slate-900 dark:text-white">
              Historical Audit Trail & Monthly Progression
            </h4>
          </div>

          {loadingHistory ? (
            <div className="text-center py-4 text-xs text-slate-400">Loading history logs...</div>
          ) : (
            <div className="space-y-2 max-h-36 overflow-y-auto pr-1">
              {history.map((h, i) => (
                <div key={h.id || i} className="flex items-center justify-between p-3 rounded-xl bg-slate-50 dark:bg-slate-900/40 border border-slate-100 dark:border-slate-800 text-xs">
                  <div className="flex items-center space-x-3">
                    <span className="px-2 py-0.5 rounded font-mono font-bold bg-slate-200 dark:bg-slate-700 text-slate-700 dark:text-slate-300">
                      {h.period_date}
                    </span>
                    <span className="text-slate-600 dark:text-slate-300">
                      {metric.indicator_type === 'boolean' 
                        ? (h.boolean_value ? "Certified Active" : "Pending") 
                        : `${h.raw_value}% (${h.numerator} / ${h.denominator})`}
                    </span>
                  </div>
                  <span className="font-bold text-jjm-600 dark:text-sky-400">
                    Score: {h.weighted_score}
                  </span>
                </div>
              ))}
            </div>
          )}
        </div>

        {/* Authority-only Edit Form */}
        {canEnterIndicatorData ? (
          <form onSubmit={handleSave} className="mt-5 pt-4 border-t border-slate-100 dark:border-slate-700">
            <div className="flex items-center space-x-2 mb-3 text-jjm-600 dark:text-sky-400">
              <Sparkles className="w-4 h-4" />
              <h4 className="text-sm font-bold text-slate-900 dark:text-white">
                Record Field Data & Recalculate PAI Score
              </h4>
            </div>

            {errorMsg && (
              <div className="mb-3 p-3 rounded-xl bg-rose-50 border border-rose-200 text-rose-700 text-xs flex items-center space-x-2">
                <AlertCircle className="w-4 h-4 shrink-0" />
                <span>{errorMsg}</span>
              </div>
            )}

            {metric.indicator_type === 'ratio' ? (
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-4 mb-4">
                <div>
                  <label className="block text-xs font-semibold text-slate-700 dark:text-slate-300 mb-1">
                    Actual Value (Numerator)
                  </label>
                  <input
                    type="number"
                    step="any"
                    value={numerator}
                    onChange={(e) => setNumerator(e.target.value)}
                    className="w-full px-3 py-2 rounded-xl border border-slate-300 dark:border-slate-600 bg-white dark:bg-slate-700 text-slate-900 dark:text-white text-sm focus:ring-2 focus:ring-jjm-500"
                    required
                  />
                </div>
                <div>
                  <label className="block text-xs font-semibold text-slate-700 dark:text-slate-300 mb-1">
                    Total Target (Denominator)
                  </label>
                  <input
                    type="number"
                    step="any"
                    value={denominator}
                    onChange={(e) => setDenominator(e.target.value)}
                    className="w-full px-3 py-2 rounded-xl border border-slate-300 dark:border-slate-600 bg-white dark:bg-slate-700 text-slate-900 dark:text-white text-sm focus:ring-2 focus:ring-jjm-500"
                    required
                  />
                </div>
              </div>
            ) : (
              <div className="mb-4">
                <label className="block text-xs font-semibold text-slate-700 dark:text-slate-300 mb-2">
                  Certification Status
                </label>
                <div className="flex items-center space-x-4">
                  <label className="flex items-center space-x-2 text-sm text-slate-800 dark:text-slate-200 cursor-pointer">
                    <input
                      type="radio"
                      name="boolStatus"
                      checked={booleanValue === true}
                      onChange={() => setBooleanValue(true)}
                      className="text-jjm-600"
                    />
                    <span>Yes (Certified / Completed)</span>
                  </label>
                  <label className="flex items-center space-x-2 text-sm text-slate-800 dark:text-slate-200 cursor-pointer">
                    <input
                      type="radio"
                      name="boolStatus"
                      checked={booleanValue === false}
                      onChange={() => setBooleanValue(false)}
                      className="text-jjm-600"
                    />
                    <span>No (Pending Resolution)</span>
                  </label>
                </div>
              </div>
            )}

            <div className="mb-4">
              <label className="block text-xs font-semibold text-slate-700 dark:text-slate-300 mb-1">
                Field Worker / Officer Verification Remarks
              </label>
              <textarea
                value={remarks}
                onChange={(e) => setRemarks(e.target.value)}
                rows={2}
                className="w-full px-3 py-2 rounded-xl border border-slate-300 dark:border-slate-600 bg-white dark:bg-slate-700 text-slate-900 dark:text-white text-sm focus:ring-2 focus:ring-jjm-500"
                placeholder="Enter field observation, Gram Sabha resolution number, or inspection remarks..."
              />
            </div>

            <div className="flex justify-end space-x-3">
              <button
                type="button"
                onClick={onClose}
                className="px-4 py-2 text-sm font-semibold text-slate-600 dark:text-slate-400 hover:bg-slate-100 dark:hover:bg-slate-700 rounded-xl"
              >
                Cancel
              </button>
              <button
                type="submit"
                disabled={saving}
                className="inline-flex items-center space-x-1.5 px-5 py-2 text-sm font-bold text-white bg-jjm-600 hover:bg-jjm-700 rounded-xl shadow-md transition-all disabled:opacity-50"
              >
                <Save className="w-4 h-4" />
                <span>{saving ? 'Updating...' : 'Save & Recalculate PAI Score'}</span>
              </button>
            </div>
          </form>
        ) : (
          <div className="mt-6 pt-4 border-t border-slate-100 dark:border-slate-700 flex items-center justify-between">
            <span className="text-xs text-slate-500 dark:text-slate-400">
              Read-only view. Only authorized Panchayat authorities can record indicator updates.
            </span>
            <button
              onClick={onClose}
              className="px-4 py-2 text-sm font-semibold text-slate-700 dark:text-slate-300 hover:bg-slate-100 dark:hover:bg-slate-700 rounded-xl"
            >
              Close
            </button>
          </div>
        )}
          </>
        )}

      </div>
    </div>
  );
}


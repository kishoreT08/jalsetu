import React, { useState, useEffect } from 'react';
import axios from 'axios';
import { useTranslation } from 'react-i18next';
import { useAuth } from '../context/AuthContext';
import { X, Save, AlertTriangle, CheckCircle, Calculator, FileText, Camera } from 'lucide-react';

const API_BASE = 'http://127.0.0.1:8000/api/v1';

export default function DataEntryModal({ metrics, initialMetric, onClose, onDataSaved, onOpenEvidenceModal }) {
  const { t, i18n } = useTranslation();
  const { user, canEnterData } = useAuth();

  const [selectedMetricId, setSelectedMetricId] = useState(
    initialMetric ? (initialMetric.indicator_code || initialMetric.id) : (metrics[0]?.indicator_code || '')
  );
  
  const currentMetric = metrics.find(m => m.indicator_code === selectedMetricId || String(m.id) === String(selectedMetricId)) || metrics[0];

  const [numerator, setNumerator] = useState('');
  const [denominator, setDenominator] = useState('');
  const [booleanVal, setBooleanVal] = useState(true);
  const [remarks, setRemarks] = useState('');
  const [loading, setLoading] = useState(false);
  const [errorMsg, setErrorMsg] = useState('');
  const [successMsg, setSuccessMsg] = useState('');

  // Populate inputs when metric changes
  useEffect(() => {
    if (currentMetric) {
      setNumerator(currentMetric.numerator_value !== null ? currentMetric.numerator_value : '');
      setDenominator(currentMetric.denominator_value !== null ? currentMetric.denominator_value : '');
      setBooleanVal(currentMetric.boolean_value !== null ? currentMetric.boolean_value : true);
      setRemarks(currentMetric.remarks || '');
      setErrorMsg('');
      setSuccessMsg('');
    }
  }, [currentMetric]);

  // Compute preview percentage and status
  const isRatio = currentMetric?.indicator_type === 'ratio';
  const numVal = parseFloat(numerator) || 0;
  const denVal = parseFloat(denominator) || 1;
  
  let previewPct = 0;
  if (isRatio) {
    previewPct = denVal > 0 ? Math.min(100, Math.round((numVal / denVal) * 100)) : 0;
  } else {
    previewPct = booleanVal ? 100 : 0;
  }

  let ragStatus = 'critical';
  let ragColor = 'bg-rose-500 text-white';
  let ragText = 'Critical (< 40%)';

  if (previewPct >= 85) {
    ragStatus = 'excellent';
    ragColor = 'bg-emerald-500 text-white';
    ragText = 'Green / Excellent (≥ 85%)';
  } else if (previewPct >= 65) {
    ragStatus = 'good';
    ragColor = 'bg-amber-500 text-white';
    ragText = 'Amber / Good (65% - 84%)';
  } else if (previewPct >= 40) {
    ragStatus = 'needs_improvement';
    ragColor = 'bg-orange-500 text-white';
    ragText = 'Orange / Action Required (40% - 64%)';
  }

  const getMetricName = (m) => {
    if (!m) return '';
    if (i18n.language === 'ta') return m.name_ta || m.name_en;
    if (i18n.language === 'hi') return m.name_hi || m.name_en;
    return m.name_en;
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    if (!canEnterData) {
      setErrorMsg('You do not have permission to enter indicator data. Please switch to Field Worker or Officer role.');
      return;
    }

    setLoading(true);
    setErrorMsg('');
    setSuccessMsg('');

    try {
      const payload = {
        indicator_code: currentMetric.indicator_code,
        remarks: remarks || `Field data recorded by ${user.full_name} (${user.role})`
      };

      if (isRatio) {
        payload.numerator_value = parseFloat(numerator);
        payload.denominator_value = parseFloat(denominator);
      } else {
        payload.boolean_value = booleanVal;
      }

      await axios.put(`${API_BASE}/indicators/metrics/${currentMetric.id}`, payload);
      setSuccessMsg(`Indicator ${currentMetric.indicator_code} updated successfully to ${previewPct}%!`);
      
      if (onDataSaved) {
        onDataSaved();
      }

      setTimeout(() => {
        onClose();
      }, 1200);
    } catch (err) {
      console.error('Data entry failed', err);
      setErrorMsg(err.response?.data?.detail || 'Failed to record field data. Check permissions and inputs.');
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
              <Calculator className="w-5 h-5" />
            </div>
            <div>
              <h3 className="font-black text-slate-900 dark:text-white text-base">
                {t('dataEntry.title')}
              </h3>
              <p className="text-xs text-slate-500 dark:text-slate-400">
                {t('dataEntry.subtitle')} • {user?.full_name || 'Field Staff'}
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

        {/* Form Body */}
        <form onSubmit={handleSubmit} className="p-6 space-y-4 max-h-[75vh] overflow-y-auto">
          
          {errorMsg && (
            <div className="p-3 bg-rose-50 dark:bg-rose-950/40 border border-rose-200 dark:border-rose-800 text-rose-700 dark:text-rose-300 text-xs rounded-xl flex items-center space-x-2">
              <AlertTriangle className="w-4 h-4 shrink-0" />
              <span>{errorMsg}</span>
            </div>
          )}

          {successMsg && (
            <div className="p-3 bg-emerald-50 dark:bg-emerald-950/40 border border-emerald-200 dark:border-emerald-800 text-emerald-700 dark:text-emerald-300 text-xs rounded-xl flex items-center space-x-2">
              <CheckCircle className="w-4 h-4 shrink-0" />
              <span>{successMsg}</span>
            </div>
          )}

          {/* Indicator Selector */}
          <div>
            <label className="block text-xs font-bold text-slate-700 dark:text-slate-300 mb-1">
              {t('dataEntry.selectIndicator')}
            </label>
            <select
              value={selectedMetricId}
              onChange={(e) => setSelectedMetricId(e.target.value)}
              className="w-full px-3.5 py-2.5 text-xs bg-slate-50 dark:bg-slate-900 border border-slate-200 dark:border-slate-700 rounded-xl font-medium focus:ring-2 focus:ring-jjm-500"
            >
              {metrics.map(m => (
                <option key={m.id} value={m.indicator_code}>
                  #{m.indicator_number} - {getMetricName(m)} ({m.indicator_code})
                </option>
              ))}
            </select>
          </div>

          {/* Live Preview Card */}
          <div className="p-4 bg-slate-50 dark:bg-slate-900/60 rounded-2xl border border-slate-200 dark:border-slate-800 flex items-center justify-between">
            <div>
              <div className="text-[11px] text-slate-500 dark:text-slate-400 font-bold uppercase">
                Calculated Score & RAG Preview
              </div>
              <div className="text-xl font-black text-slate-900 dark:text-white mt-0.5">
                {previewPct}% Achievement
              </div>
            </div>
            <div className={`px-3 py-1 rounded-full text-xs font-black shadow-sm ${ragColor}`}>
              {ragText}
            </div>
          </div>

          {/* Ratio Inputs */}
          {isRatio ? (
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
              <div>
                <label className="block text-xs font-bold text-slate-700 dark:text-slate-300 mb-1">
                  {t('dataEntry.actualNumerator')}
                </label>
                <input
                  type="number"
                  step="any"
                  required
                  value={numerator}
                  onChange={(e) => setNumerator(e.target.value)}
                  placeholder="e.g. 895"
                  className="w-full px-3.5 py-2.5 text-xs bg-slate-50 dark:bg-slate-900 border border-slate-200 dark:border-slate-700 rounded-xl focus:ring-2 focus:ring-jjm-500 font-bold"
                />
              </div>

              <div>
                <label className="block text-xs font-bold text-slate-700 dark:text-slate-300 mb-1">
                  {t('dataEntry.targetDenominator')}
                </label>
                <input
                  type="number"
                  step="any"
                  required
                  value={denominator}
                  onChange={(e) => setDenominator(e.target.value)}
                  placeholder="e.g. 950"
                  className="w-full px-3.5 py-2.5 text-xs bg-slate-50 dark:bg-slate-900 border border-slate-200 dark:border-slate-700 rounded-xl focus:ring-2 focus:ring-jjm-500 font-bold"
                />
              </div>
            </div>
          ) : (
            <div>
              <label className="block text-xs font-bold text-slate-700 dark:text-slate-300 mb-1.5">
                {t('dataEntry.booleanStatus')}
              </label>
              <div className="grid grid-cols-2 gap-3">
                <button
                  type="button"
                  onClick={() => setBooleanVal(true)}
                  className={`py-3 px-4 rounded-xl font-bold text-xs border-2 transition-all ${
                    booleanVal
                      ? 'border-emerald-500 bg-emerald-50 dark:bg-emerald-950/40 text-emerald-700 dark:text-emerald-300 shadow-sm'
                      : 'border-slate-200 dark:border-slate-700 text-slate-500 hover:bg-slate-50'
                  }`}
                >
                  ✓ {t('dataEntry.certifiedYes')}
                </button>
                <button
                  type="button"
                  onClick={() => setBooleanVal(false)}
                  className={`py-3 px-4 rounded-xl font-bold text-xs border-2 transition-all ${
                    !booleanVal
                      ? 'border-rose-500 bg-rose-50 dark:bg-rose-950/40 text-rose-700 dark:text-rose-300 shadow-sm'
                      : 'border-slate-200 dark:border-slate-700 text-slate-500 hover:bg-slate-50'
                  }`}
                >
                  ✗ {t('dataEntry.certifiedNo')}
                </button>
              </div>
            </div>
          )}

          {/* Remarks */}
          <div>
            <label className="block text-xs font-bold text-slate-700 dark:text-slate-300 mb-1">
              {t('dataEntry.fieldRemarks')}
            </label>
            <textarea
              rows="3"
              value={remarks}
              onChange={(e) => setRemarks(e.target.value)}
              placeholder="e.g. Ward 2 field verification completed; 5 additional FHTC tap connections energized."
              className="w-full px-3.5 py-2.5 text-xs bg-slate-50 dark:bg-slate-900 border border-slate-200 dark:border-slate-700 rounded-xl focus:ring-2 focus:ring-jjm-500"
            />
          </div>

          {/* Upload Evidence Link */}
          {onOpenEvidenceModal && (
            <div className="p-3 bg-sky-50/60 dark:bg-sky-950/30 rounded-xl border border-sky-100 dark:border-sky-900/50 flex items-center justify-between">
              <div className="flex items-center space-x-2 text-xs text-sky-800 dark:text-sky-300">
                <Camera className="w-4 h-4 text-jjm-600" />
                <span>Need to attach geotagged GPS photo for this update?</span>
              </div>
              <button
                type="button"
                onClick={() => {
                  onClose();
                  onOpenEvidenceModal(currentMetric);
                }}
                className="text-xs font-bold text-jjm-600 hover:text-jjm-700 dark:text-sky-400 underline"
              >
                Upload Photo Evidence
              </button>
            </div>
          )}

          {/* Actions */}
          <div className="pt-2 flex items-center justify-end space-x-3 border-t border-slate-100 dark:border-slate-700">
            <button
              type="button"
              onClick={onClose}
              className="px-4 py-2.5 text-xs font-bold text-slate-600 dark:text-slate-400 hover:bg-slate-100 dark:hover:bg-slate-700 rounded-xl transition-colors"
            >
              Cancel
            </button>
            <button
              type="submit"
              disabled={loading}
              className="flex items-center space-x-2 px-5 py-2.5 bg-jjm-600 hover:bg-jjm-700 text-white font-bold text-xs rounded-xl shadow-md transition-all disabled:opacity-50"
            >
              <Save className="w-4 h-4" />
              <span>{loading ? t('dataEntry.saving') : t('dataEntry.saveData')}</span>
            </button>
          </div>

        </form>

      </div>
    </div>
  );
}

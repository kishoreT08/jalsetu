import React, { useState } from 'react';
import axios from 'axios';
import { useTranslation } from 'react-i18next';
import { useAuth } from '../context/AuthContext';
import { X, Sliders, Save, RotateCcw, AlertCircle, CheckCircle2 } from 'lucide-react';

const API_BASE = 'http://127.0.0.1:8000/api/v1';

export default function WeightConfigModal({ metrics, onClose, onWeightsUpdated }) {
  const { t } = useTranslation();
  const [weights, setWeights] = useState(() => {
    const initial = {};
    metrics.forEach(m => {
      initial[m.indicator_code] = m.weight;
    });
    return initial;
  });
  const [reason, setReason] = useState('Panchayat governance review & prioritization');
  const [saving, setSaving] = useState(false);
  const [errorMsg, setErrorMsg] = useState('');
  const [successMsg, setSuccessMsg] = useState('');

  const handleWeightChange = (code, val) => {
    setWeights(prev => ({
      ...prev,
      [code]: Math.max(0, Math.min(100, parseFloat(val) || 0))
    }));
  };

  const totalSum = Object.values(weights).reduce((a, b) => a + b, 0);

  const handleNormalize = () => {
    if (totalSum === 0) return;
    const factor = 100.0 / totalSum;
    const normalized = {};
    Object.keys(weights).forEach(k => {
      normalized[k] = Math.round(weights[k] * factor * 10) / 10;
    });
    setWeights(normalized);
  };

  const handleResetDefault = () => {
    const defaults = {
      IND_01: 10.0,
      IND_02: 15.0,
      IND_03: 10.0,
      IND_04: 10.0,
      IND_05: 10.0,
      IND_06: 10.0,
      IND_07: 10.0,
      IND_08: 10.0,
      IND_09: 5.0,
      IND_10: 10.0
    };
    setWeights(defaults);
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    setSaving(true);
    setErrorMsg('');
    try {
      const payload = {
        weights: Object.keys(weights).map(k => ({
          indicator_code: k,
          weight: weights[k]
        })),
        reason
      };

      await axios.put(`${API_BASE}/indicators/weights`, payload);
      setSuccessMsg('Weights updated successfully! Composite score recalculated.');
      setTimeout(() => {
        if (onWeightsUpdated) onWeightsUpdated();
        onClose();
      }, 1000);
    } catch (err) {
      setErrorMsg(err.response?.data?.detail || 'Failed to update scoring weights');
    } finally {
      setSaving(false);
    }
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-slate-900/60 backdrop-blur-sm overflow-y-auto">
      <div className="bg-white dark:bg-slate-800 rounded-3xl max-w-2xl w-full p-6 sm:p-8 shadow-2xl border border-slate-200 dark:border-slate-700 my-8">
        
        <div className="flex items-start justify-between pb-4 border-b border-slate-100 dark:border-slate-700">
          <div className="flex items-center space-x-3">
            <div className="w-10 h-10 rounded-xl bg-jjm-50 dark:bg-slate-700 flex items-center justify-center text-jjm-600 dark:text-sky-300">
              <Sliders className="w-5 h-5" />
            </div>
            <div>
              <h2 className="text-xl font-bold text-slate-900 dark:text-white">
                Configure PAI Theme 4 Scoring Weights
              </h2>
              <p className="text-xs text-slate-500 dark:text-slate-400">
                Official PAI weights are unverified; customize indicators importance for your GP.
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

        {/* Total Weight Monitor */}
        <div className="my-4 p-4 rounded-2xl bg-slate-50 dark:bg-slate-900/50 border border-slate-200 dark:border-slate-700 flex items-center justify-between">
          <div>
            <span className="text-xs font-semibold text-slate-500">Total Weight Sum:</span>
            <div className="flex items-baseline space-x-2">
              <span className={`text-2xl font-black ${Math.abs(totalSum - 100) < 0.5 ? 'text-emerald-600' : 'text-amber-500'}`}>
                {Math.round(totalSum * 10) / 10}
              </span>
              <span className="text-xs text-slate-400">/ 100 Points</span>
            </div>
          </div>
          <div className="flex space-x-2">
            <button
              type="button"
              onClick={handleNormalize}
              className="px-3 py-1.5 rounded-xl bg-sky-100 hover:bg-sky-200 text-sky-800 text-xs font-bold transition-colors"
            >
              Normalize to 100
            </button>
            <button
              type="button"
              onClick={handleResetDefault}
              className="px-3 py-1.5 rounded-xl bg-slate-200 hover:bg-slate-300 text-slate-700 text-xs font-bold transition-colors"
            >
              Reset Defaults
            </button>
          </div>
        </div>

        {errorMsg && (
          <div className="mb-3 p-3 rounded-xl bg-rose-50 border border-rose-200 text-rose-700 text-xs flex items-center space-x-2">
            <AlertCircle className="w-4 h-4 shrink-0" />
            <span>{errorMsg}</span>
          </div>
        )}

        {successMsg && (
          <div className="mb-3 p-3 rounded-xl bg-emerald-50 border border-emerald-200 text-emerald-700 text-xs flex items-center space-x-2">
            <CheckCircle2 className="w-4 h-4 shrink-0" />
            <span>{successMsg}</span>
          </div>
        )}

        {/* 10 Indicators Weight Adjuster Form */}
        <form onSubmit={handleSubmit} className="space-y-3 max-h-[420px] overflow-y-auto pr-2">
          {metrics.map(m => {
            const indKey = m.indicator_code.toLowerCase();
            const title = t(`indicators.${indKey}`) || m.indicator_title;
            const currentVal = weights[m.indicator_code] ?? 10.0;

            return (
              <div 
                key={m.indicator_code}
                className="p-3 rounded-xl bg-white dark:bg-slate-700/40 border border-slate-200 dark:border-slate-700 flex items-center justify-between gap-4"
              >
                <div className="flex-1 min-w-0">
                  <span className="text-[10px] font-bold uppercase text-slate-400">
                    {m.indicator_code}
                  </span>
                  <p className="text-xs font-bold text-slate-900 dark:text-white truncate">
                    {title}
                  </p>
                </div>

                <div className="flex items-center space-x-3 w-48">
                  <input
                    type="range"
                    min="0"
                    max="30"
                    step="0.5"
                    value={currentVal}
                    onChange={(e) => handleWeightChange(m.indicator_code, e.target.value)}
                    className="w-full accent-jjm-600"
                  />
                  <input
                    type="number"
                    min="0"
                    max="100"
                    step="0.5"
                    value={currentVal}
                    onChange={(e) => handleWeightChange(m.indicator_code, e.target.value)}
                    className="w-16 px-2 py-1 text-center font-bold text-xs rounded-lg border border-slate-300 dark:border-slate-600 bg-white dark:bg-slate-800 text-slate-900 dark:text-white"
                  />
                </div>
              </div>
            );
          })}

          <div className="mt-4 pt-3 border-t border-slate-100 dark:border-slate-700">
            <label className="block text-xs font-semibold text-slate-700 dark:text-slate-300 mb-1">
              Audit Reason for Revision
            </label>
            <input
              type="text"
              value={reason}
              onChange={(e) => setReason(e.target.value)}
              className="w-full px-3 py-2 rounded-xl border border-slate-300 dark:border-slate-600 bg-white dark:bg-slate-700 text-slate-900 dark:text-white text-xs"
              placeholder="e.g. Gram Sabha resolution or BDO instruction..."
            />
          </div>

          <div className="pt-4 flex justify-end space-x-3">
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
              <span>{saving ? 'Updating...' : 'Save Weights & Recalculate'}</span>
            </button>
          </div>
        </form>

      </div>
    </div>
  );
}

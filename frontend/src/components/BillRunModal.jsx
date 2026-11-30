import React, { useState } from 'react';
import axios from 'axios';
import { useTranslation } from 'react-i18next';
import { useAuth } from '../context/AuthContext';
import { X, Play, AlertCircle, CheckCircle2, Calendar, FileText, Droplets } from 'lucide-react';

const API_BASE = 'http://127.0.0.1:8000/api/v1';

export default function BillRunModal({ onClose, onBillRunCompleted }) {
  const { t } = useTranslation();
  const { token } = useAuth();

  const now = new Date();
  const [billingMonth, setBillingMonth] = useState(now.getMonth() + 1);
  const [billingYear, setBillingYear] = useState(now.getFullYear());
  const [dueDays, setDueDays] = useState(30);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState('');
  const [result, setResult] = useState(null);

  const months = [
    { value: 1, label: 'January' },
    { value: 2, label: 'February' },
    { value: 3, label: 'March' },
    { value: 4, label: 'April' },
    { value: 5, label: 'May' },
    { value: 6, label: 'June' },
    { value: 7, label: 'July' },
    { value: 8, label: 'August' },
    { value: 9, label: 'September' },
    { value: 10, label: 'October' },
    { value: 11, label: 'November' },
    { value: 12, label: 'December' }
  ];

  const handleRunBills = async (e) => {
    e.preventDefault();
    try {
      setSubmitting(true);
      setError('');
      setResult(null);

      const config = token ? { headers: { Authorization: `Bearer ${token}` } } : {};
      const payload = {
        gp_id: 1,
        billing_month: Number(billingMonth),
        billing_year: Number(billingYear),
        due_days: Number(dueDays)
      };

      const res = await axios.post(`${API_BASE}/billing/generate`, payload, config);
      setResult(res.data);
      if (onBillRunCompleted) {
        onBillRunCompleted();
      }
    } catch (err) {
      console.error('Failed to run monthly bills', err);
      setError(err.response?.data?.detail || 'Failed to generate monthly bills. Please try again.');
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="fixed inset-0 z-50 overflow-y-auto bg-slate-900/60 backdrop-blur-sm flex items-center justify-center p-4">
      <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-3xl max-w-lg w-full overflow-hidden shadow-2xl animate-in fade-in zoom-in-95 duration-200">
        
        {/* Header */}
        <div className="p-6 border-b border-slate-100 dark:border-slate-800 flex justify-between items-center bg-gradient-to-r from-jjm-500/10 via-teal-500/10 to-transparent">
          <div className="flex items-center space-x-3">
            <div className="p-2.5 rounded-2xl bg-jjm-600 text-white shadow-md">
              <FileText className="w-5 h-5" />
            </div>
            <div>
              <h3 className="text-base font-black text-slate-900 dark:text-white">
                {t('billing.runMonthlyBills')}
              </h3>
              <p className="text-xs text-slate-500 dark:text-slate-400">
                Generate monthly water tariff demand for all connected households
              </p>
            </div>
          </div>
          <button
            onClick={onClose}
            className="p-1.5 text-slate-400 hover:text-slate-600 dark:hover:text-slate-200 rounded-full hover:bg-slate-100 dark:hover:bg-slate-800 transition-colors"
          >
            <X className="w-5 h-5" />
          </button>
        </div>

        {/* Error Alert */}
        {error && (
          <div className="m-6 mb-0 p-3 bg-red-50 dark:bg-red-950/40 border border-red-200 dark:border-red-800 rounded-2xl flex items-center space-x-2 text-red-700 dark:text-red-300 text-xs">
            <AlertCircle className="w-4 h-4 shrink-0" />
            <span>{error}</span>
          </div>
        )}

        {/* Success Result Banner */}
        {result && (
          <div className="m-6 mb-0 p-4 bg-emerald-50 dark:bg-emerald-950/40 border border-emerald-200 dark:border-emerald-800 rounded-2xl text-emerald-800 dark:text-emerald-200 space-y-2">
            <div className="flex items-center space-x-2 font-bold text-sm">
              <CheckCircle2 className="w-5 h-5 text-emerald-600" />
              <span>Bill Run Successful</span>
            </div>
            <p className="text-xs leading-relaxed">
              {result.message}
            </p>
            <div className="grid grid-cols-3 gap-2 pt-2 text-center text-xs">
              <div className="bg-white/60 dark:bg-slate-800/60 p-2 rounded-xl">
                <span className="text-[10px] text-slate-500 block uppercase font-bold">Created</span>
                <span className="font-bold text-emerald-700 dark:text-emerald-300">{result.bills_created} bills</span>
              </div>
              <div className="bg-white/60 dark:bg-slate-800/60 p-2 rounded-xl">
                <span className="text-[10px] text-slate-500 block uppercase font-bold">Skipped</span>
                <span className="font-bold text-slate-700 dark:text-slate-300">{result.bills_skipped}</span>
              </div>
              <div className="bg-white/60 dark:bg-slate-800/60 p-2 rounded-xl">
                <span className="text-[10px] text-slate-500 block uppercase font-bold">Total Demand</span>
                <span className="font-bold text-emerald-700 dark:text-emerald-300">₹{Number(result.total_amount_billed).toFixed(2)}</span>
              </div>
            </div>
          </div>
        )}

        <form onSubmit={handleRunBills} className="p-6 space-y-5">
          {/* Explanation Box */}
          <div className="p-4 bg-sky-50 dark:bg-sky-950/30 rounded-2xl border border-sky-100 dark:border-sky-800/60 text-xs text-sky-800 dark:text-sky-200 flex items-start space-x-3">
            <Droplets className="w-4 h-4 text-sky-600 shrink-0 mt-0.5" />
            <p className="leading-relaxed">
              A monthly bill run issues demand notes to all active functional household tap connections (FHTC) in Karasangal Gram Panchayat. Any previous unpaid dues are automatically carried forward as arrears.
            </p>
          </div>

          {/* Month & Year Selectors */}
          <div className="grid grid-cols-2 gap-4">
            <div>
              <label className="block text-xs font-bold uppercase tracking-wider text-slate-600 dark:text-slate-300 mb-1.5">
                Billing Month
              </label>
              <select
                value={billingMonth}
                onChange={(e) => setBillingMonth(e.target.value)}
                className="w-full px-3 py-2 text-xs bg-slate-50 dark:bg-slate-800 border border-slate-200 dark:border-slate-700 rounded-xl focus:ring-2 focus:ring-jjm-500 focus:outline-none text-slate-900 dark:text-white"
              >
                {months.map((m) => (
                  <option key={m.value} value={m.value}>
                    {m.label} ({m.value})
                  </option>
                ))}
              </select>
            </div>

            <div>
              <label className="block text-xs font-bold uppercase tracking-wider text-slate-600 dark:text-slate-300 mb-1.5">
                Billing Year
              </label>
              <input
                type="number"
                min="2020"
                max="2035"
                value={billingYear}
                onChange={(e) => setBillingYear(e.target.value)}
                className="w-full px-3 py-2 text-xs bg-slate-50 dark:bg-slate-800 border border-slate-200 dark:border-slate-700 rounded-xl focus:ring-2 focus:ring-jjm-500 focus:outline-none text-slate-900 dark:text-white"
                required
              />
            </div>
          </div>

          {/* Due Days */}
          <div>
            <label className="block text-xs font-bold uppercase tracking-wider text-slate-600 dark:text-slate-300 mb-1.5">
              Payment Window / Due Days
            </label>
            <input
              type="number"
              min="7"
              max="90"
              value={dueDays}
              onChange={(e) => setDueDays(e.target.value)}
              className="w-full px-3 py-2 text-xs bg-slate-50 dark:bg-slate-800 border border-slate-200 dark:border-slate-700 rounded-xl focus:ring-2 focus:ring-jjm-500 focus:outline-none text-slate-900 dark:text-white"
              required
            />
            <span className="text-[11px] text-slate-500 dark:text-slate-400 mt-1 block">
              Default is 30 days from bill generation date.
            </span>
          </div>

          {/* Footer Actions */}
          <div className="pt-3 border-t border-slate-100 dark:border-slate-800 flex justify-end space-x-3">
            <button
              type="button"
              onClick={onClose}
              disabled={submitting}
              className="px-4 py-2.5 rounded-xl font-bold text-xs bg-slate-100 dark:bg-slate-800 hover:bg-slate-200 dark:hover:bg-slate-700 text-slate-700 dark:text-slate-300 transition-colors"
            >
              Close
            </button>
            <button
              type="submit"
              disabled={submitting}
              className="px-6 py-2.5 rounded-xl font-bold text-xs text-white bg-gradient-to-r from-jjm-600 to-teal-600 hover:from-jjm-700 hover:to-teal-700 shadow-md flex items-center space-x-2 transition-all disabled:opacity-50"
            >
              {submitting ? (
                <span>Generating Demand...</span>
              ) : (
                <>
                  <Play className="w-4 h-4 fill-current" />
                  <span>Execute Monthly Bill Run</span>
                </>
              )}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}

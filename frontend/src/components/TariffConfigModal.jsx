import React, { useState, useEffect } from 'react';
import axios from 'axios';
import { useTranslation } from 'react-i18next';
import { useAuth } from '../context/AuthContext';
import { X, Sliders, CheckCircle2, AlertCircle, IndianRupee, ShieldCheck } from 'lucide-react';

const API_BASE = 'http://127.0.0.1:8000/api/v1';

export default function TariffConfigModal({ onClose, onTariffUpdated }) {
  const { t } = useTranslation();
  const { token, isOfficerOrAdmin } = useAuth();

  const [loading, setLoading] = useState(true);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState('');
  const [success, setSuccess] = useState('');

  const [tariffName, setTariffName] = useState('Karasangal Standard Water Tariff');
  const [monthlyRate, setMonthlyRate] = useState(60.0);
  const [commercialRate, setCommercialRate] = useState(150.0);
  const [annualSupplyCost, setAnnualSupplyCost] = useState(540000.0);
  const [dueDays, setDueDays] = useState(30);

  useEffect(() => {
    const fetchTariff = async () => {
      try {
        setLoading(true);
        const res = await axios.get(`${API_BASE}/billing/tariff?gp_id=1`);
        if (res.data) {
          setTariffName(res.data.tariff_name);
          setMonthlyRate(res.data.monthly_rate);
          setCommercialRate(res.data.commercial_rate);
          setAnnualSupplyCost(res.data.annual_supply_cost);
          setDueDays(res.data.due_days);
        }
      } catch (err) {
        console.error('Failed to load tariff', err);
      } finally {
        setLoading(false);
      }
    };

    fetchTariff();
  }, []);

  const handleSubmit = async (e) => {
    e.preventDefault();
    if (!isOfficerOrAdmin) {
      setError('Only Panchayat Officers or Admins can modify the Gram Panchayat tariff.');
      return;
    }

    try {
      setSubmitting(true);
      setError('');
      setSuccess('');

      const config = token ? { headers: { Authorization: `Bearer ${token}` } } : {};
      const payload = {
        gp_id: 1,
        tariff_name: tariffName,
        monthly_rate: parseFloat(monthlyRate),
        commercial_rate: parseFloat(commercialRate),
        annual_supply_cost: parseFloat(annualSupplyCost),
        due_days: parseInt(dueDays, 10)
      };

      await axios.put(`${API_BASE}/billing/tariff`, payload, config);
      setSuccess('Water tariff settings and annual supply cost updated successfully.');
      if (onTariffUpdated) {
        onTariffUpdated();
      }
    } catch (err) {
      console.error('Failed to update tariff', err);
      setError(err.response?.data?.detail || 'Failed to update tariff settings.');
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="fixed inset-0 z-50 overflow-y-auto bg-slate-900/60 backdrop-blur-sm flex items-center justify-center p-4">
      <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-3xl max-w-lg w-full overflow-hidden shadow-2xl animate-in fade-in zoom-in-95 duration-200">
        
        {/* Header */}
        <div className="p-6 border-b border-slate-100 dark:border-slate-800 flex justify-between items-center bg-gradient-to-r from-purple-500/10 via-indigo-500/10 to-transparent">
          <div className="flex items-center space-x-3">
            <div className="p-2.5 rounded-2xl bg-purple-600 text-white shadow-md">
              <Sliders className="w-5 h-5" />
            </div>
            <div>
              <h3 className="text-base font-black text-slate-900 dark:text-white">
                {t('billing.configureTariff')}
              </h3>
              <p className="text-xs text-slate-500 dark:text-slate-400">
                Gram Panchayat Water Tariff & Supply Cost Model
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

        {/* Alerts */}
        {error && (
          <div className="m-6 mb-0 p-3 bg-red-50 dark:bg-red-950/40 border border-red-200 dark:border-red-800 rounded-2xl flex items-center space-x-2 text-red-700 dark:text-red-300 text-xs">
            <AlertCircle className="w-4 h-4 shrink-0" />
            <span>{error}</span>
          </div>
        )}

        {success && (
          <div className="m-6 mb-0 p-3 bg-emerald-50 dark:bg-emerald-950/40 border border-emerald-200 dark:border-emerald-800 rounded-2xl flex items-center space-x-2 text-emerald-700 dark:text-emerald-300 text-xs">
            <CheckCircle2 className="w-4 h-4 shrink-0" />
            <span>{success}</span>
          </div>
        )}

        <form onSubmit={handleSubmit} className="p-6 space-y-4">
          
          <div>
            <label className="block text-xs font-bold uppercase tracking-wider text-slate-600 dark:text-slate-300 mb-1.5">
              Tariff Policy Title
            </label>
            <input
              type="text"
              value={tariffName}
              onChange={(e) => setTariffName(e.target.value)}
              className="w-full px-3 py-2 text-xs bg-slate-50 dark:bg-slate-800 border border-slate-200 dark:border-slate-700 rounded-xl focus:ring-2 focus:ring-purple-500 focus:outline-none text-slate-900 dark:text-white"
              required
            />
          </div>

          <div className="grid grid-cols-2 gap-4">
            <div>
              <label className="block text-xs font-bold uppercase tracking-wider text-slate-600 dark:text-slate-300 mb-1.5">
                Domestic Rate (₹ / mo)
              </label>
              <div className="relative">
                <span className="absolute left-3 top-2 text-slate-400 font-bold text-xs">₹</span>
                <input
                  type="number"
                  step="1"
                  min="0"
                  value={monthlyRate}
                  onChange={(e) => setMonthlyRate(e.target.value)}
                  className="w-full pl-7 pr-3 py-2 text-xs font-bold bg-slate-50 dark:bg-slate-800 border border-slate-200 dark:border-slate-700 rounded-xl focus:ring-2 focus:ring-purple-500 focus:outline-none text-slate-900 dark:text-white"
                  required
                />
              </div>
            </div>

            <div>
              <label className="block text-xs font-bold uppercase tracking-wider text-slate-600 dark:text-slate-300 mb-1.5">
                Commercial Rate (₹ / mo)
              </label>
              <div className="relative">
                <span className="absolute left-3 top-2 text-slate-400 font-bold text-xs">₹</span>
                <input
                  type="number"
                  step="1"
                  min="0"
                  value={commercialRate}
                  onChange={(e) => setCommercialRate(e.target.value)}
                  className="w-full pl-7 pr-3 py-2 text-xs font-bold bg-slate-50 dark:bg-slate-800 border border-slate-200 dark:border-slate-700 rounded-xl focus:ring-2 focus:ring-purple-500 focus:outline-none text-slate-900 dark:text-white"
                  required
                />
              </div>
            </div>
          </div>

          <div>
            <label className="block text-xs font-bold uppercase tracking-wider text-slate-600 dark:text-slate-300 mb-1.5">
              Annual Water Supply Cost (₹ / Year)
            </label>
            <div className="relative">
              <span className="absolute left-3 top-2 text-slate-400 font-bold text-xs">₹</span>
              <input
                type="number"
                step="1000"
                min="0"
                value={annualSupplyCost}
                onChange={(e) => setAnnualSupplyCost(e.target.value)}
                className="w-full pl-7 pr-3 py-2 text-xs font-bold bg-slate-50 dark:bg-slate-800 border border-slate-200 dark:border-slate-700 rounded-xl focus:ring-2 focus:ring-purple-500 focus:outline-none text-slate-900 dark:text-white"
                required
              />
            </div>
            <span className="text-[11px] text-slate-500 dark:text-slate-400 mt-1 block">
              Benchmark O&M cost (electricity, pump operator honorarium, chlorine chemicals, pipeline spares). Used to compute Revenue Recovery %.
            </span>
          </div>

          <div>
            <label className="block text-xs font-bold uppercase tracking-wider text-slate-600 dark:text-slate-300 mb-1.5">
              Default Payment Due Days
            </label>
            <input
              type="number"
              min="7"
              max="90"
              value={dueDays}
              onChange={(e) => setDueDays(e.target.value)}
              className="w-full px-3 py-2 text-xs bg-slate-50 dark:bg-slate-800 border border-slate-200 dark:border-slate-700 rounded-xl focus:ring-2 focus:ring-purple-500 focus:outline-none text-slate-900 dark:text-white"
              required
            />
          </div>

          {/* Footer Actions */}
          <div className="pt-3 border-t border-slate-100 dark:border-slate-800 flex justify-end space-x-3">
            <button
              type="button"
              onClick={onClose}
              disabled={submitting}
              className="px-4 py-2.5 rounded-xl font-bold text-xs bg-slate-100 dark:bg-slate-800 hover:bg-slate-200 dark:hover:bg-slate-700 text-slate-700 dark:text-slate-300 transition-colors"
            >
              Cancel
            </button>
            <button
              type="submit"
              disabled={submitting || !isOfficerOrAdmin}
              className="px-6 py-2.5 rounded-xl font-bold text-xs text-white bg-gradient-to-r from-purple-600 to-indigo-600 hover:from-purple-700 hover:to-indigo-700 shadow-md flex items-center space-x-2 transition-all disabled:opacity-50"
            >
              {submitting ? <span>Saving...</span> : <span>Save Tariff Policy</span>}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}

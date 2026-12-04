import React, { useState, useEffect } from 'react';
import axios from 'axios';
import { useTranslation } from 'react-i18next';
import { useAuth } from '../context/AuthContext';
import { 
  Home, Search, Filter, ShieldCheck, Eye, EyeOff, CheckCircle2, 
  XCircle, Clock, Droplets, User, Plus 
} from 'lucide-react';

import { API_BASE } from '../config';

export default function HouseholdsView() {
  const { t } = useTranslation();
  const { user, isOfficerOrAdmin, token, activeGp } = useAuth();
  const totalWards = activeGp?.total_wards || 6;
  const wardList = Array.from({ length: totalWards }, (_, idx) => idx + 1);
  const [households, setHouseholds] = useState([]);
  const [loading, setLoading] = useState(true);
  const [searchTerm, setSearchTerm] = useState('');
  const [selectedWard, setSelectedWard] = useState('all');

  // Search by single house ID for quick resident lookup
  const [quickSearchId, setQuickSearchId] = useState('');
  const [lookupResult, setLookupResult] = useState(null);
  const [lookupError, setLookupError] = useState('');

  const fetchHouseholds = async () => {
    try {
      setLoading(true);
      let url = `${API_BASE}/households?`;
      if (selectedWard !== 'all') url += `ward_no=${selectedWard}&`;
      if (searchTerm) url += `search=${encodeURIComponent(searchTerm)}&`;
      const config = token ? { headers: { Authorization: `Bearer ${token}` } } : {};
      const res = await axios.get(url, config);
      setHouseholds(res.data);
    } catch (err) {
      console.error('Failed to load households', err);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchHouseholds();
  }, [selectedWard, searchTerm, user, token]);

  const handleQuickLookup = async (e) => {
    e.preventDefault();
    if (!quickSearchId.trim()) return;
    setLookupError('');
    setLookupResult(null);
    try {
      const res = await axios.get(`${API_BASE}/households/${quickSearchId.trim().toUpperCase()}`);
      setLookupResult(res.data);
    } catch (err) {
      setLookupError('House ID not found in Karasangal GP records. Please check the ID or contact the Panchayat Office.');
    }
  };

  return (
    <div className="space-y-6">
      
      {/* Privacy Principle Banner */}
      <div className={`p-4 sm:p-5 rounded-2xl border flex items-start space-x-3.5 ${
        isOfficerOrAdmin 
          ? 'bg-purple-50 dark:bg-purple-950/30 border-purple-200 dark:border-purple-800 text-purple-900 dark:text-purple-200' 
          : 'bg-sky-50 dark:bg-sky-950/30 border-sky-200 dark:border-sky-800 text-sky-900 dark:text-sky-200'
      }`}>
        <div className="mt-0.5 p-2 rounded-xl bg-white dark:bg-slate-800 shadow-sm shrink-0">
          {isOfficerOrAdmin ? <Eye className="w-5 h-5 text-purple-600" /> : <EyeOff className="w-5 h-5 text-sky-600" />}
        </div>
        <div>
          <div className="flex items-center space-x-2">
            <h4 className="font-black text-sm">
              {isOfficerOrAdmin ? "Panchayat Officer Access Mode" : "Public Transparency Privacy Shield"}
            </h4>
            <span className="text-[10px] font-bold uppercase tracking-wider px-2 py-0.5 rounded-full bg-white/70 dark:bg-slate-800/80 border">
              {isOfficerOrAdmin ? "Names Unmasked" : "Names Masked"}
            </span>
          </div>
          <p className="text-xs mt-1 leading-relaxed opacity-90">
            {isOfficerOrAdmin 
              ? "You are logged in with verified administrative rights. Real resident names are unmasked for FHTC tap verification, grievance resolution, and Gram Sabha certification."
              : "All non-personal water governance data is public to every villager. Resident personal names are strictly masked (e.g. K. M*****n) while House IDs remain public for open accountability."
            }
          </p>
        </div>
      </div>

      {/* Quick Resident House ID Lookup Box */}
      <div className="bg-gradient-to-r from-jjm-50 to-teal-50 dark:from-slate-800 dark:to-slate-800/60 p-6 rounded-3xl border border-jjm-200/60 dark:border-slate-700">
        <h3 className="text-base font-bold text-slate-900 dark:text-white flex items-center space-x-2 mb-2">
          <Droplets className="w-5 h-5 text-jjm-600 dark:text-sky-400" />
          <span>Quick Household Tap Verification (Check by House ID)</span>
        </h3>
        <p className="text-xs text-slate-600 dark:text-slate-400 mb-4">
          Enter your village house number (e.g. <span className="font-mono font-bold text-jjm-700 dark:text-sky-300">KAR-W01-H001</span>) to check functional tap status and daily supply hours.
        </p>

        <form onSubmit={handleQuickLookup} className="flex flex-col sm:flex-row gap-3">
          <input
            type="text"
            value={quickSearchId}
            onChange={(e) => setQuickSearchId(e.target.value)}
            placeholder="Enter House ID (e.g. KAR-W02-H005)"
            className="flex-1 px-4 py-2.5 rounded-xl border border-slate-300 dark:border-slate-600 bg-white dark:bg-slate-700 text-slate-900 dark:text-white text-sm font-mono focus:ring-2 focus:ring-jjm-500 uppercase"
          />
          <button
            type="submit"
            className="px-6 py-2.5 rounded-xl bg-jjm-600 hover:bg-jjm-700 text-white font-bold text-sm shadow-md transition-all active:scale-95"
          >
            Check Status
          </button>
        </form>

        {lookupError && (
          <div className="mt-3 text-xs font-semibold text-rose-600 dark:text-rose-400">
            {lookupError}
          </div>
        )}

        {lookupResult && (
          <div className="mt-4 p-4 rounded-2xl bg-white dark:bg-slate-700 border border-slate-200 dark:border-slate-600 shadow-sm flex flex-col sm:flex-row items-start sm:items-center justify-between gap-4">
            <div>
              <div className="flex items-center space-x-2">
                <span className="font-mono font-black text-sm text-jjm-700 dark:text-sky-300">
                  {lookupResult.house_id}
                </span>
                <span className="text-xs text-slate-500">
                  (Ward {lookupResult.ward_no})
                </span>
              </div>
              <p className="text-sm font-bold text-slate-900 dark:text-white mt-1">
                Resident: {lookupResult.resident_name}
              </p>
              <div className="text-xs text-slate-500 dark:text-slate-400 mt-0.5">
                Water Source: <strong>{lookupResult.water_source}</strong> • Supply: <strong>{lookupResult.daily_supply_hours} hrs/day</strong>
              </div>
            </div>

            <div className="flex items-center space-x-2">
              {lookupResult.has_tap_connection && lookupResult.tap_functional ? (
                <span className="inline-flex items-center space-x-1.5 px-3 py-1.5 rounded-xl bg-emerald-100 text-emerald-800 text-xs font-bold border border-emerald-300">
                  <CheckCircle2 className="w-4 h-4" />
                  <span>Tap Functional</span>
                </span>
              ) : (
                <span className="inline-flex items-center space-x-1.5 px-3 py-1.5 rounded-xl bg-rose-100 text-rose-800 text-xs font-bold border border-rose-300">
                  <XCircle className="w-4 h-4" />
                  <span>Not Connected / Fault</span>
                </span>
              )}
            </div>
          </div>
        )}
      </div>

      {/* Directory Filters & Search */}
      <div className="bg-white dark:bg-slate-800 rounded-3xl p-6 shadow-sm border border-slate-200 dark:border-slate-700">
        <div className="flex flex-col md:flex-row items-center justify-between gap-4 mb-6">
          <div className="relative w-full md:w-80">
            <Search className="w-4 h-4 text-slate-400 absolute left-3.5 top-3.5" />
            <input
              type="text"
              value={searchTerm}
              onChange={(e) => setSearchTerm(e.target.value)}
              placeholder="Search by House ID..."
              className="w-full pl-10 pr-4 py-2.5 rounded-xl border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-900/50 text-slate-900 dark:text-white text-xs font-mono"
            />
          </div>

          <div className="flex items-center space-x-2 w-full md:w-auto justify-end">
            <span className="text-xs font-semibold text-slate-500">Filter Ward:</span>
            <select
              value={selectedWard}
              onChange={(e) => setSelectedWard(e.target.value)}
              className="text-xs font-bold px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-900 text-slate-800 dark:text-slate-200"
            >
              <option value="all">All Wards (1 to {totalWards})</option>
              {wardList.map(w => (
                <option key={w} value={w}>Ward {w}</option>
              ))}
            </select>
          </div>
        </div>

        {/* Households Table */}
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead className="bg-slate-50 dark:bg-slate-900/60 text-slate-500 font-bold uppercase tracking-wider border-b border-slate-200 dark:border-slate-700">
              <tr>
                <th className="py-3 px-4">House ID</th>
                <th className="py-3 px-4">Resident Name</th>
                <th className="py-3 px-4">Ward</th>
                <th className="py-3 px-4">Tap Connection</th>
                <th className="py-3 px-4">Daily Supply</th>
                <th className="py-3 px-4">Water Source</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100 dark:divide-slate-800 text-slate-700 dark:text-slate-300">
              {loading ? (
                <tr>
                  <td colSpan="6" className="text-center py-8 text-slate-400">Loading households...</td>
                </tr>
              ) : households.length === 0 ? (
                <tr>
                  <td colSpan="6" className="text-center py-8 text-slate-400">No matching households found.</td>
                </tr>
              ) : (
                households.map(h => (
                  <tr key={h.id} className="hover:bg-slate-50 dark:hover:bg-slate-750 transition-colors">
                    <td className="py-3.5 px-4 font-mono font-bold text-jjm-700 dark:text-sky-300">
                      {h.house_id}
                    </td>
                    <td className="py-3.5 px-4 font-medium flex items-center space-x-1.5">
                      <User className="w-3.5 h-3.5 text-slate-400" />
                      <span>{h.resident_name}</span>
                    </td>
                    <td className="py-3.5 px-4 font-semibold">
                      Ward {h.ward_no}
                    </td>
                    <td className="py-3.5 px-4">
                      {h.has_tap_connection && h.tap_functional ? (
                        <span className="inline-flex items-center space-x-1 text-emerald-600 dark:text-emerald-400 font-bold">
                          <CheckCircle2 className="w-4 h-4" />
                          <span>Connected</span>
                        </span>
                      ) : (
                        <span className="inline-flex items-center space-x-1 text-slate-400 font-semibold">
                          <XCircle className="w-4 h-4" />
                          <span>Pending</span>
                        </span>
                      )}
                    </td>
                    <td className="py-3.5 px-4 font-mono">
                      {h.daily_supply_hours > 0 ? `${h.daily_supply_hours} hrs/day` : '—'}
                    </td>
                    <td className="py-3.5 px-4 text-slate-500 dark:text-slate-400">
                      {h.water_source}
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
      </div>

    </div>
  );
}

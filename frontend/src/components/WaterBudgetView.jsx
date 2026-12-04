import React, { useState, useEffect } from 'react';
import axios from 'axios';
import { useTranslation } from 'react-i18next';
import { API_BASE } from '../config';
import { useAuth } from '../context/AuthContext';
import {
  FileSpreadsheet, ArrowDownCircle, ArrowUpCircle, CheckCircle2,
  AlertTriangle, Droplets, RefreshCw, Award, Calendar, FileText, ShieldCheck
} from 'lucide-react';

export default function WaterBudgetView() {
  const { i18n } = useTranslation();
  const { isOfficerOrAdmin } = useAuth();
  const [budgetData, setBudgetData] = useState(null);
  const [scenarioReport, setScenarioReport] = useState(null);
  const [activeScenario, setActiveScenario] = useState('normal'); // 'normal', 'dry_year', 'crisis'
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [approveMsg, setApproveMsg] = useState(null);

  const isTamil = i18n.language === 'ta';
  const isHindi = i18n.language === 'hi';

  const fetchBudget = async () => {
    try {
      setLoading(true);
      setError(null);
      const [legacyRes, genRes] = await Promise.all([
        axios.get(`${API_BASE}/reports/water-budget?financial_year=2024-2025`),
        axios.get(`${API_BASE}/insights/water-budget-generator?financial_year=2024-2025`),
      ]);
      setBudgetData(legacyRes.data);
      setScenarioReport(genRes.data);
    } catch (err) {
      console.error('Failed to load water budget', err);
      setError(err?.message || 'Failed to connect to water budget service');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchBudget();
  }, []);

  const handleApproveBudget = async () => {
    try {
      const token = localStorage.getItem('token');
      const headers = token ? { Authorization: `Bearer ${token}` } : {};
      // Fetch latest evidence ID so approval verifies linked evidence exists
      const evRes = await axios.get(`${API_BASE}/evidence`);
      const firstEvId = evRes.data?.[0]?.id || null;
      const res = await axios.post(
        `${API_BASE}/insights/water-budget-generator/approve`,
        { financial_year: '2024-2025', evidence_id: firstEvId, remarks: 'Approved via Water Budget Governance Gate' },
        { headers }
      );
      setApproveMsg(`Budget approved with Evidence #${res.data.evidence_id}. Indicator 9 status: ${res.data.ind_09_status}.`);
      fetchBudget();
    } catch (err) {
      setApproveMsg(err.response?.data?.detail || 'Officer role + uploaded evidence required to approve.');
    }
  };

  if (loading) {
    return (
      <div className="text-center py-16 text-slate-400 flex flex-col items-center justify-center space-y-3">
        <RefreshCw className="w-8 h-8 animate-spin text-jjm-500" />
        <p className="font-semibold text-sm">
          {isTamil ? `${budgetData?.panchayat_name || 'கிராம ஊராட்சி'} நீர் பட்ஜெட் ஏற்றப்படுகிறது...` : isHindi ? 'ग्राम जल बजट लोड हो रहा है...' : 'Loading GP Water Budget...'}
        </p>
      </div>
    );
  }

  if (error || !budgetData) {
    return (
      <div className="text-center py-12 p-8 bg-rose-50 dark:bg-rose-950/20 rounded-3xl border border-rose-200 dark:border-rose-900/50 max-w-lg mx-auto">
        <AlertTriangle className="w-12 h-12 text-rose-500 mx-auto mb-3" />
        <h3 className="text-base font-bold text-slate-900 dark:text-white">Unable to Load Water Budget Data</h3>
        <p className="text-xs text-slate-500 dark:text-slate-400 mt-1 mb-4">{error}</p>
        <button onClick={fetchBudget} className="px-4 py-2 bg-jjm-600 hover:bg-jjm-700 text-white rounded-xl text-xs font-bold">
          Retry Loading
        </button>
      </div>
    );
  }

  const sc = scenarioReport?.scenarios?.[activeScenario];
  const monthlyRows = sc?.monthly_breakdown || [];
  const maxBar = Math.max(1, ...monthlyRows.map((m) => Math.max(m.demand_ml, m.supply_ml)));

  const totalDemand = sc?.total_annual_demand_ml ?? budgetData.total_annual_demand_ml ?? 0;
  const totalSupply = sc?.total_annual_supply_ml ?? budgetData.total_annual_supply_ml ?? 0;
  const netBalance = sc?.net_annual_balance_ml ?? budgetData.net_surplus_deficit_ml ?? (totalSupply - totalDemand);
  const isBalanced = netBalance >= 0;

  return (
    <div className="space-y-6">
      {/* Top Banner + Exports */}
      <div className="bg-white dark:bg-slate-800 p-6 sm:p-7 rounded-3xl border border-slate-200 dark:border-slate-700 shadow-sm flex flex-col lg:flex-row items-start lg:items-center justify-between gap-5">
        <div>
          <div className="flex flex-wrap items-center gap-2">
            <span className="inline-flex items-center space-x-1 px-3 py-1 rounded-full bg-sky-50 dark:bg-sky-950/40 border border-sky-200 dark:border-sky-800 text-[11px] font-bold text-jjm-700 dark:text-sky-300">
              <Award className="w-3.5 h-3.5" />
              <span>PAI Indicator 9 • 3-Scenario Water Budget Generator</span>
            </span>
            {scenarioReport?.governance_status?.ind_09_can_be_green ? (
              <span className="text-xs font-semibold text-emerald-600 flex items-center space-x-1">
                <CheckCircle2 className="w-3.5 h-3.5" />
                <span>Officer Approved + Evidence Linked</span>
              </span>
            ) : (
              <span className="text-xs font-semibold text-amber-600">Pending Officer Approval + Evidence</span>
            )}
          </div>

          <h2 className="text-xl sm:text-2xl font-black text-slate-900 dark:text-white mt-2">
            {isTamil ? `${budgetData.panchayat_name} நீர் பட்ஜெட் (${budgetData.financial_year})`
              : isHindi ? `${budgetData.panchayat_name} जल बजट (${budgetData.financial_year})`
              : `${budgetData.panchayat_name || 'Community'} Water Budget (${budgetData.financial_year})`}
          </h2>
          <p className="text-xs sm:text-sm text-slate-500 dark:text-slate-400 mt-1">
            Month-by-month balance, deficit months, storage buffer days, and Normal / Dry Year / Crisis stress scenarios.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2 shrink-0">
          <a
            href={`${API_BASE}/insights/water-budget-generator/pdf?financial_year=2024-2025`}
            target="_blank"
            rel="noreferrer"
            className="px-3.5 py-2 rounded-xl bg-rose-50 hover:bg-rose-100 border border-rose-200 text-rose-700 text-xs font-bold flex items-center space-x-1.5"
          >
            <FileText className="w-4 h-4" />
            <span>Export PDF</span>
          </a>
          <a
            href={`${API_BASE}/insights/water-budget-generator/excel?financial_year=2024-2025`}
            target="_blank"
            rel="noreferrer"
            className="px-3.5 py-2 rounded-xl bg-emerald-50 hover:bg-emerald-100 border border-emerald-200 text-emerald-700 text-xs font-bold flex items-center space-x-1.5"
          >
            <FileSpreadsheet className="w-4 h-4" />
            <span>Export Excel</span>
          </a>
          {isOfficerOrAdmin && (
            <button
              onClick={handleApproveBudget}
              className="px-3.5 py-2 rounded-xl bg-jjm-600 hover:bg-jjm-700 text-white text-xs font-bold flex items-center space-x-1.5 shadow"
            >
              <ShieldCheck className="w-4 h-4" />
              <span>Officer Approve (IND_09)</span>
            </button>
          )}
        </div>
      </div>

      {approveMsg && (
        <div className="p-3.5 rounded-2xl bg-sky-50 border border-sky-200 text-sky-900 text-xs font-semibold">
          {approveMsg}
        </div>
      )}

      {/* Scenario Switcher */}
      <div className="flex flex-wrap items-center gap-2">
        {[
          { id: 'normal', label: 'Normal Rainfall Year' },
          { id: 'dry_year', label: `Dry Year (-${scenarioReport?.parameters?.dry_year_rainfall_reduction_pct || 30}% Rain)` },
          { id: 'crisis', label: `Crisis (-${scenarioReport?.parameters?.crisis_supply_disruption_pct || 40}% Supply Disruption)` },
        ].map((item) => (
          <button
            key={item.id}
            onClick={() => setActiveScenario(item.id)}
            className={`px-4 py-2 rounded-2xl text-xs font-bold border transition ${
              activeScenario === item.id
                ? 'bg-jjm-600 text-white border-jjm-600 shadow'
                : 'bg-white dark:bg-slate-800 text-slate-600 dark:text-slate-300 border-slate-200 dark:border-slate-700'
            }`}
          >
            {item.label}
          </button>
        ))}
      </div>

      {/* KPI Cards */}
      <div className="grid grid-cols-1 sm:grid-cols-4 gap-4">
        <div className="p-5 rounded-2xl bg-white dark:bg-slate-800 border border-slate-200 dark:border-slate-700">
          <span className="text-xs text-slate-500">Scenario Demand</span>
          <div className="text-2xl font-black text-rose-600 mt-1">{totalDemand} <span className="text-xs">ML</span></div>
        </div>
        <div className="p-5 rounded-2xl bg-white dark:bg-slate-800 border border-slate-200 dark:border-slate-700">
          <span className="text-xs text-slate-500">Scenario Supply</span>
          <div className="text-2xl font-black text-emerald-600 mt-1">{totalSupply} <span className="text-xs">ML</span></div>
        </div>
        <div className="p-5 rounded-2xl bg-white dark:bg-slate-800 border border-slate-200 dark:border-slate-700">
          <span className="text-xs text-slate-500">Deficit Months ({sc?.deficit_month_count || 0})</span>
          <div className="text-sm font-black text-amber-600 mt-2">
            {sc?.deficit_months?.length ? sc.deficit_months.join(', ') : 'None (Surplus)'}
          </div>
        </div>
        <div className="p-5 rounded-2xl bg-white dark:bg-slate-800 border border-slate-200 dark:border-slate-700">
          <span className="text-xs text-slate-500">Days of Storage Buffer</span>
          <div className={`text-2xl font-black mt-1 ${isBalanced ? 'text-sky-600' : 'text-amber-600'}`}>
            {sc?.days_of_storage_buffer || 0} <span className="text-xs">days</span>
          </div>
        </div>
      </div>

      {/* Month-by-Month Visual Chart */}
      {monthlyRows.length > 0 && (
        <div className="bg-white dark:bg-slate-800 p-6 rounded-3xl border border-slate-200 dark:border-slate-700 shadow-sm space-y-4">
          <div className="flex items-center justify-between">
            <h3 className="text-base font-black text-slate-900 dark:text-white">
              Month-by-Month Demand vs Supply ({activeScenario.replace('_', ' ').toUpperCase()})
            </h3>
            <div className="flex items-center space-x-4 text-xs">
              <span className="flex items-center space-x-1"><span className="w-3 h-3 rounded bg-rose-500 inline-block" /> <span>Demand (ML)</span></span>
              <span className="flex items-center space-x-1"><span className="w-3 h-3 rounded bg-emerald-500 inline-block" /> <span>Supply (ML)</span></span>
            </div>
          </div>

          <div className="grid grid-cols-12 gap-2 items-end h-44 pt-4 border-b border-slate-200 dark:border-slate-700 pb-2">
            {monthlyRows.map((m) => (
              <div key={m.month} className="flex flex-col items-center h-full justify-end">
                <div className="flex items-end space-x-1 w-full justify-center h-32">
                  <div
                    title={`${m.month} Demand: ${m.demand_ml} ML`}
                    className="w-2.5 sm:w-3 bg-rose-500 rounded-t transition-all"
                    style={{ height: `${Math.max(6, (m.demand_ml / maxBar) * 100)}%` }}
                  />
                  <div
                    title={`${m.month} Supply: ${m.supply_ml} ML`}
                    className="w-2.5 sm:w-3 bg-emerald-500 rounded-t transition-all"
                    style={{ height: `${Math.max(6, (m.supply_ml / maxBar) * 100)}%` }}
                  />
                </div>
                <span className={`text-[10px] font-bold mt-1.5 ${m.is_deficit_month ? 'text-rose-600' : 'text-slate-500'}`}>
                  {m.month}
                </span>
              </div>
            ))}
          </div>

          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="bg-slate-50 dark:bg-slate-900 text-slate-600 dark:text-slate-300">
                <tr>
                  <th className="p-2.5">Month</th>
                  <th className="p-2.5">Demand (ML)</th>
                  <th className="p-2.5">Supply (ML)</th>
                  <th className="p-2.5">Source Yield</th>
                  <th className="p-2.5">Rain/Recharge</th>
                  <th className="p-2.5">Net (ML)</th>
                  <th className="p-2.5">End Storage</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100 dark:divide-slate-700">
                {monthlyRows.map((m) => (
                  <tr key={m.month} className={m.is_deficit_month ? 'bg-rose-50/50 dark:bg-rose-950/20' : ''}>
                    <td className="p-2.5 font-bold">{m.month}</td>
                    <td className="p-2.5 text-rose-600 font-mono">{m.demand_ml}</td>
                    <td className="p-2.5 text-emerald-600 font-mono">{m.supply_ml}</td>
                    <td className="p-2.5 font-mono">{m.source_yield_ml}</td>
                    <td className="p-2.5 font-mono">{m.rain_recharge_ml}</td>
                    <td className={`p-2.5 font-mono font-bold ${m.net_balance_ml < 0 ? 'text-rose-600' : 'text-emerald-600'}`}>
                      {m.net_balance_ml > 0 ? `+${m.net_balance_ml}` : m.net_balance_ml}
                    </td>
                    <td className="p-2.5 font-mono">{m.ending_storage_ml}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {/* Marked Assumptions & Draft VDP Water Security Plan */}
      {scenarioReport && (
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-5">
          <div className="bg-white dark:bg-slate-800 p-6 rounded-3xl border border-slate-200 dark:border-slate-700 space-y-2">
            <h3 className="text-sm font-black text-slate-900 dark:text-white">
              Draft VDP Water Security Plan ({scenarioReport.label})
            </h3>
            {scenarioReport.draft_vdp_water_security_plan?.sections?.map((s, idx) => (
              <div key={idx} className="p-3 rounded-xl bg-slate-50 dark:bg-slate-900/50 text-xs">
                <div className="font-bold text-slate-900 dark:text-white">{s.heading}</div>
                <p className="text-slate-600 dark:text-slate-300 mt-1">{s.text}</p>
              </div>
            ))}
          </div>

          <div className="bg-amber-50/60 dark:bg-amber-950/20 p-6 rounded-3xl border border-amber-200 dark:border-amber-800 space-y-2">
            <h3 className="text-sm font-black text-amber-900 dark:text-amber-300">
              Clearly Marked Assumptions & Data Used
            </h3>
            <ul className="list-disc pl-5 text-xs text-amber-900 dark:text-amber-200 space-y-1">
              {(scenarioReport.assumptions?.length ? scenarioReport.assumptions : ['Primary inputs provided explicitly.']).map((a, idx) => (
                <li key={idx}>{a}</li>
              ))}
            </ul>
            <div className="pt-2 flex flex-wrap gap-1.5">
              {scenarioReport.data_used?.map((d, idx) => (
                <span key={idx} className="text-[11px] font-mono px-2 py-0.5 rounded bg-white dark:bg-slate-800 border border-amber-200">
                  {d}
                </span>
              ))}
            </div>
          </div>
        </div>
      )}
    </div>
  );
}

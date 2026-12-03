import React, { useState, useEffect } from 'react';
import axios from 'axios';
import { API_BASE } from '../config';
import { useAuth } from '../context/AuthContext';
import {
  Sparkles, CloudRain, CalendarCheck, AlertTriangle, CheckCircle2,
  ListTodo, FileText, ShieldAlert, Droplets, TrendingDown, Check, X, RefreshCw
} from 'lucide-react';

export default function AIInsightsView({ onTasksChanged }) {
  const { isOfficerOrAdmin } = useAuth();
  const [subTab, setSubTab] = useState('advisor'); // 'advisor', 'rwh', 'plan90'
  const [selectedIndicator, setSelectedIndicator] = useState('IND_03');
  const [advice, setAdvice] = useState(null);
  const [rwhPlan, setRwhPlan] = useState(null);
  const [plan90, setPlan90] = useState(null);
  const [missingData, setMissingData] = useState(null);
  const [pendingProposals, setPendingProposals] = useState([]);
  const [loading, setLoading] = useState(false);
  const [actionBanner, setActionBanner] = useState(null);

  const authConfig = () => {
    const token = localStorage.getItem('token');
    return token ? { headers: { Authorization: `Bearer ${token}` } } : {};
  };

  const loadAllInsights = async (indCode = selectedIndicator) => {
    setLoading(true);
    try {
      const [missRes, advRes, rwhRes, p90Res] = await Promise.all([
        axios.get(`${API_BASE}/insights/missing-data`),
        axios.get(`${API_BASE}/insights/indicator-advisor/${indCode}`),
        axios.get(`${API_BASE}/insights/rwh-planner`),
        axios.get(`${API_BASE}/insights/implementation-plan`),
      ]);
      setMissingData(missRes.data);
      setAdvice(advRes.data);
      setRwhPlan(rwhRes.data);
      setPlan90(p90Res.data);
    } catch (err) {
      console.error('Failed to load Phase 9B insights:', err);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadAllInsights(selectedIndicator);
  }, [selectedIndicator]);

  const handleProposeTasksFromAdvisor = async () => {
    try {
      setActionBanner(null);
      const res = await axios.post(
        `${API_BASE}/insights/indicator-advisor/${selectedIndicator}/propose-tasks`,
        {},
        authConfig()
      );
      setPendingProposals(res.data.proposed_actions || []);
      setActionBanner({
        type: 'info',
        text: `Proposed ${res.data.proposed_tasks_count} task(s) for ${selectedIndicator}. Review and confirm each task below before saving.`
      });
    } catch (err) {
      setActionBanner({
        type: 'error',
        text: err.response?.data?.detail || 'Only Panchayat Officers or Admins can propose tasks.'
      });
    }
  };

  const handleConfirmProposal = async (actionId) => {
    try {
      await axios.post(`${API_BASE}/ai/actions/${actionId}/confirm`, {}, authConfig());
      setPendingProposals((prev) =>
        prev.map((p) => (p.action_id === actionId ? { ...p, status: 'confirmed' } : p))
      );
      setActionBanner({ type: 'success', text: `Task confirmed and saved to audit log (Action ${actionId.slice(0, 8)}).` });
      if (onTasksChanged) onTasksChanged();
    } catch (err) {
      setActionBanner({
        type: 'error',
        text: err.response?.data?.detail || 'Failed to confirm task proposal.'
      });
    }
  };

  const handleCancelProposal = async (actionId) => {
    try {
      await axios.post(`${API_BASE}/ai/actions/${actionId}/cancel`, {}, authConfig());
      setPendingProposals((prev) =>
        prev.map((p) => (p.action_id === actionId ? { ...p, status: 'cancelled' } : p))
      );
    } catch (err) {
      console.error(err);
    }
  };

  const indicatorCodes = Array.from({ length: 10 }, (_, idx) => `IND_${String(idx + 1).padStart(2, '0')}`);

  return (
    <div className="space-y-6">
      {/* Header Banner */}
      <div className="bg-white dark:bg-slate-800 p-6 rounded-3xl border border-slate-200 dark:border-slate-700 shadow-sm flex flex-col md:flex-row items-start md:items-center justify-between gap-4">
        <div>
          <div className="inline-flex items-center space-x-2 px-3 py-1 rounded-full bg-indigo-50 dark:bg-indigo-950/50 border border-indigo-200 dark:border-indigo-800 text-xs font-bold text-indigo-700 dark:text-indigo-300">
            <Sparkles className="w-3.5 h-3.5" />
            <span>Phase 9B • Deterministic Insights & AI Advisory (Verify Before Official Action)</span>
          </div>
          <h2 className="text-xl sm:text-2xl font-black text-slate-900 dark:text-white mt-2">
            AI Insights, RWH Planner & 90-Day Roadmap
          </h2>
          <p className="text-xs sm:text-sm text-slate-500 dark:text-slate-400 mt-1">
            All scores, harvestable litres, approximate costs, and trends are calculated deterministically by tested code—never guessed by AI.
          </p>
        </div>

        <div className="flex flex-wrap gap-2">
          <button
            onClick={() => setSubTab('advisor')}
            className={`px-3.5 py-2 rounded-xl text-xs font-bold flex items-center space-x-1.5 transition ${
              subTab === 'advisor' ? 'bg-jjm-600 text-white shadow' : 'bg-slate-100 dark:bg-slate-700 text-slate-700 dark:text-slate-200'
            }`}
          >
            <Sparkles className="w-4 h-4" />
            <span>Indicator Advisor</span>
          </button>
          <button
            onClick={() => setSubTab('rwh')}
            className={`px-3.5 py-2 rounded-xl text-xs font-bold flex items-center space-x-1.5 transition ${
              subTab === 'rwh' ? 'bg-jjm-600 text-white shadow' : 'bg-slate-100 dark:bg-slate-700 text-slate-700 dark:text-slate-200'
            }`}
          >
            <CloudRain className="w-4 h-4" />
            <span>RWH Planner</span>
          </button>
          <button
            onClick={() => setSubTab('plan90')}
            className={`px-3.5 py-2 rounded-xl text-xs font-bold flex items-center space-x-1.5 transition ${
              subTab === 'plan90' ? 'bg-jjm-600 text-white shadow' : 'bg-slate-100 dark:bg-slate-700 text-slate-700 dark:text-slate-200'
            }`}
          >
            <CalendarCheck className="w-4 h-4" />
            <span>90-Day Plan</span>
          </button>
        </div>
      </div>

      {/* Missing-Data Detector Alert */}
      {missingData?.has_missing_data && (
        <div className="p-4 sm:p-5 rounded-2xl bg-amber-50 dark:bg-amber-950/30 border border-amber-300 dark:border-amber-800 space-y-2">
          <div className="flex items-center space-x-2 text-amber-800 dark:text-amber-300 font-bold text-sm">
            <ShieldAlert className="w-5 h-5 shrink-0" />
            <span>Missing-Data Detector: {missingData.missing_count} Input Gap(s) Detected (System asks instead of guessing)</span>
          </div>
          <ul className="list-disc pl-5 text-xs text-amber-900 dark:text-amber-200 space-y-1">
            {missingData.missing_items.map((m, idx) => (
              <li key={idx}>
                <strong>{m.entity}:</strong> {m.prompt}
              </li>
            ))}
          </ul>
        </div>
      )}

      {actionBanner && (
        <div
          className={`p-4 rounded-2xl border text-xs font-semibold flex items-center justify-between ${
            actionBanner.type === 'error'
              ? 'bg-rose-50 border-rose-200 text-rose-800'
              : actionBanner.type === 'success'
              ? 'bg-emerald-50 border-emerald-200 text-emerald-800'
              : 'bg-sky-50 border-sky-200 text-sky-800'
          }`}
        >
          <span>{actionBanner.text}</span>
          <button onClick={() => setActionBanner(null)} className="ml-3 font-bold">Dismiss</button>
        </div>
      )}

      {/* Pending Confirm/Cancel Cards for Proposed Tasks */}
      {pendingProposals.length > 0 && (
        <div className="bg-white dark:bg-slate-800 p-5 rounded-3xl border-2 border-sky-300 dark:border-sky-700 shadow-sm space-y-3">
          <h3 className="text-sm font-black text-slate-900 dark:text-white flex items-center space-x-2">
            <ListTodo className="w-4 h-4 text-jjm-600" />
            <span>Proposed Tasks Requiring Human Confirmation (Expires in 15 min)</span>
          </h3>
          <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
            {pendingProposals.map((p) => (
              <div key={p.action_id} className="p-4 rounded-2xl bg-slate-50 dark:bg-slate-900/50 border border-slate-200 dark:border-slate-700 space-y-2">
                <div className="flex items-center justify-between">
                  <span className="text-[11px] font-mono px-2 py-0.5 rounded bg-sky-100 text-sky-800">
                    {p.after?.indicator_code} • {p.after?.assignee_role}
                  </span>
                  <span className="text-[11px] font-bold uppercase text-slate-500">{p.status}</span>
                </div>
                <p className="text-xs font-bold text-slate-900 dark:text-white">{p.after?.title}</p>
                <p className="text-[11px] text-slate-500">Due: {p.after?.due_date}</p>
                {p.status === 'pending' && (
                  <div className="flex items-center space-x-2 pt-1">
                    <button
                      onClick={() => handleConfirmProposal(p.action_id)}
                      className="px-3 py-1.5 rounded-xl bg-emerald-600 hover:bg-emerald-700 text-white text-xs font-bold flex items-center space-x-1"
                    >
                      <Check className="w-3.5 h-3.5" />
                      <span>Confirm Create</span>
                    </button>
                    <button
                      onClick={() => handleCancelProposal(p.action_id)}
                      className="px-3 py-1.5 rounded-xl bg-slate-200 hover:bg-slate-300 text-slate-800 text-xs font-bold flex items-center space-x-1"
                    >
                      <X className="w-3.5 h-3.5" />
                      <span>Cancel</span>
                    </button>
                  </div>
                )}
              </div>
            ))}
          </div>
        </div>
      )}

      {loading && (
        <div className="py-10 text-center text-slate-400 flex items-center justify-center space-x-2">
          <RefreshCw className="w-5 h-5 animate-spin" />
          <span className="text-xs font-semibold">Computing verified insights...</span>
        </div>
      )}

      {/* SUB-TAB 1: INDICATOR ADVISOR */}
      {subTab === 'advisor' && advice && (
        <div className="bg-white dark:bg-slate-800 p-6 rounded-3xl border border-slate-200 dark:border-slate-700 shadow-sm space-y-5">
          <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 pb-4 border-b border-slate-100 dark:border-slate-700">
            <div className="flex items-center space-x-3">
              <label className="text-xs font-bold text-slate-600 dark:text-slate-300">Select Indicator:</label>
              <select
                value={selectedIndicator}
                onChange={(e) => setSelectedIndicator(e.target.value)}
                className="px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-900 text-xs font-bold"
              >
                {indicatorCodes.map((c) => (
                  <option key={c} value={c}>{c}</option>
                ))}
              </select>
              <span className={`px-2.5 py-1 rounded-full text-xs font-black ${
                advice.gap_tier === 'A' ? 'bg-rose-100 text-rose-800'
                : advice.gap_tier === 'B' ? 'bg-amber-100 text-amber-800'
                : 'bg-emerald-100 text-emerald-800'
              }`}>
                Tier {advice.gap_tier} ({advice.achievement_percentage}%)
              </span>
            </div>

            {isOfficerOrAdmin && (
              <button
                onClick={handleProposeTasksFromAdvisor}
                className="px-4 py-2.5 rounded-xl bg-jjm-600 hover:bg-jjm-700 text-white text-xs font-bold flex items-center space-x-2 shadow-sm"
              >
                <ListTodo className="w-4 h-4" />
                <span>Create tasks from this plan</span>
              </button>
            )}
          </div>

          <div className="p-4 rounded-2xl bg-indigo-50/70 dark:bg-indigo-950/30 border border-indigo-200 dark:border-indigo-900">
            <span className="inline-block text-[10px] font-black uppercase tracking-wider px-2 py-0.5 rounded bg-indigo-600 text-white mb-1.5">
              {advice.label} • Confidence: {advice.confidence}
            </span>
            <p className="text-sm font-semibold text-slate-800 dark:text-slate-100">{advice.summary}</p>
            <div className="mt-2 flex flex-wrap gap-1.5">
              {advice.data_used.map((d, idx) => (
                <span key={idx} className="text-[11px] font-mono px-2 py-0.5 rounded bg-white dark:bg-slate-800 border border-slate-200 dark:border-slate-700 text-slate-600 dark:text-slate-300">
                  Data used: {d}
                </span>
              ))}
            </div>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-2 gap-5">
            <div>
              <h4 className="text-xs font-black uppercase text-slate-500 mb-2">Common Causes</h4>
              <ul className="list-disc pl-5 space-y-1.5 text-xs text-slate-700 dark:text-slate-300">
                {advice.causes.map((c, i) => <li key={i}>{c}</li>)}
              </ul>
              <h4 className="text-xs font-black uppercase text-slate-500 mt-4 mb-2">Funding Routes</h4>
              <ul className="list-disc pl-5 space-y-1.5 text-xs text-emerald-700 dark:text-emerald-300 font-semibold">
                {advice.funding_routes.map((f, i) => <li key={i}>{f}</li>)}
              </ul>
            </div>

            <div>
              <h4 className="text-xs font-black uppercase text-slate-500 mb-2">Recommended Actions</h4>
              <div className="space-y-2.5">
                {advice.actions.map((a, i) => (
                  <div key={i} className="p-3 rounded-xl bg-slate-50 dark:bg-slate-900/50 border border-slate-200 dark:border-slate-700 text-xs">
                    <div className="font-bold text-slate-900 dark:text-white">{a.title}</div>
                    <div className="text-[11px] text-slate-500 mt-1">
                      Owner: <strong>{a.owner_role}</strong> • Due in: <strong>{a.due_in_days} days</strong>
                    </div>
                  </div>
                ))}
              </div>
              <h4 className="text-xs font-black uppercase text-slate-500 mt-4 mb-2">Risks</h4>
              <ul className="list-disc pl-5 space-y-1 text-xs text-rose-700 dark:text-rose-300">
                {advice.risks.map((r, i) => <li key={i}>{r}</li>)}
              </ul>
            </div>
          </div>
        </div>
      )}

      {/* SUB-TAB 2: RAINWATER HARVESTING PLANNER */}
      {subTab === 'rwh' && rwhPlan && (
        <div className="space-y-5">
          {rwhPlan.water_level_trends?.raise_recharge_priority && (
            <div className="p-4 rounded-2xl bg-rose-50 dark:bg-rose-950/30 border border-rose-200 dark:border-rose-800 flex items-start space-x-3 text-xs text-rose-800 dark:text-rose-200">
              <TrendingDown className="w-5 h-5 shrink-0 text-rose-600" />
              <div>
                <strong>Groundwater Recharge Priority Raised:</strong> Falling water levels detected in monitored source(s). Recharge pits & percolation shafts are ranked ahead of closed storage tanks.
              </div>
            </div>
          )}

          <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
            <div className="p-5 rounded-2xl bg-white dark:bg-slate-800 border border-slate-200 dark:border-slate-700">
              <div className="text-xs text-slate-500">Annual Rainfall Baseline</div>
              <div className="text-2xl font-black text-jjm-600 dark:text-sky-400 mt-1">{rwhPlan.annual_rainfall_mm} mm</div>
              <div className="text-[11px] text-slate-500 mt-1">{rwhPlan.rainfall_source_note}</div>
            </div>
            <div className="p-5 rounded-2xl bg-white dark:bg-slate-800 border border-slate-200 dark:border-slate-700">
              <div className="text-xs text-slate-500">Current Public Building RWH</div>
              <div className="text-2xl font-black text-slate-900 dark:text-white mt-1">
                {rwhPlan.projected_ind_03_impact?.current_ratio} ({rwhPlan.projected_ind_03_impact?.current_percentage}%)
              </div>
              <div className="text-[11px] text-slate-500 mt-1">{rwhPlan.buildings_needing_rwh} building(s) pending</div>
            </div>
            <div className="p-5 rounded-2xl bg-white dark:bg-slate-800 border border-slate-200 dark:border-slate-700">
              <div className="text-xs text-slate-500">Projected IND_03 After Top Upgrades</div>
              <div className="text-2xl font-black text-emerald-600 dark:text-emerald-400 mt-1">
                {rwhPlan.projected_ind_03_impact?.projected_ratio} ({rwhPlan.projected_ind_03_impact?.projected_percentage}%)
              </div>
              <div className="text-[11px] text-emerald-600 mt-1">+{rwhPlan.projected_ind_03_impact?.percentage_gain}% projected lift</div>
            </div>
          </div>

          <div className="bg-white dark:bg-slate-800 p-6 rounded-3xl border border-slate-200 dark:border-slate-700 shadow-sm overflow-x-auto">
            <div className="flex items-center justify-between mb-3">
              <h3 className="text-base font-black text-slate-900 dark:text-white">Public Buildings Ranked by Harvestable Litres per Rupee</h3>
              <span className="text-[11px] font-semibold text-amber-700 dark:text-amber-300">{rwhPlan.cost_disclaimer}</span>
            </div>
            <table className="w-full text-left text-xs">
              <thead className="bg-slate-100 dark:bg-slate-900 text-slate-600 dark:text-slate-300">
                <tr>
                  <th className="p-3 rounded-l-xl">Building</th>
                  <th className="p-3">Roof (m²)</th>
                  <th className="p-3">Existing RWH</th>
                  <th className="p-3">Harvestable / Yr</th>
                  <th className="p-3">Recommended Structure</th>
                  <th className="p-3">Cost Range</th>
                  <th className="p-3 rounded-r-xl">Litres / ₹</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100 dark:divide-slate-700">
                {rwhPlan.ranked_buildings?.map((b) => (
                  <tr key={b.building_code} className={!b.has_existing_rwh ? 'bg-amber-50/40 dark:bg-amber-950/10' : ''}>
                    <td className="p-3 font-bold text-slate-900 dark:text-white">
                      {b.name}
                      <div className="text-[10px] font-mono text-slate-400">{b.building_code} • Ward {b.ward_no}</div>
                    </td>
                    <td className="p-3">{b.roof_area_sqm} ({b.runoff_coefficient})</td>
                    <td className="p-3">
                      <span className={`px-2 py-0.5 rounded-full font-bold text-[10px] ${
                        b.has_existing_rwh ? 'bg-emerald-100 text-emerald-800' : 'bg-rose-100 text-rose-800'
                      }`}>
                        {b.has_existing_rwh ? 'Installed' : 'Needs RWH'}
                      </span>
                    </td>
                    <td className="p-3 font-mono font-bold text-jjm-700 dark:text-sky-400">
                      {Number(b.harvestable_litres_per_year).toLocaleString()} L
                    </td>
                    <td className="p-3">
                      <div className="font-semibold">{b.recommended_structure_label}</div>
                      <div className="text-[10px] text-slate-500">{b.recommendation_reason}</div>
                    </td>
                    <td className="p-3 text-[11px]">{b.cost_label}</td>
                    <td className="p-3 font-mono font-black text-emerald-600">{b.litres_per_rupee} L/₹</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {/* SUB-TAB 3: 90-DAY IMPLEMENTATION PLAN */}
      {subTab === 'plan90' && plan90 && (
        <div className="bg-white dark:bg-slate-800 p-6 rounded-3xl border border-slate-200 dark:border-slate-700 shadow-sm space-y-4">
          <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 pb-3 border-b border-slate-100 dark:border-slate-700">
            <div>
              <h3 className="text-base font-black text-slate-900 dark:text-white">
                90-Day PAI Theme 4 Implementation Plan ({plan90.milestones?.length || 0} Weekly Milestones)
              </h3>
              <p className="text-xs text-slate-500">
                {plan90.label} • Combines top Priority A/B gaps with owners, resources, dependencies & funding routes.
              </p>
            </div>
            <a
              href={`${API_BASE}/insights/implementation-plan/pdf`}
              target="_blank"
              rel="noreferrer"
              className="px-4 py-2 rounded-xl bg-rose-600 hover:bg-rose-700 text-white text-xs font-bold flex items-center space-x-1.5 shrink-0"
            >
              <FileText className="w-4 h-4" />
              <span>Export 90-Day Plan PDF</span>
            </a>
          </div>

          <div className="space-y-3">
            {plan90.milestones?.map((ms) => (
              <div key={ms.milestone_id} className="p-4 rounded-2xl bg-slate-50 dark:bg-slate-900/50 border border-slate-200 dark:border-slate-700 flex flex-col md:flex-row md:items-center justify-between gap-3">
                <div className="space-y-1">
                  <div className="flex items-center space-x-2">
                    <span className="px-2 py-0.5 rounded bg-jjm-100 text-jjm-800 font-bold text-[11px]">{ms.week_window}</span>
                    <span className="px-2 py-0.5 rounded bg-slate-200 dark:bg-slate-700 font-mono text-[11px]">{ms.indicator_code} (Tier {ms.gap_tier})</span>
                    <span className="text-[11px] text-slate-500">Due: {ms.due_date}</span>
                  </div>
                  <div className="font-bold text-sm text-slate-900 dark:text-white">{ms.title}</div>
                  <div className="text-xs text-slate-500">
                    Owner: <strong>{ms.owner_role}</strong> • Resources: {ms.resources} • Dependency: {ms.dependencies}
                  </div>
                  <div className="text-[11px] text-emerald-700 dark:text-emerald-400 font-semibold">{ms.funding_route}</div>
                </div>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}

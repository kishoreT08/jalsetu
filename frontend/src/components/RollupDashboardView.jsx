import React, { useState, useEffect, useCallback } from 'react';
import axios from 'axios';
import { useTranslation } from 'react-i18next';
import { useAuth } from '../context/AuthContext';
import { API_BASE } from '../config';
import {
  Building2, Layers, Shield, AlertTriangle, Clock, RefreshCw, Download,
  FileSpreadsheet, Search, ChevronRight, ArrowUpDown, ExternalLink, TrendingUp,
  CheckCircle2, HelpCircle
} from 'lucide-react';

const IND_CODES = [
  'IND_01', 'IND_02', 'IND_03', 'IND_04', 'IND_05',
  'IND_06', 'IND_07', 'IND_08', 'IND_09', 'IND_10',
];

function TrendChart({ series, t }) {
  if (!series || series.length === 0) {
    return (
      <div className="h-44 flex items-center justify-center text-xs text-slate-400">
        {t('rollup.noTrendData')}
      </div>
    );
  }

  const width = 460;
  const height = 160;
  const padX = 36;
  const padY = 20;
  const plotW = width - padX * 2;
  const plotH = height - padY * 2;

  const scores = series.map((s) => (s.avg_composite_score != null ? Number(s.avg_composite_score) : 0));
  const maxVal = 100;
  const minVal = Math.max(0, Math.floor((Math.min(...scores) - 10) / 10) * 10);
  const span = Math.max(10, maxVal - minVal);

  const points = series.map((s, idx) => {
    const x = series.length === 1 ? padX + plotW / 2 : padX + (idx / (series.length - 1)) * plotW;
    const val = s.avg_composite_score != null ? Number(s.avg_composite_score) : 0;
    const y = padY + plotH - ((val - minVal) / span) * plotH;
    return { x, y, val, label: s.period_month, gps: s.reporting_gps };
  });

  const polylinePts = points.map((p) => `${p.x.toFixed(1)},${p.y.toFixed(1)}`).join(' ');
  const areaPts = `${points[0].x.toFixed(1)},${(padY + plotH).toFixed(1)} ${polylinePts} ${points[points.length - 1].x.toFixed(1)},${(padY + plotH).toFixed(1)}`;

  return (
    <div className="w-full overflow-x-auto">
      <svg viewBox={`0 0 ${width} ${height}`} className="w-full h-44 select-none" role="img" aria-label={t('rollup.trendTitle')}>
        <defs>
          <linearGradient id="rollupTrendGrad" x1="0" y1="0" x2="0" y2="1">
            <stop offset="0%" stopColor="#0284c7" stopOpacity="0.28" />
            <stop offset="100%" stopColor="#0284c7" stopOpacity="0.02" />
          </linearGradient>
        </defs>
        {[0, 0.5, 1].map((frac, i) => {
          const y = padY + plotH * (1 - frac);
          const v = Math.round(minVal + span * frac);
          return (
            <g key={i}>
              <line x1={padX} y1={y} x2={width - padX} y2={y} stroke="#cbd5e1" strokeDasharray="3 3" strokeOpacity="0.5" />
              <text x={padX - 6} y={y + 3} textAnchor="end" fontSize="9" fill="#64748b">{v}</text>
            </g>
          );
        })}
        <polygon points={areaPts} fill="url(#rollupTrendGrad)" />
        <polyline fill="none" stroke="#0284c7" strokeWidth="2.5" strokeLinejoin="round" strokeLinecap="round" points={polylinePts} />
        {points.map((p, i) => (
          <g key={i}>
            <circle cx={p.x} cy={p.y} r="4" fill="#0d9488" stroke="#ffffff" strokeWidth="1.5" />
            <text x={p.x} y={p.y - 8} textAnchor="middle" fontSize="9" fontWeight="bold" fill="#0f172a" className="dark:fill-slate-100">
              {p.val.toFixed(1)}
            </text>
            <text x={p.x} y={height - 4} textAnchor="middle" fontSize="9" fill="#64748b">
              {p.label}
            </text>
          </g>
        ))}
      </svg>
    </div>
  );
}

export default function RollupDashboardView() {
  const { t, i18n } = useTranslation();
  const { token, navigateToPublicGp } = useAuth();

  const [targetScope, setTargetScope] = useState({ level: null, id: null });
  const [page, setPage] = useState(1);
  const [pageSize, setPageSize] = useState(25);
  const [search, setSearch] = useState('');
  const [filterStatus, setFilterStatus] = useState('all');
  const [sortBy, setSortBy] = useState('score_desc');
  const [staleDays, setStaleDays] = useState(30);

  const [dashboard, setDashboard] = useState(null);
  const [trends, setTrends] = useState([]);
  const [regRequests, setRegRequests] = useState([]);
  const [loading, setLoading] = useState(true);
  const [refreshing, setRefreshing] = useState(false);
  const [errorMsg, setErrorMsg] = useState('');

  const fetchRollupData = useCallback(async () => {
    if (!token) return;
    try {
      setLoading(true);
      setErrorMsg('');
      const params = {
        page,
        page_size: pageSize,
        filter_status: filterStatus,
        sort_by: sortBy,
        stale_days: staleDays,
      };
      if (targetScope.level) params.target_level = targetScope.level;
      if (targetScope.id !== null && targetScope.id !== undefined) params.target_id = targetScope.id;
      if (search.trim()) params.search = search.trim();

      const trendParams = {};
      if (targetScope.level) trendParams.target_level = targetScope.level;
      if (targetScope.id !== null && targetScope.id !== undefined) trendParams.target_id = targetScope.id;

      const headers = { Authorization: `Bearer ${token}` };
      const [dashRes, trendRes, reqRes] = await Promise.all([
        axios.get(`${API_BASE}/rollup/dashboard`, { params, headers }),
        axios.get(`${API_BASE}/rollup/trends`, { params: trendParams, headers }),
        axios.get(`${API_BASE}/onboarding/requests`, { headers }).catch(() => ({ data: [] })),
      ]);
      setDashboard(dashRes.data);
      setTrends(trendRes.data?.series || []);
      setRegRequests(reqRes.data || []);
    } catch (err) {
      setErrorMsg(err.response?.data?.detail || 'Failed to load roll-up dashboard.');
    } finally {
      setLoading(false);
    }
  }, [token, targetScope, page, pageSize, search, filterStatus, sortBy, staleDays]);

  const handleDecision = async (reqId, action) => {
    try {
      await axios.post(
        `${API_BASE}/onboarding/requests/${reqId}/decision`,
        { action, review_notes: `Reviewed via Oversight Console (${action})` },
        { headers: { Authorization: `Bearer ${token}` } }
      );
      await fetchRollupData();
    } catch (err) {
      setErrorMsg(err.response?.data?.detail || `Failed to ${action} registration.`);
    }
  };

  useEffect(() => {
    fetchRollupData();
  }, [fetchRollupData]);

  const handleManualRefresh = async () => {
    try {
      setRefreshing(true);
      await axios.post(
        `${API_BASE}/rollup/refresh`,
        null,
        { params: { stale_days: staleDays }, headers: { Authorization: `Bearer ${token}` } }
      );
      await fetchRollupData();
    } catch (err) {
      setErrorMsg(err.response?.data?.detail || 'Refresh failed.');
    } finally {
      setRefreshing(false);
    }
  };

  const handleExport = async (kind) => {
    try {
      const params = { filter_status: filterStatus, stale_days: staleDays };
      if (targetScope.level) params.target_level = targetScope.level;
      if (targetScope.id !== null && targetScope.id !== undefined) params.target_id = targetScope.id;

      const res = await axios.get(`${API_BASE}/rollup/export/${kind}`, {
        params,
        headers: { Authorization: `Bearer ${token}` },
        responseType: 'blob',
      });
      const url = window.URL.createObjectURL(new Blob([res.data]));
      const link = document.createElement('a');
      link.href = url;
      link.setAttribute('download', `JalSetu_Theme4_Rollup.${kind === 'excel' ? 'xlsx' : 'pdf'}`);
      document.body.appendChild(link);
      link.click();
      link.remove();
      window.URL.revokeObjectURL(url);
    } catch (err) {
      setErrorMsg(`Failed to export ${kind.toUpperCase()} report.`);
    }
  };

  const drillToUnit = (level, id) => {
    setTargetScope({ level, id });
    setPage(1);
  };

  const tierCellClass = (tier) => {
    if (tier === 'A') return 'bg-rose-100 text-rose-800 border-rose-300 dark:bg-rose-950/60 dark:text-rose-200 dark:border-rose-800';
    if (tier === 'B') return 'bg-amber-100 text-amber-800 border-amber-300 dark:bg-amber-950/60 dark:text-amber-200 dark:border-amber-800';
    if (tier === 'C') return 'bg-emerald-100 text-emerald-800 border-emerald-300 dark:bg-emerald-950/60 dark:text-emerald-200 dark:border-emerald-800';
    return 'bg-slate-100 text-slate-400 border-dashed border-slate-300 dark:bg-slate-900 dark:text-slate-500 dark:border-slate-700';
  };

  const localizeIndicatorName = (ind) => {
    if (i18n.language === 'ta' && ind.name_ta) return ind.name_ta;
    if (i18n.language === 'hi' && ind.name_hi) return ind.name_hi;
    return ind.name;
  };

  if (loading && !dashboard) {
    return (
      <div className="p-12 text-center text-slate-400 text-sm">
        {t('rollup.loading')}
      </div>
    );
  }

  const scope = dashboard?.scope || {};
  const breadcrumbs = dashboard?.breadcrumbs || [];
  const childUnits = dashboard?.child_units || [];
  const weakest = dashboard?.weakest_indicators || [];
  const gps = dashboard?.gps || [];
  const pagination = dashboard?.pagination || { page: 1, total_pages: 1, total_items: 0 };

  return (
    <div className="space-y-6" data-testid="rollup-dashboard">
      {/* Header & Strict Read-Only Privacy Notice */}
      <div className="bg-gradient-to-r from-jjm-900 via-jjm-800 to-water-dark rounded-3xl p-5 sm:p-6 text-white shadow-xl">
        <div className="flex flex-col lg:flex-row lg:items-center justify-between gap-4">
          <div>
            <div className="flex flex-wrap items-center gap-2 text-xs">
              <span className="inline-flex items-center space-x-1 px-2.5 py-0.5 rounded-full bg-white/15 font-bold uppercase tracking-wider">
                <Layers className="w-3.5 h-3.5" />
                <span>{scope.scope_level} {t('rollup.oversightBadge')}</span>
              </span>
              <span className="inline-flex items-center space-x-1 px-2.5 py-0.5 rounded-full bg-emerald-400/20 text-emerald-200 font-bold">
                <Shield className="w-3.5 h-3.5" />
                <span>{t('rollup.privacyModeBanner')}</span>
              </span>
            </div>

            <h1 className="text-2xl sm:text-3xl font-black mt-2">
              {scope.scope_name || t('rollup.title')}
            </h1>

            {/* Scope Drill Breadcrumbs */}
            {breadcrumbs.length > 0 && (
              <div className="flex flex-wrap items-center gap-1.5 mt-2 text-xs text-sky-200">
                {breadcrumbs.map((b, idx) => (
                  <React.Fragment key={`${b.level}-${b.id}`}>
                    {idx > 0 && <ChevronRight className="w-3.5 h-3.5 opacity-60" />}
                    <button
                      type="button"
                      onClick={() => drillToUnit(b.level, b.id)}
                      className={`px-2 py-0.5 rounded-lg transition-colors ${
                        idx === breadcrumbs.length - 1
                          ? 'bg-white/20 text-white font-bold'
                          : 'hover:bg-white/10 underline'
                      }`}
                    >
                      {b.name}
                    </button>
                  </React.Fragment>
                ))}
              </div>
            )}
          </div>

          {/* Action Buttons: Refresh, Export Excel, Export PDF */}
          <div className="flex flex-wrap items-center gap-2">
            <button
              type="button"
              onClick={handleManualRefresh}
              disabled={refreshing}
              data-testid="rollup-refresh-btn"
              className="px-3 py-2 rounded-xl bg-white/15 hover:bg-white/25 text-xs font-bold inline-flex items-center space-x-1.5 border border-white/20 disabled:opacity-50"
            >
              <RefreshCw className={`w-3.5 h-3.5 ${refreshing ? 'animate-spin' : ''}`} />
              <span>{t('rollup.refresh')}</span>
            </button>
            <button
              type="button"
              onClick={() => handleExport('excel')}
              data-testid="rollup-export-excel"
              className="px-3 py-2 rounded-xl bg-emerald-500 hover:bg-emerald-600 text-slate-950 text-xs font-bold inline-flex items-center space-x-1.5 shadow-md"
            >
              <FileSpreadsheet className="w-3.5 h-3.5" />
              <span>{t('rollup.exportExcel')}</span>
            </button>
            <button
              type="button"
              onClick={() => handleExport('pdf')}
              data-testid="rollup-export-pdf"
              className="px-3 py-2 rounded-xl bg-amber-400 hover:bg-amber-500 text-slate-950 text-xs font-bold inline-flex items-center space-x-1.5 shadow-md"
            >
              <Download className="w-3.5 h-3.5" />
              <span>{t('rollup.exportPdf')}</span>
            </button>
          </div>
        </div>
      </div>

      {errorMsg && (
        <div className="p-3 rounded-2xl bg-rose-50 dark:bg-rose-950/40 border border-rose-200 dark:border-rose-800 text-xs text-rose-700 dark:text-rose-300 font-semibold">
          {errorMsg}
        </div>
      )}

      {/* Executive KPI Cards */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        <div className="p-4 rounded-2xl bg-white dark:bg-slate-800 border border-slate-200 dark:border-slate-700 shadow-sm">
          <div className="text-xs font-bold text-slate-500 dark:text-slate-400">{t('rollup.avgScoreLabel')}</div>
          <div className="text-3xl font-black text-jjm-700 dark:text-sky-400 mt-1" data-testid="rollup-avg-score">
            {scope.avg_composite_score != null ? scope.avg_composite_score.toFixed(1) : t('rollup.noData')}
          </div>
          <div className="text-[11px] text-slate-500 mt-1">
            {scope.reporting_gps || 0} / {scope.total_gps || 0} {t('rollup.reportingCount')}
          </div>
        </div>

        <div className="p-4 rounded-2xl bg-white dark:bg-slate-800 border border-slate-200 dark:border-slate-700 shadow-sm">
          <div className="text-xs font-bold text-slate-500 dark:text-slate-400">{t('rollup.completenessLabel')}</div>
          <div className="text-3xl font-black text-teal-600 dark:text-teal-400 mt-1">
            {(scope.avg_data_completeness_pct ?? 0).toFixed(1)}%
          </div>
          <div className="text-[11px] text-slate-500 mt-1">
            {scope.no_data_gps || 0} {t('rollup.noDataExcluded')}
          </div>
        </div>

        <button
          type="button"
          onClick={() => { setFilterStatus(filterStatus === 'priority_a_mandatory' ? 'all' : 'priority_a_mandatory'); setPage(1); }}
          className="text-left p-4 rounded-2xl bg-rose-50/70 dark:bg-rose-950/30 border border-rose-200 dark:border-rose-800 shadow-sm hover:ring-2 hover:ring-rose-400 transition-all"
        >
          <div className="flex items-center justify-between text-xs font-bold text-rose-700 dark:text-rose-300">
            <span>{t('rollup.mandatoryAlertsLabel')}</span>
            <AlertTriangle className="w-4 h-4" />
          </div>
          <div className="text-3xl font-black text-rose-700 dark:text-rose-300 mt-1" data-testid="rollup-mandatory-alerts">
            {scope.mandatory_alert_gps || 0}
          </div>
          <div className="text-[11px] text-rose-600 dark:text-rose-400 mt-1">
            {(scope.mandatory_indicators || []).join(', ')} ({t('rollup.priorityABadge')})
          </div>
        </button>

        <div className="p-4 rounded-2xl bg-amber-50/70 dark:bg-amber-950/30 border border-amber-200 dark:border-amber-800 shadow-sm">
          <div className="flex items-center justify-between text-xs font-bold text-amber-800 dark:text-amber-300">
            <span>{t('rollup.staleLabel')}</span>
            <Clock className="w-4 h-4" />
          </div>
          <div className="flex items-baseline justify-between mt-1">
            <span className="text-3xl font-black text-amber-700 dark:text-amber-300" data-testid="rollup-stale-count">
              {scope.stale_gps || 0}
            </span>
            <select
              aria-label={t('rollup.staleWindowLabel')}
              value={staleDays}
              onChange={(e) => { setStaleDays(Number(e.target.value)); setPage(1); }}
              className="px-2 py-1 rounded-lg bg-white dark:bg-slate-800 border border-amber-300 dark:border-amber-700 text-[11px] font-bold text-amber-900 dark:text-amber-200"
            >
              {[7, 15, 30, 60, 90].map((d) => (
                <option key={d} value={d}>&gt; {d} {t('rollup.daysUnit')}</option>
              ))}
            </select>
          </div>
          <div className="text-[11px] text-amber-700 dark:text-amber-400 mt-1">
            A: {scope.total_priority_a || 0} • B: {scope.total_priority_b || 0} • C: {scope.total_priority_c || 0}
          </div>
        </div>
      </div>

      {/* Sub-Units Roll-Up Cards (Block cards for District Officer; District cards for State Admin) */}
      {childUnits.length > 0 && (
        <div className="space-y-3">
          <h2 className="text-sm font-black uppercase tracking-wider text-slate-600 dark:text-slate-300 flex items-center space-x-2">
            <Building2 className="w-4 h-4 text-jjm-600" />
            <span>{t('rollup.subUnitsTitle')}</span>
          </h2>
          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
            {childUnits.map((cu) => (
              <button
                key={`${cu.scope_level}-${cu.scope_id}`}
                type="button"
                onClick={() => drillToUnit(cu.scope_level, cu.scope_id)}
                data-testid={`child-unit-${cu.scope_level}-${cu.scope_id}`}
                className="text-left p-4 rounded-2xl bg-white dark:bg-slate-800 border border-slate-200 dark:border-slate-700 hover:border-jjm-500 hover:shadow-md transition-all"
              >
                <div className="flex items-center justify-between">
                  <div>
                    <span className="text-[10px] font-bold uppercase text-jjm-600 dark:text-sky-400">{cu.scope_level}</span>
                    <h3 className="font-black text-base text-slate-900 dark:text-white">{cu.scope_name}</h3>
                  </div>
                  <div className="text-right">
                    <span className="text-2xl font-black text-jjm-700 dark:text-sky-300">
                      {cu.avg_composite_score != null ? cu.avg_composite_score.toFixed(1) : t('rollup.noData')}
                    </span>
                    <span className="block text-[10px] text-slate-400">{cu.reporting_gps}/{cu.total_gps} GPs</span>
                  </div>
                </div>
                <div className="mt-3 pt-2.5 border-t border-slate-100 dark:border-slate-700 flex items-center justify-between text-[11px] text-slate-500">
                  <span>{t('rollup.completenessShort')}: <strong>{cu.avg_data_completeness_pct}%</strong></span>
                  <span className={cu.mandatory_alert_gps > 0 ? 'text-rose-600 font-bold' : ''}>
                    {t('rollup.alertsShort')}: {cu.mandatory_alert_gps}
                  </span>
                </div>
              </button>
            ))}
          </div>
        </div>
      )}

      {/* Trend Over Time & Most Common Weak Indicators */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-5">
        <div className="p-5 rounded-2xl bg-white dark:bg-slate-800 border border-slate-200 dark:border-slate-700 shadow-sm">
          <div className="flex items-center justify-between mb-3">
            <h2 className="font-black text-sm text-slate-900 dark:text-white flex items-center space-x-2">
              <TrendingUp className="w-4 h-4 text-jjm-600" />
              <span>{t('rollup.trendTitle')}</span>
            </h2>
            <span className="text-[11px] text-slate-400">{t('rollup.reportingOnlyNote')}</span>
          </div>
          <TrendChart series={trends} t={t} />
        </div>

        <div className="p-5 rounded-2xl bg-white dark:bg-slate-800 border border-slate-200 dark:border-slate-700 shadow-sm">
          <h2 className="font-black text-sm text-slate-900 dark:text-white mb-3">
            {t('rollup.weakestIndicatorsTitle')}
          </h2>
          {weakest.length === 0 ? (
            <div className="py-10 text-center text-xs text-slate-400">{t('rollup.noData')}</div>
          ) : (
            <div className="space-y-2.5 max-h-48 overflow-y-auto pr-1">
              {weakest.slice(0, 6).map((wi) => (
                <div key={wi.code} className="space-y-1">
                  <div className="flex items-center justify-between text-xs">
                    <span className="font-bold text-slate-700 dark:text-slate-200 truncate pr-2">
                      <span className="font-mono text-jjm-600 dark:text-sky-400 mr-1.5">{wi.code}</span>
                      {localizeIndicatorName(wi)}
                      {wi.mandatory && (
                        <span className="ml-1.5 px-1.5 py-0.5 text-[9px] rounded bg-rose-100 text-rose-700 dark:bg-rose-900/50 dark:text-rose-200 font-black">
                          MANDATORY
                        </span>
                      )}
                    </span>
                    <span className="shrink-0 font-mono text-[11px] text-slate-500">
                      <strong className="text-rose-600">{wi.priority_a_count} A</strong> • {wi.avg_achievement_pct ?? '—'}%
                    </span>
                  </div>
                  <div className="w-full h-1.5 rounded-full bg-slate-100 dark:bg-slate-700 overflow-hidden">
                    <div
                      className={`h-full rounded-full ${
                        (wi.avg_achievement_pct || 0) < 60 ? 'bg-rose-500' : (wi.avg_achievement_pct || 0) < 85 ? 'bg-amber-500' : 'bg-emerald-500'
                      }`}
                      style={{ width: `${Math.min(100, Math.max(4, wi.avg_achievement_pct || 0))}%` }}
                    />
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>
      </div>

      {/* Filters, Search & Sort Bar */}
      <div className="p-4 rounded-2xl bg-white dark:bg-slate-800 border border-slate-200 dark:border-slate-700 flex flex-col md:flex-row md:items-center justify-between gap-3">
        <div className="flex flex-wrap items-center gap-2">
          <div className="relative">
            <Search className="w-3.5 h-3.5 text-slate-400 absolute left-3 top-1/2 -translate-y-1/2" />
            <input
              type="text"
              value={search}
              onChange={(e) => { setSearch(e.target.value); setPage(1); }}
              placeholder={t('rollup.searchPlaceholder')}
              data-testid="rollup-search-input"
              className="pl-8 pr-3 py-1.5 rounded-xl border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-900 text-xs focus:ring-2 focus:ring-jjm-500"
            />
          </div>

          {[
            { id: 'all', label: t('rollup.filterAll') },
            { id: 'priority_a_mandatory', label: t('rollup.filterMandatoryA') },
            { id: 'stale', label: t('rollup.filterStale') },
            { id: 'no_data', label: t('rollup.filterNoData') },
          ].map((f) => (
            <button
              key={f.id}
              type="button"
              onClick={() => { setFilterStatus(f.id); setPage(1); }}
              className={`px-3 py-1.5 rounded-xl text-xs font-bold border transition-all ${
                filterStatus === f.id
                  ? 'bg-jjm-600 text-white border-jjm-600'
                  : 'bg-slate-50 dark:bg-slate-900 text-slate-600 dark:text-slate-300 border-slate-200 dark:border-slate-700'
              }`}
            >
              {f.label}
            </button>
          ))}
        </div>

        <div className="flex items-center space-x-2 text-xs">
          <ArrowUpDown className="w-3.5 h-3.5 text-slate-400" />
          <select
            aria-label="Sort Gram Panchayats"
            value={sortBy}
            onChange={(e) => { setSortBy(e.target.value); setPage(1); }}
            className="px-2.5 py-1.5 rounded-xl border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-900 font-semibold"
          >
            <option value="score_desc">{t('rollup.sortScoreDesc')}</option>
            <option value="score_asc">{t('rollup.sortScoreAsc')}</option>
            <option value="completeness_desc">{t('rollup.sortCompleteness')}</option>
            <option value="priority_a_desc">{t('rollup.sortPriorityA')}</option>
            <option value="name_asc">{t('rollup.sortName')}</option>
          </select>
        </div>
      </div>

      {/* GP Scorecard & 10-Indicator Heatmap Table */}
      <div className="bg-white dark:bg-slate-800 rounded-2xl border border-slate-200 dark:border-slate-700 shadow-sm overflow-hidden">
        <div className="overflow-x-auto">
          <table className="w-full text-left border-collapse text-xs">
            <thead>
              <tr className="bg-slate-50 dark:bg-slate-900/70 border-b border-slate-200 dark:border-slate-700 text-[11px] font-black uppercase text-slate-500">
                <th className="py-3 px-3">{t('rollup.colRank')}</th>
                <th className="py-3 px-3">{t('rollup.colGp')}</th>
                <th className="py-3 px-3">{t('rollup.colScore')}</th>
                <th className="py-3 px-3">{t('rollup.colCompleteness')}</th>
                <th className="py-3 px-3">A / B / C</th>
                <th className="py-3 px-3">{t('rollup.colHeatmap')}</th>
                <th className="py-3 px-3">{t('rollup.colLastUpdated')}</th>
                <th className="py-3 px-3 text-right">{t('rollup.colAction')}</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100 dark:divide-slate-700/70">
              {gps.length === 0 ? (
                <tr>
                  <td colSpan="8" className="py-10 text-center text-slate-400">
                    {t('rollup.noMatchingGps')}
                  </td>
                </tr>
              ) : (
                gps.map((gp) => (
                  <tr
                    key={gp.gp_id}
                    data-testid={`rollup-gp-row-${gp.lgd_code}`}
                    className="hover:bg-slate-50/80 dark:hover:bg-slate-700/30 transition-colors"
                  >
                    <td className="py-3 px-3 font-black text-slate-700 dark:text-slate-200">
                      {gp.rank !== null && gp.rank !== undefined ? `#${gp.rank}` : '—'}
                    </td>
                    <td className="py-3 px-3">
                      <div className="font-bold text-slate-900 dark:text-white">{gp.name}</div>
                      <div className="text-[11px] text-slate-500 font-mono">
                        LGD {gp.lgd_code} • {gp.block_name}
                      </div>
                      <div className="flex flex-wrap gap-1 mt-1">
                        {!gp.has_data && (
                          <span className="inline-flex items-center space-x-1 px-1.5 py-0.5 rounded bg-slate-200 text-slate-700 dark:bg-slate-700 dark:text-slate-200 text-[10px] font-bold">
                            <HelpCircle className="w-3 h-3" />
                            <span>{t('rollup.noData')}</span>
                          </span>
                        )}
                        {gp.mandatory_priority_a_flag && (
                          <span className="inline-flex items-center space-x-1 px-1.5 py-0.5 rounded bg-rose-100 text-rose-700 dark:bg-rose-900/50 dark:text-rose-200 text-[10px] font-bold">
                            <AlertTriangle className="w-3 h-3" />
                            <span>{gp.mandatory_priority_a_codes.join(', ')}</span>
                          </span>
                        )}
                        {gp.is_stale && (
                          <span className="inline-flex items-center space-x-1 px-1.5 py-0.5 rounded bg-amber-100 text-amber-800 dark:bg-amber-900/50 dark:text-amber-200 text-[10px] font-bold">
                            <Clock className="w-3 h-3" />
                            <span>{t('rollup.staleBadge')}</span>
                          </span>
                        )}
                      </div>
                    </td>
                    <td className="py-3 px-3">
                      {gp.has_data && gp.composite_score !== null ? (
                        <span className="font-black text-sm text-jjm-700 dark:text-sky-300">
                          {gp.composite_score.toFixed(1)}
                        </span>
                      ) : (
                        <span className="px-2 py-0.5 rounded-full bg-slate-100 dark:bg-slate-700 text-slate-600 dark:text-slate-300 font-bold text-[11px]">
                          {t('rollup.noData')}
                        </span>
                      )}
                    </td>
                    <td className="py-3 px-3">
                      <div className="font-semibold">{gp.data_completeness_pct}%</div>
                      <div className="text-[10px] text-slate-400">{gp.indicators_reported}/10</div>
                    </td>
                    <td className="py-3 px-3 whitespace-nowrap">
                      <span className="px-1.5 py-0.5 rounded bg-rose-100 text-rose-800 font-bold mr-1">{gp.priority_a_count}</span>
                      <span className="px-1.5 py-0.5 rounded bg-amber-100 text-amber-800 font-bold mr-1">{gp.priority_b_count}</span>
                      <span className="px-1.5 py-0.5 rounded bg-emerald-100 text-emerald-800 font-bold">{gp.priority_c_count}</span>
                    </td>
                    <td className="py-3 px-3">
                      <div className="flex items-center gap-1">
                        {IND_CODES.map((code) => {
                          const st = gp.indicator_statuses?.[code] || { tier: 'NO_DATA', pct: null };
                          const lbl = st.tier === 'NO_DATA' ? '—' : st.tier;
                          return (
                            <span
                              key={code}
                              title={`${code}: ${st.pct != null ? `${st.pct}% (${st.tier})` : t('rollup.noData')}`}
                              className={`w-6 h-6 rounded-md border flex items-center justify-center text-[10px] font-black ${tierCellClass(st.tier)}`}
                            >
                              {lbl}
                            </span>
                          );
                        })}
                      </div>
                    </td>
                    <td className="py-3 px-3 text-slate-500 whitespace-nowrap">
                      {gp.last_updated_at ? gp.last_updated_at.slice(0, 10) : t('rollup.noData')}
                    </td>
                    <td className="py-3 px-3 text-right">
                      <button
                        type="button"
                        onClick={() => navigateToPublicGp(gp.lgd_code)}
                        data-testid={`drill-gp-${gp.lgd_code}`}
                        className="px-2.5 py-1.5 rounded-xl bg-sky-50 hover:bg-sky-100 text-jjm-700 dark:bg-sky-950/50 dark:text-sky-300 border border-sky-200 dark:border-sky-800 font-bold inline-flex items-center space-x-1"
                      >
                        <span>{t('rollup.openPublicPage')}</span>
                        <ExternalLink className="w-3 h-3" />
                      </button>
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>

        {/* Pagination Footer */}
        <div
          data-testid="rollup-pagination"
          className="px-4 py-3 border-t border-slate-100 dark:border-slate-700 flex flex-col sm:flex-row sm:items-center justify-between gap-2 text-xs text-slate-500"
        >
          <div>
            {t('rollup.showingPage')} <strong>{pagination.page}</strong> / <strong>{pagination.total_pages}</strong> ({pagination.total_items} GPs)
          </div>
          <div className="flex items-center space-x-2">
            <select
              aria-label="Rows per page"
              value={pageSize}
              onChange={(e) => { setPageSize(Number(e.target.value)); setPage(1); }}
              className="px-2 py-1 rounded-lg border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-900"
            >
              {[10, 25, 50, 100].map((s) => (
                <option key={s} value={s}>{s} / page</option>
              ))}
            </select>
            <button
              type="button"
              disabled={pagination.page <= 1}
              onClick={() => setPage((p) => Math.max(1, p - 1))}
              className="px-3 py-1 rounded-lg border border-slate-200 dark:border-slate-700 disabled:opacity-40 font-bold"
            >
              Prev
            </button>
            <button
              type="button"
              disabled={pagination.page >= pagination.total_pages}
              onClick={() => setPage((p) => p + 1)}
              className="px-3 py-1 rounded-lg border border-slate-200 dark:border-slate-700 disabled:opacity-40 font-bold"
            >
              Next
            </button>
          </div>
        </div>
      </div>

      {/* GP Onboarding Registration Approvals Queue */}
      <div
        data-testid="rollup-approvals-panel"
        className="p-5 rounded-2xl bg-white dark:bg-slate-800 border border-slate-200 dark:border-slate-700 shadow-sm space-y-3"
      >
        <div className="flex items-center justify-between">
          <h2 className="font-black text-sm text-slate-900 dark:text-white flex items-center space-x-2">
            <CheckCircle2 className="w-4 h-4 text-emerald-600" />
            <span>{t('onboarding.approvalsTitle')}</span>
          </h2>
          <span className="text-[11px] font-bold text-slate-500">
            {regRequests.filter((r) => r.status === 'pending').length} {t('onboarding.pendingCountLabel')}
          </span>
        </div>

        {regRequests.length === 0 ? (
          <div className="py-4 text-center text-xs text-slate-400">
            {t('onboarding.noRegRequests')}
          </div>
        ) : (
          <div className="divide-y divide-slate-100 dark:divide-slate-700 text-xs">
            {regRequests.map((req) => (
              <div
                key={req.id}
                data-testid={`reg-request-${req.lgd_code}`}
                className="py-3 flex flex-col sm:flex-row sm:items-center justify-between gap-2"
              >
                <div>
                  <div className="font-bold text-slate-900 dark:text-white">
                    {req.gp_name} <span className="font-mono text-jjm-600">({req.gp_code})</span> • LGD {req.lgd_code}
                  </div>
                  <div className="text-[11px] text-slate-500">
                    {req.block_name}, {req.district_name} • {req.officer_name} ({req.officer_phone}) •{' '}
                    <strong className="uppercase">{req.status}</strong>
                  </div>
                </div>
                <div className="flex items-center space-x-2">
                  {req.status !== 'approved' && (
                    <button
                      type="button"
                      onClick={() => handleDecision(req.id, 'approve')}
                      data-testid={`approve-gp-${req.lgd_code}`}
                      className="px-3 py-1.5 rounded-xl bg-emerald-600 hover:bg-emerald-700 text-white font-bold"
                    >
                      {t('onboarding.approveBtn')}
                    </button>
                  )}
                  {req.status === 'pending' && (
                    <button
                      type="button"
                      onClick={() => handleDecision(req.id, 'reject')}
                      data-testid={`reject-gp-${req.lgd_code}`}
                      className="px-3 py-1.5 rounded-xl bg-rose-50 hover:bg-rose-100 text-rose-700 border border-rose-200 font-bold"
                    >
                      {t('onboarding.rejectBtn')}
                    </button>
                  )}
                  {req.status === 'approved' && (
                    <button
                      type="button"
                      onClick={() => handleDecision(req.id, 'suspend')}
                      data-testid={`suspend-gp-${req.lgd_code}`}
                      className="px-3 py-1.5 rounded-xl bg-amber-50 hover:bg-amber-100 text-amber-800 border border-amber-200 font-bold"
                    >
                      {t('onboarding.suspendBtn')}
                    </button>
                  )}
                </div>
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}

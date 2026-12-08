import React, { useState, useEffect, useCallback } from 'react';
import axios from 'axios';
import { useTranslation } from 'react-i18next';
import { useAuth } from '../context/AuthContext';
import { API_BASE } from '../config';
import { 
  AlertOctagon, AlertTriangle, CheckCircle2, ArrowRight, 
  TrendingUp, Edit3, Camera, Target, Layers, ListTodo, Sparkles, RefreshCw, MessageSquare
} from 'lucide-react';

export default function PriorityGapsSection({ metrics, onOpenDataEntry, onOpenEvidence, onOpenCreateTask, onAskAI }) {
  const { t, i18n } = useTranslation();
  const { canEnterData, canEnterIndicatorData, canUploadEvidence, isOfficerOrAdmin, activeGp } = useAuth();
  
  const [selectedTier, setSelectedTier] = useState('ALL'); // 'ALL', 'A', 'B', 'C'
  const [adviceByCode, setAdviceByCode] = useState({});
  const [loadingByCode, setLoadingByCode] = useState({});
  const [expandedByCode, setExpandedByCode] = useState({});
  const [errorByCode, setErrorByCode] = useState({});

  const fetchAiSuggestion = useCallback(async (indicatorCode) => {
    if (!indicatorCode) return;
    setExpandedByCode((prev) => ({ ...prev, [indicatorCode]: true }));
    if (adviceByCode[indicatorCode]) return;
    setLoadingByCode((prev) => ({ ...prev, [indicatorCode]: true }));
    setErrorByCode((prev) => ({ ...prev, [indicatorCode]: '' }));
    try {
      const res = await axios.get(`${API_BASE}/insights/indicator-advisor/${indicatorCode}`);
      setAdviceByCode((prev) => ({ ...prev, [indicatorCode]: res.data }));
    } catch (err) {
      setErrorByCode((prev) => ({
        ...prev,
        [indicatorCode]: err?.response?.data?.detail || 'Could not load AI analysis for this indicator.',
      }));
    } finally {
      setLoadingByCode((prev) => ({ ...prev, [indicatorCode]: false }));
    }
  }, [adviceByCode]);

  // Clear cached GP-specific AI advice when active GP changes
  useEffect(() => {
    setAdviceByCode({});
    setExpandedByCode({});
    setErrorByCode({});
  }, [activeGp?.id]);

  const getMetricName = (m) => {
    if (!m) return '';
    if (i18n.language === 'ta') return m.name_ta || m.name_en;
    if (i18n.language === 'hi') return m.name_hi || m.name_en;
    return m.name_en;
  };

  // Categorize metrics into Priority A, B, C
  const classifiedMetrics = metrics.map(m => {
    const ach = m.achievement_percentage !== undefined ? m.achievement_percentage : (m.raw_value || 0);
    const isBool = m.indicator_type === 'boolean';
    
    let priorityTier = 'C';
    let priorityLabel = 'Priority C (Sustenance)';
    let urgencyBadge = 'bg-emerald-500 text-white';
    let actionNeeded = 'Maintain continuous surveillance, operational maintenance and bi-annual water testing.';
    
    if (isBool && !m.boolean_value) {
      priorityTier = 'A';
      priorityLabel = 'Priority A (Critical Action Gap)';
      urgencyBadge = 'bg-rose-600 text-white';
      actionNeeded = 'Statutory mandate pending: Formal Gram Sabha resolution or committee constitution required immediately.';
    } else if (ach < 60) {
      priorityTier = 'A';
      priorityLabel = 'Priority A (Critical Action Gap)';
      urgencyBadge = 'bg-rose-600 text-white';
      actionNeeded = 'Severe performance deficit: Allocate 15th FC tied funds or issue MGNREGS work orders to bridge gap.';
    } else if (ach < 85) {
      priorityTier = 'B';
      priorityLabel = 'Priority B (Improvement Gap)';
      urgencyBadge = 'bg-amber-500 text-white';
      actionNeeded = 'Medium-term target: Accelerate field execution to achieve universal 100% saturation.';
    }

    const gapDelta = Math.max(0, Math.round(100 - ach));

    return {
      ...m,
      achievement: ach,
      priorityTier,
      priorityLabel,
      urgencyBadge,
      actionNeeded,
      gapDelta
    };
  });

  const priorityACount = classifiedMetrics.filter(m => m.priorityTier === 'A').length;
  const priorityBCount = classifiedMetrics.filter(m => m.priorityTier === 'B').length;
  const priorityCCount = classifiedMetrics.filter(m => m.priorityTier === 'C').length;

  const filteredMetrics = selectedTier === 'ALL'
    ? classifiedMetrics
    : classifiedMetrics.filter(m => m.priorityTier === selectedTier);

  // Automatically analyze Priority A & B problem gaps on load so villagers/officers see suggestions immediately
  useEffect(() => {
    const gapCodes = classifiedMetrics
      .filter((m) => m.priorityTier === 'A' || m.priorityTier === 'B')
      .slice(0, 4)
      .map((m) => m.indicator_code);
    gapCodes.forEach((code) => {
      if (!adviceByCode[code] && !loadingByCode[code]) {
        fetchAiSuggestion(code);
      }
    });
  }, [metrics, activeGp?.id]);

  const toggleAdvicePanel = (indicatorCode) => {
    if (expandedByCode[indicatorCode]) {
      setExpandedByCode((prev) => ({ ...prev, [indicatorCode]: false }));
    } else {
      fetchAiSuggestion(indicatorCode);
    }
  };

  return (
    <div className="space-y-6 animate-fade-in">
      
      {/* Overview Banner */}
      <div className="bg-white dark:bg-slate-800 rounded-3xl p-6 sm:p-7 border border-slate-200 dark:border-slate-700 shadow-sm">
        <div className="flex flex-col md:flex-row md:items-center justify-between gap-4">
          <div>
            <div className="flex items-center space-x-2 text-jjm-600 dark:text-sky-400 font-bold text-xs uppercase tracking-wider mb-1">
              <Layers className="w-4 h-4" />
              <span>PAI Theme 4 Gap Prioritization Matrix</span>
            </div>
            <h3 className="text-xl font-black text-slate-900 dark:text-white">
              {t('priorityGapsTitle')}
            </h3>
            <p className="text-xs text-slate-500 dark:text-slate-400 mt-1 max-w-2xl">
              Indicators are systematically classified into A/B/C action tiers to guide Gram Panchayat budget allocation and field worker interventions.
            </p>
          </div>

          {/* Quick Filter Pill Buttons */}
          <div className="flex flex-wrap items-center gap-2">
            <button
              onClick={() => setSelectedTier('ALL')}
              className={`px-3.5 py-2 rounded-xl text-xs font-bold transition-all ${
                selectedTier === 'ALL'
                  ? 'bg-jjm-600 text-white shadow-sm'
                  : 'bg-slate-100 dark:bg-slate-700 text-slate-600 dark:text-slate-300 hover:bg-slate-200'
              }`}
            >
              All (10)
            </button>
            <button
              onClick={() => setSelectedTier('A')}
              className={`flex items-center space-x-1.5 px-3.5 py-2 rounded-xl text-xs font-bold transition-all ${
                selectedTier === 'A'
                  ? 'bg-rose-600 text-white shadow-sm'
                  : 'bg-rose-50 dark:bg-rose-950/40 text-rose-700 dark:text-rose-300 border border-rose-200 dark:border-rose-800'
              }`}
            >
              <AlertOctagon className="w-3.5 h-3.5" />
              <span>Priority A ({priorityACount})</span>
            </button>
            <button
              onClick={() => setSelectedTier('B')}
              className={`flex items-center space-x-1.5 px-3.5 py-2 rounded-xl text-xs font-bold transition-all ${
                selectedTier === 'B'
                  ? 'bg-amber-600 text-white shadow-sm'
                  : 'bg-amber-50 dark:bg-amber-950/40 text-amber-700 dark:text-amber-300 border border-amber-200 dark:border-amber-800'
              }`}
            >
              <AlertTriangle className="w-3.5 h-3.5" />
              <span>Priority B ({priorityBCount})</span>
            </button>
            <button
              onClick={() => setSelectedTier('C')}
              className={`flex items-center space-x-1.5 px-3.5 py-2 rounded-xl text-xs font-bold transition-all ${
                selectedTier === 'C'
                  ? 'bg-emerald-600 text-white shadow-sm'
                  : 'bg-emerald-50 dark:bg-emerald-950/40 text-emerald-700 dark:text-emerald-300 border border-emerald-200 dark:border-emerald-800'
              }`}
            >
              <CheckCircle2 className="w-3.5 h-3.5" />
              <span>Priority C ({priorityCCount})</span>
            </button>
          </div>
        </div>

        {/* Priority Tier Explainer Badges */}
        <div className="grid grid-cols-1 sm:grid-cols-3 gap-3 mt-6 pt-5 border-t border-slate-100 dark:border-slate-700/60">
          <div className="p-3 bg-rose-50/70 dark:bg-rose-950/30 rounded-2xl border border-rose-100 dark:border-rose-900/40">
            <div className="flex items-center space-x-2 text-rose-700 dark:text-rose-300 font-bold text-xs">
              <span className="w-2.5 h-2.5 rounded-full bg-rose-600 animate-pulse" />
              <span>Priority A: Critical Action Needed</span>
            </div>
            <p className="text-[11px] text-rose-600 dark:text-rose-400 mt-1">
              {t('priorityADesc')}
            </p>
          </div>

          <div className="p-3 bg-amber-50/70 dark:bg-amber-950/30 rounded-2xl border border-amber-100 dark:border-amber-900/40">
            <div className="flex items-center space-x-2 text-amber-700 dark:text-amber-300 font-bold text-xs">
              <span className="w-2.5 h-2.5 rounded-full bg-amber-500" />
              <span>Priority B: Improvement Gap</span>
            </div>
            <p className="text-[11px] text-amber-600 dark:text-amber-400 mt-1">
              {t('priorityBDesc')}
            </p>
          </div>

          <div className="p-3 bg-emerald-50/70 dark:bg-emerald-950/30 rounded-2xl border border-emerald-100 dark:border-emerald-900/40">
            <div className="flex items-center space-x-2 text-emerald-700 dark:text-emerald-300 font-bold text-xs">
              <span className="w-2.5 h-2.5 rounded-full bg-emerald-500" />
              <span>Priority C: Sustenance on Track</span>
            </div>
            <p className="text-[11px] text-emerald-600 dark:text-emerald-400 mt-1">
              {t('priorityCDesc')}
            </p>
          </div>
        </div>
      </div>

      {/* List of Gap Cards */}
      <div className="grid grid-cols-1 gap-4">
        {filteredMetrics.map(item => {
          const isTierA = item.priorityTier === 'A';
          const isTierB = item.priorityTier === 'B';

          let borderTheme = isTierA 
            ? 'border-l-4 border-l-rose-500' 
            : isTierB 
            ? 'border-l-4 border-l-amber-500' 
            : 'border-l-4 border-l-emerald-500';

          return (
            <div
              key={item.id}
              className={`bg-white dark:bg-slate-800 rounded-2xl border border-slate-200 dark:border-slate-700 p-5 shadow-sm hover:shadow-md transition-all ${borderTheme}`}
            >
              <div className="flex flex-col lg:flex-row lg:items-center justify-between gap-4">
                
                {/* Left Column: Code, Name, Category */}
                <div className="space-y-1.5 flex-1 min-w-0">
                  <div className="flex flex-wrap items-center gap-1.5">
                    <span className="px-2 py-0.5 rounded-md bg-slate-100 dark:bg-slate-700 font-mono text-[11px] font-black text-slate-700 dark:text-slate-300">
                      {item.indicator_code}
                    </span>
                    <span className={`px-2 py-0.5 rounded-full text-[10px] font-bold ${item.urgencyBadge}`}>
                      {item.priorityLabel}
                    </span>
                    <span className="text-[11px] text-slate-400 uppercase font-bold tracking-wider">
                      {item.category}
                    </span>
                  </div>

                  <h4 className="text-sm font-black text-slate-900 dark:text-white">
                    #{item.indicator_number}. {getMetricName(item)}
                  </h4>

                  <p className="text-xs text-slate-600 dark:text-slate-300 font-medium">
                    <strong className="text-slate-700 dark:text-slate-200">Action Plan: </strong>
                    {item.actionNeeded}
                  </p>
                </div>

                {/* Middle Column: Current vs Gap Delta */}
                <div className="flex items-center space-x-6 px-4 py-3 bg-slate-50 dark:bg-slate-900/60 rounded-xl border border-slate-100 dark:border-slate-800 shrink-0">
                  <div>
                    <div className="text-[10px] font-bold uppercase text-slate-400">Current Score</div>
                    <div className="text-base font-black text-slate-900 dark:text-white">
                      {item.achievement}%
                    </div>
                  </div>

                  <div className="w-px h-8 bg-slate-200 dark:bg-slate-700" />

                  <div>
                    <div className="text-[10px] font-bold uppercase text-slate-400">Gap to Target</div>
                    <div className={`text-base font-black ${item.gapDelta > 0 ? 'text-rose-600 dark:text-rose-400' : 'text-emerald-600 dark:text-emerald-400'}`}>
                      {item.gapDelta > 0 ? `-${item.gapDelta}%` : 'Achieved ✓'}
                    </div>
                  </div>
                </div>

                {/* Right Column: 1-click Action Triggers */}
                <div className="flex flex-wrap items-center gap-2 shrink-0">
                  <button
                    type="button"
                    data-testid={`gap-ai-suggest-${item.indicator_code}`}
                    onClick={() => toggleAdvicePanel(item.indicator_code)}
                    className={`flex items-center space-x-1 px-3.5 py-2.5 font-bold text-xs rounded-xl border transition-colors ${
                      expandedByCode[item.indicator_code]
                        ? 'bg-teal-600 text-white border-teal-700 shadow-xs'
                        : 'bg-teal-50 hover:bg-teal-100 dark:bg-teal-950/40 dark:hover:bg-teal-900/50 text-teal-800 dark:text-teal-200 border-teal-200 dark:border-teal-800'
                    }`}
                    title="Analyze problem and view AI suggestions"
                  >
                    <Sparkles className="w-3.5 h-3.5" />
                    <span>{expandedByCode[item.indicator_code] ? 'Hide AI Suggestion' : 'AI Suggestion'}</span>
                  </button>

                  {canEnterIndicatorData && (
                    <button
                      onClick={() => onOpenDataEntry && onOpenDataEntry(item)}
                      className="flex items-center space-x-1 px-3.5 py-2.5 bg-jjm-50 hover:bg-jjm-100 dark:bg-sky-950/40 dark:hover:bg-sky-900/50 text-jjm-700 dark:text-sky-300 font-bold text-xs rounded-xl border border-jjm-200 dark:border-sky-800 transition-colors"
                      title="Enter field inspection data"
                    >
                      <Edit3 className="w-3.5 h-3.5" />
                      <span>{t('enterFieldData')}</span>
                    </button>
                  )}

                  {canUploadEvidence && (
                    <button
                      onClick={() => onOpenEvidence && onOpenEvidence(item)}
                      className="flex items-center space-x-1 px-3.5 py-2.5 bg-slate-100 hover:bg-slate-200 dark:bg-slate-700 dark:hover:bg-slate-600 text-slate-700 dark:text-slate-200 font-bold text-xs rounded-xl transition-colors"
                      title="Upload geotagged GPS photo evidence"
                    >
                      <Camera className="w-3.5 h-3.5" />
                      <span>Evidence</span>
                    </button>
                  )}

                  {onOpenCreateTask && (isOfficerOrAdmin || canEnterData) && (
                    <button
                      onClick={() => onOpenCreateTask(item)}
                      className="flex items-center space-x-1 px-3.5 py-2.5 bg-amber-50 hover:bg-amber-100 dark:bg-amber-950/40 dark:hover:bg-amber-900/50 text-amber-700 dark:text-amber-300 font-bold text-xs rounded-xl border border-amber-200 dark:border-amber-800 transition-colors"
                      title="Create Remedial Task for this Indicator Gap"
                    >
                      <ListTodo className="w-3.5 h-3.5" />
                      <span>Assign Task</span>
                    </button>
                  )}
                </div>

              </div>

              {/* Inline AI Problem Analysis & Suggestions Panel */}
              {expandedByCode[item.indicator_code] && (
                <div
                  data-testid={`gap-ai-panel-${item.indicator_code}`}
                  className="mt-4 pt-4 border-t border-slate-100 dark:border-slate-700/70"
                >
                  {loadingByCode[item.indicator_code] ? (
                    <div className="flex items-center space-x-2 text-xs font-semibold text-teal-700 dark:text-teal-300 py-2">
                      <RefreshCw className="w-4 h-4 animate-spin" />
                      <span>Analyzing problem metrics and generating AI suggestions...</span>
                    </div>
                  ) : errorByCode[item.indicator_code] ? (
                    <div className="p-3 rounded-xl bg-rose-50 dark:bg-rose-950/30 text-xs font-semibold text-rose-700 dark:text-rose-300">
                      {errorByCode[item.indicator_code]}
                    </div>
                  ) : adviceByCode[item.indicator_code] && (() => {
                    const adv = adviceByCode[item.indicator_code];
                    return (
                      <div className="p-4 rounded-2xl bg-indigo-50/60 dark:bg-indigo-950/25 border border-indigo-200/80 dark:border-indigo-800/60 space-y-3">
                        <div className="flex flex-wrap items-center justify-between gap-2">
                          <div className="flex items-center space-x-2">
                            <Sparkles className="w-4 h-4 text-teal-600 dark:text-teal-400" />
                            <span className="text-xs font-black uppercase tracking-wider text-indigo-800 dark:text-indigo-200">
                              AI Problem Analysis & Suggestions
                            </span>
                            <span className="text-[10px] font-bold px-2 py-0.5 rounded bg-indigo-600 text-white">
                              {adv.label || 'AI Advisory'} • Confidence: {adv.confidence || 'high'}
                            </span>
                          </div>
                          {onAskAI && (
                            <button
                              type="button"
                              onClick={() => onAskAI(item)}
                              className="inline-flex items-center space-x-1 px-2.5 py-1 rounded-lg bg-teal-600 hover:bg-teal-700 text-white text-[11px] font-bold"
                            >
                              <MessageSquare className="w-3 h-3" />
                              <span>Ask AI Follow-up</span>
                            </button>
                          )}
                        </div>

                        <p className="text-xs sm:text-sm font-semibold text-slate-800 dark:text-slate-100">
                          {adv.summary}
                        </p>

                        {adv.data_used?.length > 0 && (
                          <div className="flex flex-wrap gap-1.5">
                            {adv.data_used.map((d, idx) => (
                              <span
                                key={idx}
                                className="text-[11px] font-mono px-2 py-0.5 rounded bg-white dark:bg-slate-800 border border-slate-200 dark:border-slate-700 text-slate-600 dark:text-slate-300"
                              >
                                {d}
                              </span>
                            ))}
                          </div>
                        )}

                        <div className="grid grid-cols-1 md:grid-cols-2 gap-4 pt-1">
                          {adv.causes?.length > 0 && (
                            <div>
                              <div className="text-[11px] font-black uppercase text-slate-500 dark:text-slate-400 mb-1">
                                Likely Causes
                              </div>
                              <ul className="list-disc pl-4 space-y-1 text-xs text-slate-700 dark:text-slate-300">
                                {adv.causes.map((c, idx) => (
                                  <li key={idx}>{c}</li>
                                ))}
                              </ul>
                            </div>
                          )}

                          {adv.actions?.length > 0 && (
                            <div>
                              <div className="text-[11px] font-black uppercase text-slate-500 dark:text-slate-400 mb-1">
                                Suggested Actions
                              </div>
                              <div className="space-y-1.5">
                                {adv.actions.map((a, idx) => (
                                  <div
                                    key={idx}
                                    className="p-2.5 rounded-xl bg-white dark:bg-slate-800/80 border border-slate-200 dark:border-slate-700 text-xs"
                                  >
                                    <div className="font-bold text-slate-900 dark:text-white">{a.title}</div>
                                    <div className="text-[11px] text-slate-500 dark:text-slate-400 mt-0.5">
                                      Owner: <strong>{a.owner_role}</strong> • Due: <strong>{a.due_in_days} days</strong>
                                    </div>
                                  </div>
                                ))}
                              </div>
                            </div>
                          )}
                        </div>

                        {adv.funding_routes?.length > 0 && (
                          <div className="text-xs text-emerald-800 dark:text-emerald-300 font-semibold pt-1">
                            <span className="uppercase text-[10px] font-black text-emerald-700 dark:text-emerald-400 mr-1.5">
                              Funding:
                            </span>
                            {adv.funding_routes.join(' • ')}
                          </div>
                        )}
                      </div>
                    );
                  })()}
                </div>
              )}
            </div>
          );
        })}
      </div>

    </div>
  );
}

import React from 'react';
import { useTranslation } from 'react-i18next';
import { useAuth } from '../context/AuthContext';
import { speak } from '../utils/speech';
import { 
  Droplet, CheckCircle2, AlertCircle, ArrowUpRight, Volume2, 
  Building, Wrench, ShieldCheck, Waves, DollarSign, Award, Users, 
  FileSpreadsheet, Edit3, Camera, Sparkles
} from 'lucide-react';

export default function IndicatorCard({ metric, onSelect, onEnterData, onUploadEvidence, onAskAI }) {
  const { t, i18n } = useTranslation();
  const { canEnterIndicatorData, canUploadEvidence } = useAuth();

  const getIndicatorIcon = (code) => {
    switch (code) {
      case 'IND_01': return DollarSign; // MGNREGS NRM Spend
      case 'IND_02': return Droplet;    // Tap Water
      case 'IND_03': return Building;   // Rainwater harvesting
      case 'IND_04': return Waves;      // Desilted water bodies
      case 'IND_05': return Wrench;     // FTK testing
      case 'IND_06': return DollarSign; // 15th FC tied fund
      case 'IND_07': return Award;      // Har Ghar Jal
      case 'IND_08': return ShieldCheck;// ODF Plus
      case 'IND_09': return FileSpreadsheet; // Water Budgeting
      case 'IND_10': return Users;      // VWSC
      default: return Droplet;
    }
  };

  const IconComponent = getIndicatorIcon(metric.indicator_code);

  // RAG (Red / Amber / Green) status mapping
  const getRagInfo = () => {
    const val = metric.achievement_percentage;
    if (metric.indicator_type === 'boolean') {
      if (metric.boolean_value) {
        return {
          code: 'green',
          label: 'GREEN • Verified',
          badge: 'bg-emerald-100 text-emerald-800 dark:bg-emerald-950/60 dark:text-emerald-300 border-emerald-400',
          bar: 'bg-emerald-500',
          priority: 'C',
          priorityLabel: 'Priority C (Sustenance)'
        };
      }
      return {
        code: 'red',
        label: 'RED • Critical Gap',
        badge: 'bg-rose-100 text-rose-800 dark:bg-rose-950/60 dark:text-rose-300 border-rose-400',
        bar: 'bg-rose-500',
        priority: 'A',
        priorityLabel: 'Priority A (Critical)'
      };
    }

    if (val >= 85) {
      return {
        code: 'green',
        label: 'GREEN • On Track',
        badge: 'bg-emerald-100 text-emerald-800 dark:bg-emerald-950/60 dark:text-emerald-300 border-emerald-400',
        bar: 'bg-emerald-500',
        priority: 'C',
        priorityLabel: 'Priority C (Sustenance)'
      };
    } else if (val >= 65) {
      return {
        code: 'amber',
        label: 'AMBER • Moderate',
        badge: 'bg-amber-100 text-amber-800 dark:bg-amber-950/60 dark:text-amber-300 border-amber-400',
        bar: 'bg-amber-500',
        priority: 'B',
        priorityLabel: 'Priority B (Targeted)'
      };
    } else if (val >= 40) {
      return {
        code: 'amber',
        label: 'AMBER • Action Needed',
        badge: 'bg-amber-100 text-amber-800 dark:bg-amber-950/60 dark:text-amber-300 border-amber-400',
        bar: 'bg-amber-500',
        priority: 'A',
        priorityLabel: 'Priority A (High Gap)'
      };
    } else {
      return {
        code: 'red',
        label: 'RED • Critical Gap',
        badge: 'bg-rose-100 text-rose-800 dark:bg-rose-950/60 dark:text-rose-300 border-rose-400',
        bar: 'bg-rose-500',
        priority: 'A',
        priorityLabel: 'Priority A (Critical)'
      };
    }
  };

  const rag = getRagInfo();

  // Low literacy audio readout
  const handleReadAloud = (e) => {
    e.stopPropagation();
    const indKey = metric.indicator_code.toLowerCase();
    const title = t(`indicators.${indKey}`) || metric.indicator_title;
    let details = "";
    if (metric.indicator_type === 'boolean') {
      details = metric.boolean_value ? "Certified and active." : "In progress, not yet completed.";
    } else {
      details = `${metric.raw_value} percent achieved. Numerator ${metric.numerator}, Denominator ${metric.denominator}.`;
    }
    const weightInfo = `Weight ${metric.weight} points.`;
    speak(`${title}. ${details} ${rag.label}. ${weightInfo}`, i18n.language);
  };

  const indKey = metric.indicator_code.toLowerCase();
  const displayTitle = t(`indicators.${indKey}`) || metric.indicator_title;

  return (
    <div
      onClick={() => onSelect(metric)}
      className="bg-white dark:bg-slate-800/90 rounded-2xl p-5 sm:p-6 border border-slate-200/80 dark:border-slate-700/80 shadow-sm hover:shadow-md transition-all cursor-pointer group hover:border-jjm-400 dark:hover:border-sky-500 flex flex-col justify-between"
    >
      <div>
        {/* Header: Icon, Code, Priority & Audio Button */}
        <div className="flex items-start justify-between gap-2 mb-3">
          <div className="flex items-center space-x-3">
            <div className="w-11 h-11 rounded-xl bg-jjm-50 dark:bg-slate-700 flex items-center justify-center text-jjm-600 dark:text-sky-300 group-hover:bg-jjm-600 group-hover:text-white transition-all shrink-0">
              <IconComponent className="w-6 h-6" />
            </div>
            <div>
              <div className="flex items-center space-x-1.5 flex-wrap">
                <span className="text-[11px] font-bold uppercase tracking-wider text-slate-400 dark:text-slate-500 font-mono">
                  {metric.indicator_code}
                </span>
                <span className={`text-[10px] font-extrabold px-1.5 py-0.2 rounded border ${
                  rag.priority === 'A' 
                    ? 'bg-rose-50 text-rose-700 border-rose-200 dark:bg-rose-950/40 dark:text-rose-300' 
                    : rag.priority === 'B' 
                      ? 'bg-amber-50 text-amber-700 border-amber-200 dark:bg-amber-950/40 dark:text-amber-300' 
                      : 'bg-emerald-50 text-emerald-700 border-emerald-200 dark:bg-emerald-950/40 dark:text-emerald-300'
                }`}>
                  Priority {rag.priority}
                </span>
              </div>
              <h3 className="text-base font-bold text-slate-900 dark:text-white group-hover:text-jjm-700 dark:group-hover:text-sky-300 transition-colors line-clamp-2 mt-0.5">
                {displayTitle}
              </h3>
            </div>
          </div>

          <button
            onClick={handleReadAloud}
            className="p-2 rounded-lg text-slate-400 hover:text-jjm-600 hover:bg-jjm-50 dark:hover:bg-slate-700 transition-colors shrink-0"
            title="Read out indicator"
          >
            <Volume2 className="w-4 h-4" />
          </button>
        </div>

        {/* Metric Value & RAG Status Badge */}
        <div className="mt-4 mb-2 flex items-baseline justify-between flex-wrap gap-2">
          <div className="flex items-baseline space-x-1.5">
            {metric.indicator_type === 'boolean' ? (
              <span className={`text-xl font-black ${metric.boolean_value ? 'text-emerald-600 dark:text-emerald-400' : 'text-rose-600 dark:text-rose-400'}`}>
                {metric.boolean_value ? "YES (Active)" : "NO (Pending)"}
              </span>
            ) : (
              <>
                <span className="text-3xl font-black text-slate-900 dark:text-white">
                  {metric.raw_value}
                </span>
                <span className="text-sm font-bold text-slate-500">
                  {metric.unit}
                </span>
              </>
            )}
          </div>

          {/* Explicit RAG badge */}
          <span className={`px-2.5 py-1 rounded-full text-[11px] font-extrabold border shadow-xs ${rag.badge}`}>
            {rag.label}
          </span>
        </div>

        {/* Progress Bar with RAG color */}
        <div className="w-full bg-slate-100 dark:bg-slate-700 h-2 rounded-full overflow-hidden mb-3">
          <div
            className={`h-full ${rag.bar} transition-all duration-500`}
            style={{ width: `${Math.min(100, metric.achievement_percentage)}%` }}
          />
        </div>

        {/* Numerator / Denominator Pills for Ratio indicators */}
        {metric.indicator_type === 'ratio' && (
          <div className="flex items-center justify-between text-xs text-slate-500 dark:text-slate-400 font-mono bg-slate-50 dark:bg-slate-900/50 p-2 rounded-lg">
            <span>Actual: <strong className="text-slate-800 dark:text-slate-200">{metric.numerator ?? metric.numerator_value}</strong></span>
            <span>Target: <strong className="text-slate-800 dark:text-slate-200">{metric.denominator ?? metric.denominator_value}</strong></span>
          </div>
        )}
      </div>

      {/* Footer & Quick Actions */}
      <div className="mt-4 pt-3 border-t border-slate-100 dark:border-slate-700/60 space-y-2">
        <div className="flex items-center justify-between text-xs">
          <span className="text-slate-500 dark:text-slate-400">
            Weight: <strong className="text-slate-700 dark:text-slate-200">{metric.weight} pts</strong>
          </span>
          <div className="flex items-center space-x-1 text-jjm-600 dark:text-sky-400 font-bold group-hover:translate-x-0.5 transition-transform">
            <span>Score: {metric.weighted_score}</span>
            <ArrowUpRight className="w-3.5 h-3.5" />
          </div>
        </div>

        {/* Direct Action buttons for Authorities + Evidence + Ask AI for everyone */}
        <div className="flex flex-wrap items-center gap-2 pt-2">
          {canEnterIndicatorData && (
            <button
              type="button"
              data-testid={`record-data-${metric.indicator_code}`}
              onClick={(e) => {
                e.stopPropagation();
                if (onEnterData) onEnterData(metric);
              }}
              className="flex-1 min-w-[96px] inline-flex items-center justify-center space-x-1 px-2.5 py-1.5 rounded-lg bg-amber-50 hover:bg-amber-100 dark:bg-amber-950/40 dark:hover:bg-amber-900/50 text-amber-800 dark:text-amber-200 font-bold text-xs border border-amber-200 dark:border-amber-700/60 transition-colors"
            >
              <Edit3 className="w-3 h-3" />
              <span>Record Data</span>
            </button>
          )}
          {canUploadEvidence && (
            <button
              type="button"
              onClick={(e) => {
                e.stopPropagation();
                if (onUploadEvidence) onUploadEvidence(metric);
              }}
              className="flex-1 min-w-[96px] inline-flex items-center justify-center space-x-1 px-2.5 py-1.5 rounded-lg bg-sky-50 hover:bg-sky-100 dark:bg-sky-950/40 dark:hover:bg-sky-900/50 text-sky-800 dark:text-sky-200 font-bold text-xs border border-sky-200 dark:border-sky-700/60 transition-colors"
            >
              <Camera className="w-3 h-3" />
              <span>Geotag Photo</span>
            </button>
          )}
          {onAskAI && (
            <button
              type="button"
              data-testid={`ask-ai-${metric.indicator_code}`}
              aria-label={`Ask AI about ${metric.indicator_code}`}
              onClick={(e) => {
                e.stopPropagation();
                onAskAI(metric);
              }}
              className="flex-1 min-w-[90px] inline-flex items-center justify-center space-x-1 px-2.5 py-1.5 rounded-lg bg-teal-50 hover:bg-teal-100 dark:bg-teal-950/50 dark:hover:bg-teal-900/60 text-teal-800 dark:text-teal-200 font-bold text-xs border border-teal-200 dark:border-teal-700/60 transition-colors"
            >
              <Sparkles className="w-3 h-3" />
              <span>Ask AI</span>
            </button>
          )}
        </div>
      </div>
    </div>
  );
}


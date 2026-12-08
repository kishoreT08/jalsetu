import React from 'react';
import { useTranslation } from 'react-i18next';
import { useAuth } from '../context/AuthContext';
import { 
  Star, Award, CheckCircle, AlertTriangle, Sliders, FileText, 
  Sparkles, TrendingUp, Download 
} from 'lucide-react';

export default function ScorecardBanner({ scoreData, onOpenWeights, onOpenReport, onOpenDataEntry, onOpenEvidence, onOpenOfficialReports }) {
  const { t } = useTranslation();
  const { isOfficerOrAdmin, canEnterIndicatorData, canUploadEvidence, activeGp } = useAuth();

  if (!scoreData) return null;

  const {
    normalized_score = 0,
    star_rating = 1,
    tier_label = '',
    total_score = 0,
    total_weight_assigned = 100,
    achieved_indicators = 0,
    needs_action_count = 0,
    indicators_count = 10
  } = scoreData;

  return (
    <div className="bg-gradient-to-r from-jjm-900 via-jjm-800 to-water-dark rounded-3xl p-6 sm:p-8 text-white shadow-xl relative overflow-hidden mb-8 border border-jjm-700">
      
      {/* Background Decorative Graphic */}
      <div className="absolute right-0 top-0 bottom-0 w-1/3 opacity-10 pointer-events-none flex items-center justify-center">
        <Award className="w-80 h-80 -mr-16 text-white" />
      </div>

      <div className="relative z-10 grid grid-cols-1 lg:grid-cols-12 gap-6 items-center">
        
        {/* Left Column: Composite Score & Star Rating */}
        <div className="lg:col-span-7 space-y-4">
          <div className="inline-flex items-center space-x-2 px-3 py-1 rounded-full bg-white/10 backdrop-blur-md border border-white/20 text-xs font-semibold text-sky-200">
            <Sparkles className="w-3.5 h-3.5 text-amber-300" />
            <span>
              {activeGp?.name || 'Karasangal Gram Panchayat'} • {activeGp?.block_name || 'Kundrathur'} Block
              {activeGp?.lgd_code ? ` (LGD ${activeGp.lgd_code})` : ''}
            </span>
          </div>

          <div>
            <h1 className="text-2xl sm:text-3xl lg:text-4xl font-extrabold tracking-tight">
              {t('themeTitle')}
            </h1>
            <p className="text-sky-200 text-sm mt-1">
              Localisation of Sustainable Development Goals (LSDG) • Panchayat Advancement Index (PAI)
            </p>
          </div>

          {/* Star Rating & Tier Label */}
          <div className="flex flex-wrap items-center gap-3 pt-1">
            <div className="flex items-center space-x-1 bg-amber-400/20 px-3 py-1.5 rounded-xl border border-amber-400/30">
              {[1, 2, 3, 4, 5].map((star) => (
                <Star
                  key={star}
                  className={`w-5 h-5 ${
                    star <= star_rating 
                      ? 'text-amber-400 fill-amber-400 drop-shadow' 
                      : 'text-slate-400/40'
                  }`}
                />
              ))}
              <span className="text-sm font-bold text-amber-300 ml-1.5">
                {star_rating} / 5 Star
              </span>
            </div>

            <span className="px-3 py-1.5 rounded-xl text-xs sm:text-sm font-bold bg-white/15 backdrop-blur-md border border-white/20 text-white">
              {tier_label}
            </span>
          </div>
        </div>

        {/* Right Column: Score Dial & KPI Quick Badges */}
        <div className="lg:col-span-5 flex flex-col sm:flex-row lg:flex-col items-center sm:justify-end gap-5">
          
          <div className="flex items-center space-x-5 bg-white/10 backdrop-blur-md p-4 sm:p-5 rounded-2xl border border-white/15 w-full sm:w-auto">
            {/* Visual Circular Gauge Counter */}
            <div className="relative w-24 h-24 flex items-center justify-center shrink-0">
              <svg className="w-full h-full transform -rotate-90" viewBox="0 0 36 36">
                <path
                  className="text-white/20"
                  strokeWidth="3.5"
                  stroke="currentColor"
                  fill="none"
                  d="M18 2.0845 a 15.9155 15.9155 0 0 1 0 31.831 a 15.9155 15.9155 0 0 1 0 -31.831"
                />
                <path
                  className="text-amber-400 stroke-current transition-all duration-1000 ease-out"
                  strokeDasharray={`${normalized_score}, 100`}
                  strokeWidth="3.5"
                  strokeLinecap="round"
                  fill="none"
                  d="M18 2.0845 a 15.9155 15.9155 0 0 1 0 31.831 a 15.9155 15.9155 0 0 1 0 -31.831"
                />
              </svg>
              <div className="absolute flex flex-col items-center justify-center text-center">
                <span className="text-2xl font-black">{normalized_score}</span>
                <span className="text-[10px] text-sky-200 font-semibold uppercase tracking-wider">/ 100</span>
              </div>
            </div>

            <div className="space-y-2">
              <div className="flex items-center space-x-2 text-xs font-semibold">
                <span className="w-2.5 h-2.5 rounded-full bg-emerald-400" />
                <span>{achieved_indicators} {t('achieved')}</span>
              </div>
              <div className="flex items-center space-x-2 text-xs font-semibold">
                <span className="w-2.5 h-2.5 rounded-full bg-amber-400" />
                <span>{needs_action_count} {t('needsAction')}</span>
              </div>
              <div className="text-[11px] text-sky-300">
                Weight assigned: <span className="font-bold text-white">{total_weight_assigned} pts</span>
              </div>
            </div>
          </div>

          {/* Action Buttons: Configure Weights, Data Entry, Evidence & Gram Sabha Report */}
          <div className="flex flex-wrap items-center gap-2 w-full sm:w-auto">
            {canEnterIndicatorData && (
              <button
                onClick={onOpenDataEntry}
                className="flex-1 sm:flex-initial inline-flex items-center justify-center space-x-1.5 px-3.5 py-2.5 rounded-xl bg-amber-500 hover:bg-amber-400 text-slate-900 font-black text-xs shadow-md transition-all active:scale-95"
              >
                <TrendingUp className="w-4 h-4" />
                <span>{t('enterFieldData')}</span>
              </button>
            )}

            {canUploadEvidence && (
              <button
                onClick={onOpenEvidence}
                className="flex-1 sm:flex-initial inline-flex items-center justify-center space-x-1.5 px-3.5 py-2.5 rounded-xl bg-sky-500 hover:bg-sky-400 text-white font-bold text-xs shadow-md transition-all active:scale-95"
              >
                <Sparkles className="w-4 h-4" />
                <span>{t('uploadEvidenceBtn')}</span>
              </button>
            )}

            {isOfficerOrAdmin && (
              <button
                onClick={onOpenWeights}
                className="flex-1 sm:flex-initial inline-flex items-center justify-center space-x-1.5 px-3 py-2.5 rounded-xl bg-white/20 hover:bg-white/30 text-white font-bold text-xs backdrop-blur-md border border-white/30 shadow-md transition-all active:scale-95"
              >
                <Sliders className="w-3.5 h-3.5" />
                <span>{t('nav.weightConfig')}</span>
              </button>
            )}

            <button
              onClick={onOpenOfficialReports || onOpenReport}
              className="flex-1 sm:flex-initial inline-flex items-center justify-center space-x-1.5 px-3.5 py-2.5 rounded-xl bg-emerald-600 hover:bg-emerald-500 text-white font-bold text-xs shadow-md transition-all active:scale-95"
            >
              <Download className="w-3.5 h-3.5" />
              <span>{t('nav.officialReports') || "Export PDF/Excel"}</span>
            </button>

            <button
              onClick={onOpenReport}
              className="flex-1 sm:flex-initial inline-flex items-center justify-center space-x-1.5 px-3 py-2.5 rounded-xl bg-white/20 hover:bg-white/30 text-white font-bold text-xs backdrop-blur-md border border-white/30 shadow-md transition-all active:scale-95"
            >
              <FileText className="w-3.5 h-3.5" />
              <span>{t('nav.reports')}</span>
            </button>
          </div>

        </div>

      </div>

    </div>
  );
}

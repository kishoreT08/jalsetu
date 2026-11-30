import React, { useState, useEffect } from 'react';
import axios from 'axios';
import { useTranslation } from 'react-i18next';
import { 
  Sparkles, AlertTriangle, ArrowUpRight, CheckCircle2, 
  Layers, Waves, ShieldAlert, IndianRupee, Clock, Check
} from 'lucide-react';
import { useAuth } from '../context/AuthContext';

const API_BASE = 'http://127.0.0.1:8000/api/v1';

export default function DesiltingPrioritiesSection({ 
  onSelectAsset, 
  onOpenClearance 
}) {
  const { t } = useTranslation();
  const { isOfficerOrAdmin } = useAuth();
  const [priorities, setPriorities] = useState([]);
  const [loading, setLoading] = useState(true);

  const fetchPriorities = async () => {
    try {
      setLoading(true);
      const res = await axios.get(`${API_BASE}/water-assets/desilting-priorities`);
      setPriorities(res.data);
    } catch (err) {
      console.error('Failed to load desilting priorities', err);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchPriorities();
  }, []);

  return (
    <div className="bg-white dark:bg-slate-800 rounded-3xl p-6 shadow-sm border border-slate-200 dark:border-slate-700">
      
      {/* Header */}
      <div className="flex flex-col md:flex-row md:items-center justify-between gap-4 pb-4 border-b border-slate-100 dark:border-slate-700">
        <div>
          <div className="flex items-center space-x-2">
            <span className="px-2.5 py-0.5 rounded-full bg-teal-100 dark:bg-teal-950 text-teal-800 dark:text-teal-300 font-black text-[10px] tracking-wide uppercase">
              MGNREGS NRM Candidates
            </span>
            <span className="text-xs text-slate-400 font-mono">Category I-A LSDG Theme 4</span>
          </div>
          <h3 className="text-xl font-black text-slate-900 dark:text-white mt-1">
            Desilting Priority Ranking & NRM Works Pipeline
          </h3>
          <p className="text-xs text-slate-500 dark:text-slate-400 mt-0.5">
            Ranked by multi-factor urgency: Silt Depth, Active Blockage Chokes, Catchment Capacity & Years Since Last Desilted (Tamil Nadu Wage Rate: ₹319/day)
          </p>
        </div>

        <button
          onClick={fetchPriorities}
          className="self-start md:self-auto px-3 py-1.5 rounded-xl border border-slate-200 dark:border-slate-700 text-xs font-semibold text-slate-600 dark:text-slate-300 hover:bg-slate-50 dark:hover:bg-slate-700"
        >
          Refresh Priorities
        </button>
      </div>

      {loading ? (
        <div className="text-center py-12 text-slate-400 text-xs">
          Calculating desilting priority matrix across water bodies & feeder channels...
        </div>
      ) : (
        <div className="mt-5 space-y-3">
          {priorities.map((item) => (
            <div
              key={`${item.asset_type}-${item.asset_id}`}
              className="p-4 rounded-2xl border border-slate-200 dark:border-slate-700/80 hover:border-teal-400 dark:hover:border-teal-500 transition-all bg-slate-50/50 dark:bg-slate-900/50 flex flex-col lg:flex-row lg:items-center justify-between gap-4"
            >
              <div className="flex items-start space-x-3.5">
                {/* Priority Rank Badge */}
                <div className={`w-11 h-11 shrink-0 rounded-2xl flex flex-col items-center justify-center font-black ${
                  item.rank === 1 
                    ? 'bg-rose-500 text-white shadow-md shadow-rose-500/20' 
                    : item.rank === 2
                    ? 'bg-orange-500 text-white shadow-md shadow-orange-500/20'
                    : item.rank === 3
                    ? 'bg-amber-500 text-slate-950'
                    : 'bg-slate-200 dark:bg-slate-700 text-slate-700 dark:text-slate-200'
                }`}>
                  <span className="text-[9px] uppercase tracking-tighter leading-none">Rank</span>
                  <span className="text-base leading-tight font-mono">#{item.rank}</span>
                </div>

                <div className="space-y-1">
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="font-bold text-sm text-slate-900 dark:text-white">
                      {item.asset_name}
                    </span>
                    <span className="text-[10px] font-mono px-2 py-0.5 rounded bg-slate-200 dark:bg-slate-700 text-slate-700 dark:text-slate-300 uppercase">
                      {item.asset_type.replace('_', ' ')}
                    </span>
                    {item.is_mgnregs_nrm_candidate && (
                      <span className="text-[10px] font-bold px-2 py-0.5 rounded-full bg-teal-100 dark:bg-teal-950/60 text-teal-800 dark:text-teal-300 flex items-center space-x-1">
                        <Sparkles className="w-3 h-3" />
                        <span>MGNREGS NRM Candidate</span>
                      </span>
                    )}
                  </div>

                  <p className="text-xs text-slate-600 dark:text-slate-300">
                    {item.action_required}
                  </p>

                  <div className="flex flex-wrap items-center gap-x-4 gap-y-1 pt-1 text-[11px] text-slate-500 dark:text-slate-400">
                    <span>
                      Urgency Score: <strong className="text-slate-900 dark:text-white font-mono">{item.priority_score.toFixed(1)} / 100</strong>
                    </span>
                    {item.silt_depth_cm && (
                      <span>
                        Silt Depth: <strong className="text-amber-600 dark:text-amber-400 font-mono">{item.silt_depth_cm} cm</strong>
                      </span>
                    )}
                    {item.active_blockages_count > 0 && (
                      <span className="text-rose-600 font-semibold">
                        ⚠️ {item.active_blockages_count} Active Chokes Reported
                      </span>
                    )}
                  </div>
                </div>
              </div>

              {/* MGNREGS Estimation Pill & Action */}
              <div className="flex flex-wrap items-center justify-between lg:justify-end gap-3 pt-2 lg:pt-0 border-t lg:border-t-0 border-slate-200 dark:border-slate-700">
                <div className="px-3.5 py-2 rounded-xl bg-white dark:bg-slate-800 border border-slate-200 dark:border-slate-700 text-right">
                  <div className="text-[10px] text-slate-400 uppercase font-bold">Estimated MGNREGS Budget</div>
                  <div className="text-xs font-mono font-black text-emerald-600 dark:text-emerald-400 flex items-center justify-end space-x-1">
                    <span>₹{item.estimated_budget_inr.toLocaleString()}</span>
                    <span className="text-[10px] text-slate-400 font-normal">({item.mgnregs_estimated_person_days} person-days)</span>
                  </div>
                </div>

                {onSelectAsset && (
                  <button
                    onClick={() => onSelectAsset(item)}
                    className="px-3.5 py-2 rounded-xl bg-slate-900 dark:bg-white text-white dark:text-slate-900 font-bold text-xs hover:bg-slate-800 transition-all flex items-center space-x-1"
                  >
                    <span>View on Map</span>
                    <ArrowUpRight className="w-3.5 h-3.5" />
                  </button>
                )}
              </div>

            </div>
          ))}
        </div>
      )}

    </div>
  );
}

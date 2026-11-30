import React, { useState } from 'react';
import axios from 'axios';
import { useTranslation } from 'react-i18next';
import { 
  X, CheckCircle2, Camera, ShieldCheck, AlertTriangle, 
  ArrowRight, Users, Sparkles, MapPin, Calendar, FileText
} from 'lucide-react';
import { useAuth } from '../context/AuthContext';

const API_BASE = 'http://127.0.0.1:8000/api/v1';

export default function ClearBlockageModal({ 
  blockage, 
  onClose, 
  onBlockageCleared 
}) {
  const { t } = useTranslation();
  const { user } = useAuth();

  const [afterPhotoUrl, setAfterPhotoUrl] = useState('/evidence/karasangal_blockage_cleared_after.jpg');
  const [photoPreview, setPhotoPreview] = useState('/evidence/karasangal_blockage_cleared_after.jpg');
  const [clearingNotes, setClearingNotes] = useState('Panchayat sanitation maintenance squad with 12 MGNREGS workers completed plastic removal, weed cutting and channel silt dredging across 180 meters. Water flow has been 100% restored into the downstream pond.');
  const [personDaysUsed, setPersonDaysUsed] = useState(blockage.mgnregs_person_days || 45);
  const [submitting, setSubmitting] = useState(false);
  const [errorMsg, setErrorMsg] = useState('');
  const [showComparison, setShowComparison] = useState(false);
  const [clearedResult, setClearedResult] = useState(null);

  const handlePhotoUpload = (e) => {
    const file = e.target.files[0];
    if (file) {
      const reader = new FileReader();
      reader.onloadend = () => {
        setPhotoPreview(reader.result);
        setAfterPhotoUrl(reader.result);
      };
      reader.readAsDataURL(file);
    }
  };

  const handleClearSubmit = async (e) => {
    e.preventDefault();
    if (!afterPhotoUrl || !afterPhotoUrl.trim()) {
      setErrorMsg('Mandatory proof missing: An after-clearing geotagged photo proof must be attached to certify clearance.');
      return;
    }
    if (!clearingNotes || !clearingNotes.trim()) {
      setErrorMsg('Please specify clearing notes and actions taken.');
      return;
    }

    setSubmitting(true);
    setErrorMsg('');

    try {
      const token = localStorage.getItem('jalsetu_token');
      const res = await axios.post(
        `${API_BASE}/water-assets/blockages/${blockage.id}/clear`,
        {
          after_photo_url: afterPhotoUrl,
          clearing_notes: clearingNotes,
          mgnregs_person_days_used: parseInt(personDaysUsed) || 0
        },
        {
          headers: token ? { Authorization: `Bearer ${token}` } : {}
        }
      );

      setClearedResult(res.data);
      setShowComparison(true);
      if (onBlockageCleared) {
        onBlockageCleared(res.data);
      }
    } catch (err) {
      console.error('Failed to clear blockage', err);
      setErrorMsg(err.response?.data?.detail || 'Failed to submit clearance verification.');
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-slate-900/75 backdrop-blur-sm overflow-y-auto">
      <div className="bg-white dark:bg-slate-800 rounded-3xl max-w-2xl w-full p-6 shadow-2xl border border-slate-200 dark:border-slate-700 my-8">
        
        {/* Header */}
        <div className="flex items-center justify-between pb-4 border-b border-slate-100 dark:border-slate-700">
          <div className="flex items-center space-x-3">
            <div className="w-10 h-10 rounded-2xl bg-emerald-500/10 text-emerald-600 dark:text-emerald-400 flex items-center justify-center">
              <ShieldCheck className="w-6 h-6" />
            </div>
            <div>
              <div className="flex items-center space-x-2">
                <h3 className="text-lg font-black text-slate-900 dark:text-white">
                  Officer Review & Clearance Verification
                </h3>
                <span className="text-[10px] font-mono px-2 py-0.5 rounded-full bg-slate-100 dark:bg-slate-700 text-slate-600 dark:text-slate-300 font-bold">
                  {blockage.ticket_no}
                </span>
              </div>
              <p className="text-xs text-slate-500 dark:text-slate-400">
                Panchayat statutory sign-off with mandatory after-work photographic proof
              </p>
            </div>
          </div>
          <button 
            onClick={onClose}
            className="p-2 text-slate-400 hover:text-slate-600 dark:hover:text-slate-200 rounded-xl"
            aria-label="Close modal"
          >
            <X className="w-5 h-5" />
          </button>
        </div>

        {errorMsg && (
          <div className="mt-4 p-3 rounded-2xl bg-rose-50 dark:bg-rose-950/40 border border-rose-200 dark:border-rose-800 text-xs text-rose-800 dark:text-rose-200 flex items-center space-x-2">
            <AlertTriangle className="w-4 h-4 shrink-0 text-rose-600" />
            <span>{errorMsg}</span>
          </div>
        )}

        {/* Successful Clearance Comparison Card */}
        {showComparison && clearedResult ? (
          <div className="mt-5 space-y-4">
            <div className="p-4 rounded-2xl bg-emerald-50 dark:bg-emerald-950/40 border border-emerald-200 dark:border-emerald-800 flex items-start space-x-3">
              <CheckCircle2 className="w-6 h-6 text-emerald-600 shrink-0 mt-0.5" />
              <div>
                <h4 className="font-bold text-sm text-emerald-950 dark:text-emerald-100">
                  Blockage Officially Cleared & Verified!
                </h4>
                <p className="text-xs text-emerald-800 dark:text-emerald-200 mt-1">
                  Ticket #{clearedResult.ticket_no} is marked as <strong>CLEARED</strong>. Before and after proof is now publicly transparent on the village water portal and recorded into the GP audit log.
                </p>
              </div>
            </div>

            {/* Side-by-side Before / After Photo Comparison */}
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-4 pt-2">
              <div className="rounded-2xl border border-rose-200 dark:border-rose-800/60 overflow-hidden bg-rose-50/30 dark:bg-slate-900">
                <div className="p-2.5 bg-rose-100 dark:bg-rose-950/60 text-rose-900 dark:text-rose-200 font-bold text-xs flex items-center justify-between">
                  <span>BEFORE CLEARING</span>
                  <span className="text-[10px] font-normal uppercase">{blockage.blockage_type?.replace('_', ' ')}</span>
                </div>
                <div className="h-48 bg-slate-950 flex items-center justify-center overflow-hidden">
                  <img 
                    src={blockage.photo_url || '/evidence/karasangal_blockage_silt_before.jpg'} 
                    alt="Before Clearing" 
                    className="w-full h-full object-cover" 
                  />
                </div>
                <div className="p-2.5 text-[11px] text-slate-600 dark:text-slate-300">
                  <p className="font-semibold text-slate-800 dark:text-white line-clamp-1">{blockage.location_name}</p>
                  <p className="text-slate-500 mt-0.5 line-clamp-2">{blockage.description}</p>
                </div>
              </div>

              <div className="rounded-2xl border border-emerald-200 dark:border-emerald-800/60 overflow-hidden bg-emerald-50/30 dark:bg-slate-900">
                <div className="p-2.5 bg-emerald-100 dark:bg-emerald-950/60 text-emerald-900 dark:text-emerald-200 font-bold text-xs flex items-center justify-between">
                  <span>AFTER CLEARING (PROOF)</span>
                  <span className="text-[10px] text-emerald-700 dark:text-emerald-300 font-normal">✅ Flow Restored</span>
                </div>
                <div className="h-48 bg-slate-950 flex items-center justify-center overflow-hidden">
                  <img 
                    src={clearedResult.after_photo_url || afterPhotoUrl} 
                    alt="After Clearing Proof" 
                    className="w-full h-full object-cover" 
                  />
                </div>
                <div className="p-2.5 text-[11px] text-slate-600 dark:text-slate-300">
                  <p className="font-semibold text-emerald-700 dark:text-emerald-400">
                    Sign-off: {clearedResult.cleared_by_name || 'Panchayat Officer'}
                  </p>
                  <p className="text-slate-500 mt-0.5 line-clamp-2">{clearedResult.clearing_notes}</p>
                </div>
              </div>
            </div>

            <div className="flex justify-end pt-3">
              <button
                type="button"
                onClick={onClose}
                className="px-6 py-2.5 rounded-xl bg-slate-900 dark:bg-white text-white dark:text-slate-900 font-bold text-xs shadow-md"
              >
                Close Verification
              </button>
            </div>
          </div>
        ) : (
          /* Verification Form */
          <form onSubmit={handleClearSubmit} className="mt-5 space-y-4">
            
            {/* Citizen Report Summary Card */}
            <div className="p-4 rounded-2xl bg-slate-50 dark:bg-slate-900 border border-slate-200 dark:border-slate-700 flex flex-col sm:flex-row gap-4">
              <div className="w-full sm:w-36 h-28 shrink-0 rounded-xl overflow-hidden bg-slate-950">
                <img 
                  src={blockage.photo_url || '/evidence/karasangal_blockage_silt_before.jpg'} 
                  alt="Citizen Blockage Report" 
                  className="w-full h-full object-cover"
                />
              </div>
              <div className="flex-1 space-y-1.5 text-xs">
                <div className="flex items-center justify-between">
                  <span className="font-bold text-slate-900 dark:text-white text-sm">
                    {blockage.location_name}
                  </span>
                  <span className="px-2 py-0.5 rounded-full bg-rose-100 text-rose-800 dark:bg-rose-950 dark:text-rose-300 font-bold text-[10px] uppercase">
                    {blockage.severity} SEVERITY
                  </span>
                </div>

                <p className="text-slate-600 dark:text-slate-300">
                  {blockage.description}
                </p>

                <div className="flex flex-wrap items-center gap-3 pt-1 text-[11px] text-slate-500">
                  <span className="flex items-center space-x-1">
                    <Users className="w-3.5 h-3.5 text-jjm-600" />
                    <span>Reported by: <strong>{blockage.duplicate_count || 1} Citizen(s)</strong></span>
                  </span>
                  <span className="flex items-center space-x-1">
                    <MapPin className="w-3.5 h-3.5 text-rose-500" />
                    <span>GPS: {blockage.latitude?.toFixed(4)}, {blockage.longitude?.toFixed(4)}</span>
                  </span>
                </div>
              </div>
            </div>

            {/* Mandatory After-Clearing Photo Proof */}
            <div>
              <label className="block text-xs font-bold text-slate-700 dark:text-slate-300 mb-1.5 flex items-center justify-between">
                <span className="flex items-center space-x-1.5">
                  <Camera className="w-4 h-4 text-emerald-600" />
                  <span>Mandatory After-Clearing Photo Proof (Geotagged)</span>
                </span>
                <span className="text-[10px] text-emerald-600 dark:text-emerald-400 font-bold">Required Proof</span>
              </label>

              {photoPreview ? (
                <div className="relative rounded-2xl overflow-hidden border border-emerald-200 dark:border-emerald-800 max-h-48 bg-slate-900">
                  <img src={photoPreview} alt="After Clearing Proof" className="w-full h-44 object-cover" />
                  <div className="absolute bottom-2 left-2 px-2.5 py-1 rounded-lg bg-emerald-600/90 text-white font-bold text-[10px] flex items-center space-x-1">
                    <CheckCircle2 className="w-3 h-3" />
                    <span>After-Work Cleared Proof Attached</span>
                  </div>
                  <button
                    type="button"
                    onClick={() => { setPhotoPreview(null); setAfterPhotoUrl(''); }}
                    className="absolute top-2 right-2 p-1.5 bg-black/60 text-white rounded-full hover:bg-black/80"
                  >
                    <X className="w-4 h-4" />
                  </button>
                </div>
              ) : (
                <div className="border-2 border-dashed border-emerald-300 dark:border-emerald-700 rounded-2xl p-4 text-center hover:border-emerald-500 transition-colors">
                  <input
                    type="file"
                    accept="image/*"
                    onChange={handlePhotoUpload}
                    className="hidden"
                    id="after-photo-input"
                  />
                  <label
                    htmlFor="after-photo-input"
                    className="cursor-pointer flex flex-col items-center justify-center space-y-1"
                  >
                    <Camera className="w-8 h-8 text-emerald-500" />
                    <span className="text-xs font-bold text-emerald-700 dark:text-emerald-400">
                      Snap or Upload After-Clearing Photo Proof
                    </span>
                    <span className="text-[10px] text-slate-400">
                      Water flow must be clearly visible
                    </span>
                  </label>
                  <button
                    type="button"
                    onClick={() => {
                      setAfterPhotoUrl('/evidence/karasangal_blockage_cleared_after.jpg');
                      setPhotoPreview('/evidence/karasangal_blockage_cleared_after.jpg');
                    }}
                    className="mt-2 text-[10px] text-emerald-600 underline font-semibold"
                  >
                    Use Sample Cleared Proof Image
                  </button>
                </div>
              )}
            </div>

            {/* Officer Clearing Notes & MGNREGS person-days */}
            <div>
              <label className="block text-xs font-bold text-slate-700 dark:text-slate-300 mb-1.5">
                Officer Clearing Notes / Inspection Sign-off
              </label>
              <textarea
                rows={3}
                value={clearingNotes}
                onChange={(e) => setClearingNotes(e.target.value)}
                required
                placeholder="Describe actions taken, machinery / worker squad mobilized, debris disposal..."
                className="w-full text-xs px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-900 text-slate-800 dark:text-slate-200"
              />
            </div>

            <div className="grid grid-cols-2 gap-3">
              <div>
                <label className="block text-xs font-bold text-slate-700 dark:text-slate-300 mb-1">
                  MGNREGS Person-Days Utilized
                </label>
                <input
                  type="number"
                  min="0"
                  value={personDaysUsed}
                  onChange={(e) => setPersonDaysUsed(e.target.value)}
                  className="w-full text-xs px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-900 text-slate-800 dark:text-slate-200 font-bold"
                />
              </div>
              <div>
                <label className="block text-xs font-bold text-slate-700 dark:text-slate-300 mb-1">
                  Certifying Officer
                </label>
                <input
                  type="text"
                  disabled
                  value={user?.full_name || 'K. V. Ramanathan (Panchayat Secretary)'}
                  className="w-full text-xs px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-slate-100 dark:bg-slate-900 text-slate-500 font-bold"
                />
              </div>
            </div>

            {/* Footer Buttons */}
            <div className="flex items-center justify-end space-x-3 pt-3 border-t border-slate-100 dark:border-slate-700">
              <button
                type="button"
                onClick={onClose}
                className="px-4 py-2.5 rounded-xl border border-slate-200 dark:border-slate-700 text-slate-600 dark:text-slate-300 font-bold text-xs hover:bg-slate-100 dark:hover:bg-slate-700"
              >
                Cancel
              </button>
              <button
                type="submit"
                disabled={submitting}
                className="px-6 py-2.5 rounded-xl bg-emerald-600 hover:bg-emerald-700 text-white font-bold text-xs shadow-lg shadow-emerald-600/20 transition-all flex items-center space-x-1.5 disabled:opacity-50"
              >
                <ShieldCheck className="w-4 h-4" />
                <span>{submitting ? 'Verifying Proof...' : 'Approve & Clear Blockage'}</span>
              </button>
            </div>

          </form>
        )}

      </div>
    </div>
  );
}

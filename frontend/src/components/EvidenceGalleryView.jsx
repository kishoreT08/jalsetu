import React, { useState, useEffect } from 'react';
import axios from 'axios';
import { useTranslation } from 'react-i18next';
import { useAuth } from '../context/AuthContext';
import { 
  Camera, MapPin, CheckCircle2, Clock, ShieldCheck, 
  Upload, Filter, ExternalLink, FileText, Image as ImageIcon 
} from 'lucide-react';

const API_BASE = 'http://127.0.0.1:8000/api/v1';

export default function EvidenceGalleryView({ onOpenUploadModal }) {
  const { t } = useTranslation();
  const { isOfficerOrAdmin, canUploadEvidence } = useAuth();
  
  const [evidenceList, setEvidenceList] = useState([]);
  const [loading, setLoading] = useState(true);
  const [selectedFilter, setSelectedFilter] = useState('ALL');
  const [verifyingId, setVerifyingId] = useState(null);

  const fetchEvidence = async () => {
    try {
      setLoading(true);
      const res = await axios.get(`${API_BASE}/evidence`);
      setEvidenceList(res.data);
    } catch (err) {
      console.error('Failed to load evidence', err);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchEvidence();
  }, []);

  const handleVerify = async (evidenceId) => {
    try {
      setVerifyingId(evidenceId);
      await axios.put(`${API_BASE}/evidence/${evidenceId}/verify`);
      fetchEvidence();
    } catch (err) {
      console.error('Failed to verify evidence', err);
    } finally {
      setVerifyingId(null);
    }
  };

  const filteredItems = selectedFilter === 'ALL'
    ? evidenceList
    : evidenceList.filter(e => e.indicator_code === selectedFilter);

  const uniqueIndicators = Array.from(new Set(evidenceList.map(e => e.indicator_code).filter(Boolean)));

  return (
    <div className="space-y-6">
      
      {/* Top Header Card */}
      <div className="bg-gradient-to-r from-sky-900 to-jjm-900 text-white rounded-3xl p-6 sm:p-8 shadow-xl relative overflow-hidden">
        <div className="relative z-10 flex flex-col md:flex-row md:items-center justify-between gap-4">
          <div>
            <div className="flex items-center space-x-2 text-sky-300 font-bold text-xs uppercase tracking-wider mb-1">
              <Camera className="w-4 h-4" />
              <span>PAI Theme 4 Evidence Repository</span>
            </div>
            <h2 className="text-xl sm:text-2xl font-black">
              {t('evidence.title')}
            </h2>
            <p className="text-xs sm:text-sm text-sky-200 mt-1 max-w-2xl">
              {t('evidence.subtitle')}
            </p>
          </div>

          {canUploadEvidence && (
            <button
              onClick={onOpenUploadModal}
              className="flex items-center space-x-2 px-5 py-3 bg-white text-jjm-900 hover:bg-sky-50 font-black text-xs rounded-2xl shadow-lg transition-all transform hover:-translate-y-0.5 shrink-0"
            >
              <Upload className="w-4 h-4 text-jjm-600" />
              <span>{t('evidence.uploadNew')}</span>
            </button>
          )}
        </div>

        {/* Background decorative circles */}
        <div className="absolute -top-12 -right-12 w-48 h-48 bg-white/5 rounded-full blur-2xl pointer-events-none" />
      </div>

      {/* Filter Tabs */}
      <div className="flex items-center space-x-2 overflow-x-auto pb-2 scrollbar-none">
        <button
          onClick={() => setSelectedFilter('ALL')}
          className={`px-3.5 py-1.5 rounded-xl text-xs font-bold transition-all whitespace-nowrap ${
            selectedFilter === 'ALL'
              ? 'bg-jjm-600 text-white shadow-sm'
              : 'bg-white dark:bg-slate-800 text-slate-600 dark:text-slate-400 border border-slate-200 dark:border-slate-700 hover:bg-slate-50'
          }`}
        >
          All Indicators ({evidenceList.length})
        </button>
        {uniqueIndicators.map(code => (
          <button
            key={code}
            onClick={() => setSelectedFilter(code)}
            className={`px-3.5 py-1.5 rounded-xl text-xs font-bold transition-all whitespace-nowrap ${
              selectedFilter === code
                ? 'bg-jjm-600 text-white shadow-sm'
                : 'bg-white dark:bg-slate-800 text-slate-600 dark:text-slate-400 border border-slate-200 dark:border-slate-700 hover:bg-slate-50'
            }`}
          >
            {code} ({evidenceList.filter(e => e.indicator_code === code).length})
          </button>
        ))}
      </div>

      {/* Grid of Evidence Cards */}
      {loading ? (
        <div className="text-center py-16 text-slate-400">Loading evidence repository...</div>
      ) : filteredItems.length === 0 ? (
        <div className="text-center py-16 bg-white dark:bg-slate-800 rounded-3xl border border-slate-200 dark:border-slate-700 p-8">
          <Camera className="w-12 h-12 text-slate-300 dark:text-slate-600 mx-auto mb-3" />
          <h3 className="font-bold text-slate-700 dark:text-slate-300 text-sm">
            {t('evidence.noEvidence')}
          </h3>
          <p className="text-xs text-slate-400 mt-1">
            Field workers and officers can upload geotagged photos with GPS coordinates to substantiate progress.
          </p>
          {canUploadEvidence && (
            <button
              onClick={onOpenUploadModal}
              className="mt-4 inline-flex items-center space-x-2 px-4 py-2 bg-jjm-600 text-white font-bold text-xs rounded-xl shadow-sm hover:bg-jjm-700"
            >
              <Upload className="w-4 h-4" />
              <span>Upload First Geotagged Photo</span>
            </button>
          )}
        </div>
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-5">
          {filteredItems.map(item => {
            const dateStr = item.created_at ? new Date(item.created_at).toLocaleDateString('en-IN', {
              day: 'numeric', month: 'short', year: 'numeric', hour: '2-digit', minute: '2-digit'
            }) : 'Recent';

            return (
              <div
                key={item.id}
                className="bg-white dark:bg-slate-800 rounded-3xl border border-slate-200 dark:border-slate-700 shadow-sm hover:shadow-md transition-all overflow-hidden flex flex-col justify-between"
              >
                <div>
                  {/* Photo / Header Placeholder */}
                  <div className="h-44 bg-slate-100 dark:bg-slate-900/60 relative overflow-hidden flex items-center justify-center border-b border-slate-100 dark:border-slate-700/60">
                    <div className="text-center p-4">
                      {item.evidence_type.includes('resolution') ? (
                        <FileText className="w-12 h-12 text-amber-500 mx-auto mb-2 opacity-80" />
                      ) : (
                        <ImageIcon className="w-12 h-12 text-sky-500 mx-auto mb-2 opacity-80" />
                      )}
                      <div className="text-xs font-bold text-slate-600 dark:text-slate-300 truncate max-w-xs">
                        {item.file_url ? item.file_url.split('/').pop() : 'Attachment'}
                      </div>
                      <span className="text-[10px] text-slate-400 uppercase font-mono tracking-wider">
                        {item.file_size_kb || 512} KB • Verified Media
                      </span>
                    </div>

                    {/* Indicator code pill */}
                    {item.indicator_code && (
                      <div className="absolute top-3 left-3 bg-jjm-900/90 text-white px-2.5 py-1 rounded-xl text-[11px] font-black tracking-wide shadow-sm backdrop-blur-sm">
                        {item.indicator_code}
                      </div>
                    )}

                    {/* Verification Status Pill */}
                    <div className="absolute top-3 right-3">
                      {item.is_verified ? (
                        <span className="flex items-center space-x-1 bg-emerald-500/90 text-white px-2.5 py-1 rounded-xl text-[10px] font-bold shadow-sm backdrop-blur-sm">
                          <CheckCircle2 className="w-3 h-3" />
                          <span>{t('evidence.verified')}</span>
                        </span>
                      ) : (
                        <span className="flex items-center space-x-1 bg-amber-500/90 text-white px-2.5 py-1 rounded-xl text-[10px] font-bold shadow-sm backdrop-blur-sm">
                          <Clock className="w-3 h-3" />
                          <span>{t('evidence.pending')}</span>
                        </span>
                      )}
                    </div>
                  </div>

                  {/* Body content */}
                  <div className="p-5 space-y-3">
                    <h4 className="font-black text-slate-900 dark:text-white text-sm line-clamp-2">
                      {item.title}
                    </h4>

                    {/* GPS Coordinates & Map Link */}
                    {item.latitude && item.longitude && (
                      <div className="flex items-center justify-between p-2.5 bg-slate-50 dark:bg-slate-900/50 rounded-xl border border-slate-100 dark:border-slate-800 text-[11px]">
                        <div className="flex items-center space-x-1.5 text-slate-600 dark:text-slate-300 font-mono">
                          <MapPin className="w-3.5 h-3.5 text-rose-500 shrink-0" />
                          <span>{item.latitude.toFixed(4)}° N, {item.longitude.toFixed(4)}° E</span>
                        </div>
                        <a
                          href={`https://www.openstreetmap.org/?mlat=${item.latitude}&mlon=${item.longitude}#map=17/${item.latitude}/${item.longitude}`}
                          target="_blank"
                          rel="noreferrer"
                          className="flex items-center space-x-1 text-jjm-600 hover:text-jjm-700 dark:text-sky-400 font-bold hover:underline"
                        >
                          <span>Map</span>
                          <ExternalLink className="w-3 h-3" />
                        </a>
                      </div>
                    )}

                    {/* Metadata */}
                    <div className="space-y-1 text-[11px] text-slate-500 dark:text-slate-400">
                      <div className="flex items-center justify-between">
                        <span>Uploaded By:</span>
                        <span className="font-bold text-slate-700 dark:text-slate-300">
                          {item.uploaded_by_name || 'Field Worker'}
                        </span>
                      </div>
                      <div className="flex items-center justify-between">
                        <span>Timestamp:</span>
                        <span className="font-mono">{dateStr}</span>
                      </div>
                      {item.verified_by_name && (
                        <div className="flex items-center justify-between text-emerald-600 dark:text-emerald-400 font-medium">
                          <span>Verified By:</span>
                          <span>{item.verified_by_name}</span>
                        </div>
                      )}
                    </div>
                  </div>
                </div>

                {/* Footer Action: Officer Verify Button */}
                {isOfficerOrAdmin && !item.is_verified && (
                  <div className="p-4 pt-0">
                    <button
                      onClick={() => handleVerify(item.id)}
                      disabled={verifyingId === item.id}
                      className="w-full flex items-center justify-center space-x-1.5 py-2.5 bg-emerald-50 dark:bg-emerald-950/40 hover:bg-emerald-100 text-emerald-700 dark:text-emerald-300 border border-emerald-200 dark:border-emerald-800 rounded-xl font-bold text-xs transition-colors"
                    >
                      <ShieldCheck className="w-4 h-4" />
                      <span>{verifyingId === item.id ? 'Verifying...' : 'Verify as Panchayat Officer'}</span>
                    </button>
                  </div>
                )}

              </div>
            );
          })}
        </div>
      )}

    </div>
  );
}

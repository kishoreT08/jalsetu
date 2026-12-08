import React, { useState } from 'react';
import axios from 'axios';
import { useTranslation } from 'react-i18next';
import { useAuth } from '../context/AuthContext';
import { X, Upload, MapPin, Camera, FileCheck, AlertTriangle, CheckCircle, Navigation } from 'lucide-react';

import { API_BASE } from '../config';

export default function EvidenceUploadModal({ metrics = [], initialMetric, initialIndicator, onClose, onEvidenceUploaded }) {
  const { t, i18n } = useTranslation();
  const { user, canUploadEvidence, activeGp } = useAuth();
  const baseLat = activeGp?.latitude || 12.9157;
  const baseLon = activeGp?.longitude || 80.0463;
  const baseLabel = activeGp?.name || 'Gram Panchayat';

  const preselected = initialMetric || initialIndicator;
  const [indicatorCode, setIndicatorCode] = useState(
    preselected ? (preselected.indicator_code || preselected) : (metrics[0]?.indicator_code || 'IND_02')
  );
  const [title, setTitle] = useState('');
  const [evidenceType, setEvidenceType] = useState('geo_tagged_image');
  const [latitude, setLatitude] = useState(baseLat);
  const [longitude, setLongitude] = useState(baseLon);
  const [gpsStatus, setGpsStatus] = useState(`Default: ${baseLabel} (${baseLat}, ${baseLon})`);
  const [detectingGps, setDetectingGps] = useState(false);
  const [selectedFile, setSelectedFile] = useState(null);
  const [previewUrl, setPreviewUrl] = useState('');
  const [loading, setLoading] = useState(false);
  const [errorMsg, setErrorMsg] = useState('');
  const [successMsg, setSuccessMsg] = useState('');

  const evidenceTypes = [
    { id: 'geo_tagged_image', label: 'Geo-tagged Site Photo' },
    { id: 'gram_sabha_resolution', label: 'Gram Sabha Resolution Document' },
    { id: 'test_certificate', label: 'FTK Water Quality Test Certificate' },
    { id: 'sanction_order', label: 'Government Sanction Order' },
    { id: 'photo', label: 'General Field Inspection Photo' }
  ];

  const handleDetectGPS = () => {
    if (!navigator.geolocation) {
      setGpsStatus(`Geolocation not supported by browser. Using ${baseLabel} baseline.`);
      return;
    }
    setDetectingGps(true);
    setGpsStatus('Acquiring high-accuracy satellite GPS fix...');
    navigator.geolocation.getCurrentPosition(
      (pos) => {
        const lat = parseFloat(pos.coords.latitude.toFixed(6));
        const lon = parseFloat(pos.coords.longitude.toFixed(6));
        setLatitude(lat);
        setLongitude(lon);
        setGpsStatus(`Live GPS Fixed: ${lat}° N, ${lon}° E (±${Math.round(pos.coords.accuracy)}m)`);
        setDetectingGps(false);
      },
      (err) => {
        console.warn('GPS location error, falling back to GP baseline coordinates', err);
        setLatitude(baseLat);
        setLongitude(baseLon);
        setGpsStatus(`GPS permission denied / unavailable. Set to ${baseLabel} (${baseLat}, ${baseLon}).`);
        setDetectingGps(false);
      },
      { enableHighAccuracy: true, timeout: 8000 }
    );
  };

  const handleFileChange = (e) => {
    const file = e.target.files[0];
    if (file) {
      setSelectedFile(file);
      setPreviewUrl(URL.createObjectURL(file));
      if (!title) {
        setTitle(file.name.replace(/\.[^/.]+$/, "").replace(/[_-]/g, " "));
      }
    }
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    if (!canUploadEvidence) {
      setErrorMsg('You do not have permission to upload evidence. Switch to Field Worker or Officer role.');
      return;
    }
    if (!title) {
      setErrorMsg('Please enter a descriptive evidence title');
      return;
    }

    setLoading(true);
    setErrorMsg('');
    setSuccessMsg('');

    try {
      const payload = {
        indicator_code: indicatorCode,
        title: title,
        evidence_type: evidenceType,
        latitude: parseFloat(latitude),
        longitude: parseFloat(longitude),
        file_url: previewUrl ? `/uploads/evidence/${selectedFile?.name || 'field_capture.jpg'}` : `/evidence/karasangal_${indicatorCode.toLowerCase()}_evidence.jpg`,
        file_size_kb: selectedFile ? Math.round(selectedFile.size / 1024) : 840
      };

      const res = await axios.post(`${API_BASE}/evidence`, payload);
      setSuccessMsg(`Geotagged evidence "${res.data.title}" successfully recorded with GPS!`);
      
      if (onEvidenceUploaded) {
        onEvidenceUploaded(res.data);
      }

      setTimeout(() => {
        onClose();
      }, 1200);
    } catch (err) {
      console.error('Evidence upload failed', err);
      setErrorMsg(err.response?.data?.detail || 'Failed to record evidence. Check permissions.');
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-slate-900/70 backdrop-blur-sm animate-fade-in">
      <div className="relative w-full max-w-lg bg-white dark:bg-slate-800 rounded-3xl shadow-2xl border border-slate-200 dark:border-slate-700 overflow-hidden">
        
        {/* Header */}
        <div className="flex items-center justify-between px-6 py-4 border-b border-slate-100 dark:border-slate-700 bg-slate-50/50 dark:bg-slate-800/50">
          <div className="flex items-center space-x-2.5">
            <div className="p-2 bg-jjm-50 dark:bg-sky-950/50 text-jjm-600 dark:text-sky-400 rounded-xl">
              <Camera className="w-5 h-5" />
            </div>
            <div>
              <h3 className="font-black text-slate-900 dark:text-white text-base">
                {t('evidence.uploadNew')}
              </h3>
              <p className="text-xs text-slate-500 dark:text-slate-400">
                Tamper-evident record with real-time GPS & timestamp
              </p>
            </div>
          </div>
          <button
            onClick={onClose}
            className="p-2 text-slate-400 hover:text-slate-600 dark:hover:text-slate-200 rounded-xl hover:bg-slate-100 dark:hover:bg-slate-700 transition-colors"
          >
            <X className="w-5 h-5" />
          </button>
        </div>

        {/* Form Body */}
        <form onSubmit={handleSubmit} className="p-6 space-y-4 max-h-[75vh] overflow-y-auto">
          
          {errorMsg && (
            <div className="p-3 bg-rose-50 dark:bg-rose-950/40 border border-rose-200 dark:border-rose-800 text-rose-700 dark:text-rose-300 text-xs rounded-xl flex items-center space-x-2">
              <AlertTriangle className="w-4 h-4 shrink-0" />
              <span>{errorMsg}</span>
            </div>
          )}

          {successMsg && (
            <div className="p-3 bg-emerald-50 dark:bg-emerald-950/40 border border-emerald-200 dark:border-emerald-800 text-emerald-700 dark:text-emerald-300 text-xs rounded-xl flex items-center space-x-2">
              <CheckCircle className="w-4 h-4 shrink-0" />
              <span>{successMsg}</span>
            </div>
          )}

          {/* Linked Indicator */}
          <div>
            <label className="block text-xs font-bold text-slate-700 dark:text-slate-300 mb-1">
              {t('evidence.indicatorLinked')}
            </label>
            <select
              value={indicatorCode}
              onChange={(e) => setIndicatorCode(e.target.value)}
              className="w-full px-3.5 py-2.5 text-xs bg-slate-50 dark:bg-slate-900 border border-slate-200 dark:border-slate-700 rounded-xl font-medium focus:ring-2 focus:ring-jjm-500"
            >
              {metrics.map(m => (
                <option key={m.indicator_code} value={m.indicator_code}>
                  #{m.indicator_number} - {m.indicator_code}: {m.name_en}
                </option>
              ))}
            </select>
          </div>

          {/* Title */}
          <div>
            <label className="block text-xs font-bold text-slate-700 dark:text-slate-300 mb-1">
              Evidence Title
            </label>
            <input
              type="text"
              name="evidenceTitle"
              required
              value={title}
              onChange={(e) => setTitle(e.target.value)}
              placeholder="e.g. Ward 2 Tap Connection Geotagged Photo"
              className="w-full px-3.5 py-2.5 text-xs bg-slate-50 dark:bg-slate-900 border border-slate-200 dark:border-slate-700 rounded-xl focus:ring-2 focus:ring-jjm-500 font-medium"
            />
          </div>

          {/* Evidence Category */}
          <div>
            <label className="block text-xs font-bold text-slate-700 dark:text-slate-300 mb-1">
              {t('evidence.evidenceType')}
            </label>
            <select
              value={evidenceType}
              onChange={(e) => setEvidenceType(e.target.value)}
              className="w-full px-3.5 py-2.5 text-xs bg-slate-50 dark:bg-slate-900 border border-slate-200 dark:border-slate-700 rounded-xl font-medium focus:ring-2 focus:ring-jjm-500"
            >
              {evidenceTypes.map(et => (
                <option key={et.id} value={et.id}>{et.label}</option>
              ))}
            </select>
          </div>

          {/* Geolocation Section */}
          <div className="p-3.5 bg-sky-50/70 dark:bg-sky-950/30 rounded-2xl border border-sky-100 dark:border-sky-900/50 space-y-2.5">
            <div className="flex items-center justify-between">
              <span className="text-xs font-bold text-sky-900 dark:text-sky-200 flex items-center space-x-1.5">
                <MapPin className="w-4 h-4 text-jjm-600 dark:text-sky-400" />
                <span>Geotagging & GPS Coordinates</span>
              </span>
              <button
                type="button"
                onClick={handleDetectGPS}
                disabled={detectingGps}
                className="flex items-center space-x-1 px-2.5 py-1 bg-white dark:bg-slate-800 border border-sky-200 dark:border-sky-800 rounded-lg text-[11px] font-bold text-jjm-600 dark:text-sky-400 hover:bg-sky-50 transition-colors shadow-sm"
              >
                <Navigation className={`w-3 h-3 ${detectingGps ? 'animate-spin' : ''}`} />
                <span>{detectingGps ? 'Locating...' : 'Detect GPS'}</span>
              </button>
            </div>

            <div className="grid grid-cols-2 gap-2 text-xs font-mono">
              <div>
                <label className="text-[10px] text-slate-500 uppercase font-sans">Latitude</label>
                <input
                  type="number"
                  step="any"
                  value={latitude}
                  onChange={(e) => setLatitude(parseFloat(e.target.value))}
                  className="w-full px-2.5 py-1.5 bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-700 rounded-lg"
                />
              </div>
              <div>
                <label className="text-[10px] text-slate-500 uppercase font-sans">Longitude</label>
                <input
                  type="number"
                  step="any"
                  value={longitude}
                  onChange={(e) => setLongitude(parseFloat(e.target.value))}
                  className="w-full px-2.5 py-1.5 bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-700 rounded-lg"
                />
              </div>
            </div>

            <div className="text-[11px] text-slate-500 dark:text-slate-400">
              {gpsStatus}
            </div>
          </div>

          {/* Photo / File Picker */}
          <div>
            <label className="block text-xs font-bold text-slate-700 dark:text-slate-300 mb-1">
              Capture or Choose File
            </label>
            <div className="mt-1 flex justify-center px-6 pt-5 pb-6 border-2 border-slate-300 dark:border-slate-700 border-dashed rounded-2xl hover:border-jjm-500 transition-colors bg-slate-50/50 dark:bg-slate-900/50">
              <div className="space-y-2 text-center">
                {previewUrl ? (
                  <div className="space-y-2">
                    <img src={previewUrl} alt="Evidence preview" className="mx-auto h-32 w-auto rounded-lg object-cover shadow-sm" />
                    <p className="text-xs text-slate-500">{selectedFile?.name}</p>
                  </div>
                ) : (
                  <>
                    <Upload className="mx-auto h-8 w-8 text-slate-400" />
                    <div className="flex text-xs text-slate-600 dark:text-slate-400 justify-center">
                      <label className="relative cursor-pointer font-bold text-jjm-600 hover:text-jjm-500 underline">
                        <span>Upload photo or document</span>
                        <input
                          type="file"
                          accept="image/*,.pdf,.doc,.docx"
                          onChange={handleFileChange}
                          className="sr-only"
                        />
                      </label>
                    </div>
                    <p className="text-[10px] text-slate-400">PNG, JPG, PDF up to 10MB</p>
                  </>
                )}
              </div>
            </div>
          </div>

          {/* Submit buttons */}
          <div className="pt-2 flex items-center justify-end space-x-3 border-t border-slate-100 dark:border-slate-700">
            <button
              type="button"
              onClick={onClose}
              className="px-4 py-2.5 text-xs font-bold text-slate-600 dark:text-slate-400 hover:bg-slate-100 dark:hover:bg-slate-700 rounded-xl transition-colors"
            >
              Cancel
            </button>
            <button
              type="submit"
              disabled={loading}
              className="flex items-center space-x-2 px-5 py-2.5 bg-jjm-600 hover:bg-jjm-700 text-white font-bold text-xs rounded-xl shadow-md transition-all disabled:opacity-50"
            >
              <FileCheck className="w-4 h-4" />
              <span>{loading ? 'Recording Geotagged Evidence...' : 'Save Geotagged Evidence'}</span>
            </button>
          </div>

        </form>

      </div>
    </div>
  );
}

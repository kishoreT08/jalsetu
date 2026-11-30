import React, { useState, useEffect } from 'react';
import axios from 'axios';
import { useTranslation } from 'react-i18next';
import { useAuth } from '../context/AuthContext';
import { Camera, MapPin, X, CheckCircle2, AlertCircle, Navigation, Upload, Clock } from 'lucide-react';

const API_BASE = 'http://127.0.0.1:8000/api/v1';

export default function SubmitTaskProofModal({ isOpen, onClose, task, onProofSubmitted }) {
  const { t } = useTranslation();
  const { token, user } = useAuth();

  const [submissionNotes, setSubmissionNotes] = useState('');
  const [photoUrl, setPhotoUrl] = useState('');
  const [selectedFile, setSelectedFile] = useState(null);
  const [previewUrl, setPreviewUrl] = useState('');
  
  // Geotagging GPS states (Default: Karasangal GP 12.9157, 80.0463)
  const [latitude, setLatitude] = useState(12.9157);
  const [longitude, setLongitude] = useState(80.0463);
  const [detectingGps, setDetectingGps] = useState(false);
  const [gpsStatus, setGpsStatus] = useState('Baseline: Karasangal Gram Panchayat (12.9157, 80.0463)');

  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);
  const [success, setSuccess] = useState(false);

  useEffect(() => {
    if (isOpen && task) {
      setSubmissionNotes('');
      setSelectedFile(null);
      setPreviewUrl('');
      setError(null);
      setSuccess(false);
      setLatitude(12.9157);
      setLongitude(80.0463);
      setGpsStatus('Baseline: Karasangal Gram Panchayat (12.9157, 80.0463)');
      const defaultImg = `/evidence/karasangal_${task.indicator_code ? task.indicator_code.toLowerCase() : 'ind_04'}_after_proof.jpg`;
      setPhotoUrl(defaultImg);
    }
  }, [isOpen, task]);

  if (!isOpen || !task) return null;

  const handleDetectGPS = () => {
    if (!navigator.geolocation) {
      setGpsStatus('Geolocation not supported by device. Using Karasangal GP coordinates.');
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
        setGpsStatus(`GPS Fixed: ${lat}° N, ${lon}° E (±${Math.round(pos.coords.accuracy)}m)`);
        setDetectingGps(false);
      },
      (err) => {
        console.warn('GPS location error, using Karasangal coordinates', err);
        setLatitude(12.9157);
        setLongitude(80.0463);
        setGpsStatus('GPS permission unavailable. Used Karasangal GP (12.9157, 80.0463).');
        setDetectingGps(false);
      },
      { enableHighAccuracy: true, timeout: 8000 }
    );
  };

  const handleFileChange = (e) => {
    const file = e.target.files[0];
    if (file) {
      setSelectedFile(file);
      const objUrl = URL.createObjectURL(file);
      setPreviewUrl(objUrl);
      setPhotoUrl(objUrl);
    }
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    if (!submissionNotes.trim()) {
      setError('Please provide completion remarks or notes about the work done.');
      return;
    }

    setLoading(true);
    setError(null);
    setSuccess(false);

    try {
      const headers = token ? { Authorization: `Bearer ${token}` } : {};
      const payload = {
        title: `After-Work Completion Proof: ${task.title}`,
        file_url: previewUrl ? `/uploads/evidence/${selectedFile?.name || 'after_proof.jpg'}` : photoUrl,
        file_size_kb: selectedFile ? Math.round(selectedFile.size / 1024) : 720,
        latitude: parseFloat(latitude),
        longitude: parseFloat(longitude),
        submission_notes: submissionNotes.trim()
      };

      const res = await axios.post(`${API_BASE}/tasks/${task.id}/submit-proof`, payload, { headers });
      setSuccess(true);
      if (onProofSubmitted) {
        onProofSubmitted(res.data);
      }
      setTimeout(() => {
        onClose();
        setSuccess(false);
      }, 1200);
    } catch (err) {
      console.error('Error submitting proof:', err);
      setError(err.response?.data?.detail || 'Failed to submit after-work proof. Please try again.');
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-slate-900/60 backdrop-blur-sm animate-fade-in">
      <div className="bg-white dark:bg-slate-800 rounded-3xl max-w-xl w-full p-6 shadow-2xl border border-slate-100 dark:border-slate-700 max-h-[90vh] overflow-y-auto">
        
        {/* Header */}
        <div className="flex items-center justify-between pb-4 border-b border-slate-100 dark:border-slate-700">
          <div className="flex items-center space-x-3">
            <div className="w-10 h-10 rounded-2xl bg-amber-50 dark:bg-amber-900/40 text-amber-600 dark:text-amber-400 flex items-center justify-center font-bold">
              <Camera className="w-5 h-5" />
            </div>
            <div>
              <h3 className="text-lg font-black text-slate-900 dark:text-white">
                Submit After-Work Proof
              </h3>
              <p className="text-xs text-slate-500 dark:text-slate-400">
                Mandatory geotagged photo & GPS for Panchayat Officer approval
              </p>
            </div>
          </div>
          <button
            onClick={onClose}
            className="p-2 rounded-xl text-slate-400 hover:text-slate-600 hover:bg-slate-100 dark:hover:bg-slate-700 transition-colors"
          >
            <X className="w-5 h-5" />
          </button>
        </div>

        {/* Task Summary Banner */}
        <div className="mt-4 p-3.5 bg-slate-50 dark:bg-slate-900/50 rounded-2xl border border-slate-200 dark:border-slate-700 space-y-1">
          <div className="flex items-center justify-between text-xs">
            <span className="font-mono font-bold text-jjm-600 dark:text-sky-400">
              {task.indicator_code || 'Indicator Task'}
            </span>
            <span className="text-slate-500 font-medium flex items-center space-x-1">
              <Clock className="w-3.5 h-3.5" />
              <span>Due: {task.due_date || 'No deadline'}</span>
            </span>
          </div>
          <h4 className="text-sm font-black text-slate-800 dark:text-slate-100">
            {task.title}
          </h4>
          {task.rejection_reason && (
            <div className="mt-2 p-2.5 bg-rose-50 dark:bg-rose-950/40 border border-rose-200 dark:border-rose-900 rounded-xl text-xs text-rose-700 dark:text-rose-300">
              <strong>Previous Rejection Reason: </strong> {task.rejection_reason}
            </div>
          )}
        </div>

        {/* Form */}
        <form onSubmit={handleSubmit} className="mt-4 space-y-4">
          
          {/* Work Remarks */}
          <div>
            <label className="block text-xs font-bold text-slate-700 dark:text-slate-300 uppercase tracking-wider mb-1">
              Work Completion Remarks / Notes *
            </label>
            <textarea
              required
              rows={3}
              value={submissionNotes}
              onChange={(e) => setSubmissionNotes(e.target.value)}
              placeholder="e.g. Desilting of Karasangal pond completed. Stone bunds repaired and deep silt cleared across 1.2 acres."
              className="w-full px-3.5 py-2.5 text-xs rounded-xl border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-900 text-slate-900 dark:text-white focus:ring-2 focus:ring-jjm-500 focus:outline-none"
            />
          </div>

          {/* After-Work Photo Upload */}
          <div>
            <label className="block text-xs font-bold text-slate-700 dark:text-slate-300 uppercase tracking-wider mb-1">
              After-Work Geotagged Photo *
            </label>
            <div className="border-2 border-dashed border-slate-300 dark:border-slate-600 rounded-2xl p-4 text-center hover:border-jjm-500 transition-colors bg-slate-50/50 dark:bg-slate-900/30">
              {previewUrl ? (
                <div className="space-y-2">
                  <img
                    src={previewUrl}
                    alt="After-work preview"
                    className="max-h-44 mx-auto rounded-xl object-cover shadow-sm border border-slate-200 dark:border-slate-700"
                  />
                  <p className="text-xs text-emerald-600 dark:text-emerald-400 font-bold">
                    ✓ Photo captured: {selectedFile?.name || 'field_after_work.jpg'}
                  </p>
                </div>
              ) : (
                <div className="space-y-2 py-2">
                  <Upload className="w-8 h-8 mx-auto text-slate-400" />
                  <p className="text-xs text-slate-600 dark:text-slate-400 font-medium">
                    Upload after-work completion photo from site camera
                  </p>
                </div>
              )}
              <input
                type="file"
                accept="image/*"
                capture="environment"
                onChange={handleFileChange}
                className="mt-2 block w-full text-xs text-slate-500 file:mr-3 file:py-1.5 file:px-3 file:rounded-xl file:border-0 file:text-xs file:font-bold file:bg-jjm-50 file:text-jjm-700 hover:file:bg-jjm-100 dark:file:bg-slate-800 dark:file:text-sky-300 cursor-pointer"
              />
            </div>
            {!previewUrl && (
              <div className="mt-2">
                <label className="block text-[11px] text-slate-500 dark:text-slate-400 mb-0.5">
                  Or provide image file path / URL:
                </label>
                <input
                  type="text"
                  value={photoUrl}
                  onChange={(e) => setPhotoUrl(e.target.value)}
                  placeholder="/evidence/karasangal_after_work.jpg"
                  className="w-full px-3 py-1.5 text-xs rounded-xl border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-900 text-slate-900 dark:text-white"
                />
              </div>
            )}
          </div>

          {/* GPS Geotagging Inputs & Detection */}
          <div className="p-3.5 bg-slate-50 dark:bg-slate-900/50 rounded-2xl border border-slate-200 dark:border-slate-700 space-y-2">
            <div className="flex items-center justify-between">
              <span className="text-xs font-bold text-slate-700 dark:text-slate-300 flex items-center space-x-1.5">
                <MapPin className="w-3.5 h-3.5 text-rose-500" />
                <span>Geotagged GPS Location (Mandatory)</span>
              </span>
              <button
                type="button"
                onClick={handleDetectGPS}
                disabled={detectingGps}
                className="flex items-center space-x-1 px-2.5 py-1 text-[11px] font-bold bg-jjm-600 hover:bg-jjm-700 text-white rounded-lg shadow-sm transition-colors"
              >
                <Navigation className={`w-3 h-3 ${detectingGps ? 'animate-spin' : ''}`} />
                <span>{detectingGps ? 'Locating...' : 'Detect GPS'}</span>
              </button>
            </div>

            <div className="grid grid-cols-2 gap-3">
              <div>
                <label className="block text-[10px] text-slate-500 font-bold uppercase">Latitude</label>
                <input
                  type="number"
                  step="0.000001"
                  required
                  value={latitude}
                  onChange={(e) => setLatitude(parseFloat(e.target.value))}
                  className="w-full px-2.5 py-1.5 text-xs rounded-lg border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-900 font-mono text-slate-900 dark:text-white"
                />
              </div>
              <div>
                <label className="block text-[10px] text-slate-500 font-bold uppercase">Longitude</label>
                <input
                  type="number"
                  step="0.000001"
                  required
                  value={longitude}
                  onChange={(e) => setLongitude(parseFloat(e.target.value))}
                  className="w-full px-2.5 py-1.5 text-xs rounded-lg border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-900 font-mono text-slate-900 dark:text-white"
                />
              </div>
            </div>

            <div className="text-[11px] text-slate-500 dark:text-slate-400">
              {gpsStatus}
            </div>
          </div>

          {/* Feedback messages */}
          {error && (
            <div className="flex items-center space-x-2 p-3 bg-rose-50 dark:bg-rose-950/40 text-rose-700 dark:text-rose-300 rounded-xl text-xs font-semibold border border-rose-200 dark:border-rose-900">
              <AlertCircle className="w-4 h-4 shrink-0" />
              <span>{error}</span>
            </div>
          )}

          {success && (
            <div className="flex items-center space-x-2 p-3 bg-emerald-50 dark:bg-emerald-950/40 text-emerald-700 dark:text-emerald-300 rounded-xl text-xs font-semibold border border-emerald-200 dark:border-emerald-900">
              <CheckCircle2 className="w-4 h-4 shrink-0" />
              <span>Proof submitted successfully! Sent to Panchayat Officer for verification.</span>
            </div>
          )}

          {/* Actions */}
          <div className="flex items-center justify-end space-x-3 pt-2">
            <button
              type="button"
              onClick={onClose}
              disabled={loading}
              className="px-4 py-2.5 rounded-xl text-xs font-bold text-slate-600 dark:text-slate-300 hover:bg-slate-100 dark:hover:bg-slate-700 transition-colors"
            >
              Cancel
            </button>
            <button
              type="submit"
              disabled={loading}
              className="flex items-center space-x-2 px-5 py-2.5 rounded-xl text-xs font-bold bg-amber-600 hover:bg-amber-700 text-white shadow-md shadow-amber-600/20 disabled:opacity-50 transition-all"
            >
              <Camera className="w-4 h-4" />
              <span>{loading ? 'Submitting...' : 'Submit Geotagged Proof'}</span>
            </button>
          </div>

        </form>

      </div>
    </div>
  );
}

import React, { useState } from 'react';
import axios from 'axios';
import { useTranslation } from 'react-i18next';
import { useAuth } from '../context/AuthContext';
import { Calendar, Users, MapPin, FileText, CheckCircle2, AlertCircle, X } from 'lucide-react';

const API_BASE = 'http://127.0.0.1:8000/api/v1';

export default function CreateMeetingModal({ isOpen, onClose, onMeetingCreated }) {
  const { t } = useTranslation();
  const { token } = useAuth();

  const [formData, setFormData] = useState({
    title: '',
    meeting_type: 'gram_sabha',
    meeting_date: new Date().toISOString().slice(0, 16),
    location: 'Karasangal Panchayat Community Hall, Kundrathur',
    total_attendees: 120,
    women_attendees: 65,
    minutes_text: ''
  });

  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);
  const [success, setSuccess] = useState(false);

  if (!isOpen) return null;

  const handleSubmit = async (e) => {
    e.preventDefault();
    setLoading(true);
    setError(null);
    setSuccess(false);

    try {
      const headers = token ? { Authorization: `Bearer ${token}` } : {};
      const payload = {
        title: formData.title || undefined,
        meeting_type: formData.meeting_type,
        meeting_date: new Date(formData.meeting_date).toISOString(),
        location: formData.location,
        total_attendees: parseInt(formData.total_attendees, 10) || 0,
        women_attendees: parseInt(formData.women_attendees, 10) || 0,
        minutes_text: formData.minutes_text || undefined
      };

      const res = await axios.post(`${API_BASE}/meetings`, payload, { headers });
      setSuccess(true);
      if (onMeetingCreated) {
        onMeetingCreated(res.data);
      }
      setTimeout(() => {
        onClose();
        setSuccess(false);
      }, 1200);
    } catch (err) {
      console.error('Error creating meeting:', err);
      setError(err.response?.data?.detail || 'Failed to create meeting');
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
            <div className="w-10 h-10 rounded-2xl bg-jjm-50 dark:bg-jjm-900/40 text-jjm-600 dark:text-jjm-400 flex items-center justify-center font-bold">
              <Calendar className="w-5 h-5" />
            </div>
            <div>
              <h2 className="text-lg font-black text-slate-900 dark:text-white">
                {t('meetings.scheduleBtn') || 'Schedule Gram Sabha Meeting'}
              </h2>
              <p className="text-xs text-slate-500 dark:text-slate-400">
                Karasangal Gram Panchayat, Kundrathur
              </p>
            </div>
          </div>
          <button
            onClick={onClose}
            className="p-2 text-slate-400 hover:text-slate-600 dark:hover:text-slate-200 rounded-full hover:bg-slate-100 dark:hover:bg-slate-700"
          >
            <X className="w-5 h-5" />
          </button>
        </div>

        {/* Informational Callout */}
        <div className="mt-4 p-3.5 bg-sky-50 dark:bg-sky-950/40 border border-sky-200 dark:border-sky-800/60 rounded-2xl text-xs text-sky-800 dark:text-sky-300 flex items-start space-x-2.5">
          <CheckCircle2 className="w-4 h-4 text-sky-600 dark:text-sky-400 shrink-0 mt-0.5" />
          <div>
            <span className="font-bold">Automated 10 PAI Indicators Agenda:</span>
            <p className="mt-0.5 text-sky-700 dark:text-sky-400">
              {t('meetings.agendaNotice') ||
                'All 10 PAI Theme 4 indicators will automatically be generated in the agenda. Any unfinished decisions from the previous Gram Sabha will automatically carry over.'}
            </p>
          </div>
        </div>

        {error && (
          <div className="mt-3 p-3 bg-rose-50 dark:bg-rose-950/40 border border-rose-200 dark:border-rose-800/60 rounded-2xl text-xs text-rose-700 dark:text-rose-300 flex items-center space-x-2">
            <AlertCircle className="w-4 h-4 shrink-0" />
            <span>{error}</span>
          </div>
        )}

        {success && (
          <div className="mt-3 p-3 bg-emerald-50 dark:bg-emerald-950/40 border border-emerald-200 dark:border-emerald-800/60 rounded-2xl text-xs text-emerald-700 dark:text-emerald-300 flex items-center space-x-2">
            <CheckCircle2 className="w-4 h-4 shrink-0 text-emerald-600" />
            <span>Meeting created successfully with all 10 indicator agenda items!</span>
          </div>
        )}

        {/* Form */}
        <form onSubmit={handleSubmit} className="mt-4 space-y-4">
          <div>
            <label className="block text-xs font-bold text-slate-700 dark:text-slate-300 mb-1">
              Meeting Title / Description
            </label>
            <input
              type="text"
              placeholder="e.g. Gram Sabha - Q2 Water Review & Monsoon Planning"
              value={formData.title}
              onChange={(e) => setFormData({ ...formData, title: e.target.value })}
              className="w-full px-3.5 py-2.5 bg-slate-50 dark:bg-slate-900 border border-slate-200 dark:border-slate-700 rounded-xl text-sm focus:ring-2 focus:ring-jjm-500 outline-none"
            />
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
            <div>
              <label className="block text-xs font-bold text-slate-700 dark:text-slate-300 mb-1">
                Meeting Type
              </label>
              <select
                value={formData.meeting_type}
                onChange={(e) => setFormData({ ...formData, meeting_type: e.target.value })}
                className="w-full px-3.5 py-2.5 bg-slate-50 dark:bg-slate-900 border border-slate-200 dark:border-slate-700 rounded-xl text-sm focus:ring-2 focus:ring-jjm-500 outline-none"
              >
                <option value="gram_sabha">Gram Sabha (Village Assembly)</option>
                <option value="vwsc">VWSC / Paani Samiti</option>
                <option value="ward_sabha">Ward Sabha</option>
                <option value="panchayat_council">Panchayat Council</option>
              </select>
            </div>

            <div>
              <label className="block text-xs font-bold text-slate-700 dark:text-slate-300 mb-1">
                Date & Time
              </label>
              <input
                type="datetime-local"
                required
                value={formData.meeting_date}
                onChange={(e) => setFormData({ ...formData, meeting_date: e.target.value })}
                className="w-full px-3.5 py-2.5 bg-slate-50 dark:bg-slate-900 border border-slate-200 dark:border-slate-700 rounded-xl text-sm focus:ring-2 focus:ring-jjm-500 outline-none"
              />
            </div>
          </div>

          <div>
            <label htmlFor="meeting-location" className="block text-xs font-bold text-slate-700 dark:text-slate-300 mb-1">
              Location / Venue
            </label>
            <input
              id="meeting-location"
              type="text"
              required
              placeholder="Location / Venue"
              value={formData.location}
              onChange={(e) => setFormData({ ...formData, location: e.target.value })}
              className="w-full px-3.5 py-2.5 bg-slate-50 dark:bg-slate-900 border border-slate-200 dark:border-slate-700 rounded-xl text-sm focus:ring-2 focus:ring-jjm-500 outline-none"
            />
          </div>

          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="block text-xs font-bold text-slate-700 dark:text-slate-300 mb-1">
                Total Attendees
              </label>
              <input
                type="number"
                min="0"
                value={formData.total_attendees}
                onChange={(e) => setFormData({ ...formData, total_attendees: e.target.value })}
                className="w-full px-3.5 py-2.5 bg-slate-50 dark:bg-slate-900 border border-slate-200 dark:border-slate-700 rounded-xl text-sm focus:ring-2 focus:ring-jjm-500 outline-none"
              />
            </div>

            <div>
              <label className="block text-xs font-bold text-slate-700 dark:text-slate-300 mb-1">
                Women Attendees (≥50% LSDG)
              </label>
              <input
                type="number"
                min="0"
                value={formData.women_attendees}
                onChange={(e) => setFormData({ ...formData, women_attendees: e.target.value })}
                className="w-full px-3.5 py-2.5 bg-slate-50 dark:bg-slate-900 border border-slate-200 dark:border-slate-700 rounded-xl text-sm focus:ring-2 focus:ring-jjm-500 outline-none"
              />
            </div>
          </div>

          <div>
            <label className="block text-xs font-bold text-slate-700 dark:text-slate-300 mb-1">
              Minutes & Discussion Objectives
            </label>
            <textarea
              rows="3"
              placeholder="Key notes, resolutions, or objectives discussed in this assembly..."
              value={formData.minutes_text}
              onChange={(e) => setFormData({ ...formData, minutes_text: e.target.value })}
              className="w-full px-3.5 py-2.5 bg-slate-50 dark:bg-slate-900 border border-slate-200 dark:border-slate-700 rounded-xl text-sm focus:ring-2 focus:ring-jjm-500 outline-none resize-none"
            />
          </div>

          <div className="flex items-center justify-end space-x-3 pt-4 border-t border-slate-100 dark:border-slate-700">
            <button
              type="button"
              onClick={onClose}
              className="px-4 py-2 text-xs font-bold text-slate-600 dark:text-slate-400 hover:bg-slate-100 dark:hover:bg-slate-700 rounded-xl"
            >
              Cancel
            </button>
            <button
              type="submit"
              disabled={loading}
              className="px-5 py-2.5 bg-jjm-600 hover:bg-jjm-700 text-white rounded-xl text-xs font-black shadow-md shadow-jjm-600/25 disabled:opacity-50 transition-all flex items-center space-x-1.5"
            >
              {loading ? (
                <span>Creating Meeting...</span>
              ) : (
                <>
                  <CheckCircle2 className="w-4 h-4" />
                  <span>Create Meeting & Generate Agenda</span>
                </>
              )}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}

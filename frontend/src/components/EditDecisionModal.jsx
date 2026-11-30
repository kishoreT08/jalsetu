import React, { useState, useEffect } from 'react';
import axios from 'axios';
import { useTranslation } from 'react-i18next';
import { useAuth } from '../context/AuthContext';
import { CheckCircle2, Clock, AlertCircle, X, User, Calendar, FileText } from 'lucide-react';

const API_BASE = 'http://127.0.0.1:8000/api/v1';

const PIPELINE_STATUSES = [
  { id: 'not_discussed', labelKey: 'meetings.pipeline.not_discussed', defaultLabel: 'Not discussed', color: 'bg-slate-100 text-slate-700 dark:bg-slate-800 dark:text-slate-300' },
  { id: 'discussed', labelKey: 'meetings.pipeline.discussed', defaultLabel: 'Discussed', color: 'bg-sky-100 text-sky-800 dark:bg-sky-950 dark:text-sky-300' },
  { id: 'decided', labelKey: 'meetings.pipeline.decided', defaultLabel: 'Decided', color: 'bg-purple-100 text-purple-800 dark:bg-purple-950 dark:text-purple-300' },
  { id: 'in_progress', labelKey: 'meetings.pipeline.in_progress', defaultLabel: 'In progress', color: 'bg-amber-100 text-amber-800 dark:bg-amber-950 dark:text-amber-300' },
  { id: 'done', labelKey: 'meetings.pipeline.done', defaultLabel: 'Done', color: 'bg-emerald-100 text-emerald-800 dark:bg-emerald-950 dark:text-emerald-300' }
];

export default function EditDecisionModal({ isOpen, onClose, decision, onDecisionUpdated }) {
  const { t } = useTranslation();
  const { token } = useAuth();

  const [status, setStatus] = useState('not_discussed');
  const [discussionNotes, setDiscussionNotes] = useState('');
  const [decisionSummary, setDecisionSummary] = useState('');
  const [responsiblePerson, setResponsiblePerson] = useState('');
  const [deadline, setDeadline] = useState('');
  const [resolutionNumber, setResolutionNumber] = useState('');

  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);
  const [success, setSuccess] = useState(false);

  useEffect(() => {
    if (decision) {
      setStatus(decision.status || 'not_discussed');
      setDiscussionNotes(decision.discussion_notes || '');
      setDecisionSummary(decision.decision_summary || '');
      setResponsiblePerson(decision.responsible_person || '');
      setDeadline(decision.deadline ? decision.deadline.slice(0, 10) : '');
      setResolutionNumber(decision.resolution_number || '');
      setError(null);
      setSuccess(false);
    }
  }, [decision]);

  if (!isOpen || !decision) return null;

  const handleSubmit = async (e) => {
    e.preventDefault();
    setLoading(true);
    setError(null);
    setSuccess(false);

    try {
      const headers = token ? { Authorization: `Bearer ${token}` } : {};
      const payload = {
        status,
        discussion_notes: discussionNotes,
        decision_summary: decisionSummary,
        responsible_person: responsiblePerson,
        deadline: deadline || null,
        resolution_number: resolutionNumber || decision.resolution_number,
        is_implemented: status === 'done'
      };

      const res = await axios.put(`${API_BASE}/meetings/decisions/${decision.id}`, payload, { headers });
      setSuccess(true);
      if (onDecisionUpdated) {
        onDecisionUpdated(res.data);
      }
      setTimeout(() => {
        onClose();
        setSuccess(false);
      }, 1000);
    } catch (err) {
      console.error('Error updating decision:', err);
      setError(err.response?.data?.detail || 'Failed to update decision');
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-slate-900/60 backdrop-blur-sm animate-fade-in">
      <div className="bg-white dark:bg-slate-800 rounded-3xl max-w-xl w-full p-6 shadow-2xl border border-slate-100 dark:border-slate-700 max-h-[90vh] overflow-y-auto">
        {/* Header */}
        <div className="flex items-center justify-between pb-4 border-b border-slate-100 dark:border-slate-700">
          <div>
            <div className="flex items-center space-x-2">
              <span className="px-2.5 py-0.5 rounded-full text-[11px] font-black bg-jjm-100 dark:bg-jjm-900/50 text-jjm-800 dark:text-jjm-200">
                {decision.resolution_number}
              </span>
              {decision.indicator_code && (
                <span className="px-2 py-0.5 rounded-full text-[10px] font-bold bg-slate-100 dark:bg-slate-700 text-slate-700 dark:text-slate-300">
                  {decision.indicator_code}
                </span>
              )}
            </div>
            <h2 className="text-base font-black text-slate-900 dark:text-white mt-1">
              {decision.agenda_topic}
            </h2>
          </div>
          <button
            onClick={onClose}
            className="p-2 text-slate-400 hover:text-slate-600 dark:hover:text-slate-200 rounded-full hover:bg-slate-100 dark:hover:bg-slate-700"
          >
            <X className="w-5 h-5" />
          </button>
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
            <span>Decision updated successfully!</span>
          </div>
        )}

        <form onSubmit={handleSubmit} className="mt-4 space-y-4">
          {/* Status Pipeline Selector */}
          <div>
            <label className="block text-xs font-bold text-slate-700 dark:text-slate-300 mb-2">
              Status Pipeline
            </label>
            <div className="grid grid-cols-2 sm:grid-cols-5 gap-2">
              {PIPELINE_STATUSES.map((item) => {
                const isSelected = status === item.id;
                return (
                  <button
                    key={item.id}
                    type="button"
                    onClick={() => setStatus(item.id)}
                    className={`px-3 py-2 rounded-xl text-xs font-bold text-center border transition-all ${
                      isSelected
                        ? 'border-jjm-600 bg-jjm-50 dark:bg-jjm-900/40 text-jjm-800 dark:text-jjm-200 ring-2 ring-jjm-500 shadow-sm'
                        : 'border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800 text-slate-600 dark:text-slate-400 hover:bg-slate-100'
                    }`}
                  >
                    {t(item.labelKey) || item.defaultLabel}
                  </button>
                );
              })}
            </div>
          </div>

          {/* Discussion Notes */}
          <div>
            <label className="block text-xs font-bold text-slate-700 dark:text-slate-300 mb-1">
              Discussion Notes
            </label>
            <textarea
              rows="3"
              placeholder="Record villagers' feedback, technical challenges, and points raised during discussion..."
              value={discussionNotes}
              onChange={(e) => setDiscussionNotes(e.target.value)}
              className="w-full px-3.5 py-2.5 bg-slate-50 dark:bg-slate-900 border border-slate-200 dark:border-slate-700 rounded-xl text-sm focus:ring-2 focus:ring-jjm-500 outline-none resize-none"
            />
          </div>

          {/* Decision Summary */}
          <div>
            <label className="block text-xs font-bold text-slate-700 dark:text-slate-300 mb-1">
              Decision Summary / Resolution Action
            </label>
            <textarea
              rows="2"
              placeholder="Specific resolution approved by the assembly..."
              value={decisionSummary}
              onChange={(e) => setDecisionSummary(e.target.value)}
              className="w-full px-3.5 py-2.5 bg-slate-50 dark:bg-slate-900 border border-slate-200 dark:border-slate-700 rounded-xl text-sm focus:ring-2 focus:ring-jjm-500 outline-none resize-none"
            />
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
            <div>
              <label className="block text-xs font-bold text-slate-700 dark:text-slate-300 mb-1">
                Responsible Person / Agency
              </label>
              <input
                type="text"
                placeholder="e.g. Panchayat Secretary, VWSC, Plumber"
                value={responsiblePerson}
                onChange={(e) => setResponsiblePerson(e.target.value)}
                className="w-full px-3.5 py-2.5 bg-slate-50 dark:bg-slate-900 border border-slate-200 dark:border-slate-700 rounded-xl text-sm focus:ring-2 focus:ring-jjm-500 outline-none"
              />
            </div>

            <div>
              <label className="block text-xs font-bold text-slate-700 dark:text-slate-300 mb-1">
                Implementation Deadline
              </label>
              <input
                type="date"
                value={deadline}
                onChange={(e) => setDeadline(e.target.value)}
                className="w-full px-3.5 py-2.5 bg-slate-50 dark:bg-slate-900 border border-slate-200 dark:border-slate-700 rounded-xl text-sm focus:ring-2 focus:ring-jjm-500 outline-none"
              />
            </div>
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
                <span>Saving Changes...</span>
              ) : (
                <>
                  <CheckCircle2 className="w-4 h-4" />
                  <span>Update Decision</span>
                </>
              )}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}

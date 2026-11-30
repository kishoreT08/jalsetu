import React, { useState } from 'react';
import axios from 'axios';
import { useTranslation } from 'react-i18next';
import { useAuth } from '../context/AuthContext';
import { 
  CheckCircle2, XCircle, X, AlertTriangle, MapPin, 
  Clock, ShieldCheck, User, Image, FileText 
} from 'lucide-react';

const API_BASE = 'http://127.0.0.1:8000/api/v1';

export default function ReviewTaskModal({ isOpen, onClose, task, onTaskReviewed }) {
  const { t } = useTranslation();
  const { token, user } = useAuth();

  const [activeAction, setActiveAction] = useState('approve'); // 'approve' or 'reject'
  const [reviewNotes, setReviewNotes] = useState('Work verified on site by Panchayat Officer. Benchmark achieved.');
  const [rejectionReason, setRejectionReason] = useState('');
  
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);
  const [success, setSuccess] = useState(null);

  if (!isOpen || !task) return null;

  const handleApprove = async () => {
    setLoading(true);
    setError(null);
    setSuccess(null);

    try {
      const headers = token ? { Authorization: `Bearer ${token}` } : {};
      const res = await axios.post(
        `${API_BASE}/tasks/${task.id}/approve`,
        { review_notes: reviewNotes.trim() },
        { headers }
      );
      setSuccess('Task officially approved and closed! Status updated on dashboard.');
      if (onTaskReviewed) {
        onTaskReviewed(res.data);
      }
      setTimeout(() => {
        onClose();
        setSuccess(null);
      }, 1200);
    } catch (err) {
      console.error('Error approving task:', err);
      setError(err.response?.data?.detail || 'Failed to approve task.');
    } finally {
      setLoading(false);
    }
  };

  const handleReject = async () => {
    if (!rejectionReason.trim()) {
      setError('A rejection reason is mandatory when returning work to the assignee.');
      return;
    }

    setLoading(true);
    setError(null);
    setSuccess(null);

    try {
      const headers = token ? { Authorization: `Bearer ${token}` } : {};
      const res = await axios.post(
        `${API_BASE}/tasks/${task.id}/reject`,
        { rejection_reason: rejectionReason.trim() },
        { headers }
      );
      setSuccess('Work rejected and returned to assignee for rectification.');
      if (onTaskReviewed) {
        onTaskReviewed(res.data);
      }
      setTimeout(() => {
        onClose();
        setSuccess(null);
      }, 1200);
    } catch (err) {
      console.error('Error rejecting task:', err);
      setError(err.response?.data?.detail || 'Failed to reject task.');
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
            <div className="w-10 h-10 rounded-2xl bg-jjm-50 dark:bg-jjm-900/40 text-jjm-600 dark:text-sky-400 flex items-center justify-center font-bold">
              <ShieldCheck className="w-5 h-5" />
            </div>
            <div>
              <h3 className="text-lg font-black text-slate-900 dark:text-white">
                Officer Task Review & Verification
              </h3>
              <p className="text-xs text-slate-500 dark:text-slate-400">
                Verify geotagged after-work evidence before official closure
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

        {/* Task Details */}
        <div className="mt-4 p-4 bg-slate-50 dark:bg-slate-900/50 rounded-2xl border border-slate-200 dark:border-slate-700 space-y-2">
          <div className="flex items-center justify-between">
            <span className="font-mono text-xs font-bold text-jjm-600 dark:text-sky-400">
              {task.indicator_code || 'Indicator Task'}
            </span>
            <span className="text-xs text-slate-500 flex items-center space-x-1">
              <User className="w-3.5 h-3.5" />
              <span>Assignee: {task.assigned_to_name || 'Worker'}</span>
            </span>
          </div>
          <h4 className="text-sm font-black text-slate-900 dark:text-white">
            {task.title}
          </h4>
          {task.description && (
            <p className="text-xs text-slate-600 dark:text-slate-400">
              {task.description}
            </p>
          )}
        </div>

        {/* After-Work Geotagged Proof Preview */}
        <div className="mt-4 p-4 bg-slate-50 dark:bg-slate-900/50 rounded-2xl border border-slate-200 dark:border-slate-700 space-y-3">
          <div className="flex items-center justify-between">
            <span className="text-xs font-bold uppercase tracking-wider text-slate-700 dark:text-slate-300 flex items-center space-x-1.5">
              <Image className="w-4 h-4 text-jjm-600 dark:text-sky-400" />
              <span>Submitted After-Work Evidence</span>
            </span>
            {task.submitted_at && (
              <span className="text-[11px] text-slate-500 flex items-center space-x-1">
                <Clock className="w-3 h-3" />
                <span>{new Date(task.submitted_at).toLocaleDateString()}</span>
              </span>
            )}
          </div>

          {task.after_work_evidence_url ? (
            <div className="space-y-2">
              <img
                src={task.after_work_evidence_url}
                alt="After-work proof"
                onError={(e) => {
                  e.target.onerror = null;
                  e.target.src = 'https://images.unsplash.com/photo-1578328819058-b69f3a3b0f6b?auto=format&fit=crop&w=600&q=80';
                }}
                className="w-full h-48 object-cover rounded-xl shadow-sm border border-slate-200 dark:border-slate-700"
              />
              <div className="flex items-center justify-between text-xs text-slate-600 dark:text-slate-300 bg-white dark:bg-slate-800 p-2.5 rounded-xl border border-slate-200 dark:border-slate-700">
                <span className="flex items-center space-x-1.5 font-mono text-[11px] text-rose-600 dark:text-rose-400 font-bold">
                  <MapPin className="w-3.5 h-3.5" />
                  <span>
                    GPS: {task.after_work_latitude || 12.9157}° N, {task.after_work_longitude || 80.0463}° E
                  </span>
                </span>
                <span className="text-[11px] text-slate-400 font-medium">
                  Karasangal GP Site
                </span>
              </div>
            </div>
          ) : (
            <div className="p-4 bg-amber-50 dark:bg-amber-950/40 border border-amber-200 dark:border-amber-900 rounded-xl text-xs text-amber-700 dark:text-amber-300 flex items-center space-x-2">
              <AlertTriangle className="w-4 h-4 shrink-0" />
              <span>No after-work photo recorded yet. A photo proof is required to approve this task.</span>
            </div>
          )}
        </div>

        {/* Action Toggle (Approve / Reject) */}
        <div className="mt-5 grid grid-cols-2 gap-2 bg-slate-100 dark:bg-slate-900 p-1 rounded-2xl">
          <button
            type="button"
            onClick={() => setActiveAction('approve')}
            className={`py-2 px-3 rounded-xl text-xs font-bold transition-all flex items-center justify-center space-x-1.5 ${
              activeAction === 'approve'
                ? 'bg-emerald-600 text-white shadow-sm'
                : 'text-slate-600 dark:text-slate-400 hover:text-slate-900'
            }`}
          >
            <CheckCircle2 className="w-4 h-4" />
            <span>Approve & Close Task</span>
          </button>
          <button
            type="button"
            onClick={() => setActiveAction('reject')}
            className={`py-2 px-3 rounded-xl text-xs font-bold transition-all flex items-center justify-center space-x-1.5 ${
              activeAction === 'reject'
                ? 'bg-rose-600 text-white shadow-sm'
                : 'text-slate-600 dark:text-slate-400 hover:text-slate-900'
            }`}
          >
            <XCircle className="w-4 h-4" />
            <span>Reject & Return to Assignee</span>
          </button>
        </div>

        {/* Action Fields */}
        <div className="mt-4">
          {activeAction === 'approve' ? (
            <div className="space-y-2">
              <label className="block text-xs font-bold text-slate-700 dark:text-slate-300 uppercase tracking-wider">
                Officer Approval Remarks
              </label>
              <textarea
                rows={2}
                value={reviewNotes}
                onChange={(e) => setReviewNotes(e.target.value)}
                placeholder="e.g. Work verified on site by Panchayat Officer. Benchmark achieved."
                className="w-full px-3.5 py-2 text-xs rounded-xl border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-900 text-slate-900 dark:text-white focus:ring-2 focus:ring-emerald-500 focus:outline-none"
              />
              <p className="text-[11px] text-slate-500 dark:text-slate-400">
                Approving this task marks it as <strong>Completed</strong> and officially verifies the after-work evidence in the audit log.
              </p>
            </div>
          ) : (
            <div className="space-y-2">
              <label className="block text-xs font-bold text-rose-600 dark:text-rose-400 uppercase tracking-wider">
                Mandatory Rejection Reason *
              </label>
              <textarea
                required
                rows={3}
                value={rejectionReason}
                onChange={(e) => setRejectionReason(e.target.value)}
                placeholder="e.g. Silt removal depth is insufficient on the southern bund. Clear additional 1 foot and resubmit photo."
                className="w-full px-3.5 py-2 text-xs rounded-xl border border-rose-300 dark:border-rose-800 bg-white dark:bg-slate-900 text-slate-900 dark:text-white focus:ring-2 focus:ring-rose-500 focus:outline-none"
              />
              <p className="text-[11px] text-rose-500 dark:text-rose-400">
                The task will return to <strong>{task.assigned_to_name || 'the assignee'}</strong> with status 'Rejected' so they can rectify the work and resubmit proof.
              </p>
            </div>
          )}
        </div>

        {/* Feedback alerts */}
        {error && (
          <div className="mt-4 flex items-center space-x-2 p-3 bg-rose-50 dark:bg-rose-950/40 text-rose-700 dark:text-rose-300 rounded-xl text-xs font-semibold border border-rose-200 dark:border-rose-900">
            <AlertTriangle className="w-4 h-4 shrink-0" />
            <span>{error}</span>
          </div>
        )}

        {success && (
          <div className="mt-4 flex items-center space-x-2 p-3 bg-emerald-50 dark:bg-emerald-950/40 text-emerald-700 dark:text-emerald-300 rounded-xl text-xs font-semibold border border-emerald-200 dark:border-emerald-900">
            <CheckCircle2 className="w-4 h-4 shrink-0" />
            <span>{success}</span>
          </div>
        )}

        {/* Action Buttons */}
        <div className="mt-5 flex items-center justify-end space-x-3 pt-2 border-t border-slate-100 dark:border-slate-700">
          <button
            type="button"
            onClick={onClose}
            disabled={loading}
            className="px-4 py-2.5 rounded-xl text-xs font-bold text-slate-600 dark:text-slate-300 hover:bg-slate-100 dark:hover:bg-slate-700 transition-colors"
          >
            Cancel
          </button>
          
          {activeAction === 'approve' ? (
            <button
              type="button"
              onClick={handleApprove}
              disabled={loading || !task.after_work_evidence_id}
              className="flex items-center space-x-2 px-5 py-2.5 rounded-xl text-xs font-bold bg-emerald-600 hover:bg-emerald-700 text-white shadow-md shadow-emerald-600/20 disabled:opacity-50 transition-all"
            >
              <CheckCircle2 className="w-4 h-4" />
              <span>{loading ? 'Approving...' : 'Confirm Approval & Close'}</span>
            </button>
          ) : (
            <button
              type="button"
              onClick={handleReject}
              disabled={loading || !rejectionReason.trim()}
              className="flex items-center space-x-2 px-5 py-2.5 rounded-xl text-xs font-bold bg-rose-600 hover:bg-rose-700 text-white shadow-md shadow-rose-600/20 disabled:opacity-50 transition-all"
            >
              <XCircle className="w-4 h-4" />
              <span>{loading ? 'Rejecting...' : 'Confirm Rejection'}</span>
            </button>
          )}
        </div>

      </div>
    </div>
  );
}

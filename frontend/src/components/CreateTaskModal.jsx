import React, { useState, useEffect } from 'react';
import axios from 'axios';
import { useTranslation } from 'react-i18next';
import { useAuth } from '../context/AuthContext';
import { CheckCircle2, AlertCircle, X, Calendar, User, ListTodo, AlertTriangle } from 'lucide-react';

const API_BASE = 'http://127.0.0.1:8000/api/v1';

export default function CreateTaskModal({ isOpen, onClose, initialIndicator, metrics = [], onTaskCreated }) {
  const { t } = useTranslation();
  const { token, user } = useAuth();

  const [indicatorCode, setIndicatorCode] = useState('IND_01');
  const [assigneeId, setAssigneeId] = useState('');
  const [title, setTitle] = useState('');
  const [description, setDescription] = useState('');
  const [priority, setPriority] = useState('high');
  
  // Default deadline 14 days in future
  const defaultDueDate = () => {
    const d = new Date();
    d.setDate(d.getDate() + 14);
    return d.toISOString().slice(0, 10);
  };
  const [dueDate, setDueDate] = useState(defaultDueDate());

  const [assigneesList, setAssigneesList] = useState([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);
  const [success, setSuccess] = useState(false);

  useEffect(() => {
    if (isOpen) {
      if (initialIndicator) {
        setIndicatorCode(initialIndicator.code || initialIndicator.indicator_code || 'IND_01');
        setTitle(`Remedial Action for ${initialIndicator.name_en || initialIndicator.title || 'Indicator'}`);
      } else {
        setTitle('Remedial Action for Indicator Gap');
      }
      setDueDate(defaultDueDate());
      setError(null);
      setSuccess(false);

      // Fetch potential assignees
      axios.get(`${API_BASE}/tasks/assignees`)
        .then(res => {
          setAssigneesList(res.data);
          // Default to first field worker or user
          const defaultWorker = res.data.find(u => u.role === 'field_worker') || res.data[0];
          if (defaultWorker) setAssigneeId(defaultWorker.id);
        })
        .catch(err => console.error('Error fetching assignees:', err));
    }
  }, [isOpen, initialIndicator]);

  if (!isOpen) return null;

  const handleSubmit = async (e) => {
    e.preventDefault();
    setLoading(true);
    setError(null);
    setSuccess(false);

    try {
      const headers = token ? { Authorization: `Bearer ${token}` } : {};
      const payload = {
        indicator_code: indicatorCode,
        assigned_to_id: parseInt(assigneeId, 10),
        title,
        description: description || undefined,
        due_date: dueDate,
        priority
      };

      const res = await axios.post(`${API_BASE}/tasks`, payload, { headers });
      setSuccess(true);
      if (onTaskCreated) {
        onTaskCreated(res.data);
      }
      setTimeout(() => {
        onClose();
        setSuccess(false);
      }, 1000);
    } catch (err) {
      console.error('Error creating task:', err);
      setError(err.response?.data?.detail || 'Failed to create and assign task');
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
              <ListTodo className="w-5 h-5" />
            </div>
            <div>
              <h2 className="text-lg font-black text-slate-900 dark:text-white">
                Create & Assign Remedial Task
              </h2>
              <p className="text-xs text-slate-500 dark:text-slate-400">
                Panchayat Officer Task Delegation with Mandatory After-Work Proof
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
        <div className="mt-4 p-3.5 bg-amber-50 dark:bg-amber-950/40 border border-amber-200 dark:border-amber-800/60 rounded-2xl text-xs text-amber-800 dark:text-amber-300 flex items-start space-x-2.5">
          <AlertTriangle className="w-4 h-4 text-amber-600 dark:text-amber-400 shrink-0 mt-0.5" />
          <div>
            <span className="font-bold">Closing Rule:</span>
            <p className="mt-0.5 text-amber-700 dark:text-amber-400">
              Closing a task requires the assignee to submit an after-work geotagged photo with GPS coordinates, followed by Officer verification and approval.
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
            <span>Task created and assigned successfully! Notification dispatched.</span>
          </div>
        )}

        {/* Form */}
        <form onSubmit={handleSubmit} className="mt-4 space-y-4">
          <div>
            <label className="block text-xs font-bold text-slate-700 dark:text-slate-300 mb-1">
              Target Indicator Gap
            </label>
            <select
              value={indicatorCode}
              onChange={(e) => setIndicatorCode(e.target.value)}
              className="w-full px-3.5 py-2.5 bg-slate-50 dark:bg-slate-900 border border-slate-200 dark:border-slate-700 rounded-xl text-xs font-semibold focus:ring-2 focus:ring-jjm-500 outline-none"
            >
              <option value="IND_01">1. MGNREGS NRM Spend %</option>
              <option value="IND_02">2. Households with Tap Water %</option>
              <option value="IND_03">3. Public Buildings with RWH %</option>
              <option value="IND_04">4. Water Bodies Desilted / Repaired %</option>
              <option value="IND_05">5. 100% FTK Testing of Drinking Water</option>
              <option value="IND_06">6. 15th FC Tied Fund on Drinking Water</option>
              <option value="IND_07">7. Har Ghar Jal Certified</option>
              <option value="IND_08">8. ODF Plus Status (SBM-G)</option>
              <option value="IND_09">9. Water Budgeting Done & Approved</option>
              <option value="IND_10">10. VWSC Functional (≥50% Women)</option>
            </select>
          </div>

          <div>
            <label className="block text-xs font-bold text-slate-700 dark:text-slate-300 mb-1">
              Task Title
            </label>
            <input
              type="text"
              required
              placeholder="e.g. Desilt inlet channel of Karasangal Periya Eri"
              value={title}
              onChange={(e) => setTitle(e.target.value)}
              className="w-full px-3.5 py-2.5 bg-slate-50 dark:bg-slate-900 border border-slate-200 dark:border-slate-700 rounded-xl text-sm focus:ring-2 focus:ring-jjm-500 outline-none"
            />
          </div>

          <div>
            <label className="block text-xs font-bold text-slate-700 dark:text-slate-300 mb-1">
              Description & Work Instructions
            </label>
            <textarea
              rows="3"
              placeholder="Detailed instructions, required tools, materials, and target outcome..."
              value={description}
              onChange={(e) => setDescription(e.target.value)}
              className="w-full px-3.5 py-2.5 bg-slate-50 dark:bg-slate-900 border border-slate-200 dark:border-slate-700 rounded-xl text-sm focus:ring-2 focus:ring-jjm-500 outline-none resize-none"
            />
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
            <div>
              <label className="block text-xs font-bold text-slate-700 dark:text-slate-300 mb-1">
                Assign To
              </label>
              <select
                required
                value={assigneeId}
                onChange={(e) => setAssigneeId(e.target.value)}
                className="w-full px-3 py-2 bg-slate-50 dark:bg-slate-900 border border-slate-200 dark:border-slate-700 rounded-xl text-xs font-semibold focus:ring-2 focus:ring-jjm-500 outline-none"
              >
                {assigneesList.map((u) => (
                  <option key={u.id} value={u.id}>
                    {u.full_name} ({u.role.replace('_', ' ')})
                  </option>
                ))}
              </select>
            </div>

            <div>
              <label className="block text-xs font-bold text-slate-700 dark:text-slate-300 mb-1">
                Priority
              </label>
              <select
                value={priority}
                onChange={(e) => setPriority(e.target.value)}
                className="w-full px-3 py-2 bg-slate-50 dark:bg-slate-900 border border-slate-200 dark:border-slate-700 rounded-xl text-xs font-semibold focus:ring-2 focus:ring-jjm-500 outline-none"
              >
                <option value="urgent">🔴 Urgent</option>
                <option value="high">🟠 High</option>
                <option value="medium">🟡 Medium</option>
                <option value="low">🟢 Low</option>
              </select>
            </div>

            <div>
              <label className="block text-xs font-bold text-slate-700 dark:text-slate-300 mb-1">
                Deadline
              </label>
              <input
                type="date"
                required
                value={dueDate}
                onChange={(e) => setDueDate(e.target.value)}
                className="w-full px-3 py-2 bg-slate-50 dark:bg-slate-900 border border-slate-200 dark:border-slate-700 rounded-xl text-xs font-semibold focus:ring-2 focus:ring-jjm-500 outline-none"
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
                <span>Creating Task...</span>
              ) : (
                <>
                  <CheckCircle2 className="w-4 h-4" />
                  <span>Assign Task & Notify</span>
                </>
              )}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}

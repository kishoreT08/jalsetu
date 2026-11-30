import React, { useState, useEffect } from 'react';
import axios from 'axios';
import { useTranslation } from 'react-i18next';
import { useAuth } from '../context/AuthContext';
import CreateTaskModal from './CreateTaskModal';
import SubmitTaskProofModal from './SubmitTaskProofModal';
import ReviewTaskModal from './ReviewTaskModal';
import { 
  ListTodo, Plus, CheckCircle2, Clock, AlertTriangle, AlertCircle, 
  MapPin, User, Search, Filter, ShieldCheck, XCircle, Camera, 
  Bell, Check, ChevronRight, Layers, ArrowUpRight
} from 'lucide-react';

const API_BASE = 'http://127.0.0.1:8000/api/v1';

export default function TasksRemedialView({ metrics = [], initialIndicator = null }) {
  const { t, i18n } = useTranslation();
  const { user, token, isOfficerOrAdmin } = useAuth();

  const [tasks, setTasks] = useState([]);
  const [notifications, setNotifications] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  // Filters
  const [statusFilter, setStatusFilter] = useState('ALL');
  const [indicatorFilter, setIndicatorFilter] = useState('ALL');
  const [overdueOnly, setOverdueOnly] = useState(false);
  const [searchQuery, setSearchQuery] = useState('');

  // Modals state
  const [createModalOpen, setCreateModalOpen] = useState(false);
  const [selectedIndicatorForCreate, setSelectedIndicatorForCreate] = useState(null);
  const [proofModalOpen, setProofModalOpen] = useState(false);
  const [selectedTaskForProof, setSelectedTaskForProof] = useState(null);
  const [reviewModalOpen, setReviewModalOpen] = useState(false);
  const [selectedTaskForReview, setSelectedTaskForReview] = useState(null);

  const fetchTasks = async () => {
    try {
      setLoading(true);
      setError(null);
      const res = await axios.get(`${API_BASE}/tasks`);
      setTasks(res.data);
    } catch (err) {
      console.error('Error fetching tasks:', err);
      setError('Failed to load remedial tasks');
    } finally {
      setLoading(false);
    }
  };

  const fetchNotifications = async () => {
    if (!token) return;
    try {
      const res = await axios.get(`${API_BASE}/tasks/notifications/my`, {
        headers: { Authorization: `Bearer ${token}` }
      });
      setNotifications(res.data);
    } catch (err) {
      console.warn('Error fetching notifications:', err);
    }
  };

  useEffect(() => {
    fetchTasks();
    fetchNotifications();
  }, [token]);

  const handleMarkNotificationRead = async (notifId) => {
    try {
      await axios.post(`${API_BASE}/tasks/notifications/${notifId}/read`, {}, {
        headers: { Authorization: `Bearer ${token}` }
      });
      setNotifications(prev => prev.map(n => n.id === notifId ? { ...n, is_read: true } : n));
    } catch (err) {
      console.error('Error marking notification read:', err);
    }
  };

  // Status badge styling
  const getStatusBadge = (status) => {
    switch (status) {
      case 'assigned':
        return { label: 'Assigned', badge: 'bg-blue-100 dark:bg-blue-950/60 text-blue-700 dark:text-blue-300 border-blue-200 dark:border-blue-800' };
      case 'in_progress':
        return { label: 'In Progress', badge: 'bg-sky-100 dark:bg-sky-950/60 text-sky-700 dark:text-sky-300 border-sky-200 dark:border-sky-800' };
      case 'submitted_for_review':
        return { label: 'Pending Approval', badge: 'bg-amber-100 dark:bg-amber-950/60 text-amber-700 dark:text-amber-300 border-amber-200 dark:border-amber-800' };
      case 'completed':
        return { label: 'Completed & Verified', badge: 'bg-emerald-100 dark:bg-emerald-950/60 text-emerald-700 dark:text-emerald-300 border-emerald-200 dark:border-emerald-800' };
      case 'rejected':
        return { label: 'Rework / Rejected', badge: 'bg-rose-100 dark:bg-rose-950/60 text-rose-700 dark:text-rose-300 border-rose-200 dark:border-rose-800' };
      default:
        return { label: status, badge: 'bg-slate-100 text-slate-700 border-slate-200' };
    }
  };

  const getPriorityBadge = (priority) => {
    switch (priority) {
      case 'urgent':
        return 'bg-rose-600 text-white font-black';
      case 'high':
        return 'bg-amber-500 text-white font-bold';
      case 'medium':
        return 'bg-blue-500 text-white font-semibold';
      case 'low':
      default:
        return 'bg-slate-400 text-white font-medium';
    }
  };

  // Statistics
  const totalTasks = tasks.length;
  const assignedCount = tasks.filter(t => t.status === 'assigned').length;
  const inProgressCount = tasks.filter(t => t.status === 'in_progress').length;
  const pendingReviewCount = tasks.filter(t => t.status === 'submitted_for_review').length;
  const completedCount = tasks.filter(t => t.status === 'completed').length;
  const rejectedCount = tasks.filter(t => t.status === 'rejected').length;
  const overdueCount = tasks.filter(t => t.is_overdue).length;

  // Filtered Tasks
  const filteredTasks = tasks.filter(t => {
    if (statusFilter !== 'ALL' && t.status !== statusFilter) return false;
    if (indicatorFilter !== 'ALL' && t.indicator_code !== indicatorFilter) return false;
    if (overdueOnly && !t.is_overdue) return false;
    if (searchQuery) {
      const q = searchQuery.toLowerCase();
      const matchTitle = t.title.toLowerCase().includes(q);
      const matchDesc = t.description?.toLowerCase().includes(q);
      const matchAssignee = t.assigned_to_name?.toLowerCase().includes(q);
      const matchInd = t.indicator_code?.toLowerCase().includes(q);
      if (!matchTitle && !matchDesc && !matchAssignee && !matchInd) return false;
    }
    return true;
  });

  const unreadNotifs = notifications.filter(n => !n.is_read);

  return (
    <div className="space-y-6 animate-fade-in">
      
      {/* Overview & Action Header */}
      <div className="bg-white dark:bg-slate-800 rounded-3xl p-6 sm:p-7 border border-slate-200 dark:border-slate-700 shadow-sm">
        <div className="flex flex-col md:flex-row md:items-center justify-between gap-4">
          <div>
            <div className="flex items-center space-x-2 text-jjm-600 dark:text-sky-400 font-bold text-xs uppercase tracking-wider mb-1">
              <ListTodo className="w-4 h-4" />
              <span>PAI Theme 4 Remedial Action Engine</span>
            </div>
            <h2 className="text-xl sm:text-2xl font-black text-slate-900 dark:text-white">
              Remedial Tasks & Field Proof Verification
            </h2>
            <p className="text-xs text-slate-500 dark:text-slate-400 mt-1 max-w-2xl">
              When an indicator gap exists, Officers assign tasks with deadlines. Closing requires after-work geotagged photo proof and Officer approval. Rejected work returns to assignee.
            </p>
          </div>

          <div className="flex items-center space-x-3 shrink-0">
            <button
              onClick={() => {
                setSelectedIndicatorForCreate(initialIndicator || null);
                setCreateModalOpen(true);
              }}
              className="flex items-center space-x-2 px-4 py-2.5 bg-jjm-600 hover:bg-jjm-700 text-white font-bold text-xs rounded-2xl shadow-md shadow-jjm-600/20 transition-all"
            >
              <Plus className="w-4 h-4" />
              <span>Create Remedial Task</span>
            </button>
          </div>
        </div>

        {/* Top Metric Cards */}
        <div className="grid grid-cols-2 sm:grid-cols-4 lg:grid-cols-7 gap-3 mt-6">
          <div className="bg-slate-50 dark:bg-slate-900/60 p-3 rounded-2xl border border-slate-100 dark:border-slate-800">
            <div className="text-[10px] font-bold uppercase text-slate-400">Total Tasks</div>
            <div className="text-xl font-black text-slate-900 dark:text-white mt-0.5">{totalTasks}</div>
          </div>
          <div className="bg-blue-50/60 dark:bg-blue-950/30 p-3 rounded-2xl border border-blue-100 dark:border-blue-900/50">
            <div className="text-[10px] font-bold uppercase text-blue-600 dark:text-blue-400">Assigned</div>
            <div className="text-xl font-black text-blue-700 dark:text-blue-300 mt-0.5">{assignedCount}</div>
          </div>
          <div className="bg-sky-50/60 dark:bg-sky-950/30 p-3 rounded-2xl border border-sky-100 dark:border-sky-900/50">
            <div className="text-[10px] font-bold uppercase text-sky-600 dark:text-sky-400">In Progress</div>
            <div className="text-xl font-black text-sky-700 dark:text-sky-300 mt-0.5">{inProgressCount}</div>
          </div>
          <div className="bg-amber-50/60 dark:bg-amber-950/30 p-3 rounded-2xl border border-amber-100 dark:border-amber-900/50">
            <div className="text-[10px] font-bold uppercase text-amber-600 dark:text-amber-400">Pending Review</div>
            <div className="text-xl font-black text-amber-700 dark:text-amber-300 mt-0.5">{pendingReviewCount}</div>
          </div>
          <div className="bg-emerald-50/60 dark:bg-emerald-950/30 p-3 rounded-2xl border border-emerald-100 dark:border-emerald-900/50">
            <div className="text-[10px] font-bold uppercase text-emerald-600 dark:text-emerald-400">Completed</div>
            <div className="text-xl font-black text-emerald-700 dark:text-emerald-300 mt-0.5">{completedCount}</div>
          </div>
          <div className="bg-rose-50/60 dark:bg-rose-950/30 p-3 rounded-2xl border border-rose-100 dark:border-rose-900/50">
            <div className="text-[10px] font-bold uppercase text-rose-600 dark:text-rose-400">Rework / Rejected</div>
            <div className="text-xl font-black text-rose-700 dark:text-rose-300 mt-0.5">{rejectedCount}</div>
          </div>
          <div className="bg-red-50 dark:bg-red-950/40 p-3 rounded-2xl border border-red-200 dark:border-red-900">
            <div className="text-[10px] font-bold uppercase text-red-600 dark:text-red-400 flex items-center space-x-1">
              <AlertTriangle className="w-3 h-3" />
              <span>Overdue</span>
            </div>
            <div className="text-xl font-black text-red-700 dark:text-red-300 mt-0.5">{overdueCount}</div>
          </div>
        </div>
      </div>

      {/* Assignee In-App Notifications Banner */}
      {unreadNotifs.length > 0 && (
        <div className="bg-amber-50 dark:bg-amber-950/40 rounded-3xl p-5 border border-amber-200 dark:border-amber-900 shadow-sm space-y-3">
          <div className="flex items-center justify-between">
            <div className="flex items-center space-x-2 text-amber-800 dark:text-amber-300 font-bold text-xs uppercase tracking-wider">
              <Bell className="w-4 h-4 animate-bounce" />
              <span>Assignee Task Notifications ({unreadNotifs.length} Unread)</span>
            </div>
          </div>
          <div className="grid grid-cols-1 md:grid-cols-2 gap-2.5">
            {unreadNotifs.slice(0, 4).map(notif => (
              <div
                key={notif.id}
                className="bg-white dark:bg-slate-800 p-3 rounded-2xl border border-amber-200 dark:border-amber-900/60 flex items-start justify-between gap-3 text-xs shadow-sm"
              >
                <div>
                  <div className="font-bold text-slate-900 dark:text-white flex items-center space-x-1.5">
                    <span>{notif.title}</span>
                  </div>
                  <p className="text-[11px] text-slate-600 dark:text-slate-400 mt-0.5">
                    {notif.message}
                  </p>
                </div>
                <button
                  onClick={() => handleMarkNotificationRead(notif.id)}
                  title="Mark as read"
                  className="p-1 text-slate-400 hover:text-emerald-600 hover:bg-slate-100 dark:hover:bg-slate-700 rounded-lg shrink-0 transition-colors"
                >
                  <Check className="w-3.5 h-3.5" />
                </button>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* Filter and Search Bar */}
      <div className="bg-white dark:bg-slate-800 rounded-3xl p-4 sm:p-5 border border-slate-200 dark:border-slate-700 shadow-sm space-y-4">
        
        {/* Status Tabs */}
        <div className="flex items-center space-x-2 overflow-x-auto pb-1 scrollbar-none">
          {[
            { id: 'ALL', label: 'All Tasks', count: totalTasks },
            { id: 'assigned', label: 'Assigned', count: assignedCount },
            { id: 'in_progress', label: 'In Progress', count: inProgressCount },
            { id: 'submitted_for_review', label: 'Pending Review', count: pendingReviewCount },
            { id: 'completed', label: 'Completed', count: completedCount },
            { id: 'rejected', label: 'Rejected', count: rejectedCount }
          ].map(tab => (
            <button
              key={tab.id}
              onClick={() => setStatusFilter(tab.id)}
              className={`px-3.5 py-2 rounded-xl text-xs font-bold whitespace-nowrap transition-all ${
                statusFilter === tab.id
                  ? 'bg-jjm-600 text-white shadow-sm'
                  : 'bg-slate-100 dark:bg-slate-700 text-slate-600 dark:text-slate-300 hover:bg-slate-200'
              }`}
            >
              {tab.label} ({tab.count})
            </button>
          ))}
        </div>

        {/* Dropdowns, Overdue Checkbox & Search */}
        <div className="flex flex-col sm:flex-row items-stretch sm:items-center justify-between gap-3 pt-2 border-t border-slate-100 dark:border-slate-700">
          <div className="flex flex-wrap items-center gap-2.5">
            
            {/* Indicator dropdown */}
            <select
              value={indicatorFilter}
              onChange={(e) => setIndicatorFilter(e.target.value)}
              className="px-3 py-1.5 text-xs rounded-xl border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-900 text-slate-900 dark:text-white font-medium focus:ring-2 focus:ring-jjm-500 focus:outline-none"
            >
              <option value="ALL">All 10 Indicators</option>
              <option value="IND_01">IND_01: MGNREGS NRM Spend</option>
              <option value="IND_02">IND_02: Household Tap Connections</option>
              <option value="IND_03">IND_03: Rainwater Harvesting</option>
              <option value="IND_04">IND_04: Water Bodies Desilted</option>
              <option value="IND_05">IND_05: 100% FTK Testing</option>
              <option value="IND_06">IND_06: 15th FC Tied Fund</option>
              <option value="IND_07">IND_07: Har Ghar Jal Certified</option>
              <option value="IND_08">IND_08: ODF Plus Status</option>
              <option value="IND_09">IND_09: Water Budgeting Done</option>
              <option value="IND_10">IND_10: Functional VWSC</option>
            </select>

            {/* Overdue Only Filter */}
            <label className="flex items-center space-x-1.5 px-3 py-1.5 bg-slate-100 dark:bg-slate-700 rounded-xl text-xs font-bold text-slate-700 dark:text-slate-300 cursor-pointer hover:bg-slate-200 transition-colors">
              <input
                type="checkbox"
                checked={overdueOnly}
                onChange={(e) => setOverdueOnly(e.target.checked)}
                className="rounded border-slate-300 text-jjm-600 focus:ring-jjm-500"
              />
              <span className="flex items-center space-x-1">
                <AlertTriangle className="w-3.5 h-3.5 text-red-500" />
                <span>Overdue Only</span>
              </span>
            </label>

          </div>

          {/* Search box */}
          <div className="relative w-full sm:w-64">
            <Search className="w-3.5 h-3.5 absolute left-3 top-1/2 -translate-y-1/2 text-slate-400" />
            <input
              type="text"
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
              placeholder="Search tasks, worker, title..."
              className="w-full pl-8 pr-3 py-1.5 text-xs rounded-xl border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-900 text-slate-900 dark:text-white focus:ring-2 focus:ring-jjm-500 focus:outline-none"
            />
          </div>

        </div>

      </div>

      {/* Task Cards Grid */}
      {loading ? (
        <div className="py-12 text-center text-slate-400 text-xs">
          Loading tasks and proof records...
        </div>
      ) : filteredTasks.length === 0 ? (
        <div className="bg-white dark:bg-slate-800 rounded-3xl p-12 text-center border border-slate-200 dark:border-slate-700 space-y-3">
          <ListTodo className="w-12 h-12 mx-auto text-slate-300 dark:text-slate-600" />
          <h4 className="text-base font-bold text-slate-700 dark:text-slate-300">
            No remedial tasks found
          </h4>
          <p className="text-xs text-slate-500 dark:text-slate-400 max-w-sm mx-auto">
            Create a task for any indicator gap to assign it to a Field Worker or VWSC member with a deadline.
          </p>
          <button
            onClick={() => {
              setSelectedIndicatorForCreate(initialIndicator || null);
              setCreateModalOpen(true);
            }}
            className="inline-flex items-center space-x-1.5 px-4 py-2 bg-jjm-600 hover:bg-jjm-700 text-white font-bold text-xs rounded-xl shadow-sm transition-all"
          >
            <Plus className="w-3.5 h-3.5" />
            <span>Create First Task</span>
          </button>
        </div>
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          {filteredTasks.map(task => {
            const statusInfo = getStatusBadge(task.status);
            const priorityBadge = getPriorityBadge(task.priority);

            return (
              <div
                key={task.id}
                data-testid="task-card"
                className="bg-white dark:bg-slate-800 rounded-3xl p-5 border border-slate-200 dark:border-slate-700 shadow-sm hover:shadow-md transition-all flex flex-col justify-between space-y-4"
              >
                
                {/* Header: Indicator, Priority, Status, Overdue */}
                <div className="space-y-2">
                  <div className="flex items-center justify-between gap-2 flex-wrap">
                    <div className="flex items-center space-x-2">
                      <span className="px-2 py-0.5 rounded-md bg-slate-100 dark:bg-slate-700 font-mono text-[11px] font-black text-slate-700 dark:text-slate-300">
                        {task.indicator_code || 'IND_GAP'}
                      </span>
                      <span className={`px-2 py-0.5 rounded-full text-[10px] uppercase ${priorityBadge}`}>
                        {task.priority}
                      </span>
                    </div>

                    <div className="flex items-center space-x-1.5">
                      {task.is_overdue && (
                        <span className="px-2 py-0.5 rounded-full bg-rose-600 text-white text-[10px] font-bold flex items-center space-x-1 animate-pulse">
                          <AlertTriangle className="w-2.5 h-2.5" />
                          <span>Overdue ({task.days_overdue}d)</span>
                        </span>
                      )}
                      <span className={`px-2 py-0.5 rounded-full text-[10px] font-bold border ${statusInfo.badge}`}>
                        {statusInfo.label}
                      </span>
                    </div>
                  </div>

                  {/* Title & Description */}
                  <h3 className="text-sm font-black text-slate-900 dark:text-white">
                    {task.title}
                  </h3>
                  {task.description && (
                    <p className="text-xs text-slate-600 dark:text-slate-400 line-clamp-2">
                      {task.description}
                    </p>
                  )}
                </div>

                {/* Key Metadata: Assignee, Due Date */}
                <div className="p-3 bg-slate-50 dark:bg-slate-900/50 rounded-2xl border border-slate-100 dark:border-slate-800 text-xs space-y-1.5">
                  <div className="flex items-center justify-between text-slate-600 dark:text-slate-400">
                    <span className="flex items-center space-x-1.5">
                      <User className="w-3.5 h-3.5 text-jjm-600 dark:text-sky-400" />
                      <span>Assignee:</span>
                    </span>
                    <strong className="text-slate-800 dark:text-slate-200">
                      {task.assigned_to_name || 'Unassigned'} ({task.assigned_to_role || 'Worker'})
                    </strong>
                  </div>

                  <div className="flex items-center justify-between text-slate-600 dark:text-slate-400">
                    <span className="flex items-center space-x-1.5">
                      <Clock className="w-3.5 h-3.5 text-amber-500" />
                      <span>Deadline:</span>
                    </span>
                    <strong className={task.is_overdue ? 'text-rose-600 dark:text-rose-400' : 'text-slate-800 dark:text-slate-200'}>
                      {task.due_date || 'No deadline'}
                    </strong>
                  </div>
                </div>

                {/* Rejection Alert Box */}
                {task.status === 'rejected' && task.rejection_reason && (
                  <div className="p-3 bg-rose-50 dark:bg-rose-950/40 rounded-2xl border border-rose-200 dark:border-rose-900 text-xs text-rose-700 dark:text-rose-300 space-y-1">
                    <div className="flex items-center space-x-1 font-bold">
                      <XCircle className="w-3.5 h-3.5 shrink-0" />
                      <span>Returned by Officer for Rework:</span>
                    </div>
                    <p className="text-[11px]">{task.rejection_reason}</p>
                  </div>
                )}

                {/* Geotagged Proof Preview (If submitted or completed) */}
                {task.after_work_evidence_id && (
                  <div className="p-3 bg-slate-50 dark:bg-slate-900/60 rounded-2xl border border-slate-200 dark:border-slate-700 space-y-2">
                    <div className="flex items-center justify-between text-xs font-bold text-slate-700 dark:text-slate-300">
                      <span className="flex items-center space-x-1">
                        <Camera className="w-3.5 h-3.5 text-jjm-600" />
                        <span>After-Work Geotagged Proof</span>
                      </span>
                      <span className="text-[10px] text-emerald-600 dark:text-emerald-400 font-bold">
                        Evidence #{task.after_work_evidence_id}
                      </span>
                    </div>
                    
                    {task.after_work_evidence_url && (
                      <img
                        src={task.after_work_evidence_url}
                        alt="Proof"
                        onError={(e) => {
                          e.target.onerror = null;
                          e.target.src = 'https://images.unsplash.com/photo-1578328819058-b69f3a3b0f6b?auto=format&fit=crop&w=400&q=80';
                        }}
                        className="w-full h-32 object-cover rounded-xl border border-slate-200 dark:border-slate-700 shadow-sm"
                      />
                    )}

                    <div className="flex items-center justify-between text-[11px] text-slate-500 font-mono">
                      <span className="flex items-center space-x-1 text-rose-600 dark:text-rose-400">
                        <MapPin className="w-3 h-3" />
                        <span>{task.after_work_latitude || 12.9157}° N, {task.after_work_longitude || 80.0463}° E</span>
                      </span>
                      <span>Karasangal GP</span>
                    </div>
                  </div>
                )}

                {/* Completed / Approval Details */}
                {task.status === 'completed' && (
                  <div className="p-2.5 bg-emerald-50 dark:bg-emerald-950/40 rounded-2xl border border-emerald-200 dark:border-emerald-900 text-xs text-emerald-700 dark:text-emerald-300 flex items-center space-x-2">
                    <CheckCircle2 className="w-4 h-4 shrink-0 text-emerald-600" />
                    <div>
                      <strong>Verified & Closed by Officer: </strong>
                      <span>{task.review_notes || 'Benchmark achieved.'}</span>
                    </div>
                  </div>
                )}

                {/* Action Buttons based on task state & user role */}
                <div className="pt-2 border-t border-slate-100 dark:border-slate-700 flex items-center justify-end space-x-2">
                  
                  {/* Field worker / Assignee action: Submit Proof */}
                  {(task.status === 'assigned' || task.status === 'in_progress' || task.status === 'rejected') && (
                    <button
                      data-testid="submit-proof-btn"
                      onClick={() => {
                        setSelectedTaskForProof(task);
                        setProofModalOpen(true);
                      }}
                      className="flex items-center space-x-1.5 px-3.5 py-2 bg-amber-500 hover:bg-amber-600 text-white font-bold text-xs rounded-xl shadow-sm transition-all"
                    >
                      <Camera className="w-3.5 h-3.5" />
                      <span>{task.status === 'rejected' ? 'Resubmit Rectified Proof' : 'Submit After-Work Proof'}</span>
                    </button>
                  )}

                  {/* Officer action: Review Proof & Approve / Reject */}
                  {task.status === 'submitted_for_review' && isOfficerOrAdmin && (
                    <button
                      data-testid="review-task-btn"
                      onClick={() => {
                        setSelectedTaskForReview(task);
                        setReviewModalOpen(true);
                      }}
                      className="flex items-center space-x-1.5 px-3.5 py-2 bg-jjm-600 hover:bg-jjm-700 text-white font-bold text-xs rounded-xl shadow-sm transition-all"
                    >
                      <ShieldCheck className="w-3.5 h-3.5" />
                      <span>Review Proof & Approve / Reject</span>
                    </button>
                  )}

                  {/* If user is officer and evidence is already submitted, let officer view review modal anytime */}
                  {task.status === 'completed' && (
                    <span className="text-[11px] font-bold text-emerald-600 dark:text-emerald-400 flex items-center space-x-1">
                      <CheckCircle2 className="w-3.5 h-3.5" />
                      <span>Task Closed</span>
                    </span>
                  )}

                </div>

              </div>
            );
          })}
        </div>
      )}

      {/* Modals */}
      <CreateTaskModal
        isOpen={createModalOpen}
        onClose={() => setCreateModalOpen(false)}
        initialIndicator={selectedIndicatorForCreate}
        metrics={metrics}
        onTaskCreated={(newTask) => {
          fetchTasks();
          fetchNotifications();
        }}
      />

      <SubmitTaskProofModal
        isOpen={proofModalOpen}
        onClose={() => {
          setProofModalOpen(false);
          setSelectedTaskForProof(null);
        }}
        task={selectedTaskForProof}
        onProofSubmitted={(updatedTask) => {
          fetchTasks();
          fetchNotifications();
        }}
      />

      <ReviewTaskModal
        isOpen={reviewModalOpen}
        onClose={() => {
          setReviewModalOpen(false);
          setSelectedTaskForReview(null);
        }}
        task={selectedTaskForReview}
        onTaskReviewed={(updatedTask) => {
          fetchTasks();
          fetchNotifications();
        }}
      />

    </div>
  );
}

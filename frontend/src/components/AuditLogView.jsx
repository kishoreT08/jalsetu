import React, { useState, useEffect } from 'react';
import axios from 'axios';
import { useTranslation } from 'react-i18next';
import { useAuth } from '../context/AuthContext';
import { ShieldCheck, History, User, Clock, FileCode, CheckCircle2, AlertCircle } from 'lucide-react';

const API_BASE = 'http://127.0.0.1:8000/api/v1';

export default function AuditLogView() {
  const { t } = useTranslation();
  const { isOfficerOrAdmin, token } = useAuth();
  const [logs, setLogs] = useState([]);
  const [loading, setLoading] = useState(true);
  const [filterAction, setFilterAction] = useState('all');

  useEffect(() => {
    if (!isOfficerOrAdmin) return;
    const fetchLogs = async () => {
      try {
        setLoading(true);
        let url = `${API_BASE}/audit?limit=100`;
        if (filterAction !== 'all') url += `&action=${filterAction}`;
        const headers = token ? { Authorization: `Bearer ${token}` } : {};
        const res = await axios.get(url, { headers });
        setLogs(res.data);
      } catch (err) {
        console.error('Failed to load audit logs', err);
      } finally {
        setLoading(false);
      }
    };
    fetchLogs();
  }, [filterAction, isOfficerOrAdmin, token]);

  if (!isOfficerOrAdmin) {
    return (
      <div className="bg-white dark:bg-slate-800 p-8 rounded-3xl border border-slate-200 dark:border-slate-700 text-center">
        <div className="w-12 h-12 rounded-2xl bg-amber-50 text-amber-600 flex items-center justify-center mx-auto mb-3">
          <ShieldCheck className="w-6 h-6" />
        </div>
        <h3 className="text-lg font-bold text-slate-900 dark:text-white">
          Officer & Administrator Verification Area
        </h3>
        <p className="text-xs text-slate-500 max-w-md mx-auto mt-1 mb-4">
          Detailed system audit trails are reserved for verified Panchayat Officers and District Admins to ensure regulatory accountability.
        </p>
        <p className="text-xs text-jjm-600 font-semibold">
          Switch role to <strong>Panchayat Officer</strong> in the top navbar to inspect audit logs.
        </p>
      </div>
    );
  }

  return (
    <div className="bg-white dark:bg-slate-800 rounded-3xl p-6 shadow-sm border border-slate-200 dark:border-slate-700 space-y-6">
      
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 pb-4 border-b border-slate-100 dark:border-slate-700">
        <div>
          <div className="flex items-center space-x-2">
            <History className="w-5 h-5 text-jjm-600 dark:text-sky-400" />
            <h2 className="text-xl font-black text-slate-900 dark:text-white">
              Immutable Governance Audit Logs
            </h2>
          </div>
          <p className="text-xs text-slate-500 dark:text-slate-400 mt-0.5">
            Cryptographically timestamped audit trail of all indicator metric edits, FTK water tests, and scoring weight revisions.
          </p>
        </div>

        <select
          value={filterAction}
          onChange={(e) => setFilterAction(e.target.value)}
          className="text-xs font-bold px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-900 text-slate-800 dark:text-slate-200"
        >
          <option value="all">All Actions</option>
          <option value="CREATE_TASK">Task Creation</option>
          <option value="SUBMIT_TASK_PROOF">Task Proof Submission</option>
          <option value="REJECT_TASK">Task Rejection</option>
          <option value="APPROVE_TASK">Task Approval</option>
          <option value="UPDATE_METRIC">Metric Updates</option>
          <option value="UPDATE_WEIGHTS">Scoring Weights Revision</option>
          <option value="LOG_FTK_TEST">FTK Water Test Logs</option>
          <option value="SUBMIT_GRIEVANCE">Grievance Submissions</option>
          <option value="SEED_DATABASE">System Baseline Seed</option>
        </select>
      </div>

      <div className="overflow-x-auto">
        <table className="w-full text-left text-xs">
          <thead className="bg-slate-50 dark:bg-slate-900/60 text-slate-500 font-bold uppercase tracking-wider border-b border-slate-200 dark:border-slate-700">
            <tr>
              <th className="py-2.5 px-3">Timestamp</th>
              <th className="py-2.5 px-3">Action</th>
              <th className="py-2.5 px-3">Entity</th>
              <th className="py-2.5 px-3">Performer Role</th>
              <th className="py-2.5 px-3">Audit Details</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100 dark:divide-slate-800 text-slate-700 dark:text-slate-300">
            {loading ? (
              <tr>
                <td colSpan="5" className="text-center py-8 text-slate-400">Loading audit logs...</td>
              </tr>
            ) : logs.length === 0 ? (
              <tr>
                <td colSpan="5" className="text-center py-8 text-slate-400">No logs found.</td>
              </tr>
            ) : (
              logs.map(log => (
                <tr key={log.id} className="hover:bg-slate-50 dark:hover:bg-slate-750 font-mono text-[11px]">
                  <td className="py-3 px-3 whitespace-nowrap text-slate-500">
                    {new Date(log.timestamp).toLocaleString()}
                  </td>
                  <td className="py-3 px-3">
                    <span className="font-bold text-jjm-700 dark:text-sky-300">
                      {log.action}
                    </span>
                  </td>
                  <td className="py-3 px-3">
                    <span className="px-1.5 py-0.5 rounded bg-slate-100 dark:bg-slate-700 text-slate-700 dark:text-slate-300">
                      {log.entity_type} ({log.entity_id})
                    </span>
                  </td>
                  <td className="py-3 px-3 font-sans capitalize font-semibold">
                    {(log.user_role || log.performer_role || 'officer').replace('_', ' ')}
                  </td>
                  <td className="py-3 px-3 font-mono text-[10px] text-slate-600 dark:text-slate-400 max-w-xs truncate">
                    {typeof log.new_values === 'string' ? log.new_values : (log.new_values?.details || log.details || JSON.stringify(log.new_values || ''))}
                  </td>
                </tr>
              ))
            )}
          </tbody>
        </table>
      </div>

    </div>
  );
}

import React, { useState, useEffect } from 'react';
import axios from 'axios';
import { useTranslation } from 'react-i18next';
import { useAuth } from '../context/AuthContext';
import { speak } from '../utils/speech';
import { 
  Wrench, Droplet, CheckCircle2, AlertTriangle, AlertOctagon, 
  Plus, History, Clock, User, ShieldCheck, Sparkles, Send,
  Bell, Check, RefreshCw, XCircle, Info, ShieldAlert, Volume2
} from 'lucide-react';

const API_BASE = 'http://127.0.0.1:8000/api/v1';

export default function WaterTestingView({ onTestLogged }) {
  const { t } = useTranslation();
  const { user, token, isFieldWorker, isOfficerOrAdmin } = useAuth();
  
  // Data States
  const [tests, setTests] = useState([]);
  const [sourcesStatus, setSourcesStatus] = useState([]);
  const [progressBar, setProgressBar] = useState(null);
  const [activeAlerts, setActiveAlerts] = useState([]);
  const [reminders, setReminders] = useState([]);
  const [loading, setLoading] = useState(true);

  // Tab State
  const [activeSubTab, setActiveSubTab] = useState('overview'); // 'overview', 'sources', 'log_test', 'reminders'

  // Form State
  const [selectedSourceId, setSelectedSourceId] = useState('');
  const [ph, setPh] = useState(7.2);
  const [turbidity, setTurbidity] = useState(1.8);
  const [chlorine, setChlorine] = useState(0.25);
  const [tds, setTds] = useState(360);
  const [coliform, setColiform] = useState(false);
  const [notes, setNotes] = useState('');
  const [submitting, setSubmitting] = useState(false);
  const [successMsg, setSuccessMsg] = useState('');
  const [errorMsg, setErrorMsg] = useState('');

  // Resolve Alert Modal State
  const [resolvingAlert, setResolvingAlert] = useState(null);
  const [resolutionAction, setResolutionAction] = useState('super_chlorination');
  const [resolutionNotes, setResolutionNotes] = useState('');
  const [resolvingLoading, setResolvingLoading] = useState(false);

  // Send Reminder Modal State
  const [reminderSource, setReminderSource] = useState(null);
  const [reminderRecipient, setReminderRecipient] = useState('S. Selvam (Pump Operator)');
  const [sendingReminder, setSendingReminder] = useState(false);
  const [reminderSuccessMsg, setReminderSuccessMsg] = useState('');

  const fetchAllData = async () => {
    try {
      setLoading(true);
      const [progressRes, sourcesRes, testsRes, alertsRes, remindersRes] = await Promise.all([
        axios.get(`${API_BASE}/water-tests/progress-100`),
        axios.get(`${API_BASE}/water-tests/sources-status`),
        axios.get(`${API_BASE}/water-tests`),
        axios.get(`${API_BASE}/water-tests/alerts?is_resolved=false`),
        axios.get(`${API_BASE}/water-tests/reminders`)
      ]);
      setProgressBar(progressRes.data);
      setSourcesStatus(sourcesRes.data);
      setTests(testsRes.data);
      setActiveAlerts(alertsRes.data);
      setReminders(remindersRes.data);
      if (sourcesRes.data.length > 0 && !selectedSourceId) {
        setSelectedSourceId(sourcesRes.data[0].source_id);
      }
    } catch (err) {
      console.error('Failed to load water test and alert data', err);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchAllData();
  }, []);

  // Live status preview
  const getComputedStatus = () => {
    if (coliform) return { label: 'CRITICAL ALERT: Coliform Bacteria Contamination Detected', color: 'text-rose-600 bg-rose-50 border-rose-300' };
    if (ph < 6.5 || ph > 8.5 || turbidity > 5.0) return { label: 'HIGH ALERT: Severe Physical/Chemical Deviation', color: 'text-rose-600 bg-rose-50 border-rose-300' };
    if (chlorine < 0.2) return { label: 'WARNING: Chlorination Failure (< 0.2 ppm)', color: 'text-amber-600 bg-amber-50 border-amber-300' };
    return { label: 'Potable & Safe (Within JJM & BIS 10500 Limits)', color: 'text-emerald-600 bg-emerald-50 border-emerald-300' };
  };

  const statusPreview = getComputedStatus();

  const authHeaders = token ? { Authorization: `Bearer ${token}` } : {};

  const handleTestSubmit = async (e) => {
    e.preventDefault();
    setSubmitting(true);
    setErrorMsg('');
    setSuccessMsg('');
    try {
      const payload = {
        source_id: parseInt(selectedSourceId),
        ph: parseFloat(ph),
        turbidity_ntu: parseFloat(turbidity),
        residual_chlorine_ppm: parseFloat(chlorine),
        total_dissolved_solids_ppm: parseFloat(tds),
        coliform_bacteria: coliform,
        notes
      };

      const res = await axios.post(`${API_BASE}/water-tests`, payload, { headers: authHeaders });
      if (coliform || payload.ph < 6.5 || payload.ph > 8.5 || payload.turbidity_ntu > 5.0 || payload.residual_chlorine_ppm < 0.2) {
        setSuccessMsg('⚠️ Unsafe reading logged! Automatic Water Quality Alert triggered and notified to Panchayat Officers.');
      } else {
        setSuccessMsg('✅ Safe FTK Water Quality Test logged! Indicator 5 progress updated.');
      }
      setNotes('');
      fetchAllData();
      if (onTestLogged) onTestLogged();
    } catch (err) {
      setErrorMsg(err.response?.data?.detail || 'Failed to submit test');
    } finally {
      setSubmitting(false);
    }
  };

  const handleResolveAlert = async (e) => {
    e.preventDefault();
    if (!resolvingAlert) return;
    setResolvingLoading(true);
    try {
      await axios.post(`${API_BASE}/water-tests/alerts/${resolvingAlert.id}/resolve`, {
        action_taken: resolutionAction,
        resolution_notes: resolutionNotes || 'Super chlorination and line flushing completed.',
        retest_scheduled: true
      }, { headers: authHeaders });
      setResolvingAlert(null);
      setResolutionNotes('');
      fetchAllData();
    } catch (err) {
      alert(err.response?.data?.detail || 'Failed to resolve alert');
    } finally {
      setResolvingLoading(false);
    }
  };

  const handleSendReminder = async (source) => {
    setSendingReminder(true);
    setReminderSuccessMsg('');
    try {
      const payload = {
        source_id: source.source_id,
        reminder_type: source.is_overdue ? 'overdue_escalation' : 'routine_bi_weekly',
        recipient_name: reminderRecipient,
        recipient_phone: '+919840234567',
        channel: 'whatsapp_stub'
      };
      await axios.post(`${API_BASE}/water-tests/reminders/send`, payload, { headers: authHeaders });
      setReminderSuccessMsg(`🔔 Scheduled FTK reminder dispatched to ${reminderRecipient} for ${source.name}!`);
      setReminderSource(null);
      fetchAllData();
    } catch (err) {
      alert(err.response?.data?.detail || 'Failed to dispatch reminder');
    } finally {
      setSendingReminder(false);
    }
  };

  const canLogTest = isFieldWorker || isOfficerOrAdmin;

  const handleReadAloud = () => {
    if (!progressBar) return;
    const msg = `Drinking Water Quality FTK Testing Status. Current testing progress is ${progressBar.progress_percent} percent, with ${progressBar.tested_sources_count} out of ${progressBar.total_sources_count} sources tested. Active unsafe alerts: ${activeAlerts.length}.`;
    speak(msg, 'en');
  };

  return (
    <div className="space-y-6">
      
      {/* Top Banner */}
      <div className="bg-white dark:bg-slate-800 p-6 rounded-3xl border border-slate-200 dark:border-slate-700 shadow-sm flex flex-col md:flex-row items-start md:items-center justify-between gap-4">
        <div>
          <span className="text-xs font-bold uppercase tracking-wider text-jjm-600 dark:text-sky-400">
            PAI Theme 4 • Indicator 5 Field Test Kit (FTK) Protocols
          </span>
          <h2 className="text-xl font-black text-slate-900 dark:text-white mt-1">
            Drinking Water Source Quality & 100% Testing Log
          </h2>
          <p className="text-xs text-slate-500 dark:text-slate-400 mt-0.5">
            Routine chemical/bacteriological testing, 100% progress tracking, and emergency unsafe-reading alerts.
          </p>
        </div>

        <div className="flex items-center space-x-2">
          <button 
            onClick={handleReadAloud}
            className="flex items-center space-x-1.5 px-3 py-1.5 rounded-xl bg-jjm-50 hover:bg-jjm-100 dark:bg-slate-700 text-jjm-700 dark:text-sky-300 border border-jjm-200 dark:border-slate-600 text-xs font-bold transition-all shadow-sm"
            title="Read Aloud Summary"
          >
            <Volume2 className="w-3.5 h-3.5 text-jjm-600 dark:text-sky-400" />
            <span>Read Aloud</span>
          </button>

          <button 
            onClick={fetchAllData}
            className="flex items-center space-x-1.5 px-3 py-1.5 rounded-xl bg-slate-100 hover:bg-slate-200 dark:bg-slate-700 text-slate-700 dark:text-slate-300 text-xs font-bold transition-all"
          >
            <RefreshCw className="w-3.5 h-3.5" />
            <span>Refresh Status</span>
          </button>
        </div>
      </div>

      {/* 100% TESTING PROGRESS BAR (INDICATOR 5 TARGET) */}
      {progressBar && (
        <div className="bg-white dark:bg-slate-800 p-6 rounded-3xl border border-slate-200 dark:border-slate-700 shadow-sm space-y-4">
          <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2">
            <div>
              <span className="text-xs font-bold uppercase text-jjm-600 dark:text-sky-400">
                Active Cycle: {progressBar.cycle_name}
              </span>
              <h3 className="text-lg font-black text-slate-900 dark:text-white">
                100% Drinking Water Source Testing Progress
              </h3>
            </div>
            <div className="flex items-center space-x-3 text-xs">
              <span className="px-3 py-1 rounded-full font-bold bg-slate-100 dark:bg-slate-700 text-slate-700 dark:text-slate-300">
                ⏳ {progressBar.days_remaining_in_cycle} Days Remaining
              </span>
              <span className="px-3 py-1 rounded-full font-bold bg-jjm-50 dark:bg-jjm-900/40 text-jjm-700 dark:text-sky-300">
                Target: 100% of Functional Sources
              </span>
            </div>
          </div>

          {/* Large Visual Progress Bar */}
          <div>
            <div className="flex justify-between items-baseline mb-1">
              <span className="text-xs font-bold text-slate-700 dark:text-slate-300">
                Cycle Testing Coverage: {progressBar.tested_sources_in_cycle} of {progressBar.total_functional_sources} Sources Tested
              </span>
              <span className="text-lg font-black text-jjm-600 dark:text-sky-400">
                {progressBar.testing_progress_percent}%
              </span>
            </div>
            <div className="w-full h-4 bg-slate-100 dark:bg-slate-700 rounded-full overflow-hidden p-0.5 border border-slate-200 dark:border-slate-600">
              <div 
                className={`h-full rounded-full transition-all duration-500 ${
                  progressBar.testing_progress_percent >= 100.0
                    ? 'bg-emerald-500'
                    : progressBar.testing_progress_percent >= 75.0
                    ? 'bg-jjm-600'
                    : 'bg-amber-500'
                }`}
                style={{ width: `${progressBar.testing_progress_percent}%` }}
              />
            </div>
          </div>

          {/* Metric Status Chips */}
          <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 pt-1">
            <div className="p-3 rounded-2xl bg-emerald-50 dark:bg-emerald-950/30 border border-emerald-200 dark:border-emerald-800 text-xs">
              <span className="text-emerald-700 dark:text-emerald-400 font-semibold block">Safe Sources</span>
              <span className="text-xl font-black text-emerald-800 dark:text-emerald-200">
                {progressBar.safe_sources_count}
              </span>
            </div>
            <div className="p-3 rounded-2xl bg-amber-50 dark:bg-amber-950/30 border border-amber-200 dark:border-amber-800 text-xs">
              <span className="text-amber-700 dark:text-amber-400 font-semibold block">Needs Chlorination</span>
              <span className="text-xl font-black text-amber-800 dark:text-amber-200">
                {progressBar.needs_chlorination_count}
              </span>
            </div>
            <div className="p-3 rounded-2xl bg-rose-50 dark:bg-rose-950/30 border border-rose-200 dark:border-rose-800 text-xs">
              <span className="text-rose-700 dark:text-rose-400 font-semibold block">Unsafe / Contaminated</span>
              <span className="text-xl font-black text-rose-800 dark:text-rose-200">
                {progressBar.unsafe_sources_count}
              </span>
            </div>
            <div className="p-3 rounded-2xl bg-slate-100 dark:bg-slate-700/60 border border-slate-200 dark:border-slate-600 text-xs">
              <span className="text-slate-600 dark:text-slate-400 font-semibold block">Overdue Sources</span>
              <span className="text-xl font-black text-slate-800 dark:text-slate-200">
                {progressBar.overdue_sources_count}
              </span>
            </div>
          </div>

        </div>
      )}

      {/* ACTIVE UNSAFE-READING ALERTS BANNER (MANDATORY ALERT FEATURE) */}
      {activeAlerts.length > 0 && (
        <div className="bg-rose-50 dark:bg-rose-950/40 p-6 rounded-3xl border-2 border-rose-400 dark:border-rose-800 shadow-md space-y-4">
          <div className="flex items-center justify-between">
            <div className="flex items-center space-x-2 text-rose-800 dark:text-rose-200">
              <AlertOctagon className="w-6 h-6 text-rose-600" />
              <div>
                <h3 className="text-base font-black">
                  URGENT WATER QUALITY ALERT: {activeAlerts.length} Active Contamination Hazard(s)
                </h3>
                <p className="text-xs text-rose-700 dark:text-rose-300">
                  Immediate remedial action required by Panchayat Secretary & Pump Operator.
                </p>
              </div>
            </div>
            <span className="px-3 py-1 rounded-full text-xs font-black bg-rose-600 text-white shadow">
              ACTION REQUIRED
            </span>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            {activeAlerts.map(alert => (
              <div 
                key={alert.id}
                className="bg-white dark:bg-slate-800 p-4 rounded-2xl border border-rose-200 dark:border-rose-900 shadow-sm space-y-2 text-xs"
              >
                <div className="flex items-start justify-between">
                  <div>
                    <span className="px-2 py-0.5 rounded text-[10px] font-black uppercase bg-rose-100 text-rose-800 dark:bg-rose-900/60 dark:text-rose-200">
                      {alert.severity} • {alert.alert_type.replace('_', ' ')}
                    </span>
                    <h4 className="font-bold text-slate-900 dark:text-white mt-1">
                      {alert.title}
                    </h4>
                    <p className="text-slate-500 dark:text-slate-400 text-[11px]">
                      Source: {alert.source_name} ({alert.source_code}) • Ward {alert.ward_no}
                    </p>
                  </div>
                </div>

                <div className="p-2.5 rounded-xl bg-slate-50 dark:bg-slate-900/50 font-mono text-[11px] flex justify-between">
                  <span>Recorded: <strong className="text-rose-600">{alert.recorded_value}</strong></span>
                  <span>Safe Limit: <strong className="text-emerald-600">{alert.safe_limit}</strong></span>
                </div>

                <div className="p-2.5 rounded-xl bg-amber-50 dark:bg-amber-950/30 border border-amber-200 dark:border-amber-800 text-amber-900 dark:text-amber-200">
                  <span className="font-bold block mb-0.5">Prescribed Remedial Protocol:</span>
                  <pre className="font-sans text-[11px] whitespace-pre-wrap">{alert.remedial_action}</pre>
                </div>

                {isOfficerOrAdmin && (
                  <button
                    onClick={() => {
                      setResolvingAlert(alert);
                      setResolutionNotes(`Super-chlorination completed with bleaching powder. Verified 0.4 ppm.`);
                    }}
                    className="w-full py-2 rounded-xl bg-rose-600 hover:bg-rose-700 text-white font-bold text-xs shadow transition-all"
                  >
                    Resolve Alert & Log Remedial Action
                  </button>
                )}
              </div>
            ))}
          </div>
        </div>
      )}

      {/* Navigation Sub-Tabs */}
      <div className="flex space-x-2 border-b border-slate-200 dark:border-slate-700 pb-2">
        <button
          onClick={() => setActiveSubTab('overview')}
          className={`px-4 py-2 rounded-xl text-xs font-bold transition-all ${
            activeSubTab === 'overview'
              ? 'bg-jjm-600 text-white shadow-sm'
              : 'bg-slate-100 dark:bg-slate-800 text-slate-600 dark:text-slate-300 hover:bg-slate-200'
          }`}
        >
          Sources Testing Status & Reminders
        </button>
        <button
          onClick={() => setActiveSubTab('log_test')}
          className={`px-4 py-2 rounded-xl text-xs font-bold transition-all ${
            activeSubTab === 'log_test'
              ? 'bg-jjm-600 text-white shadow-sm'
              : 'bg-slate-100 dark:bg-slate-800 text-slate-600 dark:text-slate-300 hover:bg-slate-200'
          }`}
        >
          + Log New FTK Test Result
        </button>
        <button
          onClick={() => setActiveSubTab('reminders')}
          className={`px-4 py-2 rounded-xl text-xs font-bold transition-all ${
            activeSubTab === 'reminders'
              ? 'bg-jjm-600 text-white shadow-sm'
              : 'bg-slate-100 dark:bg-slate-800 text-slate-600 dark:text-slate-300 hover:bg-slate-200'
          }`}
        >
          Testing Reminders Log ({reminders.length})
        </button>
      </div>

      {reminderSuccessMsg && (
        <div className="p-3.5 rounded-2xl bg-emerald-50 dark:bg-emerald-950/40 border border-emerald-200 dark:border-emerald-800 text-emerald-800 dark:text-emerald-200 text-xs font-semibold flex items-center space-x-2">
          <CheckCircle2 className="w-4 h-4 text-emerald-600 shrink-0" />
          <span>{reminderSuccessMsg}</span>
        </div>
      )}

      {/* SUB-TAB 1: Drinking Water Sources Testing Status & Reminders */}
      {activeSubTab === 'overview' && (
        <div className="bg-white dark:bg-slate-800 p-6 rounded-3xl border border-slate-200 dark:border-slate-700 shadow-sm space-y-4">
          <div className="flex items-center justify-between">
            <h3 className="text-base font-bold text-slate-900 dark:text-white">
              Drinking Water Sources (OHTs, Borewells, Wells)
            </h3>
            <span className="text-xs text-slate-500">
              Total Monitored: {sourcesStatus.length} Sources
            </span>
          </div>

          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="bg-slate-50 dark:bg-slate-900/60 text-slate-500 font-bold uppercase tracking-wider border-b border-slate-200 dark:border-slate-700">
                <tr>
                  <th className="py-2.5 px-3">Source Name & Code</th>
                  <th className="py-2.5 px-3">Ward</th>
                  <th className="py-2.5 px-3">Last Tested</th>
                  <th className="py-2.5 px-3">Next Due Date</th>
                  <th className="py-2.5 px-3">Latest Readings</th>
                  <th className="py-2.5 px-3">Quality Status</th>
                  <th className="py-2.5 px-3 text-right">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100 dark:divide-slate-800 text-slate-700 dark:text-slate-300">
                {sourcesStatus.map(s => (
                  <tr key={s.source_id} className="hover:bg-slate-50 dark:hover:bg-slate-750">
                    <td className="py-2.5 px-3">
                      <div className="font-bold text-slate-900 dark:text-white">
                        {s.name}
                      </div>
                      <span className="text-[10px] text-slate-400 font-mono">
                        {s.source_code} • {s.source_type.replace('_', ' ')}
                      </span>
                    </td>
                    <td className="py-2.5 px-3 font-semibold">
                      Ward {s.ward_no}
                    </td>
                    <td className="py-2.5 px-3 font-mono text-[11px]">
                      {s.last_tested_date ? new Date(s.last_tested_date).toLocaleDateString() : 'Never'}
                    </td>
                    <td className="py-2.5 px-3">
                      <div className="font-mono text-[11px]">
                        {s.next_due_date ? new Date(s.next_due_date).toLocaleDateString() : 'Due Now'}
                      </div>
                      {s.is_overdue && (
                        <span className="text-[10px] font-bold text-rose-600 block">
                          ⚠️ OVERDUE
                        </span>
                      )}
                    </td>
                    <td className="py-2.5 px-3 font-mono text-[11px]">
                      {s.latest_ph !== null ? (
                        <span>pH: {s.latest_ph} | Cl: {s.latest_chlorine} ppm</span>
                      ) : (
                        <span className="text-slate-400">No test data</span>
                      )}
                    </td>
                    <td className="py-2.5 px-3">
                      <span className={`px-2 py-0.5 rounded-full text-[10px] font-bold ${
                        s.water_quality_status === 'safe'
                          ? 'bg-emerald-100 text-emerald-800 dark:bg-emerald-900/40 dark:text-emerald-300'
                          : s.water_quality_status === 'needs_chlorination'
                          ? 'bg-amber-100 text-amber-800 dark:bg-amber-900/40 dark:text-amber-300'
                          : 'bg-rose-100 text-rose-800 dark:bg-rose-900/40 dark:text-rose-300'
                      }`}>
                        {s.water_quality_status.replace('_', ' ').toUpperCase()}
                      </span>
                    </td>
                    <td className="py-2.5 px-3 text-right">
                      <div className="flex items-center justify-end space-x-1.5">
                        <button
                          onClick={() => {
                            setSelectedSourceId(s.source_id);
                            setActiveSubTab('log_test');
                          }}
                          className="px-2.5 py-1 rounded-lg bg-jjm-50 dark:bg-jjm-900/40 hover:bg-jjm-100 text-jjm-700 dark:text-sky-300 font-bold text-[11px]"
                        >
                          + Log Test
                        </button>
                        <button
                          onClick={() => handleSendReminder(s)}
                          disabled={sendingReminder}
                          className="px-2.5 py-1 rounded-lg bg-slate-100 dark:bg-slate-700 hover:bg-slate-200 text-slate-700 dark:text-slate-300 font-bold text-[11px] flex items-center space-x-1"
                          title="Dispatch WhatsApp scheduled reminder"
                        >
                          <Bell className="w-3 h-3 text-amber-500" />
                          <span>Remind</span>
                        </button>
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {/* SUB-TAB 2: Log New FTK Test Form */}
      {activeSubTab === 'log_test' && (
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
          <div className="lg:col-span-6 bg-white dark:bg-slate-800 p-6 rounded-3xl border border-slate-200 dark:border-slate-700 shadow-sm space-y-4">
            <div className="flex items-center space-x-2 pb-3 border-b border-slate-100 dark:border-slate-700">
              <Plus className="w-5 h-5 text-jjm-600 dark:text-sky-400" />
              <h3 className="text-base font-bold text-slate-900 dark:text-white">
                Log New FTK Test Result
              </h3>
            </div>

            {!canLogTest ? (
              <div className="p-4 rounded-2xl bg-amber-50 dark:bg-amber-950/30 border border-amber-200 dark:border-amber-800 text-amber-900 dark:text-amber-200 text-xs">
                <p className="font-bold mb-1">Worker Access Required</p>
                Please switch role to <strong>Field Worker (Jal Bandhu)</strong> or <strong>Panchayat Officer</strong> to record field test kit results.
              </div>
            ) : (
              <form onSubmit={handleTestSubmit} className="space-y-4">
                {errorMsg && (
                  <div className="p-3 rounded-xl bg-rose-50 text-rose-700 text-xs font-semibold">
                    {errorMsg}
                  </div>
                )}
                {successMsg && (
                  <div className="p-3 rounded-xl bg-emerald-50 text-emerald-700 text-xs font-semibold">
                    {successMsg}
                  </div>
                )}

                <div>
                  <label className="block text-xs font-bold text-slate-700 dark:text-slate-300 mb-1">
                    Drinking Water Source
                  </label>
                  <select
                    value={selectedSourceId}
                    onChange={(e) => setSelectedSourceId(e.target.value)}
                    className="w-full px-3 py-2 text-xs rounded-xl border border-slate-300 dark:border-slate-600 bg-white dark:bg-slate-700 text-slate-900 dark:text-white font-medium"
                    required
                  >
                    {sourcesStatus.map(s => (
                      <option key={s.source_id} value={s.source_id}>
                        {s.name} ({s.source_code} - Ward {s.ward_no})
                      </option>
                    ))}
                  </select>
                </div>

                <div className="grid grid-cols-2 gap-3">
                  <div>
                    <label className="block text-xs font-semibold text-slate-700 dark:text-slate-300 mb-1">
                      pH Level (Safe: 6.5 - 8.5)
                    </label>
                    <input
                      type="number"
                      step="0.1"
                      min="0"
                      max="14"
                      value={ph}
                      onChange={(e) => setPh(e.target.value)}
                      className="w-full px-3 py-2 text-xs rounded-xl border border-slate-300 dark:border-slate-600 bg-white dark:bg-slate-700 text-slate-900 dark:text-white font-mono"
                      required
                    />
                  </div>

                  <div>
                    <label className="block text-xs font-semibold text-slate-700 dark:text-slate-300 mb-1">
                      Turbidity (Safe: ≤ 5.0 NTU)
                    </label>
                    <input
                      type="number"
                      step="0.1"
                      min="0"
                      value={turbidity}
                      onChange={(e) => setTurbidity(e.target.value)}
                      className="w-full px-3 py-2 text-xs rounded-xl border border-slate-300 dark:border-slate-600 bg-white dark:bg-slate-700 text-slate-900 dark:text-white font-mono"
                      required
                    />
                  </div>

                  <div>
                    <label className="block text-xs font-semibold text-slate-700 dark:text-slate-300 mb-1">
                      Residual Chlorine (≥ 0.2 ppm)
                    </label>
                    <input
                      type="number"
                      step="0.05"
                      min="0"
                      value={chlorine}
                      onChange={(e) => setChlorine(e.target.value)}
                      className="w-full px-3 py-2 text-xs rounded-xl border border-slate-300 dark:border-slate-600 bg-white dark:bg-slate-700 text-slate-900 dark:text-white font-mono"
                      required
                    />
                  </div>

                  <div>
                    <label className="block text-xs font-semibold text-slate-700 dark:text-slate-300 mb-1">
                      TDS (Safe: ≤ 500 ppm)
                    </label>
                    <input
                      type="number"
                      step="1"
                      min="0"
                      value={tds}
                      onChange={(e) => setTds(e.target.value)}
                      className="w-full px-3 py-2 text-xs rounded-xl border border-slate-300 dark:border-slate-600 bg-white dark:bg-slate-700 text-slate-900 dark:text-white font-mono"
                    />
                  </div>
                </div>

                <div className="p-3 rounded-xl bg-slate-50 dark:bg-slate-700/50 border border-slate-200 dark:border-slate-600">
                  <label className="flex items-center space-x-2 text-xs font-bold text-slate-800 dark:text-slate-200 cursor-pointer">
                    <input
                      type="checkbox"
                      checked={coliform}
                      onChange={(e) => setColiform(e.target.checked)}
                      className="w-4 h-4 rounded text-rose-600 focus:ring-rose-500"
                    />
                    <span>H2S Strip / Coliform Bacteria Detected (Unsafe)?</span>
                  </label>
                </div>

                <div className={`p-3 rounded-xl border text-xs font-bold flex items-center space-x-2 ${statusPreview.color}`}>
                  <ShieldCheck className="w-4 h-4 shrink-0" />
                  <span>{statusPreview.label}</span>
                </div>

                <div>
                  <label className="block text-xs font-semibold text-slate-700 dark:text-slate-300 mb-1">
                    Field Observations / Action Taken
                  </label>
                  <textarea
                    value={notes}
                    onChange={(e) => setNotes(e.target.value)}
                    rows={2}
                    className="w-full px-3 py-2 text-xs rounded-xl border border-slate-300 dark:border-slate-600 bg-white dark:bg-slate-700 text-slate-900 dark:text-white"
                    placeholder="e.g. Bleaching powder dosed at OHT sump..."
                  />
                </div>

                <button
                  type="submit"
                  disabled={submitting}
                  className="w-full py-2.5 rounded-xl bg-jjm-600 hover:bg-jjm-700 text-white font-bold text-xs shadow-md transition-all disabled:opacity-50"
                >
                  {submitting ? 'Recording Test...' : 'Save FTK Test & Update Indicator 5'}
                </button>
              </form>
            )}
          </div>

          <div className="lg:col-span-6 bg-white dark:bg-slate-800 p-6 rounded-3xl border border-slate-200 dark:border-slate-700 shadow-sm space-y-4">
            <h3 className="text-base font-bold text-slate-900 dark:text-white">
              Recent Tests Logged
            </h3>
            <div className="overflow-x-auto max-h-96">
              <table className="w-full text-left text-xs">
                <thead className="bg-slate-50 dark:bg-slate-900/60 text-slate-500 font-bold uppercase tracking-wider border-b border-slate-200 dark:border-slate-700">
                  <tr>
                    <th className="py-2 px-2.5">Date</th>
                    <th className="py-2 px-2.5">Source</th>
                    <th className="py-2 px-2.5">pH / Cl</th>
                    <th className="py-2 px-2.5">Coliform</th>
                    <th className="py-2 px-2.5">Status</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100 dark:divide-slate-800 text-slate-700 dark:text-slate-300">
                  {tests.map(t => (
                    <tr key={t.id} className="hover:bg-slate-50">
                      <td className="py-2 px-2.5 whitespace-nowrap font-mono text-[11px]">
                        {new Date(t.test_date).toLocaleDateString()}
                      </td>
                      <td className="py-2 px-2.5 font-semibold">
                        {t.source_name || t.asset_name}
                      </td>
                      <td className="py-2 px-2.5 font-mono">
                        {t.ph} / {t.residual_chlorine_ppm} ppm
                      </td>
                      <td className="py-2 px-2.5 font-bold">
                        {t.coliform_bacteria || t.coliform_present ? (
                          <span className="text-rose-600">Present</span>
                        ) : (
                          <span className="text-emerald-600">Absent</span>
                        )}
                      </td>
                      <td className="py-2 px-2.5">
                        <span className={`px-2 py-0.5 rounded-full text-[10px] font-bold ${
                          t.overall_safe || t.overall_status === 'safe'
                            ? 'bg-emerald-100 text-emerald-800'
                            : 'bg-rose-100 text-rose-800'
                        }`}>
                          {t.overall_safe ? 'SAFE' : 'UNSAFE'}
                        </span>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        </div>
      )}

      {/* SUB-TAB 3: Testing Reminders Log */}
      {activeSubTab === 'reminders' && (
        <div className="bg-white dark:bg-slate-800 p-6 rounded-3xl border border-slate-200 dark:border-slate-700 shadow-sm space-y-4">
          <div className="flex items-center justify-between">
            <h3 className="text-base font-bold text-slate-900 dark:text-white">
              Scheduled FTK Testing Reminders Dispatched
            </h3>
            <span className="text-xs text-slate-500 font-mono">
              Via WhatsApp & SMS Stub
            </span>
          </div>

          <div className="space-y-3">
            {reminders.map(r => (
              <div 
                key={r.id}
                className="p-4 rounded-2xl border border-slate-200 dark:border-slate-700 bg-slate-50/50 dark:bg-slate-900/40 text-xs space-y-1.5"
              >
                <div className="flex items-center justify-between font-bold">
                  <span className="text-jjm-700 dark:text-sky-300">
                    {r.source_name} ({r.source_code}) • Ward {r.ward_no}
                  </span>
                  <span className="px-2 py-0.5 rounded-full text-[10px] bg-emerald-100 text-emerald-800 dark:bg-emerald-900/40 dark:text-emerald-200">
                    {r.status.toUpperCase()}
                  </span>
                </div>
                <p className="text-slate-500 dark:text-slate-400 text-[11px]">
                  Recipient: <strong>{r.recipient_name}</strong> ({r.recipient_phone}) • Due Date: {r.due_date}
                </p>
                <pre className="font-sans text-slate-700 dark:text-slate-300 text-[11px] whitespace-pre-wrap bg-white dark:bg-slate-800 p-2.5 rounded-xl border border-slate-200 dark:border-slate-700">
                  {r.message}
                </pre>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* OFFICER RESOLUTION MODAL */}
      {resolvingAlert && (
        <div className="fixed inset-0 z-50 bg-slate-900/60 backdrop-blur-sm flex items-center justify-center p-4">
          <div className="bg-white dark:bg-slate-800 w-full max-w-lg rounded-3xl p-6 shadow-2xl border border-slate-200 dark:border-slate-700 space-y-4">
            <div className="flex items-center justify-between pb-3 border-b border-slate-100 dark:border-slate-700">
              <h3 className="text-base font-black text-slate-900 dark:text-white">
                Officer Sign-Off: Resolve Water Quality Alert
              </h3>
              <button 
                onClick={() => setResolvingAlert(null)}
                className="text-slate-400 hover:text-slate-600 text-sm font-bold"
              >
                ✕
              </button>
            </div>

            <div className="p-3 rounded-xl bg-rose-50 dark:bg-rose-950/40 border border-rose-200 dark:border-rose-800 text-xs text-rose-900 dark:text-rose-200 font-semibold">
              {resolvingAlert.title} ({resolvingAlert.source_name})
            </div>

            <form onSubmit={handleResolveAlert} className="space-y-3">
              <div>
                <label className="block text-xs font-bold text-slate-700 dark:text-slate-300 mb-1">
                  Remedial Action Executed
                </label>
                <select
                  value={resolutionAction}
                  onChange={(e) => setResolutionAction(e.target.value)}
                  className="w-full px-3 py-2 text-xs rounded-xl border border-slate-300 dark:border-slate-600 bg-white dark:bg-slate-700 text-slate-900 dark:text-white font-medium"
                >
                  <option value="super_chlorination">Super-chlorination (Bleaching powder 5 ppm)</option>
                  <option value="sediment_flushing">Tank sediment flushing and filter replacement</option>
                  <option value="lime_neutralization">Lime dosing / chemical pH neutralization</option>
                  <option value="pipeline_repair">Inlet pipeline leak repair & disinfection</option>
                </select>
              </div>

              <div>
                <label className="block text-xs font-bold text-slate-700 dark:text-slate-300 mb-1">
                  Officer Inspection Notes & Re-Test Result
                </label>
                <textarea
                  value={resolutionNotes}
                  onChange={(e) => setResolutionNotes(e.target.value)}
                  rows={3}
                  className="w-full px-3 py-2 text-xs rounded-xl border border-slate-300 dark:border-slate-600 bg-white dark:bg-slate-700 text-slate-900 dark:text-white"
                  placeholder="Record chlorine levels re-tested, hours flushed, etc."
                  required
                />
              </div>

              <div className="flex space-x-2 pt-2">
                <button
                  type="button"
                  onClick={() => setResolvingAlert(null)}
                  className="w-1/2 py-2.5 rounded-xl bg-slate-100 hover:bg-slate-200 text-slate-700 font-bold text-xs transition-all"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  disabled={resolvingLoading}
                  className="w-1/2 py-2.5 rounded-xl bg-emerald-600 hover:bg-emerald-700 text-white font-bold text-xs shadow transition-all disabled:opacity-50"
                >
                  {resolvingLoading ? 'Submitting...' : 'Confirm Resolution'}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

    </div>
  );
}

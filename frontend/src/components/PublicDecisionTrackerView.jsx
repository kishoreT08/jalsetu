import React, { useState, useEffect } from 'react';
import axios from 'axios';
import { useTranslation } from 'react-i18next';
import { useAuth } from '../context/AuthContext';
import {
  Calendar, Users, CheckCircle2, Clock, AlertTriangle, AlertCircle,
  Search, Filter, Plus, ArrowRight, RotateCw, ExternalLink, Edit3, UserCheck, ShieldCheck
} from 'lucide-react';
import CreateMeetingModal from './CreateMeetingModal';
import EditDecisionModal from './EditDecisionModal';

const API_BASE = 'http://127.0.0.1:8000/api/v1';

export default function PublicDecisionTrackerView() {
  const { t, i18n } = useTranslation();
  const { user, isOfficerOrAdmin } = useAuth();

  const [trackerData, setTrackerData] = useState(null);
  const [meetingsList, setMeetingsList] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  // Filters
  const [selectedMeetingId, setSelectedMeetingId] = useState('');
  const [selectedIndicatorCode, setSelectedIndicatorCode] = useState('');
  const [selectedStatus, setSelectedStatus] = useState('all');
  const [overdueOnly, setOverdueOnly] = useState(false);
  const [searchQuery, setSearchQuery] = useState('');

  // Modals
  const [isCreateModalOpen, setIsCreateModalOpen] = useState(false);
  const [editingDecision, setEditingDecision] = useState(null);

  const fetchTrackerData = async () => {
    setLoading(true);
    setError(null);
    try {
      const params = {};
      if (selectedMeetingId) params.meeting_id = selectedMeetingId;
      if (selectedIndicatorCode) params.indicator_code = selectedIndicatorCode;
      if (selectedStatus && selectedStatus !== 'all') params.status = selectedStatus;
      if (overdueOnly) params.overdue_only = true;
      if (searchQuery.trim()) params.search = searchQuery.trim();

      const [trackerRes, meetingsRes] = await Promise.all([
        axios.get(`${API_BASE}/meetings/decisions/public-tracker`, { params }),
        axios.get(`${API_BASE}/meetings`)
      ]);

      setTrackerData(trackerRes.data);
      setMeetingsList(meetingsRes.data || []);
    } catch (err) {
      console.error('Error loading decision tracker:', err);
      setError('Failed to load Gram Sabha decisions. Please verify the backend connection.');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchTrackerData();
  }, [selectedMeetingId, selectedIndicatorCode, selectedStatus, overdueOnly, searchQuery]);

  const handleMeetingCreated = (newMeeting) => {
    fetchTrackerData();
  };

  const handleDecisionUpdated = (updatedDecision) => {
    fetchTrackerData();
  };

  const getStatusBadge = (status) => {
    switch (status) {
      case 'done':
        return {
          bg: 'bg-emerald-100 text-emerald-800 dark:bg-emerald-950/60 dark:text-emerald-300 border-emerald-300 dark:border-emerald-700',
          label: t('meetings.pipeline.done') || 'Done'
        };
      case 'in_progress':
        return {
          bg: 'bg-amber-100 text-amber-800 dark:bg-amber-950/60 dark:text-amber-300 border-amber-300 dark:border-amber-700',
          label: t('meetings.pipeline.in_progress') || 'In progress'
        };
      case 'decided':
        return {
          bg: 'bg-purple-100 text-purple-800 dark:bg-purple-950/60 dark:text-purple-300 border-purple-300 dark:border-purple-700',
          label: t('meetings.pipeline.decided') || 'Decided'
        };
      case 'discussed':
        return {
          bg: 'bg-sky-100 text-sky-800 dark:bg-sky-950/60 dark:text-sky-300 border-sky-300 dark:border-sky-700',
          label: t('meetings.pipeline.discussed') || 'Discussed'
        };
      default:
        return {
          bg: 'bg-slate-100 text-slate-700 dark:bg-slate-800 dark:text-slate-300 border-slate-300 dark:border-slate-700',
          label: t('meetings.pipeline.not_discussed') || 'Not discussed'
        };
    }
  };

  const getIndicatorDisplayName = (decision) => {
    const lang = i18n.language || 'en';
    if (lang === 'ta' && decision.indicator_name_ta) return decision.indicator_name_ta;
    if (lang === 'hi' && decision.indicator_name_hi) return decision.indicator_name_hi;
    return decision.indicator_name_en || decision.agenda_topic;
  };

  return (
    <div className="space-y-6 animate-fade-in">
      {/* Top Header & Public Callout */}
      <div className="flex flex-col md:flex-row md:items-center justify-between gap-4 bg-white dark:bg-slate-800 p-6 rounded-3xl shadow-sm border border-slate-200 dark:border-slate-700">
        <div>
          <div className="flex items-center space-x-2">
            <span className="px-3 py-1 rounded-full text-xs font-black bg-jjm-100 dark:bg-jjm-900/60 text-jjm-800 dark:text-jjm-200">
              Gram Sabha Public Tracker
            </span>
            <span className="px-2.5 py-1 rounded-full text-xs font-bold bg-emerald-50 dark:bg-emerald-950 text-emerald-700 dark:text-emerald-300 border border-emerald-200 dark:border-emerald-800">
              10 PAI Indicators Covered
            </span>
          </div>
          <h1 className="text-2xl font-black text-slate-900 dark:text-white mt-2">
            {t('meetings.title') || 'Gram Sabha Meetings & Public Decision Tracker'}
          </h1>
          <p className="text-xs text-slate-500 dark:text-slate-400 mt-1 max-w-2xl">
            {t('meetings.subtitle') ||
              'Every Gram Sabha meeting covers all 10 PAI indicators with actionable resolutions and carryover tracking.'}{' '}
            <span className="font-semibold text-jjm-600 dark:text-jjm-400">
              Pilot Village: Karasangal GP, Kundrathur block, Kancheepuram, Tamil Nadu.
            </span>
          </p>
        </div>

        <div className="flex items-center space-x-2">
          <button
            onClick={fetchTrackerData}
            title="Refresh tracker"
            className="p-2.5 text-slate-500 hover:text-slate-700 dark:text-slate-400 hover:bg-slate-100 dark:hover:bg-slate-700 rounded-2xl border border-slate-200 dark:border-slate-700"
          >
            <RotateCw className="w-4 h-4" />
          </button>

          {isOfficerOrAdmin && (
            <button
              onClick={() => setIsCreateModalOpen(true)}
              className="flex items-center space-x-2 px-4 py-2.5 bg-jjm-600 hover:bg-jjm-700 text-white rounded-2xl text-xs font-black shadow-md shadow-jjm-600/25 transition-all"
            >
              <Plus className="w-4 h-4" />
              <span>{t('meetings.scheduleBtn') || 'Schedule Gram Sabha'}</span>
            </button>
          )}
        </div>
      </div>

      {/* KPI Cards */}
      {trackerData && (
        <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-6 gap-3">
          <div className="bg-white dark:bg-slate-800 p-4 rounded-2xl border border-slate-200 dark:border-slate-700 shadow-sm">
            <span className="text-[11px] font-bold text-slate-500 dark:text-slate-400">Total Decisions</span>
            <div className="text-2xl font-black text-slate-900 dark:text-white mt-1">
              {trackerData.total_decisions}
            </div>
            <span className="text-[10px] text-slate-400">Across {trackerData.total_meetings} Meetings</span>
          </div>

          <div className={`p-4 rounded-2xl border shadow-sm ${
            trackerData.overdue_count > 0
              ? 'bg-rose-50 dark:bg-rose-950/40 border-rose-200 dark:border-rose-800/60'
              : 'bg-white dark:bg-slate-800 border-slate-200 dark:border-slate-700'
          }`}>
            <span className="text-[11px] font-bold text-rose-600 dark:text-rose-400 flex items-center space-x-1">
              <AlertTriangle className="w-3.5 h-3.5" />
              <span>Overdue Items</span>
            </span>
            <div className="text-2xl font-black text-rose-700 dark:text-rose-300 mt-1">
              {trackerData.overdue_count}
            </div>
            <span className="text-[10px] text-rose-500">Requires Urgent Action</span>
          </div>

          <div className="bg-white dark:bg-slate-800 p-4 rounded-2xl border border-slate-200 dark:border-slate-700 shadow-sm">
            <span className="text-[11px] font-bold text-amber-600 dark:text-amber-400">In Progress</span>
            <div className="text-2xl font-black text-amber-600 dark:text-amber-400 mt-1">
              {trackerData.status_counts?.in_progress || 0}
            </div>
            <span className="text-[10px] text-slate-400">Active Works</span>
          </div>

          <div className="bg-white dark:bg-slate-800 p-4 rounded-2xl border border-slate-200 dark:border-slate-700 shadow-sm">
            <span className="text-[11px] font-bold text-purple-600 dark:text-purple-400">Decided</span>
            <div className="text-2xl font-black text-purple-600 dark:text-purple-400 mt-1">
              {trackerData.status_counts?.decided || 0}
            </div>
            <span className="text-[10px] text-slate-400">Resolutions Passed</span>
          </div>

          <div className="bg-white dark:bg-slate-800 p-4 rounded-2xl border border-slate-200 dark:border-slate-700 shadow-sm">
            <span className="text-[11px] font-bold text-sky-600 dark:text-sky-400">Discussed</span>
            <div className="text-2xl font-black text-sky-600 dark:text-sky-400 mt-1">
              {trackerData.status_counts?.discussed || 0}
            </div>
            <span className="text-[10px] text-slate-400">Reviewed in Sabha</span>
          </div>

          <div className="bg-white dark:bg-slate-800 p-4 rounded-2xl border border-slate-200 dark:border-slate-700 shadow-sm">
            <span className="text-[11px] font-bold text-emerald-600 dark:text-emerald-400">Done / Implemented</span>
            <div className="text-2xl font-black text-emerald-600 dark:text-emerald-400 mt-1">
              {trackerData.status_counts?.done || 0}
            </div>
            <span className="text-[10px] text-emerald-500">100% Target Met</span>
          </div>
        </div>
      )}

      {/* Meetings Timeline Cards */}
      {meetingsList.length > 0 && (
        <div className="bg-white dark:bg-slate-800 p-5 rounded-3xl border border-slate-200 dark:border-slate-700 shadow-sm">
          <div className="flex items-center justify-between mb-3">
            <h3 className="text-sm font-bold text-slate-900 dark:text-white flex items-center space-x-2">
              <Calendar className="w-4 h-4 text-jjm-600" />
              <span>Gram Sabha Meetings History ({meetingsList.length})</span>
            </h3>
            <span className="text-xs text-slate-500">Select any meeting to filter decisions</span>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-3">
            {meetingsList.map((m) => {
              const isSelected = selectedMeetingId === String(m.id);
              const mDate = new Date(m.meeting_date).toLocaleDateString(undefined, {
                year: 'numeric', month: 'short', day: 'numeric'
              });
              return (
                <div
                  key={m.id}
                  onClick={() => setSelectedMeetingId(isSelected ? '' : String(m.id))}
                  className={`p-4 rounded-2xl border cursor-pointer transition-all ${
                    isSelected
                      ? 'border-jjm-600 bg-jjm-50/50 dark:bg-jjm-950/40 ring-2 ring-jjm-500'
                      : 'border-slate-200 dark:border-slate-700 hover:border-jjm-400 bg-slate-50/50 dark:bg-slate-900/50'
                  }`}
                >
                  <div className="flex items-center justify-between">
                    <span className="px-2 py-0.5 rounded-full text-[10px] font-black uppercase tracking-wider bg-slate-200 dark:bg-slate-700 text-slate-700 dark:text-slate-300">
                      {m.meeting_type.replace('_', ' ')}
                    </span>
                    <span className="text-xs font-semibold text-slate-500">{mDate}</span>
                  </div>

                  <h4 className="text-xs font-black text-slate-900 dark:text-white mt-1.5 line-clamp-1">
                    {m.title}
                  </h4>
                  <p className="text-[11px] text-slate-500 dark:text-slate-400 mt-0.5 line-clamp-2">
                    {m.minutes_text || m.location}
                  </p>

                  <div className="mt-3 pt-2.5 border-t border-slate-200/60 dark:border-slate-700/60 flex items-center justify-between text-[11px]">
                    <span className="text-slate-600 dark:text-slate-300">
                      👥 {m.total_attendees} attendees ({m.women_attendees} women)
                    </span>
                    {m.overdue_count > 0 && (
                      <span className="px-2 py-0.5 rounded-full text-[10px] font-black bg-rose-100 text-rose-700 dark:bg-rose-950 dark:text-rose-300">
                        {m.overdue_count} Overdue
                      </span>
                    )}
                  </div>
                </div>
              );
            })}
          </div>
        </div>
      )}

      {/* Filter Bar */}
      <div className="bg-white dark:bg-slate-800 p-4 rounded-3xl border border-slate-200 dark:border-slate-700 shadow-sm space-y-3">
        {/* Status Pipeline Tabs */}
        <div className="flex items-center space-x-2 overflow-x-auto pb-1 scrollbar-none">
          {[
            { id: 'all', label: t('meetings.allStatuses') || 'All Statuses' },
            { id: 'not_discussed', label: t('meetings.pipeline.not_discussed') || 'Not discussed' },
            { id: 'discussed', label: t('meetings.pipeline.discussed') || 'Discussed' },
            { id: 'decided', label: t('meetings.pipeline.decided') || 'Decided' },
            { id: 'in_progress', label: t('meetings.pipeline.in_progress') || 'In progress' },
            { id: 'done', label: t('meetings.pipeline.done') || 'Done' }
          ].map((tab) => {
            const isActive = selectedStatus === tab.id;
            return (
              <button
                key={tab.id}
                onClick={() => setSelectedStatus(tab.id)}
                className={`px-3 py-1.5 rounded-xl text-xs font-bold whitespace-nowrap transition-all ${
                  isActive
                    ? 'bg-jjm-600 text-white shadow-sm shadow-jjm-600/30'
                    : 'bg-slate-100 dark:bg-slate-700/60 text-slate-600 dark:text-slate-300 hover:bg-slate-200'
                }`}
              >
                {tab.label}
              </button>
            );
          })}
        </div>

        {/* Dropdowns, Search, and Overdue Toggle */}
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-2.5 pt-2 border-t border-slate-100 dark:border-slate-700">
          <div>
            <select
              value={selectedMeetingId}
              onChange={(e) => setSelectedMeetingId(e.target.value)}
              className="w-full px-3 py-2 bg-slate-50 dark:bg-slate-900 border border-slate-200 dark:border-slate-700 rounded-xl text-xs font-semibold focus:ring-2 focus:ring-jjm-500 outline-none"
            >
              <option value="">{t('meetings.allMeetings') || 'All Meetings'}</option>
              {meetingsList.map((m) => (
                <option key={m.id} value={m.id}>
                  {m.title}
                </option>
              ))}
            </select>
          </div>

          <div>
            <select
              value={selectedIndicatorCode}
              onChange={(e) => setSelectedIndicatorCode(e.target.value)}
              className="w-full px-3 py-2 bg-slate-50 dark:bg-slate-900 border border-slate-200 dark:border-slate-700 rounded-xl text-xs font-semibold focus:ring-2 focus:ring-jjm-500 outline-none"
            >
              <option value="">{t('meetings.allIndicators') || 'All 10 Indicators'}</option>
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

          <div className="relative">
            <Search className="w-3.5 h-3.5 text-slate-400 absolute left-3 top-3" />
            <input
              type="text"
              placeholder={t('meetings.searchPlaceholder') || 'Search resolution, notes, person...'}
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
              className="w-full pl-8 pr-3 py-2 bg-slate-50 dark:bg-slate-900 border border-slate-200 dark:border-slate-700 rounded-xl text-xs focus:ring-2 focus:ring-jjm-500 outline-none"
            />
          </div>

          <div className="flex items-center">
            <label className="flex items-center space-x-2 px-3 py-2 bg-rose-50 dark:bg-rose-950/40 border border-rose-200 dark:border-rose-800/60 rounded-xl cursor-pointer w-full">
              <input
                type="checkbox"
                checked={overdueOnly}
                onChange={(e) => setOverdueOnly(e.target.checked)}
                className="w-4 h-4 text-rose-600 rounded focus:ring-rose-500"
              />
              <span className="text-xs font-bold text-rose-800 dark:text-rose-300">
                {t('meetings.overdueOnly') || '⚠️ Overdue Only'}
              </span>
            </label>
          </div>
        </div>
      </div>

      {/* Decisions List */}
      <div className="space-y-3">
        {loading ? (
          <div className="p-12 text-center text-slate-500 bg-white dark:bg-slate-800 rounded-3xl border border-slate-200 dark:border-slate-700">
            <RotateCw className="w-6 h-6 animate-spin mx-auto text-jjm-600 mb-2" />
            <p className="text-xs font-bold">Loading decisions from Gram Sabha tracker...</p>
          </div>
        ) : error ? (
          <div className="p-6 text-center text-rose-600 bg-rose-50 dark:bg-rose-950/40 rounded-3xl border border-rose-200 dark:border-rose-800">
            <AlertCircle className="w-6 h-6 mx-auto mb-2" />
            <p className="text-xs font-bold">{error}</p>
          </div>
        ) : trackerData?.decisions?.length === 0 ? (
          <div className="p-12 text-center text-slate-500 bg-white dark:bg-slate-800 rounded-3xl border border-slate-200 dark:border-slate-700">
            <CheckCircle2 className="w-8 h-8 text-slate-300 dark:text-slate-600 mx-auto mb-2" />
            <p className="text-sm font-bold text-slate-700 dark:text-slate-300">
              {t('meetings.noDecisionsFound') || 'No decisions found matching the filter criteria.'}
            </p>
            <p className="text-xs text-slate-400 mt-1">Try resetting the filters or overdue toggle.</p>
          </div>
        ) : (
          trackerData?.decisions?.map((d) => {
            const badge = getStatusBadge(d.status);
            const mDate = d.meeting_date
              ? new Date(d.meeting_date).toLocaleDateString(undefined, { year: 'numeric', month: 'short', day: 'numeric' })
              : '';
            const deadlineFormatted = d.deadline
              ? new Date(d.deadline).toLocaleDateString(undefined, { year: 'numeric', month: 'short', day: 'numeric' })
              : null;

            return (
              <div
                key={d.id}
                className={`p-5 rounded-3xl border transition-all ${
                  d.is_overdue
                    ? 'bg-rose-50/40 dark:bg-rose-950/20 border-rose-300 dark:border-rose-800/80 shadow-sm'
                    : 'bg-white dark:bg-slate-800 border-slate-200 dark:border-slate-700 shadow-sm hover:border-slate-300'
                }`}
              >
                {/* Decision Header */}
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="px-3 py-1 rounded-full text-xs font-black bg-jjm-100 dark:bg-jjm-900/60 text-jjm-800 dark:text-jjm-200">
                      {d.resolution_number}
                    </span>

                    {d.indicator_code && (
                      <span className="px-2.5 py-1 rounded-full text-xs font-bold bg-slate-100 dark:bg-slate-700 text-slate-700 dark:text-slate-300">
                        {d.indicator_code}
                      </span>
                    )}

                    {/* Status Pipeline Pill */}
                    <span className={`px-2.5 py-1 rounded-full text-xs font-black border ${badge.bg}`}>
                      {badge.label}
                    </span>

                    {/* Overdue Alert Badge */}
                    {d.is_overdue && (
                      <span className="px-3 py-1 rounded-full text-xs font-black bg-rose-600 text-white shadow-sm flex items-center space-x-1 animate-pulse">
                        <AlertTriangle className="w-3.5 h-3.5" />
                        <span>⚠️ {t('meetings.overdueAlert', { days: d.days_overdue }) || `Overdue by ${d.days_overdue} days`}</span>
                      </span>
                    )}

                    {/* Carried Over Badge */}
                    {d.carried_from_meeting_id && (
                      <span className="px-2.5 py-1 rounded-full text-xs font-bold bg-amber-50 dark:bg-amber-950/60 text-amber-800 dark:text-amber-300 border border-amber-300 dark:border-amber-700 flex items-center space-x-1">
                        <RotateCw className="w-3 h-3" />
                        <span>{t('meetings.carriedFrom', { meeting: d.carried_from_meeting_title || 'Previous Gram Sabha' }) || `Carried over from ${d.carried_from_meeting_title || 'Previous Gram Sabha'}`}</span>
                      </span>
                    )}
                  </div>

                  <span className="text-xs font-bold text-slate-500">
                    {d.meeting_title} ({mDate})
                  </span>
                </div>

                {/* Topic & Indicator Title */}
                <div className="mt-3">
                  <h3 className="text-sm font-black text-slate-900 dark:text-white">
                    {d.agenda_topic}
                  </h3>
                  <p className="text-xs font-semibold text-jjm-700 dark:text-jjm-400 mt-0.5">
                    {getIndicatorDisplayName(d)}
                  </p>
                </div>

                {/* Discussion Notes & Decision Summary */}
                <div className="mt-3 grid grid-cols-1 md:grid-cols-2 gap-3 text-xs">
                  {d.discussion_notes && (
                    <div className="p-3 bg-slate-50 dark:bg-slate-900/60 rounded-2xl border border-slate-100 dark:border-slate-800">
                      <span className="font-bold text-slate-500 dark:text-slate-400 block mb-1">
                        {t('meetings.discussionNotes') || 'Discussion Notes'}:
                      </span>
                      <p className="text-slate-700 dark:text-slate-300 whitespace-pre-line">
                        {d.discussion_notes}
                      </p>
                    </div>
                  )}

                  <div className="p-3 bg-slate-50 dark:bg-slate-900/60 rounded-2xl border border-slate-100 dark:border-slate-800">
                    <span className="font-bold text-slate-500 dark:text-slate-400 block mb-1">
                      {t('meetings.decisionSummary') || 'Decision Summary'}:
                    </span>
                    <p className="text-slate-700 dark:text-slate-300 whitespace-pre-line">
                      {d.decision_summary || 'No summary recorded yet.'}
                    </p>
                  </div>
                </div>

                {/* Meta footer: Responsible person, deadline, and edit action */}
                <div className="mt-4 pt-3 border-t border-slate-100 dark:border-slate-700/60 flex flex-wrap items-center justify-between gap-3 text-xs">
                  <div className="flex flex-wrap items-center gap-4 text-slate-600 dark:text-slate-400">
                    <span className="flex items-center space-x-1.5 font-medium">
                      <UserCheck className="w-3.5 h-3.5 text-jjm-600" />
                      <span>{t('meetings.responsible') || 'Responsible'}: <strong>{d.responsible_person || 'Not assigned'}</strong></span>
                    </span>

                    {deadlineFormatted && (
                      <span className={`flex items-center space-x-1.5 font-medium ${
                        d.is_overdue ? 'text-rose-600 font-bold' : ''
                      }`}>
                        <Clock className="w-3.5 h-3.5" />
                        <span>{t('meetings.deadline') || 'Deadline'}: <strong>{deadlineFormatted}</strong></span>
                      </span>
                    )}
                  </div>

                  {/* Edit Decision Button (Accessible for field workers, officers, admins) */}
                  <button
                    onClick={() => setEditingDecision(d)}
                    className="flex items-center space-x-1.5 px-3 py-1.5 bg-slate-100 hover:bg-slate-200 dark:bg-slate-700 dark:hover:bg-slate-600 text-slate-700 dark:text-slate-200 rounded-xl font-bold transition-all"
                  >
                    <Edit3 className="w-3.5 h-3.5" />
                    <span>{t('meetings.editDecision') || 'Update Status & Notes'}</span>
                  </button>
                </div>
              </div>
            );
          })
        )}
      </div>

      {/* Modals */}
      <CreateMeetingModal
        isOpen={isCreateModalOpen}
        onClose={() => setIsCreateModalOpen(false)}
        onMeetingCreated={handleMeetingCreated}
      />

      <EditDecisionModal
        isOpen={Boolean(editingDecision)}
        decision={editingDecision}
        onClose={() => setEditingDecision(null)}
        onDecisionUpdated={handleDecisionUpdated}
      />
    </div>
  );
}

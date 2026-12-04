import React, { useState, useEffect, useRef } from 'react';
import axios from 'axios';
import { useTranslation } from 'react-i18next';
import { useAuth } from '../context/AuthContext';
import { speak, stopSpeaking, startVoiceRecognition } from '../utils/speech';
import { API_BASE } from '../config';
import {
  Sparkles, X, Send, Mic, MicOff, Volume2, Square, Trash2,
  ThumbsUp, ThumbsDown, CheckCircle2, Edit3, XCircle, RotateCcw,
  ShieldAlert, ChevronDown, ChevronUp, AlertTriangle, WifiOff,
  ListTodo, Droplets, CloudRain, BarChart3, Wrench, CalendarClock,
  FileWarning, Undo2, Accessibility
} from 'lucide-react';

const SESSION_KEY = 'jalsetu_ai_session_v1';

const SUGGESTION_CHIPS = [
  { id: 'fix', label: 'What should we fix first?', icon: AlertTriangle },
  { id: 'rwh', label: 'Suggest rainwater harvesting for our buildings', icon: CloudRain },
  { id: 'budget', label: 'Prepare a water budget', icon: BarChart3 },
  { id: 'ind5', label: 'Explain indicator 5', icon: Droplets },
  { id: 'plan90', label: 'Make a 90-day plan', icon: CalendarClock },
  { id: 'tap', label: 'Update tap status for a house', icon: Wrench },
];

function formatStateEntries(obj) {
  if (!obj || typeof obj !== 'object') return [];
  return Object.entries(obj).filter(([, v]) => v !== undefined && v !== null);
}

function ConfirmActionCard({ action, onResolved }) {
  const [status, setStatus] = useState(action.status || 'pending'); // pending | confirmed | cancelled | undone
  const [editing, setEditing] = useState(false);
  const [busy, setBusy] = useState(false);
  const [errorMsg, setErrorMsg] = useState('');
  const [afterPreview, setAfterPreview] = useState(action.after || {});

  // Editable overrides depending on action_type
  const [tapStatus, setTapStatus] = useState(action.after?.status || (action.after?.tap_functional ? 'functional' : 'non_functional'));
  const [supplyHours, setSupplyHours] = useState(action.after?.daily_supply_hours ?? '');
  const [numeratorVal, setNumeratorVal] = useState(action.after?.numerator ?? '');
  const [noteVal, setNoteVal] = useState(action.after?.remarks || action.after?.note || '');

  const buildOverridePayload = () => {
    if (!editing) return undefined;
    if (action.action_type === 'update_household_tap') {
      const payload = { status: tapStatus };
      if (supplyHours !== '' && !Number.isNaN(Number(supplyHours))) {
        payload.supply_hours = Number(supplyHours);
      }
      return payload;
    }
    if (action.action_type === 'update_indicator') {
      const payload = {};
      if (numeratorVal !== '' && !Number.isNaN(Number(numeratorVal))) {
        payload.numerator = Number(numeratorVal);
      }
      if (noteVal) payload.note = noteVal;
      return payload;
    }
    if (noteVal) return { note: noteVal };
    return undefined;
  };

  const handleApply = async () => {
    try {
      setBusy(true);
      setErrorMsg('');
      const override_payload = buildOverridePayload();
      const res = await axios.post(
        `${API_BASE}/ai/actions/${action.action_id}/confirm`,
        override_payload ? { override_payload } : {}
      );
      setStatus('confirmed');
      setEditing(false);
      if (res.data?.after) setAfterPreview(res.data.after);
      if (onResolved) onResolved('confirmed', res.data);
    } catch (err) {
      setErrorMsg(err.response?.data?.detail || 'Failed to apply action.');
    } finally {
      setBusy(false);
    }
  };

  const handleCancel = async () => {
    try {
      setBusy(true);
      setErrorMsg('');
      await axios.post(`${API_BASE}/ai/actions/${action.action_id}/cancel`);
      setStatus('cancelled');
      setEditing(false);
    } catch (err) {
      setErrorMsg(err.response?.data?.detail || 'Failed to cancel action.');
    } finally {
      setBusy(false);
    }
  };

  const handleUndo = async () => {
    try {
      setBusy(true);
      setErrorMsg('');
      await axios.post(`${API_BASE}/ai/actions/${action.action_id}/undo`);
      setStatus('undone');
      if (onResolved) onResolved('undone', action);
    } catch (err) {
      setErrorMsg(err.response?.data?.detail || 'Undo window expired or failed.');
    } finally {
      setBusy(false);
    }
  };

  return (
    <div
      data-testid={`confirm-card-${action.action_id}`}
      className="mt-2.5 p-3 rounded-xl bg-amber-50/90 dark:bg-amber-950/40 border border-amber-300 dark:border-amber-700 text-xs space-y-2.5"
    >
      <div className="flex items-center justify-between gap-2">
        <span className="font-bold text-amber-900 dark:text-amber-200 uppercase tracking-wide text-[11px]">
          Confirm Change: {(action.action_type || 'update').replace(/_/g, ' ')}
        </span>
        <span
          className={`px-2 py-0.5 rounded-full text-[10px] font-bold uppercase ${
            status === 'confirmed'
              ? 'bg-emerald-100 text-emerald-800 dark:bg-emerald-900/60 dark:text-emerald-200'
              : status === 'cancelled' || status === 'undone'
              ? 'bg-slate-200 text-slate-700 dark:bg-slate-700 dark:text-slate-300'
              : 'bg-amber-200 text-amber-900 dark:bg-amber-900/70 dark:text-amber-100'
          }`}
        >
          {status}
        </span>
      </div>

      <div className="grid grid-cols-1 sm:grid-cols-2 gap-2">
        <div className="p-2 rounded-lg bg-white/80 dark:bg-slate-900/60 border border-slate-200 dark:border-slate-700">
          <div className="text-[10px] font-bold text-slate-500 dark:text-slate-400 uppercase mb-1">Before</div>
          {formatStateEntries(action.before).length === 0 ? (
            <div className="text-[11px] italic text-slate-400">New record</div>
          ) : (
            formatStateEntries(action.before).map(([k, v]) => (
              <div key={k} className="text-[11px] text-slate-700 dark:text-slate-300 break-words">
                <span className="font-semibold">{k}:</span> {String(v)}
              </div>
            ))
          )}
        </div>
        <div className="p-2 rounded-lg bg-emerald-50/70 dark:bg-emerald-950/30 border border-emerald-200 dark:border-emerald-800">
          <div className="text-[10px] font-bold text-emerald-700 dark:text-emerald-300 uppercase mb-1">After</div>
          {formatStateEntries(afterPreview).map(([k, v]) => (
            <div key={k} className="text-[11px] text-slate-800 dark:text-slate-100 break-words">
              <span className="font-semibold">{k}:</span> {String(v)}
            </div>
          ))}
        </div>
      </div>

      {editing && status === 'pending' && (
        <div className="p-2.5 rounded-lg bg-white dark:bg-slate-900 border border-sky-300 dark:border-sky-700 space-y-2">
          {action.action_type === 'update_household_tap' && (
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-2">
              <label className="block">
                <span className="block text-[10px] font-bold text-slate-600 dark:text-slate-300 mb-0.5">Tap Status</span>
                <select
                  value={tapStatus}
                  onChange={(e) => setTapStatus(e.target.value)}
                  className="w-full px-2 py-1.5 rounded-lg border border-slate-300 dark:border-slate-600 bg-white dark:bg-slate-800 text-slate-900 dark:text-white text-xs"
                >
                  <option value="functional">functional</option>
                  <option value="non_functional">non_functional</option>
                  <option value="no_connection">no_connection</option>
                </select>
              </label>
              <label className="block">
                <span className="block text-[10px] font-bold text-slate-600 dark:text-slate-300 mb-0.5">Supply Hours/Day</span>
                <input
                  type="number"
                  step="0.5"
                  min="0"
                  max="24"
                  value={supplyHours}
                  onChange={(e) => setSupplyHours(e.target.value)}
                  className="w-full px-2 py-1.5 rounded-lg border border-slate-300 dark:border-slate-600 bg-white dark:bg-slate-800 text-slate-900 dark:text-white text-xs"
                />
              </label>
            </div>
          )}
          {action.action_type === 'update_indicator' && (
            <label className="block">
              <span className="block text-[10px] font-bold text-slate-600 dark:text-slate-300 mb-0.5">Numerator Value</span>
              <input
                type="number"
                step="any"
                value={numeratorVal}
                onChange={(e) => setNumeratorVal(e.target.value)}
                className="w-full px-2 py-1.5 rounded-lg border border-slate-300 dark:border-slate-600 bg-white dark:bg-slate-800 text-slate-900 dark:text-white text-xs"
              />
            </label>
          )}
          {action.action_type !== 'update_household_tap' && (
            <label className="block">
              <span className="block text-[10px] font-bold text-slate-600 dark:text-slate-300 mb-0.5">Note / Remarks</span>
              <input
                type="text"
                value={noteVal}
                onChange={(e) => setNoteVal(e.target.value)}
                className="w-full px-2 py-1.5 rounded-lg border border-slate-300 dark:border-slate-600 bg-white dark:bg-slate-800 text-slate-900 dark:text-white text-xs"
              />
            </label>
          )}
        </div>
      )}

      {errorMsg && (
        <div className="p-2 rounded-lg bg-rose-50 dark:bg-rose-950/50 border border-rose-200 dark:border-rose-800 text-rose-700 dark:text-rose-200 text-[11px]">
          {errorMsg}
        </div>
      )}

      {status === 'pending' && (
        <div className="flex flex-wrap items-center gap-2 pt-1">
          <button
            type="button"
            disabled={busy}
            data-testid={`apply-action-${action.action_id}`}
            onClick={handleApply}
            className="min-h-[38px] px-3 py-1.5 rounded-lg bg-emerald-600 hover:bg-emerald-700 text-white font-bold inline-flex items-center space-x-1 shadow-xs disabled:opacity-50"
          >
            <CheckCircle2 className="w-3.5 h-3.5" />
            <span>{busy ? 'Applying...' : 'Apply'}</span>
          </button>
          <button
            type="button"
            disabled={busy}
            onClick={() => setEditing((v) => !v)}
            className="min-h-[38px] px-3 py-1.5 rounded-lg bg-white dark:bg-slate-800 hover:bg-slate-100 dark:hover:bg-slate-700 text-slate-800 dark:text-slate-100 font-bold border border-slate-300 dark:border-slate-600 inline-flex items-center space-x-1"
          >
            <Edit3 className="w-3.5 h-3.5" />
            <span>{editing ? 'Done Edit' : 'Edit'}</span>
          </button>
          <button
            type="button"
            disabled={busy}
            onClick={handleCancel}
            className="min-h-[38px] px-3 py-1.5 rounded-lg bg-rose-50 dark:bg-rose-950/40 hover:bg-rose-100 dark:hover:bg-rose-900/50 text-rose-700 dark:text-rose-200 font-bold border border-rose-200 dark:border-rose-800 inline-flex items-center space-x-1"
          >
            <XCircle className="w-3.5 h-3.5" />
            <span>Cancel</span>
          </button>
        </div>
      )}

      {status === 'confirmed' && (
        <div className="flex items-center justify-between pt-1">
          <span className="text-[11px] font-bold text-emerald-700 dark:text-emerald-300">
            Saved & logged to Audit Trail.
          </span>
          <button
            type="button"
            disabled={busy}
            onClick={handleUndo}
            className="inline-flex items-center space-x-1 px-2.5 py-1 rounded-lg bg-white dark:bg-slate-800 border border-slate-300 dark:border-slate-600 text-[11px] font-bold text-slate-700 dark:text-slate-200 hover:bg-slate-100"
          >
            <Undo2 className="w-3 h-3" />
            <span>Undo</span>
          </button>
        </div>
      )}
    </div>
  );
}

export default function AssistantPanel({
  isOpen,
  onOpen,
  onClose,
  preloadedPrompt,
  onClearPreloadedPrompt,
  onDataChanged,
  onNavigateTab,
}) {
  const { i18n } = useTranslation();
  const { user, isOfficerOrAdmin, canEnterData, activeGp } = useAuth();
  const gpDisplayName = activeGp?.name || 'Gram Panchayat';

  const [messages, setMessages] = useState(() => {
    try {
      const saved = sessionStorage.getItem(SESSION_KEY);
      if (saved) return JSON.parse(saved);
    } catch {
      // ignore storage errors
    }
    return [];
  });
  const [input, setInput] = useState('');
  const [loading, setLoading] = useState(false);
  const [streamingText, setStreamingText] = useState('');
  const [isRecording, setIsRecording] = useState(false);
  const [voiceUnsupportedMsg, setVoiceUnsupportedMsg] = useState('');
  const [speakingMsgId, setSpeakingMsgId] = useState(null);
  const [simpleMode, setSimpleMode] = useState(false);
  const [isOnline, setIsOnline] = useState(() => (typeof navigator !== 'undefined' ? navigator.onLine : true));
  const [expandedDataMap, setExpandedDataMap] = useState({});
  const [feedbackMap, setFeedbackMap] = useState({});
  const [creatingTasksFor, setCreatingTasksFor] = useState(null);

  const listEndRef = useRef(null);
  const inputRef = useRef(null);
  const recognitionRef = useRef(null);

  // Keep current conversation strictly in sessionStorage (cleared on Clear button or browser session end)
  useEffect(() => {
    try {
      sessionStorage.setItem(SESSION_KEY, JSON.stringify(messages.slice(-20)));
    } catch {
      // ignore quota
    }
  }, [messages]);

  useEffect(() => {
    const onOnline = () => setIsOnline(true);
    const onOffline = () => setIsOnline(false);
    window.addEventListener('online', onOnline);
    window.addEventListener('offline', onOffline);
    return () => {
      window.removeEventListener('online', onOnline);
      window.removeEventListener('offline', onOffline);
    };
  }, []);

  useEffect(() => {
    if (isOpen && listEndRef.current) {
      listEndRef.current.scrollIntoView({ behavior: 'smooth' });
    }
  }, [isOpen, messages, streamingText]);

  useEffect(() => {
    if (!isOpen) return undefined;
    const onKeyDown = (e) => {
      if (e.key === 'Escape') {
        stopSpeaking();
        onClose();
      }
    };
    window.addEventListener('keydown', onKeyDown);
    return () => window.removeEventListener('keydown', onKeyDown);
  }, [isOpen, onClose]);

  useEffect(() => {
    if (isOpen && preloadedPrompt) {
      const promptToSend = preloadedPrompt;
      if (onClearPreloadedPrompt) onClearPreloadedPrompt();
      sendMessage(promptToSend);
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [isOpen, preloadedPrompt]);

  const sendMessage = async (textOverride = null) => {
    const text = (textOverride ?? input).trim();
    if (!text || loading) return;

    if (!textOverride) setInput('');

    const userMsgId = `u_${Date.now()}`;
    const nextHistory = messages
      .filter((m) => m.role === 'user' || (m.role === 'assistant' && !m.isError))
      .slice(-6)
      .map((m) => ({ role: m.role, content: m.content }));

    setMessages((prev) => [...prev, { id: userMsgId, role: 'user', content: text }]);

    if (!navigator.onLine) {
      setMessages((prev) => [
        ...prev,
        {
          id: `e_${Date.now()}`,
          role: 'assistant',
          isError: true,
          retryText: text,
          content: 'You appear to be offline. Reconnect to the network and tap Retry.',
        },
      ]);
      return;
    }

    setLoading(true);
    setStreamingText('');

    try {
      const authHeader = axios.defaults.headers.common['Authorization'];
      const storedToken = localStorage.getItem('jalsetu_token');
      const token = authHeader ? authHeader.replace(/^Bearer\s+/i, '') : storedToken;
      const headers = { 'Content-Type': 'application/json' };
      if (token) headers['Authorization'] = `Bearer ${token}`;

      const resp = await fetch(`${API_BASE}/ai/chat/stream`, {
        method: 'POST',
        headers,
        body: JSON.stringify({
          message: text,
          history: nextHistory,
          language: i18n.language,
        }),
      });

      if (resp.status === 429) {
        const retryAfter = resp.headers.get('Retry-After') || '60';
        setMessages((prev) => [
          ...prev,
          {
            id: `rl_${Date.now()}`,
            role: 'assistant',
            isError: true,
            retryText: text,
            content: `Too many requests right now. Please wait about ${retryAfter} seconds and tap Retry.`,
          },
        ]);
        return;
      }

      if (!resp.ok) {
        let detail = 'Assistant service is temporarily busy. Please tap Retry.';
        try {
          const errJson = await resp.json();
          if (errJson?.detail && resp.status < 500) detail = String(errJson.detail);
        } catch {
          // keep safe generic error
        }
        setMessages((prev) => [
          ...prev,
          {
            id: `e_${Date.now()}`,
            role: 'assistant',
            isError: true,
            retryText: text,
            content: detail,
          },
        ]);
        return;
      }

      let finalPayload = null;
      if (resp.body && resp.body.getReader) {
        const reader = resp.body.getReader();
        const decoder = new TextDecoder();
        let buffer = '';
        let built = '';

        while (true) {
          const { value, done } = await reader.read();
          if (done) break;
          buffer += decoder.decode(value, { stream: true });
          const lines = buffer.split('\n');
          buffer = lines.pop() || '';
          for (const line of lines) {
            if (!line.trim()) continue;
            const evt = JSON.parse(line);
            if (evt.type === 'chunk') {
              built += evt.text;
              setStreamingText(built);
            } else if (evt.type === 'done') {
              finalPayload = evt.payload;
            }
          }
        }
      } else {
        finalPayload = await resp.json();
      }

      if (!finalPayload) {
        throw new Error('Incomplete stream payload');
      }

      const assistantMsg = {
        id: `a_${Date.now()}`,
        role: 'assistant',
        content: finalPayload.reply,
        language: finalPayload.language || i18n.language,
        tools_used: finalPayload.tools_used || [],
        data_used: finalPayload.data_used || finalPayload.tools_used || [],
        cards: finalPayload.cards || [],
        proposed_actions: finalPayload.proposed_actions || [],
        permission_denied: Boolean(finalPayload.permission_denied),
        fallback_used: Boolean(finalPayload.fallback_used),
        retryText: text,
      };
      setMessages((prev) => [...prev, assistantMsg]);
    } catch {
      setMessages((prev) => [
        ...prev,
        {
          id: `e_${Date.now()}`,
          role: 'assistant',
          isError: true,
          retryText: text,
          content: 'Unable to reach JalSetu AI service right now. Please check your connection and Retry.',
        },
      ]);
    } finally {
      setLoading(false);
      setStreamingText('');
    }
  };

  const handleToggleVoice = () => {
    if (isRecording && recognitionRef.current) {
      recognitionRef.current.stop();
      setIsRecording(false);
      return;
    }
    setVoiceUnsupportedMsg('');
    const rec = startVoiceRecognition({
      language: i18n.language,
      onResult: (transcript) => {
        setInput(transcript);
        if (inputRef.current) inputRef.current.focus();
      },
      onError: (msg) => {
        setIsRecording(false);
        setVoiceUnsupportedMsg(msg || 'Voice input is unavailable in this browser. Use the typed input below.');
        if (inputRef.current) inputRef.current.focus();
      },
      onEnd: () => {
        setIsRecording(false);
      },
    });
    if (rec) {
      recognitionRef.current = rec;
      setIsRecording(true);
    } else {
      setVoiceUnsupportedMsg('Voice recognition is not supported in this browser. Type your message below instead.');
    }
  };

  const handleReadAloud = (msg) => {
    if (speakingMsgId === msg.id) {
      stopSpeaking();
      setSpeakingMsgId(null);
      return;
    }
    setSpeakingMsgId(msg.id);
    speak(msg.content, msg.language || i18n.language);
  };

  const handleFeedback = async (msg, rating) => {
    setFeedbackMap((prev) => ({ ...prev, [msg.id]: rating }));
    try {
      await axios.post(`${API_BASE}/ai/feedback`, {
        rating,
        language: msg.language || i18n.language,
        message_excerpt: (msg.retryText || '').slice(0, 300),
        reply_excerpt: (msg.content || '').slice(0, 500),
      });
    } catch {
      // keep optimistic visual receipt
    }
  };

  const handleCreateTasksFromPlan = async (card, msgId) => {
    const code = card.indicator_code || 'IND_02';
    try {
      setCreatingTasksFor(`${msgId}_${code}`);
      const res = await axios.post(`${API_BASE}/insights/indicator-advisor/${code}/propose-tasks`);
      const actions = res.data?.proposed_actions || [];
      if (actions.length > 0) {
        setMessages((prev) => [
          ...prev,
          {
            id: `pt_${Date.now()}`,
            role: 'assistant',
            content: `Created ${actions.length} task proposal(s) for ${code}. Review each card and tap Apply to assign.`,
            language: i18n.language,
            data_used: [`${code} Improvement Playbook`],
            proposed_actions: actions,
          },
        ]);
      }
    } catch (err) {
      const detail = err.response?.data?.detail || 'Only Field Workers or Officers can propose tasks from plans.';
      setMessages((prev) => [
        ...prev,
        {
          id: `pte_${Date.now()}`,
          role: 'assistant',
          content: detail,
          permission_denied: true,
          data_used: ['RBAC task proposal check'],
        },
      ]);
    } finally {
      setCreatingTasksFor(null);
    }
  };

  const handleClear = () => {
    stopSpeaking();
    setSpeakingMsgId(null);
    setMessages([]);
    sessionStorage.removeItem(SESSION_KEY);
  };

  return (
    <>
      {/* Floating Bottom-Right Assistant Launcher Button */}
      {!isOpen && (
        <button
          type="button"
          data-testid="ai-assistant-fab"
          aria-label="Open JalSetu AI Assistant"
          onClick={onOpen}
          className="fixed bottom-20 right-4 sm:bottom-6 sm:right-6 z-40 inline-flex items-center space-x-2 px-4 py-3.5 min-h-[54px] rounded-full bg-gradient-to-r from-sky-600 via-jjm-600 to-teal-600 hover:from-sky-700 hover:to-teal-700 text-white font-black text-sm shadow-xl border-2 border-white/80 dark:border-slate-800 transition-transform hover:scale-105 focus:outline-none focus:ring-4 focus:ring-teal-400"
        >
          <Sparkles className="w-5 h-5" />
          <span>Ask JalSetu AI</span>
        </button>
      )}

      {/* Assistant Panel (Full-screen sheet on mobile, right drawer card on desktop) */}
      {isOpen && (
        <aside
          role="dialog"
          aria-modal="true"
          aria-label="JalSetu AI Assistant"
          data-testid="ai-assistant-panel"
          className="fixed inset-0 sm:inset-auto sm:bottom-6 sm:right-6 sm:w-[440px] sm:max-w-[calc(100vw-2rem)] sm:h-[660px] sm:max-h-[86vh] z-50 flex flex-col bg-white dark:bg-slate-900 sm:rounded-2xl shadow-2xl border border-slate-200 dark:border-slate-700 overflow-hidden"
        >
          <div className="tiranga-strip shrink-0" />

          {/* Panel Header */}
          <div className="px-4 py-3 bg-gradient-to-r from-sky-700 via-jjm-700 to-teal-700 text-white flex items-center justify-between gap-2 shrink-0">
            <div className="min-w-0">
              <div className="flex items-center space-x-2">
                <Sparkles className="w-4 h-4 text-amber-300 shrink-0" />
                <h2 className="text-sm font-black truncate">JalSetu AI Assistant</h2>
              </div>
              <div className="flex items-center space-x-1.5 mt-0.5 text-[11px] text-sky-100">
                <span className="px-1.5 py-0.5 rounded bg-white/15 font-bold uppercase tracking-wider">
                  {(user?.role || 'resident').replace(/_/g, ' ')}
                </span>
                <span>•</span>
                <span>{isOfficerOrAdmin || canEnterData ? 'Confirm-before-save' : 'Read-only guidance'}</span>
              </div>
            </div>

            <div className="flex items-center space-x-1 shrink-0">
              <button
                type="button"
                aria-label="Toggle simple icon mode"
                title={simpleMode ? 'Standard view' : 'Simple icon-led mode'}
                onClick={() => setSimpleMode((v) => !v)}
                className={`p-2 rounded-lg text-xs font-bold transition-colors ${
                  simpleMode ? 'bg-amber-400 text-slate-950' : 'bg-white/15 hover:bg-white/25 text-white'
                }`}
              >
                <Accessibility className="w-4 h-4" />
              </button>
              <button
                type="button"
                data-testid="ai-clear-btn"
                aria-label="Clear session chat"
                title="Clear chat"
                onClick={handleClear}
                className="p-2 rounded-lg bg-white/15 hover:bg-white/25 text-white"
              >
                <Trash2 className="w-4 h-4" />
              </button>
              <button
                type="button"
                data-testid="ai-close-btn"
                aria-label="Close AI Assistant"
                onClick={() => {
                  stopSpeaking();
                  onClose();
                }}
                className="p-2 rounded-lg bg-white/15 hover:bg-white/25 text-white"
              >
                <X className="w-4 h-4" />
              </button>
            </div>
          </div>

          {!isOnline && (
            <div className="px-3 py-2 bg-rose-600 text-white text-xs font-bold flex items-center space-x-2 shrink-0">
              <WifiOff className="w-4 h-4 shrink-0" />
              <span>Offline mode — check your internet connection before sending messages.</span>
            </div>
          )}

          {/* Conversation Scroll Area */}
          <div className="flex-1 overflow-y-auto p-3 sm:p-4 space-y-3 bg-slate-50 dark:bg-slate-950">
            {/* Welcome Card + Suggestion Chips (always visible on empty session, accessible via top card) */}
            {messages.length === 0 && (
              <div className="p-3.5 rounded-2xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-700 shadow-xs space-y-3">
                <div className="flex items-start space-x-2.5">
                  <div className="p-2 rounded-xl bg-teal-50 dark:bg-teal-950/60 text-teal-700 dark:text-teal-300 shrink-0">
                    <Droplets className="w-5 h-5" />
                  </div>
                  <div>
                    <p className="text-sm font-bold text-slate-900 dark:text-white">
                      Vanakkam / Namaste! Ask me about {gpDisplayName} water data.
                    </p>
                    <p className="text-xs text-slate-600 dark:text-slate-300 mt-1 leading-relaxed">
                      I can explain indicators, suggest rainwater harvesting, prepare a water budget, and propose verified updates (with your confirmation). Tap a prompt below or speak using the mic:
                    </p>
                  </div>
                </div>

                <div className={`grid gap-2 ${simpleMode ? 'grid-cols-1' : 'grid-cols-1 sm:grid-cols-2'}`}>
                  {SUGGESTION_CHIPS.map((chip) => {
                    const Icon = chip.icon;
                    return (
                      <button
                        key={chip.id}
                        type="button"
                        data-testid={`chip-${chip.id}`}
                        onClick={() => sendMessage(chip.label)}
                        className={`flex items-center space-x-2 text-left px-3 rounded-xl border border-teal-200 dark:border-teal-800 bg-teal-50/70 dark:bg-teal-950/40 hover:bg-teal-100 dark:hover:bg-teal-900/60 text-teal-900 dark:text-teal-100 font-semibold transition-colors ${
                          simpleMode ? 'py-3.5 text-sm' : 'py-2.5 text-xs'
                        }`}
                      >
                        <Icon className="w-4 h-4 shrink-0 text-teal-700 dark:text-teal-300" />
                        <span>{chip.label}</span>
                      </button>
                    );
                  })}
                </div>
              </div>
            )}

            {/* Message Bubbles */}
            {messages.map((msg) => (
              <div
                key={msg.id}
                className={`flex flex-col ${msg.role === 'user' ? 'items-end' : 'items-start'}`}
              >
                <div
                  className={`max-w-[94%] rounded-2xl px-3.5 py-2.5 shadow-xs ${
                    msg.role === 'user'
                      ? 'bg-jjm-600 text-white text-sm rounded-br-sm'
                      : msg.isError
                      ? 'bg-rose-50 dark:bg-rose-950/60 border border-rose-300 dark:border-rose-800 text-rose-900 dark:text-rose-100 text-xs w-full'
                      : 'bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-700 text-slate-900 dark:text-slate-100 text-xs sm:text-sm rounded-bl-sm w-full'
                  }`}
                >
                  {msg.role === 'assistant' && !msg.isError && (
                    <div className="flex items-center justify-between gap-2 pb-1.5 mb-2 border-b border-slate-100 dark:border-slate-800">
                      <span className="inline-flex items-center space-x-1 px-2 py-0.5 rounded-full text-[10px] font-bold bg-amber-100 text-amber-900 dark:bg-amber-950/70 dark:text-amber-200 border border-amber-300 dark:border-amber-700">
                        <ShieldAlert className="w-3 h-3" />
                        <span>AI suggestion, please verify</span>
                      </span>
                      <button
                        type="button"
                        aria-label="Read answer aloud"
                        onClick={() => handleReadAloud(msg)}
                        className="inline-flex items-center space-x-1 px-2 py-1 rounded-lg bg-sky-50 dark:bg-sky-950/60 hover:bg-sky-100 text-sky-800 dark:text-sky-200 text-[11px] font-bold"
                      >
                        {speakingMsgId === msg.id ? <Square className="w-3 h-3" /> : <Volume2 className="w-3 h-3" />}
                        <span>{speakingMsgId === msg.id ? 'Stop' : 'Read Aloud'}</span>
                      </button>
                    </div>
                  )}

                  <div className="whitespace-pre-wrap leading-relaxed break-words">{msg.content}</div>

                  {/* Error retry CTA */}
                  {msg.isError && msg.retryText && (
                    <button
                      type="button"
                      onClick={() => sendMessage(msg.retryText)}
                      className="mt-2 inline-flex items-center space-x-1.5 px-3 py-1.5 rounded-lg bg-rose-600 hover:bg-rose-700 text-white text-xs font-bold"
                    >
                      <RotateCcw className="w-3.5 h-3.5" />
                      <span>Retry</span>
                    </button>
                  )}

                  {/* Resident write-refusal complaint shortcut */}
                  {msg.permission_denied && onNavigateTab && (
                    <button
                      type="button"
                      onClick={() => {
                        onNavigateTab('grievance');
                        onClose();
                      }}
                      className="mt-2.5 inline-flex items-center space-x-1.5 px-3 py-2 rounded-xl bg-amber-600 hover:bg-amber-700 text-white text-xs font-bold"
                    >
                      <FileWarning className="w-3.5 h-3.5" />
                      <span>File a Water Complaint Instead</span>
                    </button>
                  )}

                  {/* Structured Data Cards & Plan Cards */}
                  {msg.cards?.map((card, cIdx) => (
                    <div
                      key={cIdx}
                      className="mt-3 p-3 rounded-xl bg-slate-50 dark:bg-slate-800/80 border border-slate-200 dark:border-slate-700 space-y-2"
                    >
                      <div className="font-bold text-slate-900 dark:text-white text-xs flex items-center justify-between">
                        <span>{card.title}</span>
                      </div>

                      {card.metrics?.length > 0 && (
                        <div className="grid grid-cols-3 gap-1.5">
                          {card.metrics.map((m, mIdx) => (
                            <div key={mIdx} className="p-1.5 rounded-lg bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-700 text-center">
                              <div className="text-[10px] text-slate-500 dark:text-slate-400">{m.label}</div>
                              <div className="text-xs font-black text-teal-700 dark:text-teal-300">{m.value}</div>
                            </div>
                          ))}
                        </div>
                      )}

                      {card.rows?.length > 0 && (
                        <div className="overflow-x-auto">
                          <table className="w-full text-left text-[11px] border-collapse">
                            <thead>
                              <tr className="border-b border-slate-200 dark:border-slate-700 text-slate-500 dark:text-slate-400">
                                {card.columns?.map((col, idx) => (
                                  <th key={idx} className="py-1 pr-2 font-bold">{col}</th>
                                ))}
                              </tr>
                            </thead>
                            <tbody>
                              {card.rows.map((row, rIdx) => (
                                <tr key={rIdx} className="border-b border-slate-100 dark:border-slate-700/50 last:border-0">
                                  {row.map((cell, cellIdx) => (
                                    <td key={cellIdx} className="py-1 pr-2 text-slate-800 dark:text-slate-200">{cell}</td>
                                  ))}
                                </tr>
                              ))}
                            </tbody>
                          </table>
                        </div>
                      )}

                      {card.type === 'plan_card' && card.actions?.length > 0 && (
                        <div className="space-y-1.5">
                          {card.actions.map((act, aIdx) => (
                            <div key={aIdx} className="p-2 rounded-lg bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-700 text-[11px]">
                              <div className="font-bold text-slate-800 dark:text-slate-100">{act.title}</div>
                              <div className="text-[10px] text-slate-500 dark:text-slate-400">
                                Role: {act.owner_role} • Due in {act.due_in_days} days
                              </div>
                            </div>
                          ))}
                          {card.funding_note && (
                            <p className="text-[10px] italic text-amber-800 dark:text-amber-300">
                              {card.funding_note}
                            </p>
                          )}
                          {(isOfficerOrAdmin || canEnterData) && (
                            <button
                              type="button"
                              disabled={creatingTasksFor === `${msg.id}_${card.indicator_code || 'IND_02'}`}
                              onClick={() => handleCreateTasksFromPlan(card, msg.id)}
                              className="w-full min-h-[38px] inline-flex items-center justify-center space-x-1.5 px-3 py-1.5 rounded-lg bg-teal-600 hover:bg-teal-700 text-white text-xs font-bold disabled:opacity-50"
                            >
                              <ListTodo className="w-3.5 h-3.5" />
                              <span>Create tasks</span>
                            </button>
                          )}
                        </div>
                      )}
                    </div>
                  ))}

                  {/* Confirm Cards for any Proposed Database Actions */}
                  {msg.proposed_actions?.map((act) => (
                    <ConfirmActionCard
                      key={act.action_id}
                      action={act}
                      onResolved={() => {
                        if (onDataChanged) onDataChanged();
                      }}
                    />
                  ))}

                  {/* Expandable Data Used + Thumbs Up/Down Feedback */}
                  {msg.role === 'assistant' && !msg.isError && (
                    <div className="mt-2.5 pt-2 border-t border-slate-100 dark:border-slate-800 flex items-center justify-between gap-2 flex-wrap">
                      <button
                        type="button"
                        data-testid="toggle-data-used"
                        onClick={() => setExpandedDataMap((prev) => ({ ...prev, [msg.id]: !prev[msg.id] }))}
                        className="inline-flex items-center space-x-1 text-[11px] font-bold text-slate-600 dark:text-slate-300 hover:text-jjm-600"
                      >
                        {expandedDataMap[msg.id] ? <ChevronUp className="w-3.5 h-3.5" /> : <ChevronDown className="w-3.5 h-3.5" />}
                        <span>Data used ({msg.data_used?.length || 0})</span>
                      </button>

                      <div className="flex items-center space-x-1">
                        {feedbackMap[msg.id] ? (
                          <span className="text-[10px] font-bold text-teal-700 dark:text-teal-300">
                            Feedback saved ({feedbackMap[msg.id] === 'up' ? 'Helpful' : 'Needs work'})
                          </span>
                        ) : (
                          <>
                            <button
                              type="button"
                              aria-label="Thumbs up"
                              onClick={() => handleFeedback(msg, 'up')}
                              className="p-1.5 rounded-lg hover:bg-emerald-50 dark:hover:bg-emerald-950/40 text-slate-500 hover:text-emerald-600"
                            >
                              <ThumbsUp className="w-3.5 h-3.5" />
                            </button>
                            <button
                              type="button"
                              aria-label="Thumbs down"
                              onClick={() => handleFeedback(msg, 'down')}
                              className="p-1.5 rounded-lg hover:bg-rose-50 dark:hover:bg-rose-950/40 text-slate-500 hover:text-rose-600"
                            >
                              <ThumbsDown className="w-3.5 h-3.5" />
                            </button>
                          </>
                        )}
                      </div>

                      {expandedDataMap[msg.id] && (
                        <ul
                          data-testid="data-used-list"
                          className="w-full mt-1.5 p-2 rounded-lg bg-slate-50 dark:bg-slate-800 border border-slate-200 dark:border-slate-700 list-disc pl-5 text-[11px] text-slate-700 dark:text-slate-300 space-y-0.5"
                        >
                          {(msg.data_used?.length ? msg.data_used : ['JalSetu Panchayat Database']).map((d, i) => (
                            <li key={i}>{d}</li>
                          ))}
                        </ul>
                      )}
                    </div>
                  )}
                </div>
              </div>
            ))}

            {/* Streaming / Loading Bubble */}
            {loading && (
              <div className="p-3 rounded-2xl bg-white dark:bg-slate-900 border border-teal-200 dark:border-teal-800 text-xs text-slate-700 dark:text-slate-200">
                <div className="font-bold text-teal-700 dark:text-teal-300 mb-1">
                  Checking {gpDisplayName} JalSetu records...
                </div>
                {streamingText && <div className="whitespace-pre-wrap">{streamingText}</div>}
              </div>
            )}

            <div ref={listEndRef} />
          </div>

          {/* Voice Unsupported Typed Fallback Banner */}
          {voiceUnsupportedMsg && (
            <div
              data-testid="voice-typed-fallback"
              className="px-3 py-2 bg-amber-50 dark:bg-amber-950/60 border-t border-amber-200 dark:border-amber-800 text-[11px] font-semibold text-amber-900 dark:text-amber-100 shrink-0"
            >
              {voiceUnsupportedMsg}
            </div>
          )}

          {/* Input Composer Footer */}
          <form
            onSubmit={(e) => {
              e.preventDefault();
              sendMessage();
            }}
            className="p-3 bg-white dark:bg-slate-900 border-t border-slate-200 dark:border-slate-700 flex items-center gap-2 shrink-0"
          >
            <button
              type="button"
              data-testid="ai-mic-btn"
              aria-label={isRecording ? 'Stop voice input' : 'Start voice input'}
              onClick={handleToggleVoice}
              className={`min-w-[44px] min-h-[44px] flex items-center justify-center rounded-xl border transition-colors shrink-0 ${
                isRecording
                  ? 'bg-rose-600 text-white border-rose-700 animate-pulse'
                  : 'bg-slate-100 dark:bg-slate-800 hover:bg-slate-200 dark:hover:bg-slate-700 text-slate-700 dark:text-slate-200 border-slate-300 dark:border-slate-600'
              }`}
            >
              {isRecording ? <MicOff className="w-5 h-5" /> : <Mic className="w-5 h-5" />}
            </button>

            <input
              ref={inputRef}
              type="text"
              data-testid="ai-chat-input"
              aria-label="Ask JalSetu AI message"
              value={input}
              onChange={(e) => setInput(e.target.value)}
              placeholder="Type or speak (EN / தமிழ் / हिन्दी / Tanglish)..."
              className="flex-1 min-w-0 min-h-[44px] px-3 py-2 rounded-xl border border-slate-300 dark:border-slate-600 bg-white dark:bg-slate-800 text-slate-900 dark:text-white text-sm focus:ring-2 focus:ring-teal-500 focus:outline-none"
            />

            <button
              type="submit"
              data-testid="ai-send-btn"
              aria-label="Send message"
              disabled={loading || !input.trim()}
              className="min-w-[44px] min-h-[44px] flex items-center justify-center rounded-xl bg-teal-600 hover:bg-teal-700 text-white font-bold shadow-xs disabled:opacity-50 shrink-0"
            >
              <Send className="w-5 h-5" />
            </button>
          </form>
        </aside>
      )}
    </>
  );
}

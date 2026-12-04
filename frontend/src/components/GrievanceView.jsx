import React, { useState, useEffect, useRef } from 'react';
import axios from 'axios';
import { useTranslation } from 'react-i18next';
import { useAuth } from '../context/AuthContext';
import { startVoiceRecognition, stopSpeaking, speak } from '../utils/speech';
import { 
  AlertCircle, Mic, MicOff, CheckCircle2, Clock, Wrench, 
  Droplet, AlertTriangle, Send, Phone, Home, Sparkles, Volume2, 
  VolumeX, ShieldCheck, UserCheck, ArrowRight, Filter, Waves, FileText
} from 'lucide-react';

import { API_BASE } from '../config';

export default function GrievanceView() {
  const { t, i18n } = useTranslation();
  const { user, isFieldWorker, isOfficerOrAdmin, activeGp } = useAuth();
  const [grievances, setGrievances] = useState([]);
  const [loading, setLoading] = useState(true);

  // Form State
  const [houseId, setHouseId] = useState(user?.house_id || `${activeGp?.gp_code || 'KAR'}-W01-H001`);
  const [wardNo, setWardNo] = useState(user?.ward_no || 1);
  const [phone, setPhone] = useState(user?.phone || '9840123456');
  const [category, setCategory] = useState('water_supply');
  const [description, setDescription] = useState('');
  const [isRecording, setIsRecording] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [submittedTicket, setSubmittedTicket] = useState(null);
  const [errorMsg, setErrorMsg] = useState('');
  const [speakingId, setSpeakingId] = useState(null);

  // Live Classifier state
  const [classifying, setClassifying] = useState(false);
  const [liveRouting, setLiveRouting] = useState(null);

  // Resolution modal state
  const [selectedGrievance, setSelectedGrievance] = useState(null);
  const [resolveNotes, setResolveNotes] = useState('');
  const [updating, setUpdating] = useState(false);

  // Filter state
  const [filterCategory, setFilterCategory] = useState('all');
  const [filterStatus, setFilterStatus] = useState('all');

  const typingTimer = useRef(null);

  const fetchGrievances = async () => {
    try {
      setLoading(true);
      let url = `${API_BASE}/grievances`;
      const params = [];
      if (filterCategory !== 'all') params.push(`category=${filterCategory}`);
      if (filterStatus !== 'all') params.push(`status=${filterStatus}`);
      if (params.length > 0) url += `?${params.join('&')}`;

      const res = await axios.get(url);
      setGrievances(res.data);
    } catch (err) {
      console.error('Failed to load grievances', err);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchGrievances();
  }, [filterCategory, filterStatus]);

  // Live classification trigger
  const runLiveClassification = async (text) => {
    if (!text || text.trim().length < 4) {
      setLiveRouting(null);
      return;
    }
    try {
      setClassifying(true);
      const res = await axios.post(`${API_BASE}/grievances/classify`, {
        text: text,
        provider: 'offline_keyword'
      });
      setLiveRouting(res.data);
      if (res.data.category && res.data.category !== 'other') {
        setCategory(res.data.category);
      }
    } catch (err) {
      console.warn('Live classification error', err);
    } finally {
      setClassifying(false);
    }
  };

  const handleDescriptionChange = (e) => {
    const val = e.target.value;
    setDescription(val);

    if (typingTimer.current) clearTimeout(typingTimer.current);
    typingTimer.current = setTimeout(() => {
      runLiveClassification(val);
    }, 350);
  };

  const handleStartVoice = () => {
    if (isRecording) {
      setIsRecording(false);
      return;
    }

    setIsRecording(true);
    startVoiceRecognition({
      language: i18n.language,
      onResult: (transcript) => {
        const updated = description ? `${description} ${transcript}` : transcript;
        setDescription(updated);
        setIsRecording(false);
        runLiveClassification(updated);
      },
      onError: (err) => {
        console.warn('Speech error', err);
        setIsRecording(false);
      },
      onEnd: () => {
        setIsRecording(false);
      }
    });
  };

  const handleApplyPreset = (sampleText) => {
    setDescription(sampleText);
    runLiveClassification(sampleText);
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    setSubmitting(true);
    setErrorMsg('');
    try {
      const payload = {
        house_id: houseId.toUpperCase(),
        ward_no: parseInt(wardNo),
        citizen_phone: phone,
        category: category,
        complaint_type: category,
        description: description || `Reported ${category} issue via portal.`
      };

      const res = await axios.post(`${API_BASE}/grievances`, payload);
      setSubmittedTicket(res.data);
      setDescription('');
      setLiveRouting(null);
      fetchGrievances();

      // Read aloud confirmation for low-literacy user
      const voiceMsg = i18n.language === 'ta'
        ? `உங்கள் புகார் வெற்றிகரமாக பதிவு செய்யப்பட்டது. டிக்கெட் எண் ${res.data.ticket_no}. களப் பணியாளர் ${res.data.routed_to_name || 'செல்வம்'} ஒதுக்கப்பட்டுள்ளார்.`
        : i18n.language === 'hi'
        ? `आपकी शिकायत सफलतापूर्वक दर्ज कर ली गई है। टिकट नंबर ${res.data.ticket_no}। कर्मचारी ${res.data.routed_to_name || 'सेल्वम'} को नियुक्त किया गया है।`
        : `Grievance registered successfully. Ticket number ${res.data.ticket_no}. Assigned to ${res.data.routed_to_name || 'Field Officer'}.`;
      speak(voiceMsg, i18n.language);
    } catch (err) {
      setErrorMsg(err.response?.data?.detail || 'Failed to submit grievance');
    } finally {
      setSubmitting(false);
    }
  };

  const handleResolve = async (e) => {
    e.preventDefault();
    if (!selectedGrievance) return;
    setUpdating(true);
    try {
      await axios.put(`${API_BASE}/grievances/${selectedGrievance.id}`, {
        status: 'resolved',
        resolution_notes: resolveNotes || 'Problem inspected and repaired by GP field worker.'
      });
      setSelectedGrievance(null);
      setResolveNotes('');
      fetchGrievances();
    } catch (err) {
      console.error('Failed to resolve', err);
    } finally {
      setUpdating(false);
    }
  };

  const handleReadAloudComplaint = (g) => {
    if (speakingId === g.id) {
      stopSpeaking();
      setSpeakingId(null);
      return;
    }
    setSpeakingId(g.id);
    const readText = `Ticket ${g.ticket_no}. Category: ${g.category || g.complaint_type}. Ward ${g.ward_no}. Problem: ${g.description}. Assigned to: ${g.routed_to_name || 'Field Worker'}. Status: ${g.status}. ${g.resolution_notes ? 'Resolution: ' + g.resolution_notes : ''}`;
    speak(readText, i18n.language);
  };

  const handleReadAloudHeader = () => {
    const summary = i18n.language === 'ta'
      ? `கரசாங்கால் கிராம குடிநீர் குறைதீர்ப்பு பிரிவு. நீங்கள் குரல் மூலமாகவோ அல்லது தட்டச்சு செய்தோ புகார் அளிக்கலாம். தங்கிலீஷ் சொற்களும் ஏற்றுக்கொள்ளப்படும்.`
      : i18n.language === 'hi'
      ? `कारसांगल ग्राम पेयजल शिकायत पेटी। आप बोलकर या लिखकर शिकायत दर्ज कर सकते हैं। हिंग्लिश और तंग्लिश भी समर्थित हैं।`
      : `Karasangal Village Water Grievance Box. You can report leaks, dirty water, supply issues, or pond blockages using voice or text, including Tanglish.`;
    speak(summary, i18n.language);
  };

  const categoryOptions = [
    { id: 'water_supply', label: t('grievance.types.water_supply'), icon: Droplet, color: 'text-sky-600 bg-sky-50 dark:bg-sky-950/40 border-sky-200' },
    { id: 'quality', label: t('grievance.types.quality'), icon: AlertTriangle, color: 'text-amber-600 bg-amber-50 dark:bg-amber-950/40 border-amber-200' },
    { id: 'leakage', label: t('grievance.types.leakage'), icon: Wrench, color: 'text-rose-600 bg-rose-50 dark:bg-rose-950/40 border-rose-200' },
    { id: 'pond_channel', label: t('grievance.types.pond_channel'), icon: Waves, color: 'text-emerald-600 bg-emerald-50 dark:bg-emerald-950/40 border-emerald-200' },
    { id: 'billing', label: t('grievance.types.billing'), icon: FileText, color: 'text-indigo-600 bg-indigo-50 dark:bg-indigo-950/40 border-indigo-200' },
    { id: 'other', label: t('grievance.types.other'), icon: AlertCircle, color: 'text-purple-600 bg-purple-50 dark:bg-purple-950/40 border-purple-200' },
  ];

  const quickPresets = [
    { label: 'Tanglish: Leak', text: 'main road pipe udanjuduchu fulla leak aagi thanni oduthu', lang: 'Tanglish' },
    { label: 'Tanglish: Supply', text: '3 naala thanni varala, water supply timing mathunga', lang: 'Tanglish' },
    { label: 'Tanglish: Billing', text: 'gpay la water bill kattiten aana receipt varala, bill jaasthi', lang: 'Tanglish' },
    { label: 'தமிழ்: தரம்', text: 'குழாயில் வரும் தண்ணீர் கலங்கலாகவும் துர்நாற்றத்துடனும் உள்ளது', lang: 'Tamil' },
    { label: 'தமிழ்: கால்வாய்', text: 'பெரிய ஏரி வரத்துக் கால்வாயில் குப்பை கொட்டப்பட்டு அடைப்பு ஏற்பட்டுள்ளது', lang: 'Tamil' },
    { label: 'हिंदी: बिल', text: 'इस महीने का पानी का बिल 500 रुपये आया है जो बहुत ज्यादा है, रसीद नहीं मिली', lang: 'Hindi' },
    { label: 'English: Pond', text: 'The feeder channel to Periya Eri is choked with plastic and weeds, inlet blocked', lang: 'English' },
  ];

  return (
    <div className="space-y-6">
      
      {/* Top Banner with Read-Aloud */}
      <div className="bg-white dark:bg-slate-800 p-6 rounded-3xl border border-slate-200 dark:border-slate-700 shadow-sm flex flex-col sm:flex-row items-start sm:items-center justify-between gap-4">
        <div>
          <h2 className="text-xl font-black text-slate-900 dark:text-white flex items-center space-x-2">
            <AlertCircle className="w-5 h-5 text-jjm-600 dark:text-sky-400" />
            <span>{t('grievance.title')}</span>
          </h2>
          <p className="text-xs text-slate-500 dark:text-slate-400 mt-1 max-w-2xl">
            {t('grievance.subtitle')}
          </p>
        </div>

        <button
          onClick={handleReadAloudHeader}
          className="inline-flex items-center space-x-2 px-3.5 py-2 rounded-2xl bg-jjm-50 dark:bg-slate-700 text-jjm-700 dark:text-sky-300 border border-jjm-200 dark:border-slate-600 text-xs font-bold hover:bg-jjm-100 transition-all shadow-sm"
          title="Read Aloud Page Summary"
        >
          <Volume2 className="w-4 h-4 text-jjm-600 dark:text-sky-400" />
          <span>{t('grievance.readAloudPage')}</span>
        </button>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
        
        {/* Left Column: Multilingual Voice & Text Complaint Box */}
        <div className="lg:col-span-6 bg-white dark:bg-slate-800 p-6 rounded-3xl border border-slate-200 dark:border-slate-700 shadow-sm space-y-5">
          
          {submittedTicket && (
            <div className="p-4 rounded-2xl bg-emerald-50 dark:bg-emerald-950/40 border border-emerald-300 dark:border-emerald-800 text-emerald-800 dark:text-emerald-200 space-y-1.5 animate-fadeIn">
              <div className="flex items-center justify-between">
                <div className="flex items-center space-x-2">
                  <CheckCircle2 className="w-5 h-5 text-emerald-600" />
                  <h4 className="font-bold text-sm">Grievance Registered Successfully!</h4>
                </div>
                <span className="text-[10px] uppercase font-bold px-2 py-0.5 rounded-full bg-emerald-200 dark:bg-emerald-800 text-emerald-900 dark:text-emerald-100">
                  {submittedTicket.category || category}
                </span>
              </div>
              <p className="text-xs">
                Tracking Ticket: <strong className="font-mono text-sm underline">{submittedTicket.ticket_no}</strong>
              </p>
              <div className="text-[11px] pt-1 border-t border-emerald-200 dark:border-emerald-800 flex items-center justify-between">
                <span>Auto-routed to: <strong>{submittedTicket.routed_to_name || 'S. Selvam (Pump Operator)'}</strong></span>
                <span className="font-mono text-[10px] bg-white/70 dark:bg-black/30 px-2 py-0.5 rounded-md">
                  {submittedTicket.linked_indicator_code || 'IND_02'}
                </span>
              </div>
            </div>
          )}

          {/* Quick Multilingual & Tanglish Preset Chips */}
          <div>
            <label className="block text-[11px] font-bold uppercase tracking-wider text-slate-500 dark:text-slate-400 mb-1.5">
              {t('grievance.quickPresetsTitle')}
            </label>
            <div className="flex flex-wrap gap-1.5">
              {quickPresets.map((qp, idx) => (
                <button
                  key={idx}
                  type="button"
                  onClick={() => handleApplyPreset(qp.text)}
                  className="px-2.5 py-1 text-[11px] font-medium rounded-xl bg-slate-100 dark:bg-slate-700/60 hover:bg-jjm-50 hover:text-jjm-700 dark:hover:bg-slate-600 text-slate-700 dark:text-slate-300 border border-slate-200 dark:border-slate-600 transition-all text-left"
                >
                  <span className="font-bold text-[10px] text-jjm-600 dark:text-sky-400 mr-1">[{qp.lang}]</span>
                  {qp.label}
                </button>
              ))}
            </div>
          </div>

          <form onSubmit={handleSubmit} className="space-y-4">
            
            {/* Category Selection Chips */}
            <div>
              <label className="block text-xs font-bold uppercase tracking-wider text-slate-500 dark:text-slate-400 mb-2">
                1. {t('grievance.issueType')}
              </label>
              <div className="grid grid-cols-2 sm:grid-cols-3 gap-2">
                {categoryOptions.map(opt => {
                  const Icon = opt.icon;
                  const isSelected = category === opt.id;
                  return (
                    <button
                      key={opt.id}
                      type="button"
                      onClick={() => setCategory(opt.id)}
                      className={`p-3 rounded-2xl border text-left transition-all flex flex-col justify-between ${
                        isSelected
                          ? 'border-jjm-600 bg-jjm-50/90 dark:bg-sky-950/60 ring-2 ring-jjm-500 shadow-sm'
                          : 'border-slate-200 dark:border-slate-700 hover:bg-slate-50 dark:hover:bg-slate-750'
                      }`}
                    >
                      <div className={`w-7 h-7 rounded-lg ${opt.color} flex items-center justify-center mb-1.5`}>
                        <Icon className="w-3.5 h-3.5" />
                      </div>
                      <span className="text-xs font-bold text-slate-900 dark:text-white line-clamp-1">
                        {opt.label}
                      </span>
                    </button>
                  );
                })}
              </div>
            </div>

            {/* Voice Dictation (Web Speech API) & Text Box */}
            <div className="pt-1">
              <div className="flex items-center justify-between mb-1.5">
                <label className="text-xs font-bold uppercase tracking-wider text-slate-500 dark:text-slate-400">
                  2. {t('grievance.description')}
                </label>

                {/* Voice Input Button */}
                <button
                  type="button"
                  onClick={handleStartVoice}
                  className={`inline-flex items-center space-x-1.5 px-3 py-1.5 rounded-xl text-xs font-bold transition-all shadow-sm ${
                    isRecording
                      ? 'bg-rose-600 text-white animate-pulse'
                      : 'bg-jjm-100 hover:bg-jjm-200 text-jjm-800 dark:bg-slate-700 dark:text-sky-300'
                  }`}
                >
                  {isRecording ? <MicOff className="w-3.5 h-3.5" /> : <Mic className="w-3.5 h-3.5" />}
                  <span>{isRecording ? t('listening') : t('grievance.speakDescription')}</span>
                </button>
              </div>

              <textarea
                value={description}
                onChange={handleDescriptionChange}
                rows={3}
                className="w-full p-3 text-xs rounded-xl border border-slate-300 dark:border-slate-600 bg-white dark:bg-slate-700 text-slate-900 dark:text-white focus:ring-2 focus:ring-jjm-500"
                placeholder="Type in English, தமிழ், हिंदी, or Tanglish (e.g. 'thanni varala' or 'pipe udanjuduchu')..."
                required
              />
            </div>

            {/* Live Auto-Classification & Officer Routing Badge */}
            {(liveRouting || classifying) && (
              <div className="p-3 rounded-2xl bg-sky-50 dark:bg-sky-950/40 border border-sky-200 dark:border-sky-800 space-y-2 text-xs animate-fadeIn">
                <div className="flex items-center justify-between">
                  <div className="flex items-center space-x-1.5 font-bold text-sky-900 dark:text-sky-200">
                    <Sparkles className="w-4 h-4 text-sky-600 animate-spin" />
                    <span>{t('grievance.detectedCategory')}: <strong className="uppercase underline">{liveRouting?.category || 'Analyzing...'}</strong></span>
                  </div>
                  {liveRouting && (
                    <span className="px-2 py-0.5 text-[10px] font-bold rounded-full bg-sky-200 dark:bg-sky-800 text-sky-900 dark:text-sky-100">
                      {Math.round(liveRouting.confidence * 100)}% {t('grievance.confidence')}
                    </span>
                  )}
                </div>

                {liveRouting && (
                  <div className="grid grid-cols-1 sm:grid-cols-2 gap-2 text-[11px] pt-1 border-t border-sky-200 dark:border-sky-800">
                    <div>
                      <span className="text-slate-500 dark:text-slate-400 block">{t('grievance.linkedIndicator')}:</span>
                      <strong className="text-slate-800 dark:text-slate-200">
                        {liveRouting.linked_indicator_code} - {liveRouting.linked_indicator_name}
                      </strong>
                    </div>
                    <div>
                      <span className="text-slate-500 dark:text-slate-400 block">{t('grievance.routedOfficer')}:</span>
                      <strong className="text-slate-800 dark:text-slate-200">
                        {liveRouting.routed_officer_name} ({liveRouting.routed_officer_role})
                      </strong>
                    </div>
                  </div>
                )}

                {liveRouting?.detected_keywords?.length > 0 && (
                  <div className="text-[10px] text-sky-700 dark:text-sky-300 pt-0.5">
                    <span>Matched Keywords: </span>
                    {liveRouting.detected_keywords.map((kw, i) => (
                      <span key={i} className="inline-block bg-white dark:bg-sky-900/60 px-1.5 py-0.2 rounded border border-sky-300 dark:border-sky-700 mr-1 font-mono">
                        {kw}
                      </span>
                    ))}
                  </div>
                )}
              </div>
            )}

            {/* Resident Details: House ID, Ward & Phone */}
            <div className="grid grid-cols-1 sm:grid-cols-3 gap-3 pt-1">
              <div>
                <label className="block text-[11px] font-bold text-slate-600 dark:text-slate-400 mb-1">
                  {t('grievance.houseId')}
                </label>
                <input
                  type="text"
                  value={houseId}
                  onChange={(e) => setHouseId(e.target.value)}
                  className="w-full px-3 py-2 text-xs rounded-xl border border-slate-300 dark:border-slate-600 bg-white dark:bg-slate-700 text-slate-900 dark:text-white font-mono uppercase"
                  required
                />
              </div>

              <div>
                <label className="block text-[11px] font-bold text-slate-600 dark:text-slate-400 mb-1">
                  {t('grievance.ward')}
                </label>
                <select
                  value={wardNo}
                  onChange={(e) => setWardNo(e.target.value)}
                  className="w-full px-3 py-2 text-xs rounded-xl border border-slate-300 dark:border-slate-600 bg-white dark:bg-slate-700 text-slate-900 dark:text-white font-bold"
                >
                  {[1, 2, 3, 4, 5, 6].map(w => (
                    <option key={w} value={w}>Ward {w}</option>
                  ))}
                </select>
              </div>

              <div>
                <label className="block text-[11px] font-bold text-slate-600 dark:text-slate-400 mb-1">
                  {t('grievance.phone')}
                </label>
                <input
                  type="tel"
                  value={phone}
                  onChange={(e) => setPhone(e.target.value)}
                  className="w-full px-3 py-2 text-xs rounded-xl border border-slate-300 dark:border-slate-600 bg-white dark:bg-slate-700 text-slate-900 dark:text-white font-mono"
                  required
                />
              </div>
            </div>

            <button
              type="submit"
              disabled={submitting}
              className="w-full py-3.5 rounded-2xl bg-jjm-600 hover:bg-jjm-700 text-white font-black text-sm shadow-md transition-all active:scale-95 disabled:opacity-50 flex items-center justify-center space-x-2 mt-2"
            >
              <Send className="w-4 h-4" />
              <span>{submitting ? 'Registering...' : t('grievance.submit')}</span>
            </button>
          </form>
        </div>

        {/* Right Column: Grievance Status & Resolution Queue */}
        <div className="lg:col-span-6 bg-white dark:bg-slate-800 p-6 rounded-3xl border border-slate-200 dark:border-slate-700 shadow-sm flex flex-col justify-between space-y-4">
          <div>
            <div className="flex flex-col sm:flex-row items-start sm:items-center justify-between gap-2 mb-3">
              <h3 className="text-base font-bold text-slate-900 dark:text-white flex items-center space-x-2">
                <span>Village Grievances & Resolution Queue</span>
                <span className="text-xs px-2 py-0.5 rounded-full bg-slate-100 dark:bg-slate-700 font-mono text-slate-600 dark:text-slate-300">
                  {grievances.length}
                </span>
              </h3>

              {/* Filters */}
              <div className="flex items-center space-x-2">
                <select
                  value={filterCategory}
                  onChange={(e) => setFilterCategory(e.target.value)}
                  className="px-2.5 py-1 text-xs rounded-xl border border-slate-300 dark:border-slate-600 bg-white dark:bg-slate-700 text-slate-900 dark:text-white"
                >
                  <option value="all">All Categories</option>
                  <option value="water_supply">Water Supply</option>
                  <option value="quality">Quality / FTK</option>
                  <option value="leakage">Leakage</option>
                  <option value="pond_channel">Pond / Feeder</option>
                  <option value="billing">Billing / Tariff</option>
                  <option value="other">Other</option>
                </select>

                <select
                  value={filterStatus}
                  onChange={(e) => setFilterStatus(e.target.value)}
                  className="px-2.5 py-1 text-xs rounded-xl border border-slate-300 dark:border-slate-600 bg-white dark:bg-slate-700 text-slate-900 dark:text-white"
                >
                  <option value="all">All Status</option>
                  <option value="pending">Pending</option>
                  <option value="in_progress">In Progress</option>
                  <option value="resolved">Resolved</option>
                </select>
              </div>
            </div>

            <div className="space-y-3 max-h-[560px] overflow-y-auto pr-1">
              {grievances.length === 0 ? (
                <div className="p-8 text-center text-xs text-slate-500 dark:text-slate-400">
                  No grievances found matching the selected filters.
                </div>
              ) : (
                grievances.map(g => (
                  <div 
                    key={g.id}
                    className="p-4 rounded-2xl bg-slate-50 dark:bg-slate-750 border border-slate-200 dark:border-slate-700 flex flex-col justify-between gap-2.5 hover:border-jjm-300 transition-all"
                  >
                    <div className="flex items-start justify-between">
                      <div>
                        <div className="flex items-center space-x-2">
                          <span className="font-mono font-bold text-xs text-jjm-700 dark:text-sky-300">
                            {g.ticket_no}
                          </span>
                          <span className="text-xs text-slate-400">• Ward {g.ward_no} • {g.house_id}</span>
                        </div>
                        <div className="flex items-center space-x-2 mt-1">
                          <span className="text-[11px] font-bold px-2 py-0.5 rounded-md bg-white dark:bg-slate-700 text-slate-700 dark:text-slate-200 border border-slate-200 dark:border-slate-600 uppercase">
                            {g.category || g.complaint_type}
                          </span>
                          <span className="text-[10px] font-mono text-jjm-600 dark:text-sky-400 bg-sky-50 dark:bg-sky-950/40 px-1.5 py-0.5 rounded">
                            {g.linked_indicator_code || 'IND_02'}
                          </span>
                        </div>
                      </div>

                      <div className="flex items-center space-x-2">
                        <button
                          onClick={() => handleReadAloudComplaint(g)}
                          className={`p-1.5 rounded-xl border transition-all ${
                            speakingId === g.id
                              ? 'bg-rose-500 text-white border-rose-600 animate-pulse'
                              : 'bg-white dark:bg-slate-700 text-slate-600 dark:text-slate-300 border-slate-200 dark:border-slate-600 hover:text-jjm-600'
                          }`}
                          title={t('grievance.readAloudComplaint')}
                        >
                          <Volume2 className="w-3.5 h-3.5" />
                        </button>

                        <span className={`px-2.5 py-0.5 rounded-full text-[10px] font-bold ${
                          g.status === 'resolved'
                            ? 'bg-emerald-100 text-emerald-800 dark:bg-emerald-950/60 dark:text-emerald-300'
                            : g.status === 'in_progress'
                            ? 'bg-sky-100 text-sky-800 dark:bg-sky-950/60 dark:text-sky-300'
                            : 'bg-amber-100 text-amber-800 dark:bg-amber-950/60 dark:text-amber-300'
                        }`}>
                          {g.status.toUpperCase()}
                        </span>
                      </div>
                    </div>

                    <p className="text-xs text-slate-700 dark:text-slate-200">
                      {g.description}
                    </p>

                    <div className="text-[11px] text-slate-500 dark:text-slate-400 flex items-center justify-between pt-1 border-t border-slate-200 dark:border-slate-700">
                      <span>Routed to: <strong className="text-slate-700 dark:text-slate-200">{g.routed_to_name || 'S. Selvam'}</strong></span>
                      {g.classifier_source && (
                        <span className="text-[10px] text-slate-400">
                          via {g.classifier_source}
                        </span>
                      )}
                    </div>

                    {g.resolution_notes && (
                      <div className="text-[11px] p-2 rounded-xl bg-emerald-50 dark:bg-emerald-950/30 text-emerald-800 dark:text-emerald-300 border border-emerald-200 dark:border-emerald-800">
                        <strong>Resolution:</strong> {g.resolution_notes}
                      </div>
                    )}

                    {(isFieldWorker || isOfficerOrAdmin) && g.status !== 'resolved' && (
                      <div className="pt-1 flex justify-end">
                        <button
                          onClick={() => setSelectedGrievance(g)}
                          className="px-3 py-1 rounded-xl bg-jjm-600 hover:bg-jjm-700 text-white text-xs font-bold transition-all shadow-sm"
                        >
                          Resolve / Action Taken
                        </button>
                      </div>
                    )}
                  </div>
                ))
              )}
            </div>
          </div>
        </div>

      </div>

      {/* Worker Resolution Modal */}
      {selectedGrievance && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-slate-900/60 backdrop-blur-sm">
          <div className="bg-white dark:bg-slate-800 rounded-3xl max-w-md w-full p-6 shadow-2xl border border-slate-200 dark:border-slate-700">
            <h3 className="text-base font-bold text-slate-900 dark:text-white mb-1">
              Resolve Grievance: {selectedGrievance.ticket_no}
            </h3>
            <p className="text-xs text-slate-500 mb-3">
              Routed to: <strong>{selectedGrievance.routed_to_name || 'Field Maintenance'}</strong> ({selectedGrievance.category})
            </p>

            <form onSubmit={handleResolve} className="space-y-4">
              <textarea
                value={resolveNotes}
                onChange={(e) => setResolveNotes(e.target.value)}
                rows={3}
                placeholder="e.g. Replaced leaking valve gasket, restored full water pressure, tested water flow."
                className="w-full p-3 text-xs rounded-xl border border-slate-300 dark:border-slate-600 bg-white dark:bg-slate-700 text-slate-900 dark:text-white"
                required
              />

              <div className="flex justify-end space-x-2">
                <button
                  type="button"
                  onClick={() => setSelectedGrievance(null)}
                  className="px-4 py-2 text-xs font-semibold text-slate-600 dark:text-slate-300 rounded-xl"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  disabled={updating}
                  className="px-4 py-2 text-xs font-bold text-white bg-emerald-600 hover:bg-emerald-700 rounded-xl shadow-md"
                >
                  {updating ? 'Saving...' : 'Mark as Resolved'}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

    </div>
  );
}

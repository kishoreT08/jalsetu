import React, { useState, useEffect } from 'react';
import axios from 'axios';
import { useTranslation } from 'react-i18next';
import { useAuth } from '../context/AuthContext';
import { speak } from '../utils/speech';
import { 
  Droplet, Droplets, CheckCircle2, XCircle, AlertTriangle, MessageSquare, 
  Send, RefreshCw, Home, ShieldAlert, BarChart3, Clock, Check, ArrowRight, Volume2
} from 'lucide-react';

import { API_BASE } from '../config';

export default function CoverageGapView() {
  const { t } = useTranslation();
  const { user, activeGp } = useAuth();
  const gpCode = activeGp?.gp_code || 'KAR';
  const defaultHouseId = `${gpCode}-W01-H001`;
  
  const [coverageData, setCoverageData] = useState(null);
  const [loading, setLoading] = useState(true);
  
  // 1-Tap Form State
  const [houseId, setHouseId] = useState(defaultHouseId);
  const [waterReceived, setWaterReceived] = useState(true);
  const [supplyHours, setSupplyHours] = useState(2.0);
  const [pressureRating, setPressureRating] = useState('good');
  const [notes, setNotes] = useState('');
  const [submitting, setSubmitting] = useState(false);
  const [verifySuccessMsg, setVerifySuccessMsg] = useState('');
  
  // WhatsApp Stub State
  const [senderPhone, setSenderPhone] = useState('+919840123456');
  const [whatsappText, setWhatsappText] = useState(`YES ${defaultHouseId} 2.5hrs`);
  const [whatsappReply, setWhatsappReply] = useState(null);
  const [sendingWhatsapp, setSendingWhatsapp] = useState(false);

  const fetchCoverageGap = async () => {
    try {
      setLoading(true);
      const res = await axios.get(`${API_BASE}/supply-checks/coverage-gap`);
      setCoverageData(res.data);
    } catch (err) {
      console.error('Failed to load coverage gap data', err);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchCoverageGap();
  }, []);

  // Submit 1-tap verification
  const handleVerifySubmit = async (received) => {
    setSubmitting(true);
    setVerifySuccessMsg('');
    try {
      const payload = {
        house_id_str: houseId.trim().toUpperCase(),
        water_received: received,
        supply_hours: received ? parseFloat(supplyHours) : 0.0,
        pressure_rating: received ? pressureRating : 'zero',
        channel: 'web',
        notes: notes || (received ? 'Water supply verified via Web 1-tap' : 'Reported NO WATER today')
      };
      const res = await axios.post(`${API_BASE}/supply-checks/verify`, payload);
      setVerifySuccessMsg(
        received 
          ? `💧 Supply verified for ${payload.house_id_str}! Water received (${payload.supply_hours} hrs).`
          : `⚠️ Deficit logged for ${payload.house_id_str}. Ward operator notified of zero supply.`
      );
      setNotes('');
      fetchCoverageGap();
    } catch (err) {
      alert(err.response?.data?.detail || 'Failed to submit verification');
    } finally {
      setSubmitting(false);
    }
  };

  // Submit WhatsApp Stub simulation
  const handleWhatsAppStubSubmit = async (e) => {
    e.preventDefault();
    setSendingWhatsapp(true);
    setWhatsappReply(null);
    try {
      const payload = {
        sender_phone: senderPhone,
        message_text: whatsappText
      };
      const res = await axios.post(`${API_BASE}/supply-checks/whatsapp-stub`, payload);
      setWhatsappReply(res.data);
      fetchCoverageGap();
    } catch (err) {
      alert(err.response?.data?.detail || 'Failed to process WhatsApp stub');
    } finally {
      setSendingWhatsapp(false);
    }
  };

  const handleReadAloud = () => {
    if (!coverageData) return;
    const msg = `Daily Water Supply Verification. Official Tap Connections: ${coverageData.official_coverage_percent} percent. Actual verified water delivery today: ${coverageData.actual_verified_supply_percent} percent. Coverage gap: ${coverageData.coverage_gap_percent} percent. Total households checked: ${coverageData.total_checks_today}.`;
    speak(msg, 'en');
  };

  return (
    <div className="space-y-6">
      
      {/* Header Banner */}
      <div className="bg-white dark:bg-slate-800 p-6 rounded-3xl border border-slate-200 dark:border-slate-700 shadow-sm flex flex-col md:flex-row items-start md:items-center justify-between gap-4">
        <div>
          <span className="text-xs font-bold uppercase tracking-wider text-jjm-600 dark:text-sky-400">
            PAI Theme 4 • Indicator 2 Ground Truth vs Official Tap Connections
          </span>
          <h2 className="text-xl font-black text-slate-900 dark:text-white mt-1">
            Resident Daily Supply Verification & Coverage Gap
          </h2>
          <p className="text-xs text-slate-500 dark:text-slate-400 mt-0.5">
            Compare official tap connections against real-time daily citizen supply reports ("Did water come today?").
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
            onClick={fetchCoverageGap}
            className="flex items-center space-x-1.5 px-3 py-1.5 rounded-xl bg-slate-100 hover:bg-slate-200 dark:bg-slate-700 text-slate-700 dark:text-slate-300 text-xs font-bold transition-all"
          >
            <RefreshCw className="w-3.5 h-3.5" />
            <span>Refresh Live Gap</span>
          </button>
        </div>
      </div>

      {/* Coverage Gap Metric Comparison Cards */}
      {coverageData && (
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
          
          {/* Card 1: Official Tap Connections (PAI Indicator 2) */}
          <div className="bg-white dark:bg-slate-800 p-5 rounded-2xl border border-slate-200 dark:border-slate-700 shadow-sm">
            <div className="flex items-center justify-between">
              <span className="text-xs font-bold uppercase text-slate-500 dark:text-slate-400">
                Official Tap Connections
              </span>
              <span className="p-2 rounded-xl bg-blue-50 dark:bg-blue-900/30 text-blue-600 dark:text-blue-400">
                <Home className="w-4 h-4" />
              </span>
            </div>
            <div className="mt-2 flex items-baseline space-x-2">
              <span className="text-2xl font-black text-slate-900 dark:text-white">
                {coverageData.official_coverage_percent}%
              </span>
              <span className="text-xs font-medium text-slate-500">
                ({coverageData.official_tap_connections}/{coverageData.total_households} HHs)
              </span>
            </div>
            <p className="text-[11px] text-slate-500 dark:text-slate-400 mt-1">
              PAI Theme 4 Indicator 2 certified tap connection coverage.
            </p>
          </div>

          {/* Card 2: Today's Verified Actual Supply */}
          <div className="bg-white dark:bg-slate-800 p-5 rounded-2xl border border-slate-200 dark:border-slate-700 shadow-sm">
            <div className="flex items-center justify-between">
              <span className="text-xs font-bold uppercase text-emerald-600 dark:text-emerald-400">
                Today's Verified Supply
              </span>
              <span className="p-2 rounded-xl bg-emerald-50 dark:bg-emerald-900/30 text-emerald-600 dark:text-emerald-400">
                <Droplet className="w-4 h-4" />
              </span>
            </div>
            <div className="mt-2 flex items-baseline space-x-2">
              <span className="text-2xl font-black text-emerald-600 dark:text-emerald-400">
                {coverageData.verified_supply_percent}%
              </span>
              <span className="text-xs font-medium text-slate-500">
                ({coverageData.water_received_today_count} HHs got water)
              </span>
            </div>
            <p className="text-[11px] text-slate-500 dark:text-slate-400 mt-1">
              Verified ground delivery via Web 1-tap & WhatsApp bot today.
            </p>
          </div>

          {/* Card 3: Reliability Deficit / Coverage Gap */}
          <div className="bg-white dark:bg-slate-800 p-5 rounded-2xl border-2 border-rose-300 dark:border-rose-900/60 shadow-sm bg-rose-50/20 dark:bg-rose-950/10">
            <div className="flex items-center justify-between">
              <span className="text-xs font-bold uppercase text-rose-600 dark:text-rose-400">
                Reliability Gap (Deficit)
              </span>
              <span className="p-2 rounded-xl bg-rose-100 dark:bg-rose-900/40 text-rose-600 dark:text-rose-400">
                <AlertTriangle className="w-4 h-4" />
              </span>
            </div>
            <div className="mt-2 flex items-baseline space-x-2">
              <span className="text-2xl font-black text-rose-600 dark:text-rose-400">
                -{coverageData.reliability_gap_percent}%
              </span>
              <span className="text-xs font-bold text-rose-700 dark:text-rose-300">
                Deficit Gap
              </span>
            </div>
            <p className="text-[11px] text-slate-600 dark:text-slate-400 mt-1">
              Connected households with unfulfilled/dry daily supply.
            </p>
          </div>

          {/* Card 4: Dry Households Needing Attention */}
          <div className="bg-white dark:bg-slate-800 p-5 rounded-2xl border border-slate-200 dark:border-slate-700 shadow-sm">
            <div className="flex items-center justify-between">
              <span className="text-xs font-bold uppercase text-amber-600 dark:text-amber-400">
                Dry / Low-Flow Reports
              </span>
              <span className="p-2 rounded-xl bg-amber-50 dark:bg-amber-900/30 text-amber-600 dark:text-amber-400">
                <ShieldAlert className="w-4 h-4" />
              </span>
            </div>
            <div className="mt-2 flex items-baseline space-x-2">
              <span className="text-2xl font-black text-amber-600 dark:text-amber-400">
                {coverageData.water_not_received_today_count}
              </span>
              <span className="text-xs font-medium text-slate-500">
                Households flagged
              </span>
            </div>
            <p className="text-[11px] text-slate-500 dark:text-slate-400 mt-1">
              Immediate inspection list for Ward field workers.
            </p>
          </div>

        </div>
      )}

      {/* Two-Column Interactive Section: 1-Tap Web Check & WhatsApp Simulator */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
        
        {/* Left Column: 1-Tap Resident Supply Check */}
        <div className="lg:col-span-6 bg-white dark:bg-slate-800 p-6 rounded-3xl border border-slate-200 dark:border-slate-700 shadow-sm space-y-4">
          <div className="flex items-center space-x-2 pb-3 border-b border-slate-100 dark:border-slate-700">
            <Droplet className="w-5 h-5 text-jjm-600 dark:text-sky-400" />
            <div>
              <h3 className="text-base font-bold text-slate-900 dark:text-white">
                Resident 1-Tap Verification ("Did water come today?")
              </h3>
              <p className="text-xs text-slate-500 dark:text-slate-400">
                One-touch feedback accessible for low-literacy villagers across Karasangal GP.
              </p>
            </div>
          </div>

          {verifySuccessMsg && (
            <div className="p-3.5 rounded-2xl bg-emerald-50 dark:bg-emerald-950/40 border border-emerald-200 dark:border-emerald-800 text-emerald-800 dark:text-emerald-200 text-xs font-semibold flex items-center space-x-2">
              <CheckCircle2 className="w-4 h-4 text-emerald-600 shrink-0" />
              <span>{verifySuccessMsg}</span>
            </div>
          )}

          <div className="space-y-3">
            <div>
              <label className="block text-xs font-bold text-slate-700 dark:text-slate-300 mb-1">
                Your House ID (e.g. KAR-W01-H001)
              </label>
              <input 
                type="text"
                value={houseId}
                onChange={(e) => setHouseId(e.target.value)}
                placeholder="e.g. KAR-W01-H001"
                className="w-full px-3 py-2 text-xs font-mono font-bold rounded-xl border border-slate-300 dark:border-slate-600 bg-white dark:bg-slate-700 text-slate-900 dark:text-white"
              />
            </div>

            <div className="grid grid-cols-2 gap-3">
              <div>
                <label className="block text-xs font-semibold text-slate-700 dark:text-slate-300 mb-1">
                  Supply Duration (Hours)
                </label>
                <select 
                  value={supplyHours}
                  onChange={(e) => setSupplyHours(e.target.value)}
                  className="w-full px-3 py-2 text-xs rounded-xl border border-slate-300 dark:border-slate-600 bg-white dark:bg-slate-700 text-slate-900 dark:text-white"
                >
                  <option value="1.0">1.0 Hour</option>
                  <option value="1.5">1.5 Hours</option>
                  <option value="2.0">2.0 Hours (Standard)</option>
                  <option value="2.5">2.5 Hours</option>
                  <option value="3.0">3.0+ Hours</option>
                </select>
              </div>

              <div>
                <label className="block text-xs font-semibold text-slate-700 dark:text-slate-300 mb-1">
                  Water Pressure
                </label>
                <select 
                  value={pressureRating}
                  onChange={(e) => setPressureRating(e.target.value)}
                  className="w-full px-3 py-2 text-xs rounded-xl border border-slate-300 dark:border-slate-600 bg-white dark:bg-slate-700 text-slate-900 dark:text-white"
                >
                  <option value="good">Good / Normal Pressure</option>
                  <option value="low">Low Pressure (Trickle)</option>
                  <option value="zero">Zero Pressure</option>
                </select>
              </div>
            </div>

            <div>
              <label className="block text-xs font-semibold text-slate-700 dark:text-slate-300 mb-1">
                Optional Notes / Location Details
              </label>
              <input 
                type="text"
                value={notes}
                onChange={(e) => setNotes(e.target.value)}
                placeholder="e.g. Morning supply from Main OHT"
                className="w-full px-3 py-2 text-xs rounded-xl border border-slate-300 dark:border-slate-600 bg-white dark:bg-slate-700 text-slate-900 dark:text-white"
              />
            </div>

            {/* BIG 1-TAP ACTION BUTTONS */}
            <div className="pt-2 grid grid-cols-2 gap-3">
              <button
                type="button"
                disabled={submitting}
                onClick={() => handleVerifySubmit(true)}
                className="flex items-center justify-center space-x-2 py-3.5 px-4 rounded-2xl bg-emerald-600 hover:bg-emerald-700 text-white font-black text-sm shadow-md transition-all active:scale-[0.98] disabled:opacity-50"
              >
                <CheckCircle2 className="w-5 h-5" />
                <span>💧 Yes, Got Water!</span>
              </button>

              <button
                type="button"
                disabled={submitting}
                onClick={() => handleVerifySubmit(false)}
                className="flex items-center justify-center space-x-2 py-3.5 px-4 rounded-2xl bg-rose-600 hover:bg-rose-700 text-white font-black text-sm shadow-md transition-all active:scale-[0.98] disabled:opacity-50"
              >
                <XCircle className="w-5 h-5" />
                <span>❌ No Water Today</span>
              </button>
            </div>
            <p className="text-[11px] text-center text-slate-400">
              One tap records confirmation directly into Karasangal GP water registry.
            </p>
          </div>
        </div>

        {/* Right Column: WhatsApp Supply Inbound Message Simulator Stub */}
        <div className="lg:col-span-6 bg-white dark:bg-slate-800 p-6 rounded-3xl border border-slate-200 dark:border-slate-700 shadow-sm space-y-4">
          <div className="flex items-center space-x-2 pb-3 border-b border-slate-100 dark:border-slate-700">
            <MessageSquare className="w-5 h-5 text-emerald-600" />
            <div>
              <h3 className="text-base font-bold text-slate-900 dark:text-white">
                WhatsApp Supply Verification Stub
              </h3>
              <p className="text-xs text-slate-500 dark:text-slate-400">
                Simulates citizen sending WhatsApp SMS stub e.g. "YES KAR-W01-H001" or "NO KAR-W01-H002".
              </p>
            </div>
          </div>

          {/* Quick Pre-set Chips */}
          <div>
            <label className="block text-[11px] font-bold uppercase tracking-wider text-slate-500 mb-1.5">
              Quick Test Templates:
            </label>
            <div className="flex flex-wrap gap-1.5">
              {[
                'YES KAR-W01-H001 2.5hrs',
                'NO KAR-W04-H022 zero pressure',
                'YES KAR-W02-H015',
                'ஆம் KAR-W01-H002',
                'இல்லை KAR-W06-H044'
              ].map((tmpl, idx) => (
                <button
                  key={idx}
                  type="button"
                  onClick={() => setWhatsappText(tmpl)}
                  className="px-2.5 py-1 text-xs rounded-lg bg-slate-100 dark:bg-slate-700 hover:bg-slate-200 dark:hover:bg-slate-600 text-slate-800 dark:text-slate-200 font-mono transition-all"
                >
                  {tmpl}
                </button>
              ))}
            </div>
          </div>

          <form onSubmit={handleWhatsAppStubSubmit} className="space-y-3">
            <div>
              <label className="block text-xs font-bold text-slate-700 dark:text-slate-300 mb-1">
                Citizen Phone Number
              </label>
              <input 
                type="text"
                value={senderPhone}
                onChange={(e) => setSenderPhone(e.target.value)}
                className="w-full px-3 py-2 text-xs font-mono rounded-xl border border-slate-300 dark:border-slate-600 bg-white dark:bg-slate-700 text-slate-900 dark:text-white"
                required
              />
            </div>

            <div>
              <label className="block text-xs font-bold text-slate-700 dark:text-slate-300 mb-1">
                Inbound WhatsApp Message Text
              </label>
              <div className="flex space-x-2">
                <input 
                  type="text"
                  value={whatsappText}
                  onChange={(e) => setWhatsappText(e.target.value)}
                  placeholder="e.g. YES KAR-W01-H001 or NO KAR-W04-H022"
                  className="flex-1 px-3 py-2 text-xs font-mono font-bold rounded-xl border border-slate-300 dark:border-slate-600 bg-white dark:bg-slate-700 text-slate-900 dark:text-white"
                  required
                />
                <button
                  type="submit"
                  disabled={sendingWhatsapp}
                  className="px-4 py-2 rounded-xl bg-emerald-600 hover:bg-emerald-700 text-white font-bold text-xs flex items-center space-x-1 shadow-md transition-all disabled:opacity-50"
                >
                  <Send className="w-3.5 h-3.5" />
                  <span>Send Stub</span>
                </button>
              </div>
            </div>
          </form>

          {/* WhatsApp Bot Simulated Auto-reply Preview */}
          {whatsappReply && (
            <div className="p-4 rounded-2xl bg-emerald-50 dark:bg-emerald-950/40 border border-emerald-200 dark:border-emerald-800 space-y-2">
              <div className="flex items-center justify-between text-xs font-bold text-emerald-900 dark:text-emerald-200">
                <span className="flex items-center space-x-1">
                  <Check className="w-4 h-4 text-emerald-600" />
                  <span>Bot Auto-Reply Dispatched</span>
                </span>
                <span className="font-mono text-[11px] px-2 py-0.5 rounded bg-emerald-200 dark:bg-emerald-800 text-emerald-900 dark:text-emerald-100">
                  {whatsappReply.status.toUpperCase()}
                </span>
              </div>
              <pre className="text-xs font-sans text-slate-700 dark:text-slate-300 whitespace-pre-wrap bg-white dark:bg-slate-900 p-3 rounded-xl border border-emerald-100 dark:border-emerald-900">
                {whatsappReply.reply_message}
              </pre>
            </div>
          )}

        </div>

      </div>

      {/* Ward-wise Breakdown & Dry Households Attention Table */}
      {coverageData && (
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
          
          {/* Ward-wise Breakdown */}
          <div className="lg:col-span-7 bg-white dark:bg-slate-800 p-6 rounded-3xl border border-slate-200 dark:border-slate-700 shadow-sm">
            <h3 className="text-base font-bold text-slate-900 dark:text-white mb-3">
              Ward-by-Ward Reliability & Coverage Gap
            </h3>
            <div className="overflow-x-auto">
              <table className="w-full text-left text-xs">
                <thead className="bg-slate-50 dark:bg-slate-900/60 text-slate-500 font-bold uppercase tracking-wider border-b border-slate-200 dark:border-slate-700">
                  <tr>
                    <th className="py-2.5 px-3">Ward</th>
                    <th className="py-2.5 px-3">Total HH</th>
                    <th className="py-2.5 px-3">Official Taps</th>
                    <th className="py-2.5 px-3">Verified Supply</th>
                    <th className="py-2.5 px-3">Reliability Gap</th>
                    <th className="py-2.5 px-3">Status</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100 dark:divide-slate-800 text-slate-700 dark:text-slate-300">
                  {coverageData.ward_breakdown.map((w) => (
                    <tr key={w.ward_no} className="hover:bg-slate-50 dark:hover:bg-slate-750">
                      <td className="py-2.5 px-3 font-bold">
                        Ward {w.ward_no}
                      </td>
                      <td className="py-2.5 px-3 font-mono">
                        {w.total_households}
                      </td>
                      <td className="py-2.5 px-3">
                        <span className="font-semibold">{w.official_tap_percent}%</span>
                        <span className="text-[10px] text-slate-400 block font-mono">({w.official_tap_connections} taps)</span>
                      </td>
                      <td className="py-2.5 px-3 font-semibold text-emerald-600 dark:text-emerald-400">
                        {w.verified_supply_percent}%
                        <span className="text-[10px] text-slate-400 block font-mono">({w.verified_water_received} received)</span>
                      </td>
                      <td className="py-2.5 px-3 font-black text-rose-600 dark:text-rose-400">
                        -{w.reliability_gap_percent}%
                      </td>
                      <td className="py-2.5 px-3">
                        <span className={`px-2 py-0.5 rounded-full text-[10px] font-bold ${
                          w.status === 'normal'
                            ? 'bg-emerald-100 text-emerald-800 dark:bg-emerald-900/40 dark:text-emerald-300'
                            : w.status === 'attention_needed'
                            ? 'bg-amber-100 text-amber-800 dark:bg-amber-900/40 dark:text-amber-300'
                            : 'bg-rose-100 text-rose-800 dark:bg-rose-900/40 dark:text-rose-300'
                        }`}>
                          {w.status.replace('_', ' ').toUpperCase()}
                        </span>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>

          {/* Dry Households Attention List */}
          <div className="lg:col-span-5 bg-white dark:bg-slate-800 p-6 rounded-3xl border border-slate-200 dark:border-slate-700 shadow-sm">
            <div className="flex items-center justify-between mb-3">
              <h3 className="text-base font-bold text-slate-900 dark:text-white">
                Flagged Dry Households Attention List
              </h3>
              <span className="text-xs px-2 py-0.5 rounded-full font-bold bg-rose-100 text-rose-800 dark:bg-rose-900/40 dark:text-rose-300">
                {coverageData.dry_households_attention_list.length} Flagged
              </span>
            </div>
            
            <p className="text-xs text-slate-500 dark:text-slate-400 mb-3">
              Households reporting zero water or low pressure today for Jal Bandhu follow-up.
            </p>

            <div className="space-y-2.5 max-h-72 overflow-y-auto pr-1">
              {coverageData.dry_households_attention_list.map((d, idx) => (
                <div 
                  key={idx}
                  className="p-3 rounded-2xl border border-rose-100 dark:border-rose-900/50 bg-rose-50/40 dark:bg-rose-950/20 text-xs space-y-1"
                >
                  <div className="flex items-center justify-between font-bold">
                    <span className="text-rose-800 dark:text-rose-300 font-mono">
                      {d.house_id} (Ward {d.ward_no})
                    </span>
                    <span className="text-[10px] text-slate-500 font-normal">
                      Reported {d.reported_time} via {d.channel}
                    </span>
                  </div>
                  <p className="text-slate-600 dark:text-slate-300 text-[11px]">
                    {d.notes}
                  </p>
                  <div className="flex items-center justify-between pt-1 text-[10px]">
                    <span className="text-rose-600 font-semibold uppercase">
                      Pressure: {d.pressure_rating}
                    </span>
                    <span className="text-slate-400">
                      Operator Action: Pending Valve Check
                    </span>
                  </div>
                </div>
              ))}
            </div>

          </div>

        </div>
      )}

    </div>
  );
}

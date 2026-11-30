import React, { useState } from 'react';
import axios from 'axios';
import { useTranslation } from 'react-i18next';
import { useAuth } from '../context/AuthContext';
import { X, Send, MessageSquare, Phone, CheckCircle2, AlertCircle, Globe } from 'lucide-react';

const API_BASE = 'http://127.0.0.1:8000/api/v1';

export default function SendRemindersModal({ targetHouse, onClose, onRemindersSent }) {
  const { t } = useTranslation();
  const { token } = useAuth();

  const [channel, setChannel] = useState('whatsapp');
  const [language, setLanguage] = useState('ta');
  const [wardNo, setWardNo] = useState('all');
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState('');
  const [result, setResult] = useState(null);

  const previewTemplates = {
    ta: {
      sms: "கரசாங்கால் ஊராட்சி குடிநீர் கட்டண நினைவூட்டல்: வீடு எண் KAR-W01-H001. நிலுவை: ரூ.180.00. தாமதமின்றி செலுத்தவும்.",
      whatsapp: "வணக்கம் திரு/திருமதி K. M*****n, கரசாங்கால் கிராம ஊராட்சி குடிநீர் மற்றும் சுகாதாரக் குழு (VWSC). உங்கள் வீடு எண் KAR-W01-H001 குடிநீர் கட்டண நிலுவைத் தொகை ரூ.180.00. ஊராட்சி அலுவலகம் அல்லது களப் பணியாளரிடம் ரொக்கமாகவோ / UPI மூலமாகவோ செலுத்தி ரசீது பெற்றுக்கொள்ளவும்."
    },
    en: {
      sms: "Karasangal GP Water Bill Reminder: House KAR-W01-H001. Due: Rs.180.00. Please clear dues at Panchayat Office.",
      whatsapp: "Dear Resident K. M*****n, Karasangal Gram Panchayat Water & Sanitation Committee (VWSC) reminds you that your household water charge balance for House ID KAR-W01-H001 is Rs.180.00. Kindly clear via Cash or UPI at the Panchayat Office."
    },
    hi: {
      sms: "कारसांगल ग्राम पंचायत जल प्रभार अनुस्मारक: मकान KAR-W01-H001. बकाया: रु.180.00. कृपया पंचायत कार्यालय में जमा करें।",
      whatsapp: "नमस्ते K. M*****n, कारसांगल ग्राम पंचायत जल एवं स्वच्छता समिति (VWSC) की ओर से सूचित किया जाता है कि मकान आईडी KAR-W01-H001 का जल प्रभार बकाया रु.180.00 है। कृपया पंचायत कार्यालय में नकद अथवा UPI द्वारा जमा कर आधिकारिक रसीद प्राप्त करें।"
    }
  };

  const handleSend = async (e) => {
    e.preventDefault();
    try {
      setSubmitting(true);
      setError('');
      setResult(null);

      const config = token ? { headers: { Authorization: `Bearer ${token}` } } : {};
      const payload = {
        channel: channel,
        language: language,
        all_defaulters: !targetHouse,
        bill_ids: targetHouse?.latest_bill_id ? [targetHouse.latest_bill_id] : null
      };

      const res = await axios.post(`${API_BASE}/billing/reminders`, payload, config);
      setResult(res.data);
      if (onRemindersSent) {
        onRemindersSent();
      }
    } catch (err) {
      console.error('Failed to send reminders', err);
      setError(err.response?.data?.detail || 'Failed to dispatch reminders.');
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="fixed inset-0 z-50 overflow-y-auto bg-slate-900/60 backdrop-blur-sm flex items-center justify-center p-4">
      <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-3xl max-w-lg w-full overflow-hidden shadow-2xl animate-in fade-in zoom-in-95 duration-200">
        
        {/* Header */}
        <div className="p-6 border-b border-slate-100 dark:border-slate-800 flex justify-between items-center bg-gradient-to-r from-emerald-500/10 via-teal-500/10 to-transparent">
          <div className="flex items-center space-x-3">
            <div className="p-2.5 rounded-2xl bg-emerald-600 text-white shadow-md">
              <MessageSquare className="w-5 h-5" />
            </div>
            <div>
              <h3 className="text-base font-black text-slate-900 dark:text-white">
                {t('billing.sendReminders')}
              </h3>
              <p className="text-xs text-slate-500 dark:text-slate-400">
                SMS / WhatsApp Automated Water Dues Notifications
              </p>
            </div>
          </div>
          <button
            onClick={onClose}
            className="p-1.5 text-slate-400 hover:text-slate-600 dark:hover:text-slate-200 rounded-full hover:bg-slate-100 dark:hover:bg-slate-800 transition-colors"
          >
            <X className="w-5 h-5" />
          </button>
        </div>

        {/* Alerts */}
        {error && (
          <div className="m-6 mb-0 p-3 bg-red-50 dark:bg-red-950/40 border border-red-200 dark:border-red-800 rounded-2xl flex items-center space-x-2 text-red-700 dark:text-red-300 text-xs">
            <AlertCircle className="w-4 h-4 shrink-0" />
            <span>{error}</span>
          </div>
        )}

        {/* Result */}
        {result && (
          <div className="m-6 mb-0 p-4 bg-emerald-50 dark:bg-emerald-950/40 border border-emerald-200 dark:border-emerald-800 rounded-2xl text-emerald-800 dark:text-emerald-200 space-y-2">
            <div className="flex items-center space-x-2 font-bold text-sm">
              <CheckCircle2 className="w-5 h-5 text-emerald-600" />
              <span>Reminders Dispatched Successfully</span>
            </div>
            <p className="text-xs leading-relaxed">
              {result.total_sent} reminder messages simulated and logged via mock {result.channel.toUpperCase()} provider.
            </p>
            {(result.dispatched_reminders || result.dispatched_logs) && (result.dispatched_reminders || result.dispatched_logs).length > 0 && (
              <div className="max-h-36 overflow-y-auto space-y-1.5 pt-2 text-[11px] font-mono">
                {(result.dispatched_reminders || result.dispatched_logs).slice(0, 5).map((log, idx) => (
                  <div key={idx} className="bg-white/70 dark:bg-slate-800/80 p-2 rounded-xl border border-emerald-100 dark:border-slate-700">
                    <span className="font-bold text-slate-800 dark:text-slate-200">{log.recipient_phone} ({log.recipient_name})</span>: {log.simulated_delivery_id || log.message_id || 'DELIVERED'}
                  </div>
                ))}
              </div>
            )}
          </div>
        )}

        <form onSubmit={handleSend} className="p-6 space-y-4">
          
          {/* Target */}
          {targetHouse ? (
            <div className="p-3 bg-slate-50 dark:bg-slate-800/50 rounded-2xl border border-slate-200 dark:border-slate-700 text-xs">
              <span className="text-slate-400 font-bold block uppercase text-[10px]">Target Recipient</span>
              <span className="font-mono font-bold text-slate-900 dark:text-white">{targetHouse.house_id}</span>
              <span className="text-slate-600 dark:text-slate-300 ml-2">({targetHouse.resident_name}) — Arrears: ₹{targetHouse.outstanding_balance}</span>
            </div>
          ) : (
            <div>
              <label className="block text-xs font-bold uppercase tracking-wider text-slate-600 dark:text-slate-300 mb-1.5">
                Target Defaulters Filter
              </label>
              <select
                value={wardNo}
                onChange={(e) => setWardNo(e.target.value)}
                className="w-full px-3 py-2 text-xs bg-slate-50 dark:bg-slate-800 border border-slate-200 dark:border-slate-700 rounded-xl focus:ring-2 focus:ring-emerald-500 focus:outline-none text-slate-900 dark:text-white"
              >
                <option value="all">All Wards (All Overdue Households)</option>
                <option value="1">Ward 1 Defaulters Only</option>
                <option value="2">Ward 2 Defaulters Only</option>
                <option value="3">Ward 3 Defaulters Only</option>
                <option value="4">Ward 4 Defaulters Only</option>
              </select>
            </div>
          )}

          {/* Channel Selector */}
          <div>
            <label className="block text-xs font-bold uppercase tracking-wider text-slate-600 dark:text-slate-300 mb-1.5">
              Notification Channel
            </label>
            <div className="grid grid-cols-2 gap-3">
              <button
                type="button"
                onClick={() => setChannel('whatsapp')}
                className={`p-3 rounded-2xl border text-xs font-bold flex items-center justify-center space-x-2 transition-all ${
                  channel === 'whatsapp'
                    ? 'border-emerald-600 bg-emerald-50 dark:bg-emerald-950/40 text-emerald-700 dark:text-emerald-300 shadow-sm'
                    : 'border-slate-200 dark:border-slate-700 hover:bg-slate-50 dark:hover:bg-slate-800 text-slate-700 dark:text-slate-300'
                }`}
              >
                <MessageSquare className="w-4 h-4 text-emerald-600" />
                <span>WhatsApp Notification</span>
              </button>

              <button
                type="button"
                onClick={() => setChannel('sms')}
                className={`p-3 rounded-2xl border text-xs font-bold flex items-center justify-center space-x-2 transition-all ${
                  channel === 'sms'
                    ? 'border-emerald-600 bg-emerald-50 dark:bg-emerald-950/40 text-emerald-700 dark:text-emerald-300 shadow-sm'
                    : 'border-slate-200 dark:border-slate-700 hover:bg-slate-50 dark:hover:bg-slate-800 text-slate-700 dark:text-slate-300'
                }`}
              >
                <Phone className="w-4 h-4 text-sky-600" />
                <span>Standard SMS</span>
              </button>
            </div>
          </div>

          {/* Language Selector */}
          <div>
            <label className="block text-xs font-bold uppercase tracking-wider text-slate-600 dark:text-slate-300 mb-1.5">
              Message Language
            </label>
            <div className="grid grid-cols-3 gap-2">
              {[
                { code: 'ta', label: 'தமிழ் (Tamil)' },
                { code: 'en', label: 'English' },
                { code: 'hi', label: 'हिन्दी (Hindi)' }
              ].map((lang) => (
                <button
                  key={lang.code}
                  type="button"
                  onClick={() => setLanguage(lang.code)}
                  className={`py-2 px-3 rounded-xl border text-xs font-bold text-center transition-all ${
                    language === lang.code
                      ? 'border-jjm-600 bg-jjm-50 dark:bg-jjm-950/40 text-jjm-700 dark:text-sky-300 shadow-sm'
                      : 'border-slate-200 dark:border-slate-700 hover:bg-slate-50 dark:hover:bg-slate-800 text-slate-700 dark:text-slate-300'
                  }`}
                >
                  {lang.label}
                </button>
              ))}
            </div>
          </div>

          {/* Template Live Preview */}
          <div>
            <label className="block text-xs font-bold uppercase tracking-wider text-slate-600 dark:text-slate-300 mb-1.5">
              Message Template Preview ({channel.toUpperCase()} - {language.toUpperCase()})
            </label>
            <div className="p-3 bg-slate-50 dark:bg-slate-800/60 rounded-2xl border border-slate-200 dark:border-slate-700 text-xs text-slate-700 dark:text-slate-300 leading-relaxed font-sans">
              {previewTemplates[language]?.[channel]}
            </div>
          </div>

          {/* Footer Actions */}
          <div className="pt-3 border-t border-slate-100 dark:border-slate-800 flex justify-end space-x-3">
            <button
              type="button"
              onClick={onClose}
              disabled={submitting}
              className="px-4 py-2.5 rounded-xl font-bold text-xs bg-slate-100 dark:bg-slate-800 hover:bg-slate-200 dark:hover:bg-slate-700 text-slate-700 dark:text-slate-300 transition-colors"
            >
              {result ? 'Close' : 'Cancel'}
            </button>
            <button
              type="submit"
              disabled={submitting}
              className="px-6 py-2.5 rounded-xl font-bold text-xs text-white bg-gradient-to-r from-emerald-600 to-teal-600 hover:from-emerald-700 hover:to-teal-700 shadow-md flex items-center space-x-2 transition-all disabled:opacity-50"
            >
              {submitting ? (
                <span>Dispatching...</span>
              ) : (
                <>
                  <Send className="w-4 h-4" />
                  <span>Send Overdue Reminders</span>
                </>
              )}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}

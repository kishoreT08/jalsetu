import React, { useState, useEffect } from 'react';
import axios from 'axios';
import { useTranslation } from 'react-i18next';
import { useAuth } from '../context/AuthContext';
import { API_BASE } from '../config';
import { X, Search, Shield, Phone, CheckCircle2, Building2, ArrowRight, ArrowLeft } from 'lucide-react';

export default function GPRegistrationModal({ onClose, onRegistered }) {
  const { t } = useTranslation();
  const { applySessionFromAuthResponse } = useAuth();

  const [step, setStep] = useState(1);
  const [lgdQuery, setLgdQuery] = useState('');
  const [lgdList, setLgdList] = useState([]);
  const [selectedEntry, setSelectedEntry] = useState(null);
  const [gpCode, setGpCode] = useState('');

  const [officerName, setOfficerName] = useState('');
  const [officerEmail, setOfficerEmail] = useState('');
  const [officerPhone, setOfficerPhone] = useState('');
  const [username, setUsername] = useState('');
  const [password, setPassword] = useState('');

  const [challengeId, setChallengeId] = useState(null);
  const [devOtpHint, setDevOtpHint] = useState('');
  const [otpCode, setOtpCode] = useState('');
  const [verificationToken, setVerificationToken] = useState('');
  const [phoneVerified, setPhoneVerified] = useState(false);

  const [totalWards, setTotalWards] = useState(6);
  const [totalPopulation, setTotalPopulation] = useState(2500);
  const [totalHouseholds, setTotalHouseholds] = useState(550);
  const [languages, setLanguages] = useState(['en', 'ta']);
  const [privacyAccepted, setPrivacyAccepted] = useState(false);

  const [loading, setLoading] = useState(false);
  const [errorMsg, setErrorMsg] = useState('');

  useEffect(() => {
    const timer = setTimeout(async () => {
      try {
        const res = await axios.get(`${API_BASE}/onboarding/lgd-directory`, {
          params: { q: lgdQuery.trim() || undefined, only_unregistered: true },
        });
        setLgdList(res.data || []);
      } catch (err) {
        console.warn('Could not load LGD directory', err);
      }
    }, 150);
    return () => clearTimeout(timer);
  }, [lgdQuery]);

  const handleSelectLgd = (entry) => {
    setSelectedEntry(entry);
    setGpCode(entry.suggested_gp_code || '');
    if (!username) {
      setUsername(`officer_${(entry.suggested_gp_code || entry.gp_lgd_code).toLowerCase()}`);
    }
    setErrorMsg('');
  };

  const handleSendOtp = async () => {
    setErrorMsg('');
    try {
      setLoading(true);
      const res = await axios.post(`${API_BASE}/onboarding/otp/send`, {
        phone: officerPhone,
        purpose: 'gp_registration',
      });
      setChallengeId(res.data.challenge_id);
      setDevOtpHint(res.data.dev_otp || '');
    } catch (err) {
      setErrorMsg(err.response?.data?.detail || 'Failed to send OTP.');
    } finally {
      setLoading(false);
    }
  };

  const handleVerifyOtp = async () => {
    setErrorMsg('');
    try {
      setLoading(true);
      const res = await axios.post(`${API_BASE}/onboarding/otp/verify`, {
        phone: officerPhone,
        otp_code: otpCode,
        challenge_id: challengeId,
        purpose: 'gp_registration',
      });
      setVerificationToken(res.data.verification_token);
      setPhoneVerified(true);
    } catch (err) {
      setErrorMsg(err.response?.data?.detail || 'OTP verification failed.');
    } finally {
      setLoading(false);
    }
  };

  const toggleLanguage = (code) => {
    setLanguages((prev) =>
      prev.includes(code)
        ? (prev.length > 1 ? prev.filter((c) => c !== code) : prev)
        : [...prev, code]
    );
  };

  const handleSubmitRegistration = async (e) => {
    e.preventDefault();
    if (!privacyAccepted) {
      setErrorMsg(t('onboarding.privacyRequired'));
      return;
    }
    setErrorMsg('');
    try {
      setLoading(true);
      const res = await axios.post(`${API_BASE}/onboarding/register`, {
        gp_lgd_code: selectedEntry.gp_lgd_code,
        gp_code: gpCode,
        officer_name: officerName,
        officer_email: officerEmail,
        officer_phone: officerPhone,
        verification_token: verificationToken,
        username,
        password,
        languages,
        total_wards: Number(totalWards),
        total_population: Number(totalPopulation),
        total_households: Number(totalHouseholds),
        privacy_accepted: true,
      });
      if (res.data?.user && res.data?.access_token && applySessionFromAuthResponse) {
        applySessionFromAuthResponse(res.data.user, res.data.access_token);
      }
      if (onRegistered) onRegistered(res.data);
      onClose();
    } catch (err) {
      setErrorMsg(err.response?.data?.detail || 'Registration failed.');
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-slate-900/75 backdrop-blur-sm">
      <div
        data-testid="gp-registration-modal"
        className="w-full max-w-2xl bg-white dark:bg-slate-800 rounded-3xl shadow-2xl border border-slate-200 dark:border-slate-700 overflow-hidden"
      >
        {/* Header */}
        <div className="px-6 py-4 bg-gradient-to-r from-jjm-700 to-water-dark text-white flex items-center justify-between">
          <div className="flex items-center space-x-2.5">
            <Building2 className="w-5 h-5" />
            <div>
              <h2 className="font-black text-base">{t('onboarding.regTitle')}</h2>
              <p className="text-[11px] text-sky-100">{t('onboarding.regSubtitle')}</p>
            </div>
          </div>
          <button
            type="button"
            onClick={onClose}
            className="p-1.5 rounded-xl bg-white/15 hover:bg-white/25"
          >
            <X className="w-4 h-4" />
          </button>
        </div>

        {/* Step Indicator */}
        <div className="px-6 py-2.5 bg-slate-50 dark:bg-slate-900/60 border-b border-slate-200 dark:border-slate-700 flex items-center justify-between text-xs font-bold">
          {[1, 2, 3].map((s) => (
            <div
              key={s}
              className={`flex items-center space-x-1.5 ${
                step === s ? 'text-jjm-700 dark:text-sky-400' : step > s ? 'text-emerald-600' : 'text-slate-400'
              }`}
            >
              <span className={`w-5 h-5 rounded-full flex items-center justify-center text-[10px] ${
                step >= s ? 'bg-jjm-600 text-white' : 'bg-slate-200 dark:bg-slate-700 text-slate-500'
              }`}>
                {s}
              </span>
              <span className="hidden sm:inline">{t(`onboarding.regStep${s}`)}</span>
            </div>
          ))}
        </div>

        <div className="p-6 max-h-[72vh] overflow-y-auto space-y-4">
          {errorMsg && (
            <div className="p-3 rounded-xl bg-rose-50 dark:bg-rose-950/40 border border-rose-200 dark:border-rose-800 text-xs font-semibold text-rose-700 dark:text-rose-300">
              {errorMsg}
            </div>
          )}

          {step === 1 && (
            <div className="space-y-3">
              <div className="relative">
                <Search className="w-4 h-4 text-slate-400 absolute left-3 top-1/2 -translate-y-1/2" />
                <input
                  type="text"
                  value={lgdQuery}
                  onChange={(e) => setLgdQuery(e.target.value)}
                  placeholder={t('onboarding.searchLgdPlaceholder')}
                  data-testid="reg-lgd-search"
                  className="w-full pl-9 pr-3 py-2.5 rounded-xl border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-900 text-xs"
                />
              </div>

              <div className="max-h-56 overflow-y-auto divide-y divide-slate-100 dark:divide-slate-700 border border-slate-200 dark:border-slate-700 rounded-2xl">
                {lgdList.length === 0 ? (
                  <div className="p-6 text-center text-xs text-slate-400">
                    {t('onboarding.noLgdResults')}
                  </div>
                ) : (
                  lgdList.map((entry) => {
                    const active = selectedEntry?.gp_lgd_code === entry.gp_lgd_code;
                    return (
                      <button
                        key={entry.gp_lgd_code}
                        type="button"
                        data-testid={`lgd-option-${entry.gp_lgd_code}`}
                        onClick={() => handleSelectLgd(entry)}
                        className={`w-full text-left p-3 flex items-center justify-between text-xs transition-colors ${
                          active ? 'bg-sky-50 dark:bg-sky-950/50' : 'hover:bg-slate-50 dark:hover:bg-slate-700/40'
                        }`}
                      >
                        <div>
                          <div className="font-bold text-slate-900 dark:text-white">{entry.gp_name}</div>
                          <div className="text-[11px] text-slate-500">
                            LGD {entry.gp_lgd_code} • {entry.block_name}, {entry.district_name}, {entry.state_name}
                          </div>
                        </div>
                        <span className="px-2 py-0.5 rounded bg-slate-100 dark:bg-slate-700 font-mono font-bold text-[10px]">
                          {entry.suggested_gp_code}
                        </span>
                      </button>
                    );
                  })
                )}
              </div>

              {selectedEntry && (
                <div className="p-3 rounded-xl bg-sky-50 dark:bg-sky-950/40 border border-sky-200 dark:border-sky-800 flex flex-col sm:flex-row sm:items-center justify-between gap-2 text-xs">
                  <div>
                    <strong>{selectedEntry.gp_name}</strong> (LGD {selectedEntry.gp_lgd_code})
                  </div>
                  <div className="flex items-center space-x-2">
                    <span className="text-[11px] font-bold">GP Code:</span>
                    <input
                      type="text"
                      value={gpCode}
                      onChange={(e) => setGpCode(e.target.value.toUpperCase())}
                      maxLength={12}
                      className="w-24 px-2 py-1 rounded-lg border border-sky-300 dark:border-sky-700 bg-white dark:bg-slate-900 font-mono font-bold text-xs uppercase"
                    />
                  </div>
                </div>
              )}

              <div className="flex justify-end">
                <button
                  type="button"
                  disabled={!selectedEntry}
                  onClick={() => setStep(2)}
                  data-testid="reg-next-step1"
                  className="px-4 py-2 rounded-xl bg-jjm-600 text-white text-xs font-bold inline-flex items-center space-x-1.5 disabled:opacity-40"
                >
                  <span>{t('onboarding.next')}</span>
                  <ArrowRight className="w-3.5 h-3.5" />
                </button>
              </div>
            </div>
          )}

          {step === 2 && (
            <div className="space-y-3 text-xs">
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                <div>
                  <label className="block font-bold mb-1">{t('onboarding.officerName')}</label>
                  <input
                    type="text"
                    value={officerName}
                    onChange={(e) => setOfficerName(e.target.value)}
                    data-testid="reg-officer-name"
                    className="w-full px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-900"
                  />
                </div>
                <div>
                  <label className="block font-bold mb-1">{t('onboarding.officerEmail')}</label>
                  <input
                    type="email"
                    value={officerEmail}
                    onChange={(e) => setOfficerEmail(e.target.value)}
                    data-testid="reg-officer-email"
                    className="w-full px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-900"
                  />
                </div>
                <div>
                  <label className="block font-bold mb-1">{t('onboarding.username')}</label>
                  <input
                    type="text"
                    value={username}
                    onChange={(e) => setUsername(e.target.value)}
                    data-testid="reg-username"
                    className="w-full px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-900 font-mono"
                  />
                </div>
                <div>
                  <label className="block font-bold mb-1">{t('onboarding.password')}</label>
                  <input
                    type="password"
                    value={password}
                    onChange={(e) => setPassword(e.target.value)}
                    data-testid="reg-password"
                    className="w-full px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-900"
                  />
                </div>
              </div>

              {/* Phone & Stub OTP Verification */}
              <div className="p-3.5 rounded-2xl bg-slate-50 dark:bg-slate-900/70 border border-slate-200 dark:border-slate-700 space-y-2.5">
                <label className="font-bold flex items-center space-x-1.5">
                  <Phone className="w-3.5 h-3.5 text-jjm-600" />
                  <span>{t('onboarding.mobileOtpTitle')}</span>
                </label>
                <div className="flex flex-col sm:flex-row gap-2">
                  <input
                    type="tel"
                    value={officerPhone}
                    disabled={phoneVerified}
                    onChange={(e) => setOfficerPhone(e.target.value)}
                    placeholder="9840112233"
                    data-testid="reg-phone-input"
                    className="flex-1 px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-800 font-mono"
                  />
                  {!phoneVerified && (
                    <button
                      type="button"
                      disabled={loading}
                      onClick={handleSendOtp}
                      data-testid="reg-send-otp-btn"
                      className="px-4 py-2 rounded-xl bg-teal-600 hover:bg-teal-700 text-white font-bold"
                    >
                      {t('onboarding.sendOtp')}
                    </button>
                  )}
                </div>

                {devOtpHint && !phoneVerified && (
                  <div className="p-2.5 rounded-xl bg-amber-50 dark:bg-amber-950/40 border border-amber-200 dark:border-amber-800 space-y-2">
                    <div className="text-[11px] text-amber-800 dark:text-amber-200 font-semibold">
                      OTP Stub Provider Demo Code: <code className="font-mono font-black" data-testid="reg-dev-otp">{devOtpHint}</code>
                    </div>
                    <div className="flex gap-2">
                      <input
                        type="text"
                        value={otpCode}
                        onChange={(e) => setOtpCode(e.target.value)}
                        placeholder="Enter 6-digit OTP"
                        data-testid="reg-otp-input"
                        className="flex-1 px-3 py-1.5 rounded-lg border border-amber-300 bg-white dark:bg-slate-800 font-mono"
                      />
                      <button
                        type="button"
                        disabled={loading}
                        onClick={handleVerifyOtp}
                        data-testid="reg-verify-otp-btn"
                        className="px-4 py-1.5 rounded-lg bg-emerald-600 text-white font-bold"
                      >
                        {t('onboarding.verifyOtp')}
                      </button>
                    </div>
                  </div>
                )}

                {phoneVerified && (
                  <div className="flex items-center space-x-1.5 text-emerald-600 font-bold text-xs" data-testid="reg-phone-verified">
                    <CheckCircle2 className="w-4 h-4" />
                    <span>{t('onboarding.phoneVerified')}</span>
                  </div>
                )}
              </div>

              <div className="flex justify-between pt-2">
                <button
                  type="button"
                  onClick={() => setStep(1)}
                  className="px-4 py-2 rounded-xl border border-slate-200 dark:border-slate-700 font-bold inline-flex items-center space-x-1"
                >
                  <ArrowLeft className="w-3.5 h-3.5" />
                  <span>{t('onboarding.back')}</span>
                </button>
                <button
                  type="button"
                  disabled={!phoneVerified || !officerName || !officerEmail || !username || password.length < 6}
                  onClick={() => setStep(3)}
                  data-testid="reg-next-step2"
                  className="px-4 py-2 rounded-xl bg-jjm-600 text-white font-bold inline-flex items-center space-x-1.5 disabled:opacity-40"
                >
                  <span>{t('onboarding.next')}</span>
                  <ArrowRight className="w-3.5 h-3.5" />
                </button>
              </div>
            </div>
          )}

          {step === 3 && (
            <form onSubmit={handleSubmitRegistration} className="space-y-4 text-xs">
              <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
                <div>
                  <label className="block font-bold mb-1">{t('onboarding.totalWards')}</label>
                  <input
                    type="number"
                    min={1}
                    max={50}
                    value={totalWards}
                    onChange={(e) => setTotalWards(e.target.value)}
                    className="w-full px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-900"
                  />
                </div>
                <div>
                  <label className="block font-bold mb-1">{t('onboarding.population')}</label>
                  <input
                    type="number"
                    min={0}
                    value={totalPopulation}
                    onChange={(e) => setTotalPopulation(e.target.value)}
                    className="w-full px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-900"
                  />
                </div>
                <div>
                  <label className="block font-bold mb-1">{t('onboarding.householdsEst')}</label>
                  <input
                    type="number"
                    min={0}
                    value={totalHouseholds}
                    onChange={(e) => setTotalHouseholds(e.target.value)}
                    className="w-full px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-900"
                  />
                </div>
              </div>

              <div>
                <label className="block font-bold mb-1.5">{t('onboarding.languagesLabel')}</label>
                <div className="flex flex-wrap gap-2">
                  {[
                    { code: 'en', label: 'English' },
                    { code: 'ta', label: 'தமிழ் (Tamil)' },
                    { code: 'hi', label: 'हिन्दी (Hindi)' },
                  ].map((lng) => (
                    <button
                      key={lng.code}
                      type="button"
                      onClick={() => toggleLanguage(lng.code)}
                      className={`px-3 py-1.5 rounded-xl border font-bold ${
                        languages.includes(lng.code)
                          ? 'bg-jjm-600 text-white border-jjm-600'
                          : 'bg-slate-50 dark:bg-slate-900 border-slate-200 dark:border-slate-700'
                      }`}
                    >
                      {lng.label}
                    </button>
                  ))}
                </div>
              </div>

              {/* Privacy Notice */}
              <div className="p-3.5 rounded-2xl bg-sky-50 dark:bg-sky-950/40 border border-sky-200 dark:border-sky-800 space-y-2">
                <div className="flex items-center space-x-2 font-black text-sky-900 dark:text-sky-200">
                  <Shield className="w-4 h-4 text-jjm-600" />
                  <span>{t('onboarding.privacyTitle')}</span>
                </div>
                <p className="text-[11px] text-sky-800 dark:text-sky-300 leading-relaxed">
                  {t('onboarding.privacyBody')}
                </p>
                <label className="flex items-center space-x-2 font-bold text-slate-800 dark:text-slate-100 cursor-pointer pt-1">
                  <input
                    type="checkbox"
                    checked={privacyAccepted}
                    onChange={(e) => setPrivacyAccepted(e.target.checked)}
                    data-testid="reg-privacy-checkbox"
                    className="rounded border-slate-300 text-jjm-600"
                  />
                  <span>{t('onboarding.privacyAgree')}</span>
                </label>
              </div>

              <div className="flex justify-between pt-2">
                <button
                  type="button"
                  onClick={() => setStep(2)}
                  className="px-4 py-2 rounded-xl border border-slate-200 dark:border-slate-700 font-bold inline-flex items-center space-x-1"
                >
                  <ArrowLeft className="w-3.5 h-3.5" />
                  <span>{t('onboarding.back')}</span>
                </button>
                <button
                  type="submit"
                  disabled={loading || !privacyAccepted}
                  data-testid="reg-submit-btn"
                  className="px-5 py-2.5 rounded-xl bg-emerald-600 hover:bg-emerald-700 text-white font-black disabled:opacity-40"
                >
                  {loading ? t('onboarding.submitting') : t('onboarding.submitReg')}
                </button>
              </div>
            </form>
          )}
        </div>
      </div>
    </div>
  );
}

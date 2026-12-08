import React, { useState } from 'react';
import { useTranslation } from 'react-i18next';
import { useAuth } from '../context/AuthContext';
import { useTheme } from '../context/ThemeContext';
import { speak, stopSpeaking } from '../utils/speech';
import { 
  Droplets, Volume2, VolumeX, Moon, Sun, UserCheck, ShieldCheck, 
  Globe, Menu, X, CheckCircle2, ChevronDown, Download, Shield, Building2
} from 'lucide-react';

export default function Navbar({ onOpenWeightConfig, onOpenGramSabhaModal, onOpenLoginModal, onOpenReportsModal, onOpenPrivacyModal, onOpenAdminGPs, onOpenRegisterGP }) {
  const { t, i18n } = useTranslation();
  const { user, demoUsers, loginAsRole, isOfficerOrAdmin, isHigherRole, activeGp, allowedGps, publicGps, switchActiveGp } = useAuth();
  const { darkMode, toggleTheme } = useTheme();
  const [roleModalOpen, setRoleModalOpen] = useState(false);
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);
  const [isSpeaking, setIsSpeaking] = useState(false);

  const gpChoices = allowedGps.length > 0 ? allowedGps : publicGps;
  const gpTitle = activeGp?.name || 'Karasangal Gram Panchayat';
  const gpSubtitle = `${gpTitle} (LGD ${activeGp?.lgd_code || '224150'}) • ${activeGp?.block_name || 'Kundrathur'}, ${activeGp?.district_name || 'Kancheepuram'}`;

  const handleOpenLogin = () => {
    if (onOpenLoginModal) {
      onOpenLoginModal();
    } else {
      setRoleModalOpen(true);
    }
  };

  const changeLanguage = (lng) => {
    i18n.changeLanguage(lng);
  };

  const handleReadAloudHeader = () => {
    if (isSpeaking) {
      stopSpeaking();
      setIsSpeaking(false);
    } else {
      const text = `${t('appName')}. ${t('tagline')}. ${t('pilotGP')}. ${t('transparencyNotice')}`;
      speak(text, i18n.language);
      setIsSpeaking(true);
      setTimeout(() => setIsSpeaking(false), 8000);
    }
  };

  const getRoleBadgeColor = (role) => {
    switch (role) {
      case 'panchayat_officer':
      case 'gp_officer':
        return 'bg-purple-100 text-purple-800 dark:bg-purple-900/40 dark:text-purple-300 border-purple-300';
      case 'block_officer':
        return 'bg-teal-100 text-teal-800 dark:bg-teal-900/40 dark:text-teal-300 border-teal-300';
      case 'district_officer':
        return 'bg-indigo-100 text-indigo-800 dark:bg-indigo-900/40 dark:text-indigo-300 border-indigo-300';
      case 'state_admin':
        return 'bg-cyan-100 text-cyan-800 dark:bg-cyan-900/40 dark:text-cyan-300 border-cyan-300';
      case 'admin':
      case 'super_admin':
        return 'bg-rose-100 text-rose-800 dark:bg-rose-900/40 dark:text-rose-300 border-rose-300';
      case 'field_worker':
        return 'bg-amber-100 text-amber-800 dark:bg-amber-900/40 dark:text-amber-300 border-amber-300';
      default:
        return 'bg-blue-100 text-blue-800 dark:bg-blue-900/40 dark:text-blue-300 border-blue-300';
    }
  };

  return (
    <header className="sticky top-0 z-40 bg-white/95 dark:bg-slate-900/95 backdrop-blur-md shadow-sm border-b border-slate-200 dark:border-slate-800">
      {/* Indian Tiranga Ribbon */}
      <div className="tiranga-strip w-full" />

      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
        <div className="flex items-center justify-between h-16 sm:h-20">
          
          {/* Logo & Panchayat Metadata */}
          <div className="flex items-center space-x-3">
            <div className="w-10 h-10 sm:w-12 sm:h-12 rounded-xl bg-gradient-to-br from-jjm-500 to-water-dark flex items-center justify-center shadow-md text-white">
              <Droplets className="w-6 h-6 sm:w-7 sm:h-7 animate-pulse" />
            </div>
            <div>
              <div className="flex items-center space-x-2">
                <span className="text-xl sm:text-2xl font-black tracking-tight bg-gradient-to-r from-jjm-700 via-water-dark to-jjm-600 dark:from-sky-400 dark:to-teal-300 bg-clip-text text-transparent">
                  {t('appName')}
                </span>
                <span className="hidden sm:inline-flex items-center px-2 py-0.5 rounded text-[11px] font-bold bg-amber-100 text-amber-900 dark:bg-amber-900/30 dark:text-amber-300 border border-amber-300">
                  PAI Theme 4
                </span>
              </div>
              <p className="text-xs font-medium text-slate-500 dark:text-slate-400 hidden sm:block">
                {gpSubtitle}
              </p>
            </div>
          </div>

          {/* Controls: GP Switcher, Audio Read-Aloud, Language, Role, Dark Mode */}
          <div className="flex items-center space-x-1 sm:space-x-2.5">
            {gpChoices.length > 1 && !isHigherRole && (
              <select
                data-testid="gp-switcher"
                aria-label="Switch Gram Panchayat"
                value={activeGp?.id || ''}
                onChange={(e) => switchActiveGp(Number(e.target.value))}
                className="max-w-[155px] sm:max-w-[200px] px-2.5 py-1.5 rounded-lg border border-sky-200 dark:border-sky-800 bg-sky-50 dark:bg-sky-950/40 text-xs font-bold text-jjm-800 dark:text-sky-200 truncate"
                title={allowedGps.length > 1 ? 'Switch Active Gram Panchayat Scope' : 'Browse Public GP Portals'}
              >
                {gpChoices.map((g) => (
                  <option key={g.id} value={g.id}>
                    {g.gp_code} — {g.name.replace(' Gram Panchayat', '')}
                  </option>
                ))}
              </select>
            )}

            {(user?.role === 'admin' || user?.role === 'super_admin') && onOpenAdminGPs && (
              <button
                data-testid="admin-gp-console-btn"
                onClick={onOpenAdminGPs}
                className="flex px-2.5 py-1.5 rounded-lg font-bold text-xs items-center space-x-1 bg-purple-50 hover:bg-purple-100 text-purple-800 dark:bg-purple-950/40 dark:text-purple-200 border border-purple-200 dark:border-purple-800"
                title="Manage Panchayats & User GP Access"
              >
                <Building2 className="w-3.5 h-3.5" />
                <span className="hidden md:inline">GPs</span>
              </button>
            )}

            {onOpenRegisterGP && (
              <button
                data-testid="navbar-register-gp-btn"
                onClick={onOpenRegisterGP}
                className="hidden md:flex px-2.5 py-1.5 rounded-lg font-bold text-xs items-center space-x-1 bg-teal-50 hover:bg-teal-100 text-teal-800 dark:bg-teal-950/40 dark:text-teal-200 border border-teal-200 dark:border-teal-800"
                title={t('onboarding.registerGpBtn')}
              >
                <Building2 className="w-3.5 h-3.5" />
                <span>{t('onboarding.registerGpBtn')}</span>
              </button>
            )}
            
            {/* Low Literacy Audio Read-Aloud Button */}
            <button
              onClick={handleReadAloudHeader}
              className={`hidden sm:flex p-2 sm:px-3 sm:py-2 rounded-lg font-medium text-xs sm:text-sm items-center space-x-1.5 transition-all shadow-sm ${
                isSpeaking 
                  ? 'bg-rose-600 text-white animate-pulse' 
                  : 'bg-jjm-50 hover:bg-jjm-100 text-jjm-700 dark:bg-slate-800 dark:text-sky-300 dark:hover:bg-slate-700'
              }`}
              title={isSpeaking ? t('stopSpeech') : t('readAloud')}
            >
              {isSpeaking ? <VolumeX className="w-4 h-4" /> : <Volume2 className="w-4 h-4" />}
              <span className="hidden md:inline font-semibold">
                {isSpeaking ? t('stopSpeech') : t('readAloud')}
              </span>
            </button>

            {/* Language Selector: EN / TA / HI */}
            <div className="flex items-center bg-slate-100 dark:bg-slate-800 p-1 rounded-lg border border-slate-200 dark:border-slate-700 text-xs font-bold">
              <button
                onClick={() => changeLanguage('en')}
                className={`px-2 py-1 rounded transition-colors ${
                  i18n.language === 'en'
                    ? 'bg-white dark:bg-slate-700 text-jjm-700 dark:text-sky-300 shadow-sm'
                    : 'text-slate-600 dark:text-slate-400 hover:text-slate-900'
                }`}
              >
                EN
              </button>
              <button
                onClick={() => changeLanguage('ta')}
                className={`px-2 py-1 rounded transition-colors ${
                  i18n.language === 'ta'
                    ? 'bg-white dark:bg-slate-700 text-jjm-700 dark:text-sky-300 shadow-sm'
                    : 'text-slate-600 dark:text-slate-400 hover:text-slate-900'
                }`}
              >
                தமிழ்
              </button>
              <button
                onClick={() => changeLanguage('hi')}
                className={`px-2 py-1 rounded transition-colors ${
                  i18n.language === 'hi'
                    ? 'bg-white dark:bg-slate-700 text-jjm-700 dark:text-sky-300 shadow-sm'
                    : 'text-slate-600 dark:text-slate-400 hover:text-slate-900'
                }`}
              >
                हिन्दी
              </button>
            </div>

            {/* Active User Role Badge & Switcher Modal Trigger */}
            <button
              onClick={handleOpenLogin}
              className={`flex items-center space-x-1.5 px-3 py-1.5 rounded-lg border text-xs sm:text-sm font-semibold transition-all hover:ring-2 hover:ring-sky-300 ${
                getRoleBadgeColor(user?.role)
              }`}
            >
              <UserCheck className="w-4 h-4" />
              <span className="hidden sm:inline">
                {t(`roles.${user?.role || 'resident'}`)}
              </span>
              <ChevronDown className="w-3.5 h-3.5" />
            </button>

            {/* Official Reports Modal Trigger */}
            <button
              onClick={onOpenReportsModal}
              className="hidden sm:flex p-2 sm:px-3 sm:py-2 rounded-lg font-semibold text-xs sm:text-sm items-center space-x-1.5 transition-all shadow-sm bg-emerald-50 hover:bg-emerald-100 text-emerald-700 dark:bg-emerald-950/40 dark:text-emerald-300 dark:hover:bg-emerald-900/50 border border-emerald-200 dark:border-emerald-800"
              title={t('nav.officialReports') || "Official Reports (PDF/Excel)"}
            >
              <Download className="w-4 h-4 text-emerald-600 dark:text-emerald-400" />
              <span className="hidden lg:inline">
                {t('nav.officialReports') || "Reports"}
              </span>
            </button>

            {/* Privacy Policy Trigger */}
            <button
              onClick={onOpenPrivacyModal}
              className="hidden sm:flex p-2 sm:px-2.5 sm:py-2 rounded-lg font-semibold text-xs items-center space-x-1 transition-all bg-slate-100 hover:bg-slate-200 text-slate-700 dark:bg-slate-800 dark:text-slate-300 dark:hover:bg-slate-700 border border-slate-200 dark:border-slate-700"
              title={t('nav.privacyNotice') || "Privacy Policy"}
            >
              <ShieldCheck className="w-4 h-4 text-jjm-600 dark:text-sky-400" />
              <span className="hidden xl:inline text-xs">
                {t('nav.privacyNotice') || "Privacy"}
              </span>
            </button>

            {/* Dark Mode Toggle */}
            <button
              data-testid="theme-toggle-btn"
              aria-label="Toggle Light/Dark Theme"
              onClick={toggleTheme}
              className="p-2 rounded-lg text-slate-600 hover:text-slate-900 dark:text-slate-300 dark:hover:text-white bg-slate-100 hover:bg-slate-200 dark:bg-slate-800 dark:hover:bg-slate-700 transition-colors"
              title="Toggle Light/Dark Theme"
            >
              {darkMode ? <Sun className="w-4 h-4 text-amber-400" /> : <Moon className="w-4 h-4" />}
            </button>
          </div>
        </div>
      </div>

      {/* Role Switching Modal */}
      {roleModalOpen && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-slate-900/60 backdrop-blur-sm">
          <div className="bg-white dark:bg-slate-800 rounded-2xl max-w-md w-full p-6 shadow-2xl border border-slate-200 dark:border-slate-700">
            <div className="flex items-center justify-between pb-3 border-b border-slate-100 dark:border-slate-700">
              <div className="flex items-center space-x-2">
                <ShieldCheck className="w-5 h-5 text-jjm-600 dark:text-sky-400" />
                <h3 className="text-lg font-bold text-slate-900 dark:text-white">
                  {t('switchRole')}
                </h3>
              </div>
              <button 
                onClick={() => setRoleModalOpen(false)}
                className="p-1 rounded-md text-slate-400 hover:text-slate-600 dark:hover:text-slate-200"
              >
                <X className="w-5 h-5" />
              </button>
            </div>

            <p className="text-xs text-slate-500 dark:text-slate-400 mt-2 mb-4">
              Explore how transparency and citizen privacy behave differently for villagers vs officers:
            </p>

            <div className="space-y-2.5">
              {demoUsers.map((u) => {
                const isActive = user?.role === u.role;
                return (
                  <button
                    key={u.role}
                    onClick={() => {
                      loginAsRole(u.role);
                      setRoleModalOpen(false);
                    }}
                    className={`w-full text-left p-3.5 rounded-xl border transition-all flex items-start space-x-3 ${
                      isActive 
                        ? 'border-jjm-600 bg-jjm-50/70 dark:bg-sky-950/30 ring-2 ring-jjm-500/20'
                        : 'border-slate-200 dark:border-slate-700 hover:bg-slate-50 dark:hover:bg-slate-700/50'
                    }`}
                  >
                    <div className="mt-0.5">
                      {isActive ? (
                        <CheckCircle2 className="w-5 h-5 text-jjm-600 dark:text-sky-400" />
                      ) : (
                        <div className="w-5 h-5 rounded-full border-2 border-slate-300 dark:border-slate-600" />
                      )}
                    </div>
                    <div>
                      <div className="flex items-center space-x-2">
                        <span className="font-bold text-sm text-slate-900 dark:text-white">
                          {t(`roles.${u.role}`)}
                        </span>
                        <span className="text-xs px-2 py-0.5 rounded font-mono bg-slate-200 dark:bg-slate-700 text-slate-700 dark:text-slate-300">
                          {u.name}
                        </span>
                      </div>
                      <p className="text-xs text-slate-500 dark:text-slate-400 mt-0.5">
                        {u.description}
                      </p>
                    </div>
                  </button>
                );
              })}
            </div>

            <div className="mt-5 pt-3 border-t border-slate-100 dark:border-slate-700 flex justify-end">
              <button
                onClick={() => setRoleModalOpen(false)}
                className="px-4 py-2 text-sm font-semibold text-slate-700 dark:text-slate-300 hover:bg-slate-100 dark:hover:bg-slate-700 rounded-lg"
              >
                Close
              </button>
            </div>
          </div>
        </div>
      )}
    </header>
  );
}

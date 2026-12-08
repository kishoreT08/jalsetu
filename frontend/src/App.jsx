import React, { useState, useEffect } from 'react';
import axios from 'axios';
import { useTranslation } from 'react-i18next';
import { useAuth } from './context/AuthContext';
import Navbar from './components/Navbar';
import ScorecardBanner from './components/ScorecardBanner';
import IndicatorCard from './components/IndicatorCard';
import IndicatorDetailModal from './components/IndicatorDetailModal';
import WeightConfigModal from './components/WeightConfigModal';
import LoginModal from './components/LoginModal';
import DataEntryModal from './components/DataEntryModal';
import EvidenceUploadModal from './components/EvidenceUploadModal';
import EvidenceGalleryView from './components/EvidenceGalleryView';
import PriorityGapsSection from './components/PriorityGapsSection';
import WaterMap from './components/WaterMap';
import HouseholdsView from './components/HouseholdsView';
import WaterTestingView from './components/WaterTestingView';
import WaterBudgetView from './components/WaterBudgetView';
import GrievanceView from './components/GrievanceView';
import AuditLogView from './components/AuditLogView';
import BillingDashboardView from './components/BillingDashboardView';
import GramSabhaReportModal from './components/GramSabhaReportModal';
import PublicDecisionTrackerView from './components/PublicDecisionTrackerView';
import TasksRemedialView from './components/TasksRemedialView';
import CreateTaskModal from './components/CreateTaskModal';
import CoverageGapView from './components/CoverageGapView';
import ReportsDownloadModal from './components/ReportsDownloadModal';
import PrivacyNoticeModal from './components/PrivacyNoticeModal';
import AIInsightsView from './components/AIInsightsView';
import AssistantPanel from './components/AssistantPanel';
import AdminGPModal from './components/AdminGPModal';
import PublicGPPage from './components/PublicGPPage';
import RollupDashboardView from './components/RollupDashboardView';
import GPRegistrationModal from './components/GPRegistrationModal';
import OnboardingWizardView from './components/OnboardingWizardView';
import SettingsAdminView from './components/SettingsAdminView';
import { 
  BarChart3, MapPin, Home, Wrench, FileSpreadsheet, Upload,
  AlertCircle, History, Sliders, Volume2, ListFilter, Camera, IndianRupee, Users, ListTodo, Droplets, Sparkles, Layers
} from 'lucide-react';

import { API_BASE } from './config';

export default function App() {
  const { t } = useTranslation();
  const { user, isOfficerOrAdmin, isHigherRole, isOversightUser, canEnterData, canUploadEvidence, activeGp, gpVersion, routeLgdCode } = useAuth();
  
  const [activeTab, setActiveTab] = useState('scorecard');
  const [scoreData, setScoreData] = useState(null);
  const [metrics, setMetrics] = useState([]);
  const [loading, setLoading] = useState(true);

  // Modals state
  const [selectedMetric, setSelectedMetric] = useState(null);
  const [weightModalOpen, setWeightModalOpen] = useState(false);
  const [reportModalOpen, setReportModalOpen] = useState(false);
  const [reportsDownloadModalOpen, setReportsDownloadModalOpen] = useState(false);
  const [privacyModalOpen, setPrivacyModalOpen] = useState(false);
  const [adminGpModalOpen, setAdminGpModalOpen] = useState(false);
  const [registerGpModalOpen, setRegisterGpModalOpen] = useState(false);
  const [loginModalOpen, setLoginModalOpen] = useState(false);
  const [dataEntryModalOpen, setDataEntryModalOpen] = useState(false);
  const [dataEntryMetric, setDataEntryMetric] = useState(null);
  const [evidenceModalOpen, setEvidenceModalOpen] = useState(false);
  const [evidenceMetric, setEvidenceMetric] = useState(null);
  const [createTaskModalOpen, setCreateTaskModalOpen] = useState(false);
  const [createTaskIndicator, setCreateTaskIndicator] = useState(null);
  const [assistantOpen, setAssistantOpen] = useState(false);
  const [assistantPrompt, setAssistantPrompt] = useState('');
  const [dataVersion, setDataVersion] = useState(0);

  const handleAskAI = (metric) => {
    const code = metric?.indicator_code || '';
    const name = metric?.indicator_name_en || '';
    setAssistantPrompt(`Explain indicator ${code} (${name}) and how to improve it.`);
    setAssistantOpen(true);
  };

  const fetchScoreAndMetrics = async () => {
    if (activeGp?.status && activeGp.status !== 'approved' && user?.role !== 'admin') {
      setLoading(false);
      return;
    }
    try {
      setLoading(true);
      const res = await axios.get(`${API_BASE}/indicators/score`);
      setScoreData(res.data);
      setMetrics(res.data.metrics || []);
    } catch (err) {
      console.error('Failed to load score data', err);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchScoreAndMetrics();
  }, [gpVersion, activeGp?.status]);

  useEffect(() => {
    if (isHigherRole) {
      setActiveTab('rollup');
    } else if (activeTab === 'rollup' && !isOversightUser) {
      setActiveTab('scorecard');
    }
  }, [user?.role, isHigherRole, isOversightUser]);

  const openDataEntry = (metric = null) => {
    setDataEntryMetric(metric);
    setDataEntryModalOpen(true);
  };

  const openEvidenceUpload = (metric = null) => {
    setEvidenceMetric(metric);
    setEvidenceModalOpen(true);
  };

  const navTabs = isHigherRole
    ? [
        { id: 'rollup', label: t('nav.rollup') || 'Roll-Up Dashboard', icon: Layers },
        ...((user?.role === 'state_admin' || user?.role === 'super_admin')
          ? [{ id: 'settings', label: t('nav.settings') || 'Settings & PAI Export', icon: Sliders }]
          : []),
        { id: 'scorecard', label: t('nav.scorecard'), icon: BarChart3 },
        { id: 'map', label: t('nav.map'), icon: MapPin },
        { id: 'meetings', label: t('nav.meetings') || 'Gram Sabha & Decisions', icon: Users },
        { id: 'audit', label: t('nav.audit'), icon: History },
      ]
    : [
        ...(isOversightUser ? [{ id: 'rollup', label: t('nav.rollup') || 'Roll-Up Dashboard', icon: Layers }] : []),
        ...(isOfficerOrAdmin ? [{ id: 'onboarding', label: t('nav.onboarding') || 'Onboarding & Import', icon: Upload }] : []),
        { id: 'scorecard', label: t('nav.scorecard'), icon: BarChart3 },
        { id: 'gaps', label: 'A/B/C Priority Gaps', icon: ListFilter },
        { id: 'insights', label: 'AI Insights & RWH', icon: Sparkles },
        { id: 'tasks', label: t('nav.tasks') || 'Remedial Tasks', icon: ListTodo },
        { id: 'evidence', label: 'Geotagged Evidence', icon: Camera },
        { id: 'map', label: t('nav.map'), icon: MapPin },
        { id: 'households', label: t('nav.households'), icon: Home },
        { id: 'supply', label: t('nav.supplyCoverage') || 'Supply & Coverage Gap', icon: Droplets },
        { id: 'billing', label: t('nav.billing'), icon: IndianRupee },
        { id: 'meetings', label: t('nav.meetings') || 'Gram Sabha & Decisions', icon: Users },
        { id: 'testing', label: t('nav.waterTesting'), icon: Wrench },
        { id: 'budget', label: t('nav.waterBudget'), icon: FileSpreadsheet },
        { id: 'grievance', label: t('nav.grievances'), icon: AlertCircle },
        ...(isOfficerOrAdmin ? [
          { id: 'settings', label: t('nav.settings') || 'Settings & PAI Export', icon: Sliders },
          { id: 'audit', label: t('nav.audit'), icon: History },
        ] : [])
      ];

  return (
    <div className="min-h-screen overflow-x-hidden bg-slate-50 dark:bg-slate-900 text-slate-900 dark:text-slate-100 font-sans transition-colors pb-20 sm:pb-8">
      {/* WCAG Skip Link */}
      <a 
        href="#main-content" 
        className="sr-only focus:not-sr-only focus:fixed focus:top-2 focus:left-2 focus:z-50 focus:px-4 focus:py-2 focus:bg-jjm-600 focus:text-white focus:rounded-xl focus:shadow-lg focus:outline-none font-bold text-sm"
      >
        Skip to main content
      </a>
      
      {/* Top Accessible Navbar */}
      <Navbar 
        onOpenWeightConfig={() => setWeightModalOpen(true)}
        onOpenGramSabhaModal={() => setReportModalOpen(true)}
        onOpenLoginModal={() => setLoginModalOpen(true)}
        onOpenReportsModal={() => setReportsDownloadModalOpen(true)}
        onOpenPrivacyModal={() => setPrivacyModalOpen(true)}
        onOpenAdminGPs={() => setAdminGpModalOpen(true)}
        onOpenRegisterGP={() => setRegisterGpModalOpen(true)}
      />

      {routeLgdCode ? (
        <main id="main-content">
          <PublicGPPage onOpenLogin={() => setLoginModalOpen(true)} />
        </main>
      ) : activeGp?.status === 'pending' && user?.role !== 'admin' ? (
        <main id="main-content" className="max-w-2xl mx-auto px-4 py-14">
          <div
            data-testid="pending-gp-banner"
            className="p-8 rounded-3xl bg-white dark:bg-slate-800 border-2 border-amber-300 dark:border-amber-700 shadow-xl text-center space-y-4"
          >
            <div className="w-14 h-14 mx-auto rounded-2xl bg-amber-100 text-amber-700 flex items-center justify-center">
              <AlertCircle className="w-8 h-8" />
            </div>
            <h1 className="text-2xl font-black text-slate-900 dark:text-white">
              {t('onboarding.pendingApprovalTitle')}
            </h1>
            <p className="text-sm text-slate-600 dark:text-slate-300">
              <strong>{activeGp.name}</strong> (LGD {activeGp.lgd_code}) — {t('onboarding.pendingApprovalDesc')}
            </p>
            <div className="flex justify-center gap-3 pt-2">
              <button
                type="button"
                onClick={() => window.location.reload()}
                className="px-4 py-2 rounded-xl bg-jjm-600 text-white text-xs font-bold"
              >
                {t('onboarding.checkStatusBtn')}
              </button>
              <button
                type="button"
                onClick={() => setLoginModalOpen(true)}
                className="px-4 py-2 rounded-xl border border-slate-300 dark:border-slate-600 text-xs font-bold"
              >
                {t('switchRole')}
              </button>
            </div>
          </div>
        </main>
      ) : (
      <main id="main-content" className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-6 sm:py-8">
        
        {/* Banner with Composite PAI Theme 4 Score & Quick Action Buttons */}
        {activeTab !== 'rollup' && (
          <ScorecardBanner
            scoreData={scoreData}
            onOpenWeights={() => setWeightModalOpen(true)}
            onOpenReport={() => setReportModalOpen(true)}
            onOpenOfficialReports={() => setReportsDownloadModalOpen(true)}
            onOpenDataEntry={() => openDataEntry(null)}
            onOpenEvidence={() => openEvidenceUpload(null)}
          />
        )}

        {/* Big Icon Navigation Bar for Low-Literacy & Usability */}
        <div className="flex items-center space-x-2 overflow-x-auto pb-4 mb-6 scrollbar-none border-b border-slate-200 dark:border-slate-800">
          {navTabs.map(tab => {
            const Icon = tab.icon;
            const isActive = activeTab === tab.id;
            return (
              <button
                key={tab.id}
                onClick={() => setActiveTab(tab.id)}
                className={`flex items-center space-x-2 px-4 py-3 rounded-2xl font-bold text-xs sm:text-sm whitespace-nowrap transition-all big-tap-button ${
                  isActive
                    ? 'bg-jjm-600 text-white shadow-md shadow-jjm-600/25 ring-2 ring-jjm-500'
                    : 'bg-white dark:bg-slate-800 text-slate-600 dark:text-slate-400 hover:bg-slate-100 dark:hover:bg-slate-700/60 border border-slate-200 dark:border-slate-700'
                }`}
              >
                <Icon className="w-4 h-4 shrink-0" />
                <span>{tab.label}</span>
              </button>
            );
          })}
        </div>

        {/* Tab Views */}
        {activeTab === 'rollup' && isOversightUser && (
          <RollupDashboardView key={`rollup_${user?.role}_${user?.scope_level}_${user?.scope_id}`} />
        )}

        {activeTab === 'onboarding' && isOfficerOrAdmin && !isHigherRole && (
          <OnboardingWizardView
            key={`onb_${activeGp?.id}_${gpVersion}`}
            onDataChanged={() => {
              fetchScoreAndMetrics();
              setDataVersion((v) => v + 1);
            }}
          />
        )}

        {activeTab === 'scorecard' && (
          <div className="space-y-8">
            <div className="flex items-center justify-between">
              <div>
                <h2 className="text-xl font-black text-slate-900 dark:text-white">
                  The 10 PAI Theme 4 Indicators (Water Sufficient Panchayat)
                </h2>
                <p className="text-xs text-slate-500 dark:text-slate-400 mt-0.5">
                  Tap any indicator card to inspect audit history, statutory benchmark, or record updates.
                </p>
              </div>

              {canEnterData && (
                <button
                  onClick={() => openDataEntry(null)}
                  className="hidden sm:inline-flex items-center space-x-1.5 px-3.5 py-2 rounded-xl bg-amber-500 hover:bg-amber-600 text-slate-900 font-bold text-xs shadow-md transition-all"
                >
                  <Wrench className="w-4 h-4" />
                  <span>Record Field Data</span>
                </button>
              )}
            </div>

            {loading ? (
              <div className="text-center py-16 text-slate-400">Loading indicators...</div>
            ) : (
              <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-5">
                {metrics.map(metric => (
                  <IndicatorCard
                    key={metric.id}
                    metric={metric}
                    onSelect={(m) => setSelectedMetric(m)}
                    onEnterData={(m) => openDataEntry(m)}
                    onUploadEvidence={(m) => openEvidenceUpload(m)}
                    onAskAI={(m) => handleAskAI(m)}
                  />
                ))}
              </div>
            )}

            {/* Inlined Priority Gaps Preview inside Scorecard */}
            <div className="pt-6 border-t border-slate-200 dark:border-slate-800">
              <PriorityGapsSection 
                metrics={metrics}
                onSelectIndicator={(m) => setSelectedMetric(m)}
                onOpenDataEntry={(m) => openDataEntry(m)}
                onOpenEvidence={(m) => openEvidenceUpload(m)}
              />
            </div>
          </div>
        )}

        {activeTab === 'gaps' && (
          <PriorityGapsSection 
            metrics={metrics}
            onSelectIndicator={(m) => setSelectedMetric(m)}
            onOpenDataEntry={(m) => openDataEntry(m)}
            onOpenEvidence={(m) => openEvidenceUpload(m)}
            onOpenCreateTask={(m) => {
              setCreateTaskIndicator(m);
              setCreateTaskModalOpen(true);
            }}
          />
        )}

        {activeTab === 'tasks' && (
          <TasksRemedialView 
            key={`tasks_${activeGp?.id}_${gpVersion}_${dataVersion}`}
            metrics={metrics}
            initialIndicator={createTaskIndicator}
          />
        )}

        {activeTab === 'insights' && (
          <AIInsightsView key={`insights_${activeGp?.id}_${gpVersion}_${dataVersion}`} onTasksChanged={fetchScoreAndMetrics} />
        )}

        {activeTab === 'evidence' && (
          <EvidenceGalleryView 
            key={`ev_${activeGp?.id}_${gpVersion}`}
            onOpenUpload={() => openEvidenceUpload(null)}
            onEvidenceVerified={fetchScoreAndMetrics}
          />
        )}

        {activeTab === 'map' && <WaterMap key={`map_${activeGp?.id}_${gpVersion}_${dataVersion}`} />}
        {activeTab === 'households' && <HouseholdsView key={`hh_${activeGp?.id}_${gpVersion}_${dataVersion}`} />}
        {activeTab === 'supply' && <CoverageGapView key={`cov_${activeGp?.id}_${gpVersion}_${dataVersion}`} />}
        {activeTab === 'billing' && <BillingDashboardView key={`bill_${activeGp?.id}_${gpVersion}`} />}
        {activeTab === 'meetings' && <PublicDecisionTrackerView key={`mtg_${activeGp?.id}_${gpVersion}`} />}
        {activeTab === 'testing' && <WaterTestingView key={`test_${activeGp?.id}_${gpVersion}`} onTestLogged={fetchScoreAndMetrics} />}
        {activeTab === 'budget' && <WaterBudgetView key={`bud_${activeGp?.id}_${gpVersion}`} />}
        {activeTab === 'grievance' && <GrievanceView key={`grv_${activeGp?.id}_${gpVersion}`} />}
        {activeTab === 'audit' && isOfficerOrAdmin && <AuditLogView key={`audit_${activeGp?.id}_${gpVersion}_${dataVersion}`} />}
        {activeTab === 'settings' && (isOfficerOrAdmin || user?.role === 'state_admin') && (
          <SettingsAdminView
            key={`settings_${activeGp?.id}_${gpVersion}_${user?.role}`}
            onSettingsUpdated={() => {
              fetchScoreAndMetrics();
              setDataVersion((v) => v + 1);
            }}
          />
        )}

      </main>
      )}

      {/* Indicator Detail & Verification Modal */}
      {selectedMetric && (
        <IndicatorDetailModal
          metric={selectedMetric}
          onClose={() => setSelectedMetric(null)}
          onMetricUpdated={() => {
            fetchScoreAndMetrics();
            setSelectedMetric(null);
          }}
          onOpenEvidenceUpload={(m) => {
            setSelectedMetric(null);
            openEvidenceUpload(m);
          }}
          onAskAI={(m) => handleAskAI(m)}
        />
      )}

      {/* Field Worker & Officer Indicator Data Entry Modal */}
      {dataEntryModalOpen && (
        <DataEntryModal
          initialMetric={dataEntryMetric}
          metrics={metrics}
          onClose={() => {
            setDataEntryModalOpen(false);
            setDataEntryMetric(null);
          }}
          onDataSaved={() => {
            fetchScoreAndMetrics();
            setDataEntryModalOpen(false);
            setDataEntryMetric(null);
          }}
          onOpenEvidenceUpload={(metric) => {
            setDataEntryModalOpen(false);
            openEvidenceUpload(metric);
          }}
        />
      )}

      {/* Geotagged Photo & Document Evidence Upload Modal */}
      {evidenceModalOpen && (
        <EvidenceUploadModal
          initialIndicator={evidenceMetric}
          metrics={metrics}
          onClose={() => {
            setEvidenceModalOpen(false);
            setEvidenceMetric(null);
          }}
          onEvidenceUploaded={() => {
            fetchScoreAndMetrics();
            setEvidenceModalOpen(false);
            setEvidenceMetric(null);
          }}
        />
      )}

      {/* 4-Role Switcher & JWT Credentials Login Modal */}
      {loginModalOpen && (
        <LoginModal
          onClose={() => setLoginModalOpen(false)}
        />
      )}

      {registerGpModalOpen && (
        <GPRegistrationModal
          onClose={() => setRegisterGpModalOpen(false)}
          onRegistered={() => setDataVersion((v) => v + 1)}
        />
      )}

      {/* Configurable Weights Modal */}
      {weightModalOpen && (
        <WeightConfigModal
          metrics={metrics}
          onClose={() => setWeightModalOpen(false)}
          onWeightsUpdated={fetchScoreAndMetrics}
        />
      )}

      {/* Gram Sabha Formal Resolution Summary Modal */}
      {reportModalOpen && (
        <GramSabhaReportModal
          onClose={() => setReportModalOpen(false)}
        />
      )}

      {/* Official Multi-Format (PDF & Excel) Statutory Reports Modal */}
      {reportsDownloadModalOpen && (
        <ReportsDownloadModal
          isOpen={reportsDownloadModalOpen}
          onClose={() => setReportsDownloadModalOpen(false)}
        />
      )}

      {/* DPDP Act 2023 Compliant Citizen Privacy Notice Modal */}
      {privacyModalOpen && (
        <PrivacyNoticeModal
          isOpen={privacyModalOpen}
          onClose={() => setPrivacyModalOpen(false)}
        />
      )}

      {/* Multi-GP Admin Management Console */}
      {adminGpModalOpen && (
        <AdminGPModal
          isOpen={adminGpModalOpen}
          onClose={() => setAdminGpModalOpen(false)}
        />
      )}

      {/* Remedial Task Creation Modal */}
      {createTaskModalOpen && (
        <CreateTaskModal
          isOpen={createTaskModalOpen}
          onClose={() => {
            setCreateTaskModalOpen(false);
            setCreateTaskIndicator(null);
          }}
          initialIndicator={createTaskIndicator}
          metrics={metrics}
          onTaskCreated={() => {
            fetchScoreAndMetrics();
            setActiveTab('tasks');
          }}
        />
      )}

      {/* Mobile-First Bottom Navigation Bar */}
      <nav className="sm:hidden fixed bottom-0 left-0 right-0 z-40 bg-white/95 dark:bg-slate-900/95 backdrop-blur-md border-t border-slate-200 dark:border-slate-800 shadow-lg px-2 py-2 flex items-center justify-around">
        <button
          onClick={() => setActiveTab('scorecard')}
          className={`flex flex-col items-center p-1 rounded-xl text-[10px] font-bold ${
            activeTab === 'scorecard' ? 'text-jjm-600 dark:text-sky-400' : 'text-slate-400'
          }`}
        >
          <BarChart3 className="w-5 h-5 mb-0.5" />
          <span>PAI Score</span>
        </button>

        <button
          onClick={() => setActiveTab('gaps')}
          className={`flex flex-col items-center p-1 rounded-xl text-[10px] font-bold ${
            activeTab === 'gaps' ? 'text-jjm-600 dark:text-sky-400' : 'text-slate-400'
          }`}
        >
          <ListFilter className="w-5 h-5 mb-0.5" />
          <span>A/B/C Gaps</span>
        </button>

        <button
          onClick={() => setActiveTab('evidence')}
          className={`flex flex-col items-center p-1 rounded-xl text-[10px] font-bold ${
            activeTab === 'evidence' ? 'text-jjm-600 dark:text-sky-400' : 'text-slate-400'
          }`}
        >
          <Camera className="w-5 h-5 mb-0.5" />
          <span>Evidence</span>
        </button>

        <button
          onClick={() => setActiveTab('billing')}
          className={`flex flex-col items-center p-1 rounded-xl text-[10px] font-bold ${
            activeTab === 'billing' ? 'text-jjm-600 dark:text-sky-400' : 'text-slate-400'
          }`}
        >
          <IndianRupee className="w-5 h-5 mb-0.5" />
          <span>Billing</span>
        </button>

        <button
          onClick={() => setActiveTab('map')}
          className={`flex flex-col items-center p-1 rounded-xl text-[10px] font-bold ${
            activeTab === 'map' ? 'text-jjm-600 dark:text-sky-400' : 'text-slate-400'
          }`}
        >
          <MapPin className="w-5 h-5 mb-0.5" />
          <span>GIS Map</span>
        </button>

        <button
          onClick={() => setActiveTab('grievance')}
          className={`flex flex-col items-center p-1 rounded-xl text-[10px] font-bold ${
            activeTab === 'grievance' ? 'text-jjm-600 dark:text-sky-400' : 'text-slate-400'
          }`}
        >
          <AlertCircle className="w-5 h-5 mb-0.5" />
          <span>Complaints</span>
        </button>
      </nav>

      {/* Footer */}
      <footer className="mt-16 py-8 border-t border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900/50 text-center text-xs text-slate-500">
        <div className="max-w-7xl mx-auto px-4 flex flex-col sm:flex-row items-center justify-between gap-4">
          <p>
            <strong>JalSetu</strong> • {activeGp?.name || 'Karasangal Gram Panchayat'} (LGD {activeGp?.lgd_code || '224150'}), {activeGp?.block_name || 'Kundrathur'} block, {activeGp?.district_name || 'Kancheepuram'}, {activeGp?.state_name || 'Tamil Nadu'}.
          </p>
          <div className="flex flex-wrap items-center justify-center gap-4 text-xs">
            <button
              onClick={() => setReportsDownloadModalOpen(true)}
              className="text-emerald-600 dark:text-emerald-400 hover:underline font-semibold"
            >
              📊 Statutory Reports (PDF & Excel)
            </button>
            <span>•</span>
            <button
              onClick={() => setPrivacyModalOpen(true)}
              className="text-jjm-600 dark:text-sky-400 hover:underline font-semibold"
            >
              🔒 Privacy Notice (DPDP 2023)
            </button>
            <span>•</span>
            <button
              onClick={() => setReportModalOpen(true)}
              className="text-purple-600 dark:text-purple-400 hover:underline font-semibold"
            >
              📜 Gram Sabha Resolution Summary
            </button>
          </div>
          <p className="flex items-center space-x-2">
            <span>Aligned with Jal Jeevan Mission & LSDG Theme 4</span>
            <span className="font-bold text-jjm-600 dark:text-sky-400">Har Ghar Jal</span>
          </p>
        </div>
      </footer>

      {/* Floating Phase 9C AI Assistant Button & Panel */}
      <AssistantPanel
        isOpen={assistantOpen}
        onOpen={() => setAssistantOpen(true)}
        onClose={() => setAssistantOpen(false)}
        preloadedPrompt={assistantPrompt}
        onClearPreloadedPrompt={() => setAssistantPrompt('')}
        onNavigateTab={(tab) => setActiveTab(tab)}
        onDataChanged={() => {
          setDataVersion((v) => v + 1);
          fetchScoreAndMetrics();
        }}
      />

    </div>
  );
}

import React, { useState, useEffect } from 'react';
import axios from 'axios';
import { useTranslation } from 'react-i18next';
import { useAuth } from '../context/AuthContext';
import { 
  IndianRupee, TrendingUp, AlertTriangle, CheckCircle2, 
  FileSpreadsheet, Sliders, Play, Send, Banknote, ShieldCheck, 
  Eye, EyeOff, Search, Filter, Download, ArrowUpRight, 
  Receipt, Users, Droplets, Calendar, RefreshCw
} from 'lucide-react';

import BillRunModal from './BillRunModal';
import RecordPaymentModal from './RecordPaymentModal';
import TariffConfigModal from './TariffConfigModal';
import PaymentReceiptModal from './PaymentReceiptModal';
import SendRemindersModal from './SendRemindersModal';

import { API_BASE } from '../config';

export default function BillingDashboardView() {
  const { t } = useTranslation();
  const { user, token, isOfficerOrAdmin, canEnterData, activeGp } = useAuth();

  const [summary, setSummary] = useState(null);
  const [defaulters, setDefaulters] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  // Filters for defaulters list
  const [selectedWard, setSelectedWard] = useState('all');
  const [minMonths, setMinMonths] = useState('');
  const [searchQuery, setSearchQuery] = useState('');

  // Modals state
  const [billRunOpen, setBillRunOpen] = useState(false);
  const [recordPaymentOpen, setRecordPaymentOpen] = useState(false);
  const [selectedBillForPayment, setSelectedBillForPayment] = useState(null);
  const [tariffConfigOpen, setTariffConfigOpen] = useState(false);
  const [receiptModalOpen, setReceiptModalOpen] = useState(false);
  const [activeReceipt, setActiveReceipt] = useState(null);
  const [reminderModalOpen, setReminderModalOpen] = useState(false);
  const [targetReminderHouse, setTargetReminderHouse] = useState(null);

  const fetchDashboardData = async () => {
    try {
      setLoading(true);
      setError('');
      const config = token ? { headers: { Authorization: `Bearer ${token}` } } : {};
      
      const summaryRes = await axios.get(`${API_BASE}/billing/dashboard`, config);
      setSummary(summaryRes.data);

      let defaulterUrl = `${API_BASE}/billing/defaulters?`;
      if (selectedWard !== 'all') defaulterUrl += `ward_no=${selectedWard}&`;
      if (minMonths) defaulterUrl += `min_months_overdue=${minMonths}&`;
      
      const defaulterRes = await axios.get(defaulterUrl, config);
      setDefaulters(defaulterRes.data);
    } catch (err) {
      console.error('Failed to load billing dashboard data', err);
      setError('Failed to load billing and revenue data. Please check connection.');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchDashboardData();
  }, [selectedWard, minMonths, token, user]);

  const handleExportCsv = (reportType = 'billing') => {
    const wardParam = selectedWard !== 'all' ? `&ward_no=${selectedWard}` : '';
    const tokenParam = token ? `&token=${token}` : '';
    const url = `${API_BASE}/billing/export-csv?report_type=${reportType}${wardParam}`;
    
    // Download directly via window
    const link = document.createElement('a');
    link.href = url;
    link.setAttribute('download', `${reportType}_report.csv`);
    document.body.appendChild(link);
    link.click();
    document.body.removeChild(link);
  };

  const handlePaymentSuccess = (receipt) => {
    setRecordPaymentOpen(false);
    setSelectedBillForPayment(null);
    setActiveReceipt(receipt);
    setReceiptModalOpen(true);
    fetchDashboardData();
  };

  const openPaymentForDefaulter = (d) => {
    // Construct lightweight bill object
    setSelectedBillForPayment({
      id: d.latest_bill_id,
      household_id: d.household_id,
      house_id: d.house_id,
      resident_name: d.resident_name,
      ward_no: d.ward_no,
      amount_due: d.total_billed,
      amount_paid: d.total_paid,
      balance_due: d.outstanding_balance,
      bill_number: d.latest_bill_number
    });
    setRecordPaymentOpen(true);
  };

  const openReminderForDefaulter = (d) => {
    setTargetReminderHouse(d);
    setReminderModalOpen(true);
  };

  const filteredDefaulters = defaulters.filter((d) => {
    const q = searchQuery.toLowerCase();
    return (
      d.house_id.toLowerCase().includes(q) ||
      d.resident_name.toLowerCase().includes(q) ||
      (d.latest_bill_number && d.latest_bill_number.toLowerCase().includes(q))
    );
  });

  return (
    <div className="space-y-6">
      
      {/* Privacy Principle Banner */}
      <div className={`p-4 sm:p-5 rounded-2xl border flex items-start space-x-3.5 ${
        isOfficerOrAdmin 
          ? 'bg-purple-50 dark:bg-purple-950/30 border-purple-200 dark:border-purple-800 text-purple-900 dark:text-purple-200' 
          : 'bg-sky-50 dark:bg-sky-950/30 border-sky-200 dark:border-sky-800 text-sky-900 dark:text-sky-200'
      }`}>
        <div className="mt-0.5 p-2 rounded-xl bg-white dark:bg-slate-800 shadow-sm shrink-0">
          {isOfficerOrAdmin ? <Eye className="w-5 h-5 text-purple-600" /> : <EyeOff className="w-5 h-5 text-sky-600" />}
        </div>
        <div className="flex-1">
          <div className="flex items-center space-x-2">
            <h4 className="font-black text-sm">
              {isOfficerOrAdmin ? "Panchayat Officer Revenue Console" : "Public Transparency Privacy Shield"}
            </h4>
            <span className="text-[10px] font-bold uppercase tracking-wider px-2 py-0.5 rounded-full bg-white/70 dark:bg-slate-800/80 border">
              {isOfficerOrAdmin ? "Names Visible" : "Names Masked"}
            </span>
          </div>
          <p className="text-xs mt-1 leading-relaxed opacity-90">
            {isOfficerOrAdmin 
              ? "Full resident names and collection details are unmasked for official revenue recovery, receipt issuance, and audit verification."
              : t('billing.privacyNotice')
            }
          </p>
        </div>
        <button
          onClick={fetchDashboardData}
          className="p-2 text-slate-500 hover:text-slate-800 dark:hover:text-slate-200 rounded-xl hover:bg-white/50 dark:hover:bg-slate-800/50 transition-colors"
          title="Refresh Data"
        >
          <RefreshCw className="w-4 h-4" />
        </button>
      </div>

      {/* Header & Quick Actions Bar */}
      <div className="flex flex-col sm:flex-row justify-between items-start sm:items-center gap-4 bg-white dark:bg-slate-800/70 p-5 rounded-3xl border border-slate-200 dark:border-slate-700 shadow-sm">
        <div>
          <h2 className="text-lg font-black text-slate-900 dark:text-white flex items-center space-x-2">
            <IndianRupee className="w-5 h-5 text-emerald-600 dark:text-emerald-400" />
            <span>{t('billing.title')}</span>
          </h2>
          <p className="text-xs text-slate-500 dark:text-slate-400 mt-0.5">
            {t('billing.subtitle')}
          </p>
        </div>

        {/* Action Buttons */}
        <div className="flex flex-wrap items-center gap-2 w-full sm:w-auto">
          {/* Record Payment Button */}
          <button
            onClick={() => {
              setSelectedBillForPayment(null);
              setRecordPaymentOpen(true);
            }}
            className="flex-1 sm:flex-none px-4 py-2.5 rounded-2xl text-xs font-bold text-white bg-emerald-600 hover:bg-emerald-700 shadow-md flex items-center justify-center space-x-1.5 transition-all"
          >
            <Banknote className="w-4 h-4" />
            <span>{t('billing.recordPayment')}</span>
          </button>

          {/* Bill Run Button (Officer / Admin) */}
          {isOfficerOrAdmin && (
            <button
              onClick={() => setBillRunOpen(true)}
              className="flex-1 sm:flex-none px-4 py-2.5 rounded-2xl text-xs font-bold text-white bg-jjm-600 hover:bg-jjm-700 shadow-md flex items-center justify-center space-x-1.5 transition-all"
            >
              <Play className="w-3.5 h-3.5 fill-current" />
              <span>{t('billing.runMonthlyBills')}</span>
            </button>
          )}

          {/* Tariff Config (Officer / Admin) */}
          {isOfficerOrAdmin && (
            <button
              onClick={() => setTariffConfigOpen(true)}
              className="px-3 py-2.5 rounded-2xl text-xs font-bold bg-slate-100 dark:bg-slate-700 hover:bg-slate-200 dark:hover:bg-slate-600 text-slate-700 dark:text-slate-200 flex items-center space-x-1.5 transition-colors"
              title="Configure Tariff Rate & Annual Supply Cost"
            >
              <Sliders className="w-4 h-4" />
              <span className="hidden md:inline">{t('billing.configureTariff')}</span>
            </button>
          )}

          {/* Send Reminders */}
          {canEnterData && (
            <button
              onClick={() => {
                setTargetReminderHouse(null);
                setReminderModalOpen(true);
              }}
              className="px-3 py-2.5 rounded-2xl text-xs font-bold bg-teal-50 dark:bg-teal-950/40 border border-teal-200 dark:border-teal-800 text-teal-700 dark:text-teal-300 hover:bg-teal-100 flex items-center space-x-1.5 transition-colors"
            >
              <Send className="w-3.5 h-3.5" />
              <span className="hidden md:inline">{t('billing.sendReminders')}</span>
            </button>
          )}

          {/* Export CSV Dropdown / Buttons */}
          <button
            onClick={() => handleExportCsv('defaulters')}
            className="px-3 py-2.5 rounded-2xl text-xs font-bold bg-slate-100 dark:bg-slate-700 hover:bg-slate-200 dark:hover:bg-slate-600 text-slate-700 dark:text-slate-200 flex items-center space-x-1.5 transition-colors"
            title="Download Defaulters CSV Register"
          >
            <Download className="w-4 h-4" />
            <span>CSV</span>
          </button>
        </div>
      </div>

      {/* KPI Summary Cards Grid */}
      {summary && (
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
          
          {/* Card 1: Billed vs Collected */}
          <div className="bg-white dark:bg-slate-800 p-5 rounded-3xl border border-slate-200 dark:border-slate-700 shadow-sm space-y-3">
            <div className="flex justify-between items-start">
              <span className="text-xs font-bold uppercase tracking-wider text-slate-500 dark:text-slate-400">
                {t('billing.billedVsCollected')}
              </span>
              <div className="p-2 rounded-xl bg-emerald-50 dark:bg-emerald-950/50 text-emerald-600">
                <IndianRupee className="w-4 h-4" />
              </div>
            </div>
            <div>
              <div className="flex items-baseline space-x-2">
                <span className="text-2xl font-black text-slate-900 dark:text-white">
                  ₹{Number(summary.total_collected_amount ?? summary.total_collected ?? 0).toLocaleString('en-IN')}
                </span>
                <span className="text-xs font-bold text-slate-500">
                  / ₹{Number(summary.total_billed_amount ?? summary.total_billed ?? 0).toLocaleString('en-IN')}
                </span>
              </div>
              
              {/* Progress Bar */}
              <div className="w-full bg-slate-100 dark:bg-slate-700 h-2 rounded-full mt-3 overflow-hidden">
                <div 
                  className="bg-emerald-500 h-full rounded-full transition-all duration-500"
                  style={{ width: `${Math.min(100, summary.collection_efficiency_pct)}%` }}
                ></div>
              </div>

              <div className="flex justify-between items-center text-[11px] font-bold mt-1.5">
                <span className="text-slate-500 dark:text-slate-400">{t('billing.collectionEfficiency')}</span>
                <span className="text-emerald-600 dark:text-emerald-400">{summary.collection_efficiency_pct}%</span>
              </div>
            </div>
          </div>

          {/* Card 2: Recovery against Annual Supply Cost */}
          <div className="bg-white dark:bg-slate-800 p-5 rounded-3xl border border-slate-200 dark:border-slate-700 shadow-sm space-y-3">
            <div className="flex justify-between items-start">
              <span className="text-xs font-bold uppercase tracking-wider text-slate-500 dark:text-slate-400">
                {t('billing.annualRecovery')}
              </span>
              <div className="p-2 rounded-xl bg-sky-50 dark:bg-sky-950/50 text-sky-600">
                <TrendingUp className="w-4 h-4" />
              </div>
            </div>
            <div>
              <div className="flex items-baseline space-x-2">
                <span className="text-2xl font-black text-sky-600 dark:text-sky-400">
                  {summary.recovery_against_annual_supply_cost_pct}%
                </span>
                <span className="text-[11px] text-slate-400">Cost Recovery</span>
              </div>
              
              <div className="w-full bg-slate-100 dark:bg-slate-700 h-2 rounded-full mt-3 overflow-hidden">
                <div 
                  className="bg-sky-500 h-full rounded-full transition-all duration-500"
                  style={{ width: `${Math.min(100, summary.recovery_against_annual_supply_cost_pct)}%` }}
                ></div>
              </div>

              <div className="flex justify-between items-center text-[11px] font-bold mt-1.5">
                <span className="text-slate-500 dark:text-slate-400">O&M Supply Cost</span>
                <span className="text-slate-700 dark:text-slate-300">₹{Number(summary.annual_supply_cost).toLocaleString('en-IN')}</span>
              </div>
            </div>
          </div>

          {/* Card 3: Total Outstanding Arrears */}
          <div className="bg-white dark:bg-slate-800 p-5 rounded-3xl border border-slate-200 dark:border-slate-700 shadow-sm space-y-3">
            <div className="flex justify-between items-start">
              <span className="text-xs font-bold uppercase tracking-wider text-slate-500 dark:text-slate-400">
                {t('billing.outstandingArrears')}
              </span>
              <div className="p-2 rounded-xl bg-amber-50 dark:bg-amber-950/50 text-amber-600">
                <AlertTriangle className="w-4 h-4" />
              </div>
            </div>
            <div>
              <div className="flex items-baseline space-x-2">
                <span className="text-2xl font-black text-amber-600 dark:text-amber-400">
                  ₹{Number(summary.total_outstanding_amount ?? summary.total_balance_due ?? 0).toLocaleString('en-IN')}
                </span>
              </div>
              <p className="text-[11px] text-slate-500 dark:text-slate-400 mt-2">
                Total outstanding uncollected dues across all wards
              </p>
            </div>
          </div>

          {/* Card 4: Connections & Defaulters Count */}
          <div className="bg-white dark:bg-slate-800 p-5 rounded-3xl border border-slate-200 dark:border-slate-700 shadow-sm space-y-3">
            <div className="flex justify-between items-start">
              <span className="text-xs font-bold uppercase tracking-wider text-slate-500 dark:text-slate-400">
                Connection Health
              </span>
              <div className="p-2 rounded-xl bg-purple-50 dark:bg-purple-950/50 text-purple-600">
                <Users className="w-4 h-4" />
              </div>
            </div>
            <div>
              <div className="flex items-baseline space-x-2">
                <span className="text-2xl font-black text-slate-900 dark:text-white">
                  {summary.defaulter_households_count}
                </span>
                <span className="text-xs font-bold text-slate-500">
                  / {summary.tap_connections_count ?? summary.total_tap_connections} Defaulters
                </span>
              </div>
              <div className="mt-2 text-[11px] flex justify-between font-bold">
                <span className="text-slate-500">Compliant Rate:</span>
                <span className="text-emerald-600">
                  {(summary.tap_connections_count ?? summary.total_tap_connections) > 0 
                    ? Math.round((((summary.tap_connections_count ?? summary.total_tap_connections) - summary.defaulter_households_count) / (summary.tap_connections_count ?? summary.total_tap_connections)) * 100)
                    : 100}%
                </span>
              </div>
            </div>
          </div>

        </div>
      )}

      {/* Monthly Billing & Collection Trends */}
      {summary && summary.monthly_trends && summary.monthly_trends.length > 0 && (
        <div className="bg-white dark:bg-slate-800 p-6 rounded-3xl border border-slate-200 dark:border-slate-700 shadow-sm space-y-4">
          <div className="flex justify-between items-center">
            <div>
              <h3 className="text-sm font-black text-slate-900 dark:text-white flex items-center space-x-2">
                <TrendingUp className="w-4 h-4 text-jjm-600" />
                <span>{t('billing.monthlyTrends')}</span>
              </h3>
              <p className="text-xs text-slate-500 dark:text-slate-400">
                Month-by-month demand generation vs realized revenue collections
              </p>
            </div>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
            {summary.monthly_trends.map((t, idx) => (
              <div key={idx} className="p-4 bg-slate-50 dark:bg-slate-800/60 rounded-2xl border border-slate-100 dark:border-slate-700/80 space-y-2">
                <div className="flex justify-between items-center">
                  <span className="font-bold text-xs text-slate-800 dark:text-slate-200">
                    {t.month_year}
                  </span>
                  <span className="text-[11px] font-bold px-2 py-0.5 rounded-full bg-emerald-100 dark:bg-emerald-950/60 text-emerald-700 dark:text-emerald-300">
                    {t.recovery_pct}% Collected
                  </span>
                </div>
                
                <div className="text-xs space-y-1 pt-1">
                  <div className="flex justify-between text-slate-500 dark:text-slate-400">
                    <span>Billed:</span>
                    <span className="font-semibold text-slate-800 dark:text-slate-200">₹{t.total_billed.toFixed(2)}</span>
                  </div>
                  <div className="flex justify-between text-slate-500 dark:text-slate-400">
                    <span>Collected:</span>
                    <span className="font-bold text-emerald-600 dark:text-emerald-400">₹{t.total_collected.toFixed(2)}</span>
                  </div>
                  <div className="flex justify-between text-slate-500 dark:text-slate-400">
                    <span>Outstanding:</span>
                    <span className="font-semibold text-amber-600 dark:text-amber-400">₹{t.total_balance.toFixed(2)}</span>
                  </div>
                </div>

                <div className="w-full bg-slate-200 dark:bg-slate-700 h-1.5 rounded-full overflow-hidden mt-2">
                  <div 
                    className="bg-emerald-500 h-full rounded-full" 
                    style={{ width: `${Math.min(100, t.recovery_pct)}%` }}
                  ></div>
                </div>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* Ward-wise Breakdown Table */}
      {summary && (summary.ward_summaries || summary.ward_summary) && (summary.ward_summaries || summary.ward_summary).length > 0 && (
        <div className="bg-white dark:bg-slate-800 rounded-3xl border border-slate-200 dark:border-slate-700 shadow-sm overflow-hidden">
          <div className="p-5 border-b border-slate-100 dark:border-slate-700">
            <h3 className="text-sm font-black text-slate-900 dark:text-white">
              {t('billing.wardBreakdown')}
            </h3>
            <p className="text-xs text-slate-500 dark:text-slate-400">
              Ward-level tap density, overdue accounts, and collection rate comparison
            </p>
          </div>

          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="bg-slate-50 dark:bg-slate-800/80 text-slate-400 uppercase font-bold tracking-wider text-[10px] border-b border-slate-200 dark:border-slate-700">
                <tr>
                  <th className="p-3.5 pl-5">Ward</th>
                  <th className="p-3.5">Tap Connections</th>
                  <th className="p-3.5">Defaulters Count</th>
                  <th className="p-3.5">Total Arrears (₹)</th>
                  <th className="p-3.5 pr-5">Ward Recovery %</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100 dark:divide-slate-700/60 font-medium">
                {(summary.ward_summaries || summary.ward_summary).map((w) => (
                  <tr key={w.ward_no} className="hover:bg-slate-50/80 dark:hover:bg-slate-800/50 transition-colors">
                    <td className="p-3.5 pl-5 font-bold text-slate-900 dark:text-white">
                      Ward {w.ward_no}
                    </td>
                    <td className="p-3.5 text-slate-700 dark:text-slate-300">
                      {w.tap_connections} taps
                    </td>
                    <td className="p-3.5 text-amber-600 dark:text-amber-400 font-bold">
                      {w.defaulters_count}
                    </td>
                    <td className="p-3.5 font-bold text-slate-900 dark:text-white">
                      ₹{Number(w.total_arrears ?? w.total_balance_due ?? 0).toFixed(2)}
                    </td>
                    <td className="p-3.5 pr-5">
                      <div className="flex items-center space-x-2">
                        <div className="w-16 bg-slate-200 dark:bg-slate-700 h-1.5 rounded-full overflow-hidden">
                          <div 
                            className="bg-emerald-500 h-full rounded-full" 
                            style={{ width: `${Math.min(100, w.recovery_rate_pct)}%` }}
                          ></div>
                        </div>
                        <span className="font-bold text-emerald-600 dark:text-emerald-400 text-xs">
                          {w.recovery_rate_pct}%
                        </span>
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {/* Defaulters & Outstanding Balances Register */}
      <div className="bg-white dark:bg-slate-800 rounded-3xl border border-slate-200 dark:border-slate-700 shadow-sm overflow-hidden space-y-4 p-5 sm:p-6">
        
        {/* Table Title & Action Bar */}
        <div className="flex flex-col md:flex-row md:items-center justify-between gap-4">
          <div>
            <h3 className="text-base font-black text-slate-900 dark:text-white flex items-center space-x-2">
              <AlertTriangle className="w-5 h-5 text-amber-500" />
              <span>{t('billing.defaultersList')}</span>
            </h3>
            <p className="text-xs text-slate-500 dark:text-slate-400">
              Households with outstanding unpaid bills in {activeGp?.name || 'Gram Panchayat'}
            </p>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <button
              onClick={() => handleExportCsv('defaulters')}
              className="px-3 py-2 text-xs font-bold text-slate-700 dark:text-slate-300 bg-slate-100 dark:bg-slate-700 hover:bg-slate-200 rounded-xl flex items-center space-x-1.5"
            >
              <Download className="w-3.5 h-3.5" />
              <span>Export Defaulters CSV</span>
            </button>
            <button
              onClick={() => handleExportCsv('billing')}
              className="px-3 py-2 text-xs font-bold text-slate-700 dark:text-slate-300 bg-slate-100 dark:bg-slate-700 hover:bg-slate-200 rounded-xl flex items-center space-x-1.5"
            >
              <Download className="w-3.5 h-3.5" />
              <span>Export Billing Register</span>
            </button>
          </div>
        </div>

        {/* Filter Controls */}
        <div className="flex flex-col sm:flex-row gap-3 pt-2">
          {/* Search Box */}
          <div className="relative flex-1">
            <Search className="w-4 h-4 absolute left-3 top-2.5 text-slate-400" />
            <input
              type="text"
              placeholder="Search by House ID or Resident..."
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
              className="w-full pl-9 pr-3 py-2 text-xs bg-slate-50 dark:bg-slate-800/80 border border-slate-200 dark:border-slate-700 rounded-xl focus:ring-2 focus:ring-emerald-500 focus:outline-none"
            />
          </div>

          {/* Ward Filter */}
          <select
            value={selectedWard}
            onChange={(e) => setSelectedWard(e.target.value)}
            className="px-3 py-2 text-xs bg-slate-50 dark:bg-slate-800 border border-slate-200 dark:border-slate-700 rounded-xl focus:ring-2 focus:ring-emerald-500 focus:outline-none text-slate-700 dark:text-slate-200"
          >
            <option value="all">All Wards</option>
            <option value="1">Ward 1</option>
            <option value="2">Ward 2</option>
            <option value="3">Ward 3</option>
            <option value="4">Ward 4</option>
          </select>

          {/* Overdue Months Filter */}
          <select
            value={minMonths}
            onChange={(e) => setMinMonths(e.target.value)}
            className="px-3 py-2 text-xs bg-slate-50 dark:bg-slate-800 border border-slate-200 dark:border-slate-700 rounded-xl focus:ring-2 focus:ring-emerald-500 focus:outline-none text-slate-700 dark:text-slate-200"
          >
            <option value="">Any Overdue</option>
            <option value="2">≥ 2 Months Overdue</option>
            <option value="3">≥ 3 Months Overdue</option>
          </select>
        </div>

        {/* Defaulter Rows */}
        <div className="overflow-x-auto -mx-5 sm:-mx-6 border-t border-slate-200 dark:border-slate-700">
          <table className="w-full text-left text-xs">
            <thead className="bg-slate-50 dark:bg-slate-800/80 text-slate-400 uppercase font-bold tracking-wider text-[10px] border-b border-slate-200 dark:border-slate-700">
              <tr>
                <th className="p-3.5 pl-6">{t('billing.houseId')}</th>
                <th className="p-3.5">{t('billing.residentName')}</th>
                <th className="p-3.5">{t('billing.ward')}</th>
                <th className="p-3.5">Unpaid Bills</th>
                <th className="p-3.5">Overdue</th>
                <th className="p-3.5">Total Billed</th>
                <th className="p-3.5">Paid</th>
                <th className="p-3.5">Balance Due</th>
                <th className="p-3.5 pr-6 text-right">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100 dark:divide-slate-700/60 font-medium">
              {filteredDefaulters.length === 0 ? (
                <tr>
                  <td colSpan="9" className="p-8 text-center text-slate-400">
                    No defaulter records match your search filter.
                  </td>
                </tr>
              ) : (
                filteredDefaulters.map((d) => (
                  <tr key={d.household_id} className="hover:bg-slate-50/80 dark:hover:bg-slate-800/50 transition-colors">
                    <td className="p-3.5 pl-6 font-mono font-bold text-slate-900 dark:text-white">
                      {d.house_id}
                    </td>
                    <td className="p-3.5 text-slate-800 dark:text-slate-200">
                      <div className="flex items-center space-x-1.5">
                        <span>{d.resident_name}</span>
                        {d.is_name_masked && (
                          <span className="text-[10px] text-sky-600 dark:text-sky-400" title="Masked for Villager Confidentiality">
                            🔒
                          </span>
                        )}
                      </div>
                    </td>
                    <td className="p-3.5 text-slate-600 dark:text-slate-400">
                      Ward {d.ward_no}
                    </td>
                    <td className="p-3.5 text-slate-700 dark:text-slate-300">
                      <span className="px-2 py-0.5 rounded-full bg-slate-100 dark:bg-slate-700 font-bold">
                        {d.unpaid_bills_count} bills
                      </span>
                    </td>
                    <td className="p-3.5">
                      <span className="font-bold text-amber-600 dark:text-amber-400">
                        {d.months_overdue} {d.months_overdue === 1 ? 'month' : 'months'}
                      </span>
                    </td>
                    <td className="p-3.5 text-slate-700 dark:text-slate-300">
                      ₹{d.total_billed.toFixed(2)}
                    </td>
                    <td className="p-3.5 text-emerald-600 dark:text-emerald-400 font-medium">
                      ₹{d.total_paid.toFixed(2)}
                    </td>
                    <td className="p-3.5 font-bold text-amber-600 dark:text-amber-400">
                      ₹{d.outstanding_balance.toFixed(2)}
                    </td>
                    <td className="p-3.5 pr-6 text-right space-x-1.5">
                      <button
                        onClick={() => openPaymentForDefaulter(d)}
                        className="px-2.5 py-1 text-xs font-bold text-white bg-emerald-600 hover:bg-emerald-700 rounded-lg shadow-sm transition-colors"
                      >
                        Collect
                      </button>
                      <button
                        onClick={() => openReminderForDefaulter(d)}
                        className="px-2 py-1 text-xs font-bold text-teal-700 dark:text-teal-300 bg-teal-50 dark:bg-teal-950/40 hover:bg-teal-100 rounded-lg border border-teal-200 dark:border-teal-800 transition-colors"
                        title="Send SMS/WhatsApp Reminder"
                      >
                        <Send className="w-3 h-3 inline" />
                      </button>
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
      </div>

      {/* MODALS */}
      {billRunOpen && (
        <BillRunModal
          onClose={() => {
            setBillRunOpen(false);
            fetchDashboardData();
          }}
          onBillRunCompleted={() => {
            fetchDashboardData();
          }}
        />
      )}

      {recordPaymentOpen && (
        <RecordPaymentModal
          initialBill={selectedBillForPayment}
          onClose={() => {
            setRecordPaymentOpen(false);
            setSelectedBillForPayment(null);
          }}
          onPaymentRecorded={handlePaymentSuccess}
        />
      )}

      {tariffConfigOpen && (
        <TariffConfigModal
          onClose={() => setTariffConfigOpen(false)}
          onTariffUpdated={() => {
            setTariffConfigOpen(false);
            fetchDashboardData();
          }}
        />
      )}

      {receiptModalOpen && activeReceipt && (
        <PaymentReceiptModal
          receipt={activeReceipt}
          onClose={() => {
            setReceiptModalOpen(false);
            setActiveReceipt(null);
          }}
        />
      )}

      {reminderModalOpen && (
        <SendRemindersModal
          targetHouse={targetReminderHouse}
          onClose={() => {
            setReminderModalOpen(false);
            setTargetReminderHouse(null);
          }}
          onRemindersSent={() => {
            fetchDashboardData();
          }}
        />
      )}

    </div>
  );
}

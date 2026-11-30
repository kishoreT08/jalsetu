import React, { useState, useEffect } from 'react';
import axios from 'axios';
import { useTranslation } from 'react-i18next';
import { useAuth } from '../context/AuthContext';
import { 
  X, CheckCircle2, AlertCircle, Banknote, CreditCard, 
  Search, ShieldCheck, ArrowRight, IndianRupee 
} from 'lucide-react';

const API_BASE = 'http://127.0.0.1:8000/api/v1';

export default function RecordPaymentModal({ initialBill, onClose, onPaymentRecorded }) {
  const { t } = useTranslation();
  const { token, user } = useAuth();

  const [unpaidBills, setUnpaidBills] = useState([]);
  const [selectedBillId, setSelectedBillId] = useState(initialBill ? (initialBill.id || initialBill.latest_bill_id || '') : '');
  const [selectedBill, setSelectedBill] = useState(initialBill || null);
  const [amountPaid, setAmountPaid] = useState(initialBill ? initialBill.balance_due : '');
  const [paymentMode, setPaymentMode] = useState('cash');
  const [upiReference, setUpiReference] = useState('');
  const [notes, setNotes] = useState('');
  const [loadingBills, setLoadingBills] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState('');
  const [filterQuery, setFilterQuery] = useState('');

  // Fetch unpaid bills if not passed or if bill ID is missing
  useEffect(() => {
    const fetchUnpaidBills = async () => {
      try {
        setLoadingBills(true);
        const config = token ? { headers: { Authorization: `Bearer ${token}` } } : {};
        const res = await axios.get(`${API_BASE}/billing/bills?status=unpaid`, config);
        const partialRes = await axios.get(`${API_BASE}/billing/bills?status=partially_paid`, config);
        const combined = [...res.data, ...partialRes.data];
        setUnpaidBills(combined);

        if (initialBill && !initialBill.id && !initialBill.latest_bill_id) {
          const match = combined.find(b => b.household_id === initialBill.household_id || b.house_id === initialBill.house_id);
          if (match) {
            setSelectedBillId(match.id);
            setSelectedBill(match);
            if (!amountPaid) setAmountPaid(match.balance_due);
          }
        } else if (!selectedBill && combined.length > 0) {
          const first = combined[0];
          setSelectedBillId(first.id);
          setSelectedBill(first);
          setAmountPaid(first.balance_due);
        }
      } catch (err) {
        console.error('Failed to load unpaid bills', err);
      } finally {
        setLoadingBills(false);
      }
    };

    fetchUnpaidBills();
  }, [initialBill, token]);

  const handleSelectBill = (billId) => {
    setSelectedBillId(billId);
    const found = unpaidBills.find(b => b.id === Number(billId));
    if (found) {
      setSelectedBill(found);
      setAmountPaid(found.balance_due);
    }
  };

  const filteredBills = unpaidBills.filter(b => 
    b.house_id?.toLowerCase().includes(filterQuery.toLowerCase()) ||
    b.bill_number?.toLowerCase().includes(filterQuery.toLowerCase()) ||
    b.resident_name?.toLowerCase().includes(filterQuery.toLowerCase())
  );

  const parsedAmount = parseFloat(amountPaid) || 0;
  const currentBalance = selectedBill ? selectedBill.balance_due : 0;
  const remainingBalanceAfter = Math.max(0, currentBalance - parsedAmount);
  const isPartial = parsedAmount < currentBalance && parsedAmount > 0;

  const handleSubmit = async (e) => {
    e.preventDefault();
    if (!selectedBillId) {
      setError('Please select a bill to record payment.');
      return;
    }
    if (parsedAmount <= 0) {
      setError('Payment amount must be greater than zero.');
      return;
    }
    if (parsedAmount > currentBalance) {
      setError(`Payment amount cannot exceed current balance due of ₹${currentBalance}.`);
      return;
    }
    if (paymentMode === 'upi' && !upiReference.trim()) {
      setError('Please enter the UPI Reference / Transaction ID for online audit verification.');
      return;
    }

    try {
      setSubmitting(true);
      setError('');
      const config = token ? { headers: { Authorization: `Bearer ${token}` } } : {};
      const payload = {
        bill_id: Number(selectedBillId),
        amount_paid: parsedAmount,
        payment_mode: paymentMode,
        upi_reference: paymentMode === 'upi' ? upiReference.trim() : null,
        notes: notes.trim() || undefined
      };

      const res = await axios.post(`${API_BASE}/billing/payments`, payload, config);
      const receiptRes = await axios.get(`${API_BASE}/billing/receipts/${res.data.receipt_number}`, config);
      onPaymentRecorded(receiptRes.data);
    } catch (err) {
      console.error('Failed to record payment', err);
      setError(err.response?.data?.detail || 'Failed to record payment. Please try again.');
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="fixed inset-0 z-50 overflow-y-auto bg-slate-900/60 backdrop-blur-sm flex items-center justify-center p-4">
      <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-3xl max-w-xl w-full overflow-hidden shadow-2xl animate-in fade-in zoom-in-95 duration-200">
        
        {/* Header */}
        <div className="p-6 border-b border-slate-100 dark:border-slate-800 flex justify-between items-center bg-gradient-to-r from-emerald-500/10 via-teal-500/10 to-transparent">
          <div className="flex items-center space-x-3">
            <div className="p-2.5 rounded-2xl bg-emerald-600 text-white shadow-md">
              <Banknote className="w-5 h-5" />
            </div>
            <div>
              <h3 className="text-base font-black text-slate-900 dark:text-white">
                {t('billing.recordPayment')}
              </h3>
              <p className="text-xs text-slate-500 dark:text-slate-400">
                Collect household water tariff and issue formal receipt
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

        {/* Error Alert */}
        {error && (
          <div className="m-6 mb-0 p-3 bg-red-50 dark:bg-red-950/40 border border-red-200 dark:border-red-800 rounded-2xl flex items-center space-x-2 text-red-700 dark:text-red-300 text-xs">
            <AlertCircle className="w-4 h-4 shrink-0" />
            <span>{error}</span>
          </div>
        )}

        <form onSubmit={handleSubmit} className="p-6 space-y-5">
          
          {/* Bill Selection */}
          {!initialBill && (
            <div>
              <label className="block text-xs font-bold uppercase tracking-wider text-slate-600 dark:text-slate-300 mb-2">
                Select Household Bill
              </label>
              
              {/* Filter */}
              <div className="relative mb-2">
                <Search className="w-4 h-4 absolute left-3 top-2.5 text-slate-400" />
                <input
                  type="text"
                  placeholder="Search by House ID, Bill No, or Resident..."
                  value={filterQuery}
                  onChange={(e) => setFilterQuery(e.target.value)}
                  className="w-full pl-9 pr-3 py-2 text-xs bg-slate-50 dark:bg-slate-800/80 border border-slate-200 dark:border-slate-700 rounded-xl focus:ring-2 focus:ring-emerald-500 focus:outline-none"
                />
              </div>

              <select
                value={selectedBillId}
                onChange={(e) => handleSelectBill(e.target.value)}
                className="w-full px-3 py-2.5 text-xs bg-slate-50 dark:bg-slate-800 border border-slate-200 dark:border-slate-700 rounded-xl focus:ring-2 focus:ring-emerald-500 focus:outline-none text-slate-900 dark:text-white"
              >
                {filteredBills.map((b) => (
                  <option key={b.id} value={b.id}>
                    {b.bill_number} — {b.house_id} ({b.resident_name}) | Due: ₹{b.balance_due} | {b.billing_month}/{b.billing_year}
                  </option>
                ))}
              </select>
            </div>
          )}

          {/* Selected Bill Summary Card */}
          {selectedBill && (
            <div className="p-4 bg-slate-50 dark:bg-slate-800/50 rounded-2xl border border-slate-200 dark:border-slate-700 space-y-2">
              <div className="flex justify-between items-start">
                <div>
                  <span className="text-[10px] font-bold uppercase tracking-wider text-slate-400 block">
                    House ID & Ward
                  </span>
                  <span className="font-mono font-black text-sm text-slate-900 dark:text-white">
                    {selectedBill.house_id}
                  </span>
                  <span className="text-xs text-slate-500 dark:text-slate-400 ml-2">
                    (Ward {selectedBill.ward_no})
                  </span>
                </div>
                <div className="text-right">
                  <span className="text-[10px] font-bold uppercase tracking-wider text-slate-400 block">
                    Bill Period
                  </span>
                  <span className="text-xs font-bold text-slate-700 dark:text-slate-300">
                    {selectedBill.billing_month}/{selectedBill.billing_year}
                  </span>
                </div>
              </div>

              <div className="pt-2 flex justify-between items-center text-xs border-t border-slate-200 dark:border-slate-700">
                <span className="text-slate-500 dark:text-slate-400">Resident:</span>
                <span className="font-medium text-slate-800 dark:text-slate-200">{selectedBill.resident_name}</span>
              </div>
              <div className="flex justify-between items-center text-xs">
                <span className="text-slate-500 dark:text-slate-400">Total Billed:</span>
                <span className="text-slate-800 dark:text-slate-200">₹{Number(selectedBill.amount_due).toFixed(2)}</span>
              </div>
              <div className="flex justify-between items-center text-xs font-bold">
                <span className="text-slate-700 dark:text-slate-300">Current Balance Due:</span>
                <span className="text-amber-600 dark:text-amber-400 font-mono text-sm">₹{Number(selectedBill.balance_due).toFixed(2)}</span>
              </div>
            </div>
          )}

          {/* Amount to Pay */}
          <div>
            <div className="flex justify-between items-center mb-1.5">
              <label className="text-xs font-bold uppercase tracking-wider text-slate-600 dark:text-slate-300">
                Payment Amount (₹)
              </label>
              {selectedBill && (
                <button
                  type="button"
                  onClick={() => setAmountPaid(selectedBill.balance_due)}
                  className="text-[11px] font-bold text-emerald-600 dark:text-emerald-400 hover:underline"
                >
                  Pay Full Balance (₹{selectedBill.balance_due})
                </button>
              )}
            </div>
            <div className="relative">
              <span className="absolute left-3.5 top-2.5 text-slate-400 font-bold">₹</span>
              <input
                type="number"
                step="0.01"
                min="1"
                max={currentBalance}
                value={amountPaid}
                onChange={(e) => setAmountPaid(e.target.value)}
                placeholder="Enter amount..."
                className="w-full pl-8 pr-3 py-2 text-sm font-bold bg-slate-50 dark:bg-slate-800 border border-slate-200 dark:border-slate-700 rounded-xl focus:ring-2 focus:ring-emerald-500 focus:outline-none text-slate-900 dark:text-white"
                required
              />
            </div>

            {/* Partial vs Full Indicator */}
            {selectedBill && parsedAmount > 0 && (
              <div className="mt-2 text-xs flex items-center justify-between">
                <span className={isPartial ? "text-amber-600 dark:text-amber-400 font-medium" : "text-emerald-600 dark:text-emerald-400 font-medium"}>
                  {isPartial ? "⚠️ Partial Payment" : "✓ Full Payment (Clears Bill)"}
                </span>
                <span className="text-slate-500 dark:text-slate-400">
                  Remaining after: <strong className="text-slate-800 dark:text-slate-200">₹{remainingBalanceAfter.toFixed(2)}</strong>
                </span>
              </div>
            )}
          </div>

          {/* Payment Mode (Cash / UPI) */}
          <div>
            <label className="block text-xs font-bold uppercase tracking-wider text-slate-600 dark:text-slate-300 mb-2">
              {t('billing.mode')}
            </label>
            <div className="grid grid-cols-2 gap-3">
              <button
                type="button"
                onClick={() => setPaymentMode('cash')}
                className={`p-3 rounded-2xl border text-xs font-bold flex items-center justify-center space-x-2 transition-all ${
                  paymentMode === 'cash'
                    ? 'border-emerald-600 bg-emerald-50 dark:bg-emerald-950/40 text-emerald-700 dark:text-emerald-300 shadow-sm'
                    : 'border-slate-200 dark:border-slate-700 hover:bg-slate-50 dark:hover:bg-slate-800 text-slate-700 dark:text-slate-300'
                }`}
              >
                <Banknote className="w-4 h-4" />
                <span>{t('billing.cash')}</span>
              </button>

              <button
                type="button"
                onClick={() => setPaymentMode('upi')}
                className={`p-3 rounded-2xl border text-xs font-bold flex items-center justify-center space-x-2 transition-all ${
                  paymentMode === 'upi'
                    ? 'border-emerald-600 bg-emerald-50 dark:bg-emerald-950/40 text-emerald-700 dark:text-emerald-300 shadow-sm'
                    : 'border-slate-200 dark:border-slate-700 hover:bg-slate-50 dark:hover:bg-slate-800 text-slate-700 dark:text-slate-300'
                }`}
              >
                <CreditCard className="w-4 h-4" />
                <span>{t('billing.upi')}</span>
              </button>
            </div>
          </div>

          {/* UPI Reference Field (Conditional) */}
          {paymentMode === 'upi' && (
            <div>
              <label className="block text-xs font-bold uppercase tracking-wider text-slate-600 dark:text-slate-300 mb-1.5">
                {t('billing.upiRef')} <span className="text-red-500">*</span>
              </label>
              <input
                type="text"
                placeholder="e.g. UPI/432109876543 or Ref ID"
                value={upiReference}
                onChange={(e) => setUpiReference(e.target.value)}
                className="w-full px-3 py-2 text-xs bg-slate-50 dark:bg-slate-800 border border-slate-200 dark:border-slate-700 rounded-xl focus:ring-2 focus:ring-emerald-500 focus:outline-none text-slate-900 dark:text-white"
                required
              />
            </div>
          )}

          {/* Collector / Notes */}
          <div>
            <label className="block text-xs font-bold uppercase tracking-wider text-slate-600 dark:text-slate-300 mb-1.5">
              Collector Notes / Remarks (Optional)
            </label>
            <input
              type="text"
              placeholder="e.g. Collected during Ward 2 morning camp"
              value={notes}
              onChange={(e) => setNotes(e.target.value)}
              className="w-full px-3 py-2 text-xs bg-slate-50 dark:bg-slate-800 border border-slate-200 dark:border-slate-700 rounded-xl focus:ring-2 focus:ring-emerald-500 focus:outline-none text-slate-900 dark:text-white"
            />
          </div>

          {/* Actions */}
          <div className="pt-3 border-t border-slate-100 dark:border-slate-800 flex justify-end space-x-3">
            <button
              type="button"
              onClick={onClose}
              disabled={submitting}
              className="px-4 py-2.5 rounded-xl font-bold text-xs bg-slate-100 dark:bg-slate-800 hover:bg-slate-200 dark:hover:bg-slate-700 text-slate-700 dark:text-slate-300 transition-colors"
            >
              Cancel
            </button>
            <button
              type="submit"
              disabled={submitting || !selectedBill}
              className="px-6 py-2.5 rounded-xl font-bold text-xs text-white bg-gradient-to-r from-emerald-600 to-teal-600 hover:from-emerald-700 hover:to-teal-700 shadow-md flex items-center space-x-2 transition-all disabled:opacity-50"
            >
              {submitting ? (
                <span>Recording...</span>
              ) : (
                <>
                  <CheckCircle2 className="w-4 h-4" />
                  <span>Submit & Generate Receipt</span>
                </>
              )}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}

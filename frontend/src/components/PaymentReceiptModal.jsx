import React from 'react';
import { useTranslation } from 'react-i18next';
import { CheckCircle2, Printer, X, Droplets, ShieldCheck, CreditCard, Banknote } from 'lucide-react';

export default function PaymentReceiptModal({ receipt, onClose }) {
  const { t } = useTranslation();

  if (!receipt) return null;

  const handlePrint = () => {
    window.print();
  };

  const formattedDate = receipt.payment_date 
    ? new Date(receipt.payment_date).toLocaleDateString('en-IN', {
        day: '2-digit',
        month: 'short',
        year: 'numeric',
        hour: '2-digit',
        minute: '2-digit'
      })
    : 'N/A';

  return (
    <div className="fixed inset-0 z-50 overflow-y-auto bg-slate-900/70 backdrop-blur-sm flex items-center justify-center p-4">
      <div 
        id="printable-receipt"
        className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-3xl max-w-lg w-full overflow-hidden shadow-2xl animate-in fade-in zoom-in-95 duration-200"
      >
        {/* Tricolor Tiranga Ribbon */}
        <div className="h-2 w-full flex">
          <div className="flex-1 bg-[#FF9933]"></div>
          <div className="flex-1 bg-white"></div>
          <div className="flex-1 bg-[#138808]"></div>
        </div>

        {/* Modal Top Actions */}
        <div className="p-4 sm:p-6 pb-2 flex justify-between items-start border-b border-slate-100 dark:border-slate-800 print:hidden">
          <div className="flex items-center space-x-2 text-jjm-600 dark:text-sky-400">
            <Droplets className="w-6 h-6" />
            <span className="font-black text-sm uppercase tracking-wider">JalSetu Receipt</span>
          </div>
          <div className="flex items-center space-x-2">
            <button
              onClick={handlePrint}
              className="px-3 py-1.5 text-xs font-bold text-slate-700 dark:text-slate-200 bg-slate-100 dark:bg-slate-800 hover:bg-slate-200 rounded-xl flex items-center space-x-1.5 transition-colors"
            >
              <Printer className="w-3.5 h-3.5" />
              <span>{t('billing.printReceipt')}</span>
            </button>
            <button
              onClick={onClose}
              className="p-1.5 text-slate-400 hover:text-slate-600 dark:hover:text-slate-200 rounded-full hover:bg-slate-100 dark:hover:bg-slate-800 transition-colors"
            >
              <X className="w-5 h-5" />
            </button>
          </div>
        </div>

        {/* Printable Receipt Body */}
        <div className="p-6 sm:p-8 space-y-6">
          {/* Official Letterhead */}
          <div className="text-center space-y-1">
            <p className="text-[11px] font-black uppercase tracking-widest text-[#FF9933]">
              Karasangal Gram Panchayat
            </p>
            <h3 className="text-lg font-black text-slate-900 dark:text-white">
              Village Water & Sanitation Committee (VWSC)
            </h3>
            <p className="text-xs text-slate-500 dark:text-slate-400">
              Kundrathur Block, Kancheepuram District, Tamil Nadu
            </p>
            <div className="inline-block mt-2 px-3 py-1 bg-emerald-50 dark:bg-emerald-950/40 border border-emerald-200 dark:border-emerald-800 rounded-full text-emerald-700 dark:text-emerald-300 text-xs font-bold">
              ✓ Household Water Charge Payment Receipt
            </div>
          </div>

          {/* Receipt Number & Date Banner */}
          <div className="bg-slate-50 dark:bg-slate-800/60 rounded-2xl p-4 border border-slate-200 dark:border-slate-700 flex flex-wrap justify-between items-center gap-2">
            <div>
              <span className="text-[10px] font-bold uppercase tracking-wider text-slate-400 block">
                {t('billing.receiptNo')}
              </span>
              <span className="font-mono font-black text-sm text-slate-900 dark:text-white">
                {receipt.receipt_number}
              </span>
            </div>
            <div className="text-right">
              <span className="text-[10px] font-bold uppercase tracking-wider text-slate-400 block">
                Date & Time
              </span>
              <span className="text-xs font-medium text-slate-700 dark:text-slate-300">
                {formattedDate}
              </span>
            </div>
          </div>

          {/* Household Details Grid */}
          <div className="grid grid-cols-2 gap-4 text-xs">
            <div className="p-3 bg-slate-50 dark:bg-slate-800/40 rounded-xl border border-slate-100 dark:border-slate-800">
              <span className="text-[10px] uppercase font-bold text-slate-400 block">{t('billing.houseId')}</span>
              <span className="font-mono font-black text-slate-900 dark:text-white text-sm">
                {receipt.house_id}
              </span>
            </div>
            <div className="p-3 bg-slate-50 dark:bg-slate-800/40 rounded-xl border border-slate-100 dark:border-slate-800">
              <span className="text-[10px] uppercase font-bold text-slate-400 block">{t('billing.ward')}</span>
              <span className="font-bold text-slate-900 dark:text-white">
                Ward {receipt.ward_no}
              </span>
            </div>
            <div className="p-3 bg-slate-50 dark:bg-slate-800/40 rounded-xl border border-slate-100 dark:border-slate-800">
              <span className="text-[10px] uppercase font-bold text-slate-400 block">{t('billing.residentName')}</span>
              <span className="font-bold text-slate-800 dark:text-slate-200">
                {receipt.resident_name}
              </span>
            </div>
            <div className="p-3 bg-slate-50 dark:bg-slate-800/40 rounded-xl border border-slate-100 dark:border-slate-800">
              <span className="text-[10px] uppercase font-bold text-slate-400 block">Billing Period</span>
              <span className="font-bold text-slate-800 dark:text-slate-200">
                {receipt.billing_period}
              </span>
            </div>
          </div>

          {/* Payment Amount & Breakdown */}
          <div className="border border-slate-200 dark:border-slate-700 rounded-2xl overflow-hidden">
            <div className="p-4 bg-gradient-to-r from-emerald-500 to-teal-600 text-white flex justify-between items-center">
              <div>
                <span className="text-[11px] uppercase tracking-wider font-bold block opacity-90">
                  {t('billing.amountPaid')}
                </span>
                <span className="text-2xl font-black">
                  ₹{Number(receipt.amount_paid).toFixed(2)}
                </span>
              </div>
              <div className="flex items-center space-x-1.5 px-3 py-1 bg-white/20 rounded-full text-xs font-bold">
                {receipt.payment_mode === 'upi' ? (
                  <>
                    <CreditCard className="w-4 h-4" />
                    <span>UPI Online</span>
                  </>
                ) : (
                  <>
                    <Banknote className="w-4 h-4" />
                    <span>Cash</span>
                  </>
                )}
              </div>
            </div>

            <div className="p-4 bg-slate-50 dark:bg-slate-800/50 space-y-2 text-xs">
              {receipt.payment_mode === 'upi' && receipt.upi_reference && (
                <div className="flex justify-between items-center pb-2 border-b border-slate-200 dark:border-slate-700">
                  <span className="text-slate-500 dark:text-slate-400">{t('billing.upiRef')}:</span>
                  <span className="font-mono font-bold text-slate-800 dark:text-slate-200">{receipt.upi_reference}</span>
                </div>
              )}
              <div className="flex justify-between items-center pb-2 border-b border-slate-200 dark:border-slate-700">
                <span className="text-slate-500 dark:text-slate-400">Bill Number:</span>
                <span className="font-mono text-slate-800 dark:text-slate-200">{receipt.bill_number}</span>
              </div>
              <div className="flex justify-between items-center pb-2 border-b border-slate-200 dark:border-slate-700">
                <span className="text-slate-500 dark:text-slate-400">Total Billed:</span>
                <span className="font-semibold text-slate-800 dark:text-slate-200">₹{Number(receipt.bill_amount_due ?? receipt.total_bill_amount ?? 0).toFixed(2)}</span>
              </div>
              <div className="flex justify-between items-center pt-1 font-bold">
                <span className="text-slate-700 dark:text-slate-300">{t('billing.balance')}:</span>
                <span className={(receipt.balance_remaining ?? receipt.balance_due ?? 0) > 0 ? "text-amber-600 dark:text-amber-400" : "text-emerald-600 dark:text-emerald-400"}>
                  ₹{Number(receipt.balance_remaining ?? receipt.balance_due ?? 0).toFixed(2)} {(receipt.balance_remaining ?? receipt.balance_due ?? 0) === 0 && "(Nil)"}
                </span>
              </div>
            </div>
          </div>

          {/* Signatures & Seal */}
          <div className="pt-4 flex justify-between items-end text-center text-[10px] text-slate-400 dark:text-slate-500">
            <div>
              <p className="font-mono text-slate-600 dark:text-slate-400">
                {receipt.payment_reference}
              </p>
              <p>System Generated Digital Receipt</p>
            </div>
            <div className="border-t border-slate-300 dark:border-slate-700 pt-1 w-36">
              <p className="font-bold text-slate-700 dark:text-slate-300">
                {receipt.collected_by_name || receipt.collected_by || "Panchayat Secretary"}
              </p>
              <p>Authorized Signature / Stamp</p>
            </div>
          </div>
        </div>

        {/* Modal Bottom Button */}
        <div className="p-4 bg-slate-50 dark:bg-slate-800/80 border-t border-slate-100 dark:border-slate-800 flex justify-end space-x-3 print:hidden">
          <button
            type="button"
            onClick={onClose}
            className="w-full sm:w-auto px-5 py-2.5 rounded-xl font-bold text-xs bg-slate-200 dark:bg-slate-700 hover:bg-slate-300 dark:hover:bg-slate-600 text-slate-700 dark:text-slate-200 transition-colors"
          >
            {t('billing.close')}
          </button>
        </div>
      </div>
    </div>
  );
}

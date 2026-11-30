import React, { useState, useEffect } from 'react';
import axios from 'axios';
import { useTranslation } from 'react-i18next';
import { X, Printer, Download, Award, CheckCircle2, ShieldCheck } from 'lucide-react';

const API_BASE = 'http://127.0.0.1:8000/api/v1';

export default function GramSabhaReportModal({ onClose }) {
  const { t, i18n } = useTranslation();
  const [report, setReport] = useState(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    const fetchReport = async () => {
      try {
        setLoading(true);
        const res = await axios.get(`${API_BASE}/reports/gram-sabha-summary?gp_id=1`);
        setReport(res.data);
      } catch (err) {
        console.error('Failed to load Gram Sabha report', err);
      } finally {
        setLoading(false);
      }
    };
    fetchReport();
  }, []);

  const handlePrint = () => {
    window.print();
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-slate-900/60 backdrop-blur-sm overflow-y-auto">
      <div className="bg-white dark:bg-slate-800 rounded-3xl max-w-3xl w-full p-6 sm:p-8 shadow-2xl border border-slate-200 dark:border-slate-700 my-8">
        
        <div className="flex items-start justify-between pb-4 border-b border-slate-100 dark:border-slate-700 print:hidden">
          <div className="flex items-center space-x-2 text-jjm-600 dark:text-sky-400">
            <Award className="w-5 h-5" />
            <h2 className="text-lg font-bold text-slate-900 dark:text-white">
              Official Gram Sabha PAI Theme 4 Resolution Summary
            </h2>
          </div>
          <div className="flex items-center space-x-2">
            <button
              onClick={handlePrint}
              className="px-3 py-1.5 rounded-xl bg-jjm-50 hover:bg-jjm-100 text-jjm-700 dark:bg-slate-700 dark:text-sky-300 text-xs font-bold flex items-center space-x-1"
            >
              <Printer className="w-4 h-4" />
              <span>Print / Export PDF</span>
            </button>
            <button
              onClick={onClose}
              className="p-1.5 rounded-lg text-slate-400 hover:text-slate-600 dark:hover:text-slate-200"
            >
              <X className="w-5 h-5" />
            </button>
          </div>
        </div>

        {loading ? (
          <div className="text-center py-12 text-slate-400">Generating report...</div>
        ) : !report ? (
          <div className="text-center py-12 text-rose-500">Failed to generate report.</div>
        ) : (
          <div className="mt-4 space-y-6 print:m-0 text-slate-800 dark:text-slate-200">
            
            {/* Header Document Style */}
            <div className="text-center pb-4 border-b border-slate-200 dark:border-slate-700">
              <div className="w-12 h-12 mx-auto rounded-full bg-jjm-100 text-jjm-800 flex items-center justify-center mb-2 font-bold text-lg">
                🇮🇳
              </div>
              <h1 className="text-xl sm:text-2xl font-black text-slate-900 dark:text-white">
                {report.panchayat_name}
              </h1>
              <p className="text-xs font-semibold text-slate-500 mt-0.5">
                {report.block} Block • {report.district} District • {report.state}
              </p>
              <div className="inline-block mt-3 px-4 py-1.5 rounded-full bg-sky-50 dark:bg-sky-950/40 border border-sky-200 text-sky-800 dark:text-sky-300 font-bold text-xs">
                {report.theme}
              </div>
            </div>

            {/* Score & Rating Banner */}
            <div className="p-4 rounded-2xl bg-slate-50 dark:bg-slate-900/50 border border-slate-200 dark:border-slate-700 flex items-center justify-between">
              <div>
                <span className="text-xs text-slate-500">Official PAI Theme 4 Score</span>
                <p className="text-2xl font-black text-jjm-700 dark:text-sky-400 mt-0.5">
                  {report.composite_score} / 100
                </p>
              </div>
              <div className="text-right">
                <span className="text-xs text-slate-500">Designated Tier</span>
                <p className="text-sm font-bold text-slate-900 dark:text-white mt-0.5">
                  {report.tier_label}
                </p>
              </div>
            </div>

            {/* 10 Indicators Status Table */}
            <div className="overflow-x-auto">
              <table className="w-full text-left text-xs border border-slate-200 dark:border-slate-700">
                <thead className="bg-slate-100 dark:bg-slate-700/60 font-bold uppercase text-slate-600 dark:text-slate-300">
                  <tr>
                    <th className="p-2 border">#</th>
                    <th className="p-2 border">Indicator</th>
                    <th className="p-2 border">Actual Value</th>
                    <th className="p-2 border">Achievement</th>
                    <th className="p-2 border">Remarks</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-200 dark:divide-slate-700 font-medium">
                  {report.indicators.map((ind, idx) => (
                    <tr key={idx}>
                      <td className="p-2 border font-bold text-center">{ind.indicator_number}</td>
                      <td className="p-2 border">{ind.title}</td>
                      <td className="p-2 border font-mono font-bold">{ind.raw_value}</td>
                      <td className="p-2 border font-bold text-emerald-600">{ind.achievement_percentage}</td>
                      <td className="p-2 border text-[11px] text-slate-500">{ind.remarks}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>

            {/* Formal Gram Sabha Resolution */}
            <div className="p-4 rounded-2xl bg-amber-50 dark:bg-amber-950/20 border border-amber-200 dark:border-amber-800 text-xs text-amber-900 dark:text-amber-200 space-y-2">
              <p className="font-bold uppercase tracking-wider">
                Gram Sabha Resolution Draft (தீர்மானம்):
              </p>
              <p className="leading-relaxed">
                "The Gram Sabha of Karasangal Gram Panchayat, meeting on this day, having reviewed the 10 PAI Theme 4 indicators under the Localisation of Sustainable Development Goals (LSDG), hereby records an overall composite score of <strong>{report.composite_score}% ({report.tier_label})</strong>. The Panchayat resolves to achieve 100% functional tap connection certification (Har Ghar Jal) and complete desiltation of minor water bodies by the next quarter."
              </p>
            </div>

            {/* Signatures */}
            <div className="grid grid-cols-2 pt-6 text-center text-xs font-bold text-slate-600 dark:text-slate-400">
              <div>
                <div className="border-t border-slate-300 dark:border-slate-600 w-40 mx-auto pt-2">
                  Panchayat President
                </div>
              </div>
              <div>
                <div className="border-t border-slate-300 dark:border-slate-600 w-40 mx-auto pt-2">
                  Panchayat Secretary (Karpagam)
                </div>
              </div>
            </div>

          </div>
        )}

      </div>
    </div>
  );
}

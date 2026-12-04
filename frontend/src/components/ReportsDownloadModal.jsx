import React, { useState } from 'react';
import { useTranslation } from 'react-i18next';
import { useAuth } from '../context/AuthContext';
import { 
  FileSpreadsheet, FileText, Download, X, CheckCircle2, 
  BarChart3, IndianRupee, Users, CheckSquare, Loader2
} from 'lucide-react';

import { API_BASE } from '../config';

export default function ReportsDownloadModal({ isOpen, onClose }) {
  const { t, i18n } = useTranslation();
  const { token, activeGp } = useAuth();
  const [downloading, setDownloading] = useState({});

  if (!isOpen) return null;

  const isTamil = i18n.language === 'ta';
  const isHindi = i18n.language === 'hi';
  const gpSlug = (activeGp?.gp_code || 'GP').toUpperCase();

  const reports = [
    {
      id: 'indicators',
      icon: BarChart3,
      color: 'sky',
      title: isTamil ? "PAI தீம் 4 குறியீடுகள் அறிக்கை" : isHindi ? "पीएआई थीम 4 संकेतक सारांश" : "PAI Theme 4 Annual Indicator Summary",
      desc: isTamil 
        ? "தேசிய போர்ட்டலில் பதிவு செய்வதற்கான 10 அதிகாரப்பூர்வ PAI குறியீடுகள், மதிப்பெண்கள் மற்றும் இடைவெளிகள்."
        : isHindi
        ? "राष्ट्रीय पंचायत पोर्टल प्रविष्टि हेतु 10 आधिकारिक संकेतकों के स्कोर और अंतराल का वार्षिक सारांश।"
        : "Complete 10-indicator scorecards, RAG status, target baselines, and A/B/C priority gaps for annual PAI portal upload.",
      pdfUrl: `${API_BASE}/reports/indicators/pdf`,
      excelUrl: `${API_BASE}/reports/indicators/excel`,
      filenamePdf: `PAI_Theme4_${gpSlug}_Annual_Report.pdf`,
      filenameExcel: `PAI_Theme4_${gpSlug}_Annual_Report.xlsx`,
    },
    {
      id: 'bills-recovery',
      icon: IndianRupee,
      color: 'emerald',
      title: isTamil ? "குடிநீர் கட்டணம் & வசூல் அறிக்கை" : isHindi ? "जल प्रभार बिलिंग एवं वसूली रिपोर्ट" : "Water Tariff Billing & Recovery Audit",
      desc: isTamil
        ? "வருடாந்திர விநியோக செலவு மீட்பு விகிதம், வார்டு வாரியான வசூல் மற்றும் நிலுவைத் தொகை பட்டியல்."
        : isHindi
        ? "वार्षिक आपूर्ति लागत के विरुद्ध वसूली दर (%), वार्ड-वार राजस्व और बकाया राशि का पूर्ण विवरण।"
        : "Recovery % against annual supply cost, ward-level collection analytics, and top defaulter lists with PII masking.",
      pdfUrl: `${API_BASE}/reports/bills-recovery/pdf`,
      excelUrl: `${API_BASE}/reports/bills-recovery/excel`,
      filenamePdf: `Water_Billing_Recovery_Audit_${gpSlug}.pdf`,
      filenameExcel: `Water_Billing_Recovery_Audit_${gpSlug}.xlsx`,
    },
    {
      id: 'gram-sabha-decisions',
      icon: Users,
      color: 'purple',
      title: isTamil ? "கிராம சபை தீர்மானங்கள் & நடவடிக்கைகள்" : isHindi ? "ग्राम सभा निर्णय एवं कार्य योजना" : "Gram Sabha Decisions & Action Pipeline",
      desc: isTamil
        ? "அனைத்து 10 குறியீடுகளுக்கான விவாதங்கள், தீர்மானங்கள், பொறுப்பாளர்கள், காலக்கெடு மற்றும் முந்தைய கூட்ட தொடர்ச்சி."
        : isHindi
        ? "सभी 10 संकेतकों से जुड़े ग्राम सभा संकल्प, उत्तरदायी व्यक्ति, समय सीमा एवं लंबित निर्णयों का विवरण।"
        : "10-indicator agenda coverage, assigned officials, statutory deadlines, pipeline statuses, and carried-forward items.",
      pdfUrl: `${API_BASE}/reports/gram-sabha-decisions/pdf`,
      excelUrl: `${API_BASE}/reports/gram-sabha-decisions/excel`,
      filenamePdf: `Gram_Sabha_Decisions_Audit_${gpSlug}.pdf`,
      filenameExcel: `Gram_Sabha_Decisions_Audit_${gpSlug}.xlsx`,
    },
    {
      id: 'task-closure',
      icon: CheckSquare,
      color: 'blue',
      title: isTamil ? "பணிகள் நிறைவு & புவிக்குறியீட்டு தணிக்கை" : isHindi ? "सुधारात्मक कार्य पूर्णता और भू-टैग ऑडिट" : "Remedial Tasks & Proof Closure Audit",
      desc: isTamil
        ? "குறியீட்டு இடைவெளி சரிசெய்தல் பணிகள், களப் புகைப்படங்கள், ஜிபிஎஸ் இருப்பிடம் மற்றும் அலுவலர் ஒப்புதல் சான்றுகள்."
        : isHindi
        ? "कार्यों की पूर्णता, कार्य के बाद के जियोटैग्ड फोटो साक्ष्य, जीपीएस निर्देशांक और अधिकारी अनुमोदन रिकॉर्ड।"
        : "Remedial gap closures, after-work geotagged photographic proof, GPS timestamps, and officer approval audit trail.",
      pdfUrl: `${API_BASE}/reports/task-closure/pdf`,
      excelUrl: `${API_BASE}/reports/task-closure/excel`,
      filenamePdf: `Task_Closure_Evidence_Audit_${gpSlug}.pdf`,
      filenameExcel: `Task_Closure_Evidence_Audit_${gpSlug}.xlsx`,
    }
  ];

  const handleDownload = async (url, defaultFilename, key) => {
    try {
      setDownloading(prev => ({ ...prev, [key]: true }));
      const headers = token ? { Authorization: `Bearer ${token}` } : {};
      
      const response = await fetch(url, { headers });
      if (!response.ok) throw new Error('Download failed');

      const blob = await response.blob();
      const downloadUrl = window.URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = downloadUrl;
      a.download = defaultFilename;
      document.body.appendChild(a);
      a.click();
      a.remove();
      window.URL.revokeObjectURL(downloadUrl);
    } catch (err) {
      console.error("Export download error:", err);
      // Fallback direct link
      window.open(url, '_blank');
    } finally {
      setDownloading(prev => ({ ...prev, [key]: false }));
    }
  };

  return (
    <div 
      className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-slate-900/60 backdrop-blur-sm overflow-y-auto"
      role="dialog"
      aria-modal="true"
      aria-labelledby="reports-modal-title"
    >
      <div className="bg-white dark:bg-slate-800 rounded-3xl max-w-3xl w-full p-6 sm:p-8 shadow-2xl border border-slate-200 dark:border-slate-700 my-8 animate-in fade-in zoom-in-95 duration-200">
        
        {/* Header */}
        <div className="flex items-start justify-between pb-4 border-b border-slate-100 dark:border-slate-700">
          <div className="flex items-center space-x-3 text-jjm-600 dark:text-sky-400">
            <div className="p-2.5 rounded-2xl bg-jjm-50 dark:bg-sky-950/60 text-jjm-600 dark:text-sky-400">
              <Download className="w-6 h-6" />
            </div>
            <div>
              <h2 id="reports-modal-title" className="text-lg sm:text-xl font-bold text-slate-900 dark:text-white">
                {isTamil ? "அதிகாரப்பூர்வ தணிக்கை மற்றும் தரவு அறிக்கைகள்" : isHindi ? "आधिकारिक ऑडिट और डेटा रिपोर्ट डाउनलोड" : "Official Audit & Statutory Reports"}
              </h2>
              <p className="text-xs text-slate-500 dark:text-slate-400">
                Karasangal Gram Panchayat (LGD: 224150) • Excel & PDF Formats
              </p>
            </div>
          </div>
          <button
            onClick={onClose}
            aria-label="Close reports modal"
            className="p-2 rounded-xl text-slate-400 hover:text-slate-600 dark:hover:text-slate-200 hover:bg-slate-100 dark:hover:bg-slate-700 transition"
          >
            <X className="w-5 h-5" />
          </button>
        </div>

        {/* Reports List */}
        <div className="mt-6 space-y-4 max-h-[62vh] overflow-y-auto pr-1">
          {reports.map((rep) => {
            const Icon = rep.icon;
            const isPdfLoading = downloading[`${rep.id}_pdf`];
            const isExcelLoading = downloading[`${rep.id}_excel`];

            return (
              <div 
                key={rep.id}
                className="p-4 sm:p-5 rounded-2xl bg-slate-50 dark:bg-slate-900/60 border border-slate-200/80 dark:border-slate-700/80 flex flex-col sm:flex-row items-start sm:items-center justify-between gap-4 hover:border-slate-300 dark:hover:border-slate-600 transition"
              >
                <div className="flex items-start space-x-3.5">
                  <div className="p-2.5 rounded-xl bg-white dark:bg-slate-800 shadow-sm border border-slate-100 dark:border-slate-700 text-jjm-600 dark:text-sky-400 shrink-0 mt-0.5">
                    <Icon className="w-5 h-5" />
                  </div>
                  <div>
                    <h3 className="font-bold text-slate-900 dark:text-white text-sm sm:text-base">
                      {rep.title}
                    </h3>
                    <p className="text-xs text-slate-600 dark:text-slate-300 mt-1 max-w-lg leading-relaxed">
                      {rep.desc}
                    </p>
                  </div>
                </div>

                {/* Download Action Buttons */}
                <div className="flex items-center space-x-2 w-full sm:w-auto justify-end shrink-0 pt-2 sm:pt-0 border-t sm:border-0 border-slate-200 dark:border-slate-800">
                  {/* PDF Button */}
                  <button
                    onClick={() => handleDownload(rep.pdfUrl, rep.filenamePdf, `${rep.id}_pdf`)}
                    disabled={isPdfLoading}
                    aria-label={`Download PDF for ${rep.title}`}
                    className="flex-1 sm:flex-none px-3.5 py-2 rounded-xl bg-rose-50 hover:bg-rose-100 dark:bg-rose-950/40 dark:hover:bg-rose-900/60 border border-rose-200 dark:border-rose-900 text-rose-700 dark:text-rose-300 text-xs font-bold flex items-center justify-center space-x-1.5 transition active:scale-95 disabled:opacity-50"
                  >
                    {isPdfLoading ? (
                      <Loader2 className="w-3.5 h-3.5 animate-spin" />
                    ) : (
                      <FileText className="w-3.5 h-3.5 text-rose-600 dark:text-rose-400" />
                    )}
                    <span>PDF</span>
                  </button>

                  {/* Excel Button */}
                  <button
                    onClick={() => handleDownload(rep.excelUrl, rep.filenameExcel, `${rep.id}_excel`)}
                    disabled={isExcelLoading}
                    aria-label={`Download Excel for ${rep.title}`}
                    className="flex-1 sm:flex-none px-3.5 py-2 rounded-xl bg-emerald-50 hover:bg-emerald-100 dark:bg-emerald-950/40 dark:hover:bg-emerald-900/60 border border-emerald-200 dark:border-emerald-900 text-emerald-700 dark:text-emerald-300 text-xs font-bold flex items-center justify-center space-x-1.5 transition active:scale-95 disabled:opacity-50"
                  >
                    {isExcelLoading ? (
                      <Loader2 className="w-3.5 h-3.5 animate-spin" />
                    ) : (
                      <FileSpreadsheet className="w-3.5 h-3.5 text-emerald-600 dark:text-emerald-400" />
                    )}
                    <span>Excel (.xlsx)</span>
                  </button>
                </div>
              </div>
            );
          })}
        </div>

        {/* Footer */}
        <div className="mt-6 pt-4 border-t border-slate-100 dark:border-slate-700 flex items-center justify-between text-xs text-slate-500 dark:text-slate-400">
          <div className="flex items-center space-x-1.5">
            <CheckCircle2 className="w-4 h-4 text-emerald-500" />
            <span>Standardized Ministry of Panchayati Raj (MoPR) Schema</span>
          </div>
          <button
            onClick={onClose}
            className="px-4 py-2 rounded-xl bg-slate-100 hover:bg-slate-200 dark:bg-slate-700 dark:hover:bg-slate-600 text-slate-700 dark:text-slate-200 font-bold text-xs transition"
          >
            {isTamil ? "மூடுக (Close)" : isHindi ? "बंद करें" : "Close"}
          </button>
        </div>

      </div>
    </div>
  );
}

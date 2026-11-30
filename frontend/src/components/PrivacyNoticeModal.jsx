import React from 'react';
import { useTranslation } from 'react-i18next';
import { ShieldCheck, X, Lock, Eye, Database, FileText, CheckCircle2 } from 'lucide-react';

export default function PrivacyNoticeModal({ isOpen, onClose }) {
  const { t, i18n } = useTranslation();
  if (!isOpen) return null;

  const isTamil = i18n.language === 'ta';
  const isHindi = i18n.language === 'hi';

  return (
    <div 
      className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-slate-900/60 backdrop-blur-sm overflow-y-auto"
      role="dialog"
      aria-modal="true"
      aria-labelledby="privacy-modal-title"
    >
      <div className="bg-white dark:bg-slate-800 rounded-3xl max-w-2xl w-full p-6 sm:p-8 shadow-2xl border border-slate-200 dark:border-slate-700 my-8 animate-in fade-in zoom-in-95 duration-200">
        
        {/* Header */}
        <div className="flex items-start justify-between pb-4 border-b border-slate-100 dark:border-slate-700">
          <div className="flex items-center space-x-3 text-jjm-600 dark:text-sky-400">
            <div className="p-2.5 rounded-2xl bg-jjm-50 dark:bg-sky-950/60 text-jjm-600 dark:text-sky-400">
              <ShieldCheck className="w-6 h-6" />
            </div>
            <div>
              <h2 id="privacy-modal-title" className="text-lg sm:text-xl font-bold text-slate-900 dark:text-white">
                {isTamil ? "தனியுரிமை கொள்கை & தரவு பாதுகாப்பு" : isHindi ? "गोपनीयता नीति और डेटा सुरक्षा" : "Privacy Notice & Data Protection"}
              </h2>
              <p className="text-xs text-slate-500 dark:text-slate-400">
                {isTamil ? "டிஜிட்டல் தனிநபர் தரவு பாதுகாப்புச் சட்டம் (DPDP 2023) இணக்கம்" : isHindi ? "डिजिटल व्यक्तिगत डेटा संरक्षण अधिनियम (DPDP 2023) अनुपालन" : "Digital Personal Data Protection (DPDP) Act, 2023 Compliant"}
              </p>
            </div>
          </div>
          <button
            onClick={onClose}
            aria-label="Close privacy notice"
            className="p-2 rounded-xl text-slate-400 hover:text-slate-600 dark:hover:text-slate-200 hover:bg-slate-100 dark:hover:bg-slate-700 transition"
          >
            <X className="w-5 h-5" />
          </button>
        </div>

        {/* Content */}
        <div className="mt-5 space-y-4 text-sm text-slate-700 dark:text-slate-300 max-h-[60vh] overflow-y-auto pr-2">
          
          <div className="p-3.5 rounded-2xl bg-sky-50/70 dark:bg-sky-950/30 border border-sky-100 dark:border-sky-900/50 flex items-start space-x-3">
            <Lock className="w-5 h-5 text-jjm-600 dark:text-sky-400 shrink-0 mt-0.5" />
            <div>
              <h4 className="font-bold text-slate-900 dark:text-white text-xs sm:text-sm">
                {isTamil ? "1. தனிநபர் தகவல் மறைத்தல் (PII Masking)" : isHindi ? "1. व्यक्तिगत पहचान संरक्षण (PII मास्किंग)" : "1. Resident Identity & PII Masking"}
              </h4>
              <p className="text-xs text-slate-600 dark:text-slate-300 mt-1">
                {isTamil 
                  ? "பொதுமக்கள் பார்க்கும் அனைத்து அறிக்கைகள் மற்றும் கட்டண பட்டியல்களில் குடும்பத் தலைவர் பெயர்கள் மறைக்கப்பட்டு வீட்டு எண் (எ.கா. KAR-W01-H001) மட்டுமே காட்டப்படும். அங்கீகரிக்கப்பட்ட பஞ்சாயத்து அலுவலர்களுக்கு மட்டுமே முழு விவரங்கள் அணுகல் உண்டு."
                  : isHindi
                  ? "सार्वजनिक सूचियों में निवासियों के नाम छिपाए जाते हैं और केवल मकान पहचान संख्या (जैसे KAR-W01-H001) दिखाई देती है। केवल अधिकृत पंचायत अधिकारियों को पूरा विवरण देखने की अनुमति है।"
                  : "Resident names and contact numbers are strictly masked across public dashboards and payment rosters. Only masked House IDs (e.g., KAR-W01-H001) are visible publicly, preventing unauthorized profiling."}
              </p>
            </div>
          </div>

          <div className="p-3.5 rounded-2xl bg-slate-50 dark:bg-slate-900/50 border border-slate-200 dark:border-slate-700/80 flex items-start space-x-3">
            <Database className="w-5 h-5 text-emerald-600 dark:text-emerald-400 shrink-0 mt-0.5" />
            <div>
              <h4 className="font-bold text-slate-900 dark:text-white text-xs sm:text-sm">
                {isTamil ? "2. சேகரிக்கப்படும் தகவல்கள் (Purpose Limitation)" : isHindi ? "2. एकत्रित डेटा और उसका उद्देश्य" : "2. Purpose Limitation & Data Collected"}
              </h4>
              <p className="text-xs text-slate-600 dark:text-slate-300 mt-1">
                {isTamil 
                  ? "குடிநீர் விநியோகம் சரிபார்ப்பு, FTK நீர் தர பரிசோதனை முடிவுகள், கால்வாய் அடைப்பு புவிக்குறியீட்டு புகைப்படங்கள் மற்றும் புகார்கள் மட்டுமே பொது நலனுக்காக சேகரிக்கப்படுகின்றன."
                  : isHindi
                  ? "केवल दैनिक जल आपूर्ति सत्यापन, पानी की गुणवत्ता परीक्षण रिपोर्ट, जल स्रोतों की जीपीएस स्थिति और जन शिकायतें ही जनहित में एकत्र की जाती हैं।"
                  : "Data collected is strictly limited to daily water supply verification, field test kit (FTK) contamination alerts, geotagged infrastructure photos, and grievance resolution logs for Karasangal Gram Panchayat."}
              </p>
            </div>
          </div>

          <div className="p-3.5 rounded-2xl bg-slate-50 dark:bg-slate-900/50 border border-slate-200 dark:border-slate-700/80 flex items-start space-x-3">
            <Eye className="w-5 h-5 text-amber-600 dark:text-amber-400 shrink-0 mt-0.5" />
            <div>
              <h4 className="font-bold text-slate-900 dark:text-white text-xs sm:text-sm">
                {isTamil ? "3. பங்கு அடிப்படையிலான அணுகல் (Role-Based Access)" : isHindi ? "3. भूमिका आधारित पहुंच नियंत्रण" : "3. Strict Role-Based Access Control (RBAC)"}
              </h4>
              <p className="text-xs text-slate-600 dark:text-slate-300 mt-1">
                {isTamil 
                  ? "பொதுமக்கள், களப் பணியாளர்கள், ஊராட்சி அலுவலர்கள் மற்றும் நிர்வாகிகள் ஆகிய 4 நிலைகளில் மட்டுமே அணுகல் அனுமதிக்கப்பட்டுள்ளது. தரவு மாற்றங்கள் தணிக்கை பதிவேட்டில் (Audit Trail) பதிவு செய்யப்படுகின்றன."
                  : isHindi
                  ? "निवासी, फील्ड कार्यकर्ता, पंचायत अधिकारी और व्यवस्थापक के बीच 4-स्तरीय सुरक्षा अनुमति लागू है। सभी क्रियाएं अपरिवर्तनीय ऑडिट लॉग में दर्ज की जाती हैं।"
                  : "Four segregated access tiers (Resident, Field Worker, Panchayat Officer, Admin) enforce least-privilege principles. All administrative actions and tariff changes are permanently logged in immutable audit records."}
              </p>
            </div>
          </div>

          <div className="p-3.5 rounded-2xl bg-slate-50 dark:bg-slate-900/50 border border-slate-200 dark:border-slate-700/80 flex items-start space-x-3">
            <FileText className="w-5 h-5 text-purple-600 dark:text-purple-400 shrink-0 mt-0.5" />
            <div>
              <h4 className="font-bold text-slate-900 dark:text-white text-xs sm:text-sm">
                {isTamil ? "4. குடிமக்களின் உரிமைகள் (Citizen Data Rights)" : isHindi ? "4. नागरिकों के अधिकार" : "4. Resident Rights & Grievance Redressal"}
              </h4>
              <p className="text-xs text-slate-600 dark:text-slate-300 mt-1">
                {isTamil 
                  ? "உங்கள் வீட்டுத் தகவல்களை சரிபார்க்கவோ திருத்தவோ ஊராட்சி அலுவலகத்தை அணுகலாம் அல்லது 'புகார் பெட்டி' (Grievance Box) மூலமாக குரல் அல்லது எழுத்து வடிவில் கோரிக்கை வைக்கலாம்."
                  : isHindi
                  ? "नागरिक अपनी जानकारी देखने, शिकायत दर्ज करने या संशोधन के लिए पंचायत कार्यालय अथवा डिजिटल शिकायत पेटी का उपयोग कर सकते हैं।"
                  : "Under DPDP 2023, residents have the right to inspect their household connection records, rectify inaccuracies via the Gram Panchayat office, and submit multimodal grievances."}
              </p>
            </div>
          </div>

        </div>

        {/* Footer */}
        <div className="mt-6 pt-4 border-t border-slate-100 dark:border-slate-700 flex items-center justify-between">
          <span className="text-[11px] text-slate-500 dark:text-slate-400 flex items-center space-x-1">
            <CheckCircle2 className="w-3.5 h-3.5 text-emerald-500" />
            <span>Karasangal GP Data Governance Board</span>
          </span>
          <button
            onClick={onClose}
            className="px-5 py-2.5 rounded-2xl bg-jjm-600 hover:bg-jjm-700 text-white font-bold text-xs shadow-md shadow-jjm-600/20 transition active:scale-95"
          >
            {isTamil ? "புரிந்துகொண்டேன் (Close)" : isHindi ? "स्वीकार करें (बंद करें)" : "Understood & Close"}
          </button>
        </div>

      </div>
    </div>
  );
}

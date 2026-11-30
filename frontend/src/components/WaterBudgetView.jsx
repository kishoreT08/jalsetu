import React, { useState, useEffect } from 'react';
import axios from 'axios';
import { useTranslation } from 'react-i18next';
import { 
  FileSpreadsheet, ArrowDownCircle, ArrowUpCircle, CheckCircle2, 
  AlertTriangle, Droplets, PieChart, RefreshCw, Award, Calendar, Layers
} from 'lucide-react';

const API_BASE = 'http://127.0.0.1:8000/api/v1';

export default function WaterBudgetView() {
  const { t, i18n } = useTranslation();
  const [budgetData, setBudgetData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  const isTamil = i18n.language === 'ta';
  const isHindi = i18n.language === 'hi';

  const fetchBudget = async () => {
    try {
      setLoading(true);
      setError(null);
      const res = await axios.get(`${API_BASE}/reports/water-budget?financial_year=2024-2025`);
      setBudgetData(res.data);
    } catch (err) {
      console.error('Failed to load water budget', err);
      setError(err?.message || 'Failed to connect to water budget service');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchBudget();
  }, []);

  if (loading) {
    return (
      <div className="text-center py-16 text-slate-400 flex flex-col items-center justify-center space-y-3">
        <RefreshCw className="w-8 h-8 animate-spin text-jjm-500" />
        <p className="font-semibold text-sm">
          {isTamil ? "கரசங்கால் கிராம ஊராட்சி நீர் பட்ஜெட் ஏற்றப்படுகிறது..." : isHindi ? "ग्राम जल बजट लोड हो रहा है..." : "Loading Karasangal GP Water Budget..."}
        </p>
      </div>
    );
  }

  if (error || !budgetData) {
    return (
      <div className="text-center py-12 p-8 bg-rose-50 dark:bg-rose-950/20 rounded-3xl border border-rose-200 dark:border-rose-900/50 max-w-lg mx-auto">
        <AlertTriangle className="w-12 h-12 text-rose-500 mx-auto mb-3" />
        <h3 className="text-base font-bold text-slate-900 dark:text-white">
          {isTamil ? "நீர் பட்ஜெட் தகவல்களைப் பெறுவதில் சிக்கல்" : isHindi ? "जल बजट डेटा लोड करने में त्रुटि" : "Unable to Load Water Budget Data"}
        </h3>
        <p className="text-xs text-slate-500 dark:text-slate-400 mt-1 mb-4">
          {error || "Unknown service error occurred"}
        </p>
        <button
          onClick={fetchBudget}
          className="px-4 py-2 bg-jjm-600 hover:bg-jjm-700 text-white rounded-xl text-xs font-bold transition shadow"
        >
          {isTamil ? "மீண்டும் முயற்சி செய்" : isHindi ? "पुनः प्रयास करें" : "Retry Loading"}
        </button>
      </div>
    );
  }

  // Derive demand and supply items safely with fallbacks
  const rawItems = budgetData.items || [];
  
  const demandItems = rawItems.filter(i => i.demand_supply_type === 'demand').length > 0 
    ? rawItems.filter(i => i.demand_supply_type === 'demand')
    : (budgetData.demand_breakdown || []).map(d => ({
        category: d.sector,
        quantity_million_litres: d.amount_ml,
        percentage: d.percentage,
        remarks: "Annual allocated consumption",
        demand_supply_type: "demand"
      }));

  const supplyItems = rawItems.filter(i => i.demand_supply_type === 'supply').length > 0
    ? rawItems.filter(i => i.demand_supply_type === 'supply')
    : (budgetData.supply_breakdown || []).map(s => ({
        category: s.source_type,
        quantity_million_litres: s.amount_ml,
        percentage: s.percentage,
        remarks: "Sustainable local replenishment",
        demand_supply_type: "supply"
      }));

  const totalDemand = budgetData.total_annual_demand_ml || 0;
  const totalSupply = budgetData.total_annual_supply_ml || 0;
  const netBalance = budgetData.net_surplus_deficit_ml ?? (totalSupply - totalDemand);
  const isBalanced = budgetData.is_balanced ?? budgetData.is_water_surplus ?? (netBalance >= 0);

  return (
    <div className="space-y-6">
      
      {/* Top Banner */}
      <div className="bg-white dark:bg-slate-800 p-6 sm:p-7 rounded-3xl border border-slate-200 dark:border-slate-700 shadow-sm flex flex-col md:flex-row items-start md:items-center justify-between gap-5">
        <div>
          <div className="flex items-center space-x-2">
            <span className="inline-flex items-center space-x-1 px-3 py-1 rounded-full bg-sky-50 dark:bg-sky-950/40 border border-sky-200 dark:border-sky-800 text-[11px] font-bold text-jjm-700 dark:text-sky-300">
              <Award className="w-3.5 h-3.5" />
              <span>PAI Theme 4 • Indicator 8 & 9 (Water Budgeting)</span>
            </span>
            <span className="text-xs text-slate-400">•</span>
            <span className="text-xs font-semibold text-emerald-600 dark:text-emerald-400 flex items-center space-x-1">
              <CheckCircle2 className="w-3.5 h-3.5" />
              <span>{isTamil ? "கிராம சபை ஒப்புதல் பெற்றது" : isHindi ? "ग्राम सभा द्वारा अनुमोदित" : "Gram Sabha Approved"}</span>
            </span>
          </div>

          <h2 className="text-xl sm:text-2xl font-black text-slate-900 dark:text-white mt-2">
            {isTamil 
              ? `கரசங்கால் கிராம ஊராட்சி சமூகம் சார்ந்த நீர் பட்ஜெட் (${budgetData.financial_year})` 
              : isHindi 
              ? `करसंगाल ग्राम पंचायत सामुदायिक जल बजट (${budgetData.financial_year})` 
              : `Karasangal GP Community Water Budget (${budgetData.financial_year})`}
          </h2>
          <p className="text-xs sm:text-sm text-slate-500 dark:text-slate-400 mt-1 max-w-2xl">
            {isTamil
              ? "கிராமத்தின் குடிநீர் (55 LPCD), கால்நடைகள் மற்றும் விவசாயப் பாசனத் தேவைகளை, ஏரிகள், குளங்கள் மற்றும் நிலத்தடி நீர் மறுஊட்டலுடன் சமநிலைப்படுத்தும் திட்டம்."
              : isHindi
              ? "गांव की पेयजल, पशुधन एवं कृषि आवश्यकताओं को सतही जल स्रोतों व भूजल पुनर्भरण के साथ संतुलित करने की योजना।"
              : "Balancing village drinking (55 LPCD norm), livestock, and agricultural irrigation demands against sustainable groundwater and surface water recharge."}
          </p>
        </div>

        {/* Balance Status Badge */}
        <div className={`px-5 py-3.5 rounded-2xl border text-xs font-bold flex items-center space-x-3 shrink-0 shadow-sm ${
          isBalanced 
            ? 'bg-emerald-50/90 dark:bg-emerald-950/40 text-emerald-800 dark:text-emerald-300 border-emerald-300 dark:border-emerald-800' 
            : 'bg-rose-50/90 dark:bg-rose-950/40 text-rose-800 dark:text-rose-300 border-rose-300 dark:border-rose-800'
        }`}>
          {isBalanced ? (
            <CheckCircle2 className="w-6 h-6 text-emerald-600 dark:text-emerald-400 shrink-0" />
          ) : (
            <AlertTriangle className="w-6 h-6 text-rose-600 dark:text-rose-400 shrink-0" />
          )}
          <div>
            <div className="font-extrabold text-sm">
              {isBalanced 
                ? (isTamil ? "நீர் உபரி நிலை (Surplus)" : isHindi ? "जल अधिशेष (Surplus)" : "Water Balanced (Surplus)")
                : (isTamil ? "நீர் பற்றாக்குறை நிலை (Deficit)" : isHindi ? "जल घाटा (Deficit)" : "Water Deficit")}
            </div>
            <div className="text-[11px] font-mono mt-0.5 opacity-90">
              {isTamil ? "நிகர சமநிலை:" : isHindi ? "शुद्ध संतुलन:" : "Net Balance:"} {netBalance > 0 ? `+${netBalance}` : netBalance} ML (Million Litres)
            </div>
          </div>
        </div>
      </div>

      {/* KPI Cards: Total Demand vs Total Sustainable Supply */}
      <div className="grid grid-cols-1 sm:grid-cols-3 gap-5">
        
        {/* Demand Card */}
        <div className="p-5 rounded-2xl bg-white dark:bg-slate-800 border border-slate-200 dark:border-slate-700 shadow-sm flex items-center justify-between">
          <div>
            <span className="text-xs font-semibold text-slate-500 dark:text-slate-400">
              {isTamil ? "மொத்த வருடாந்திர தேவை" : isHindi ? "कुल वार्षिक मांग" : "Total Annual Demand"}
            </span>
            <div className="text-2xl font-black text-rose-600 dark:text-rose-400 mt-1">
              {totalDemand} <span className="text-sm font-bold text-slate-500">ML</span>
            </div>
          </div>
          <div className="p-3 rounded-xl bg-rose-50 dark:bg-rose-950/40 text-rose-600">
            <ArrowDownCircle className="w-6 h-6" />
          </div>
        </div>

        {/* Sustainable Supply Card */}
        <div className="p-5 rounded-2xl bg-white dark:bg-slate-800 border border-slate-200 dark:border-slate-700 shadow-sm flex items-center justify-between">
          <div>
            <span className="text-xs font-semibold text-slate-500 dark:text-slate-400">
              {isTamil ? "நிலையான நீர் இருப்பு" : isHindi ? "कुल वार्षिक जल उपलब्धता" : "Total Sustainable Supply"}
            </span>
            <div className="text-2xl font-black text-emerald-600 dark:text-emerald-400 mt-1">
              {totalSupply} <span className="text-sm font-bold text-slate-500">ML</span>
            </div>
          </div>
          <div className="p-3 rounded-xl bg-emerald-50 dark:bg-emerald-950/40 text-emerald-600">
            <ArrowUpCircle className="w-6 h-6" />
          </div>
        </div>

        {/* Net Safety Margin Card */}
        <div className="p-5 rounded-2xl bg-white dark:bg-slate-800 border border-slate-200 dark:border-slate-700 shadow-sm flex items-center justify-between">
          <div>
            <span className="text-xs font-semibold text-slate-500 dark:text-slate-400">
              {isTamil ? "பாதுகாப்பு சேமிப்பு / உபரி" : isHindi ? "जल सुरक्षा मार्जिन" : "Water Security Margin"}
            </span>
            <div className={`text-2xl font-black mt-1 ${netBalance >= 0 ? 'text-sky-600 dark:text-sky-400' : 'text-amber-600'}`}>
              {netBalance > 0 ? `+${netBalance}` : netBalance} <span className="text-sm font-bold text-slate-500">ML</span>
            </div>
          </div>
          <div className="p-3 rounded-xl bg-sky-50 dark:bg-sky-950/40 text-sky-600">
            <Droplets className="w-6 h-6" />
          </div>
        </div>

      </div>

      {/* Demand vs Supply Detailed Breakdown Columns */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        
        {/* Demand Breakdown Column */}
        <div className="bg-white dark:bg-slate-800 p-6 rounded-3xl border border-slate-200 dark:border-slate-700 shadow-sm">
          <div className="flex items-center justify-between mb-4 pb-3 border-b border-slate-100 dark:border-slate-700">
            <div className="flex items-center space-x-2 text-rose-600 dark:text-rose-400">
              <ArrowDownCircle className="w-5 h-5" />
              <h3 className="text-base font-bold text-slate-900 dark:text-white">
                {isTamil ? "தேவை பகுப்பாய்வு (Water Demand)" : isHindi ? "मांग विश्लेषण (Water Demand)" : "Sectoral Water Demand"}
              </h3>
            </div>
            <span className="text-sm font-bold text-rose-600 dark:text-rose-400 bg-rose-50 dark:bg-rose-950/40 px-3 py-1 rounded-full border border-rose-200 dark:border-rose-900">
              {totalDemand} ML (100%)
            </span>
          </div>

          <div className="space-y-4">
            {demandItems.map((item, idx) => {
              const pct = item.percentage ?? (totalDemand > 0 ? Math.round((item.quantity_million_litres / totalDemand) * 100) : 0);
              return (
                <div key={idx} className="p-4 rounded-2xl bg-rose-50/40 dark:bg-rose-950/20 border border-rose-100 dark:border-rose-900/30">
                  <div className="flex items-center justify-between">
                    <span className="font-bold text-xs sm:text-sm text-slate-900 dark:text-white">
                      {item.category}
                    </span>
                    <span className="font-mono font-black text-sm text-rose-600 dark:text-rose-400">
                      {item.quantity_million_litres} ML
                    </span>
                  </div>
                  
                  {/* Progress bar */}
                  <div className="w-full bg-slate-200 dark:bg-slate-700 h-2 rounded-full mt-2.5 overflow-hidden">
                    <div 
                      className="bg-rose-500 h-full rounded-full transition-all duration-500"
                      style={{ width: `${Math.min(pct, 100)}%` }}
                    />
                  </div>

                  <div className="flex items-center justify-between text-[11px] text-slate-500 dark:text-slate-400 mt-1.5">
                    <span>{item.remarks}</span>
                    <span className="font-semibold text-rose-600 dark:text-rose-400">{pct}%</span>
                  </div>
                </div>
              );
            })}
          </div>
        </div>

        {/* Sustainable Supply Breakdown Column */}
        <div className="bg-white dark:bg-slate-800 p-6 rounded-3xl border border-slate-200 dark:border-slate-700 shadow-sm">
          <div className="flex items-center justify-between mb-4 pb-3 border-b border-slate-100 dark:border-slate-700">
            <div className="flex items-center space-x-2 text-emerald-600 dark:text-emerald-400">
              <ArrowUpCircle className="w-5 h-5" />
              <h3 className="text-base font-bold text-slate-900 dark:text-white">
                {isTamil ? "நீர் இருப்பு & மறுஊட்டம் (Water Supply)" : isHindi ? "उपलब्धता एवं स्रोत (Water Supply)" : "Sustainable Water Availability"}
              </h3>
            </div>
            <span className="text-sm font-bold text-emerald-600 dark:text-emerald-400 bg-emerald-50 dark:bg-emerald-950/40 px-3 py-1 rounded-full border border-emerald-200 dark:border-emerald-900">
              {totalSupply} ML (100%)
            </span>
          </div>

          <div className="space-y-4">
            {supplyItems.map((item, idx) => {
              const pct = item.percentage ?? (totalSupply > 0 ? Math.round((item.quantity_million_litres / totalSupply) * 100) : 0);
              return (
                <div key={idx} className="p-4 rounded-2xl bg-emerald-50/40 dark:bg-emerald-950/20 border border-emerald-100 dark:border-emerald-900/30">
                  <div className="flex items-center justify-between">
                    <span className="font-bold text-xs sm:text-sm text-slate-900 dark:text-white">
                      {item.category}
                    </span>
                    <span className="font-mono font-black text-sm text-emerald-600 dark:text-emerald-400">
                      {item.quantity_million_litres} ML
                    </span>
                  </div>

                  {/* Progress bar */}
                  <div className="w-full bg-slate-200 dark:bg-slate-700 h-2 rounded-full mt-2.5 overflow-hidden">
                    <div 
                      className="bg-emerald-500 h-full rounded-full transition-all duration-500"
                      style={{ width: `${Math.min(pct, 100)}%` }}
                    />
                  </div>

                  <div className="flex items-center justify-between text-[11px] text-slate-500 dark:text-slate-400 mt-1.5">
                    <span>{item.remarks}</span>
                    <span className="font-semibold text-emerald-600 dark:text-emerald-400">{pct}%</span>
                  </div>
                </div>
              );
            })}
          </div>
        </div>

      </div>

      {/* Statutory Gram Sabha Approval Footer Card */}
      <div className="p-5 rounded-2xl bg-slate-100 dark:bg-slate-800/80 border border-slate-200 dark:border-slate-700 text-xs text-slate-600 dark:text-slate-300 flex flex-col sm:flex-row items-start sm:items-center justify-between gap-3">
        <div className="flex items-center space-x-2">
          <Calendar className="w-4 h-4 text-jjm-600 dark:text-sky-400" />
          <span>
            {isTamil 
              ? `இவ்வறிக்கை 15 ஆகஸ்ட் 2024 அன்று நடைபெற்ற கிராம சபைக் கூட்டத்தில் தீர்மானம் எண் 12 மூலம் அதிகாரப்பூர்வமாக நிறைவேற்றப்பட்டது.`
              : isHindi
              ? `यह बजट 15 अगस्त 2024 की ग्राम सभा बैठक में संकल्प संख्या 12 द्वारा आधिकारिक रूप से अनुमोदित है।`
              : `Formal resolution passed in Karasangal Gram Sabha meeting on 15-Aug-2024 (Resolution No. 12/2024).`}
          </span>
        </div>
        <span className="font-bold text-jjm-700 dark:text-sky-400 shrink-0">
          MoPR LSDG Theme 4 Verified
        </span>
      </div>

    </div>
  );
}

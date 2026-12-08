import React, { useState, useEffect } from 'react';
import { 
  MapContainer, TileLayer, Marker, Popup, Circle, 
  Polyline, Polygon, useMapEvents 
} from 'react-leaflet';
import L from 'leaflet';
import axios from 'axios';
import { useTranslation } from 'react-i18next';
import { 
  MapPin, AlertTriangle, CheckCircle2, ShieldCheck, 
  Layers, Waves, Camera, Wrench, Sparkles, Satellite, 
  WifiOff, Wifi, Eye, Filter, ArrowRight, RefreshCw, 
  Plus, Users, Info, ChevronRight, Droplets
} from 'lucide-react';
import { useAuth } from '../context/AuthContext';
import ReportBlockageModal from './ReportBlockageModal';
import ClearBlockageModal from './ClearBlockageModal';
import DesiltingPrioritiesSection from './DesiltingPrioritiesSection';

import { API_BASE } from '../config';

// Fallback GP Center Coordinates
const DEFAULT_GP_CENTER = [12.9157, 80.0463];

// Helper to create custom SVG markers for water assets
const createAssetIcon = (assetType, status) => {
  let bgColor = '#0284c7'; // Sky blue
  let icon = '💧';

  if (assetType === 'overhead_tank') {
    bgColor = '#0369a1';
    icon = '🚰';
  } else if (assetType === 'borewell' || assetType === 'borewell_source') {
    bgColor = '#d97706';
    icon = '⚡';
  } else if (assetType === 'open_well' || assetType === 'well') {
    bgColor = '#0891b2';
    icon = '🪣';
  } else if (assetType === 'lake_eri' || assetType === 'eri') {
    bgColor = '#0369a1';
    icon = '🌊';
  } else if (assetType === 'pond' || assetType === 'kulam') {
    bgColor = '#0f766e';
    icon = '🏞️';
  } else if (assetType === 'temple_tank') {
    bgColor = '#7c3aed';
    icon = '🏛️';
  } else if (assetType === 'kuttai') {
    bgColor = '#b45309';
    icon = '🌿';
  }

  const borderColor = status === 'functional' || status === 'good' ? '#ffffff' : '#f59e0b';

  return L.divIcon({
    html: `
      <div style="
        background-color: ${bgColor};
        border: 2.5px solid ${borderColor};
        border-radius: 50%;
        width: 32px;
        height: 32px;
        display: flex;
        align-items: center;
        justify-content: center;
        box-shadow: 0 4px 6px -1px rgba(0,0,0,0.3);
        font-size: 15px;
      ">
        ${icon}
      </div>
    `,
    className: 'custom-asset-marker',
    iconSize: [32, 32],
    iconAnchor: [16, 16],
    popupAnchor: [0, -16]
  });
};

// Helper for Blockage Report Markers with merged duplicate badge
const createBlockageIcon = (severity, isCleared, duplicateCount = 1) => {
  let bgColor = '#ef4444'; // Red for open
  let symbol = '⚠️';

  if (isCleared) {
    bgColor = '#10b981'; // Green for cleared
    symbol = '✅';
  } else if (severity === 'critical') {
    bgColor = '#dc2626';
    symbol = '🚨';
  } else if (severity === 'high') {
    bgColor = '#ea580c';
    symbol = '⚠️';
  } else if (severity === 'medium') {
    bgColor = '#d97706';
    symbol = '🟡';
  }

  const showBadge = duplicateCount > 1;

  return L.divIcon({
    html: `
      <div style="position: relative;">
        <div style="
          background-color: ${bgColor};
          border: 2.5px solid #ffffff;
          border-radius: 50%;
          width: 34px;
          height: 34px;
          display: flex;
          align-items: center;
          justify-content: center;
          box-shadow: 0 4px 8px -1px rgba(0,0,0,0.4);
          font-size: 15px;
          animation: ${!isCleared && severity === 'critical' ? 'pulse 2s infinite' : 'none'};
        ">
          ${symbol}
        </div>
        ${showBadge ? `
          <div style="
            position: absolute;
            top: -6px;
            right: -6px;
            background-color: #1e293b;
            color: #f8fafc;
            border: 1.5px solid #ffffff;
            border-radius: 9999px;
            font-size: 10px;
            font-weight: 800;
            padding: 1px 5px;
            box-shadow: 0 2px 4px rgba(0,0,0,0.3);
          ">
            ${duplicateCount}
          </div>
        ` : ''}
      </div>
    `,
    className: 'custom-blockage-marker',
    iconSize: [34, 34],
    iconAnchor: [17, 17],
    popupAnchor: [0, -17]
  });
};

// Click listener to drop pin on map
function MapClickHandler({ onMapClick }) {
  useMapEvents({
    click(e) {
      if (onMapClick) {
        onMapClick(e.latlng);
      }
    }
  });
  return null;
}

export default function WaterMap() {
  const { t } = useTranslation();
  const { isOfficerOrAdmin, activeGp } = useAuth();
  const mapCenter = [activeGp?.latitude || DEFAULT_GP_CENTER[0], activeGp?.longitude || DEFAULT_GP_CENTER[1]];
  const gpTitleName = activeGp?.name || 'Gram Panchayat';

  // Sub-tab selection: 'map', 'public_reports', 'desilting_priorities'
  const [activeSubTab, setActiveSubTab] = useState('map');

  // Data state
  const [assets, setAssets] = useState([]);
  const [channels, setChannels] = useState([]);
  const [blockages, setBlockages] = useState([]);
  const [ndwiData, setNdwiData] = useState(null);
  const [loading, setLoading] = useState(true);

  // Layer Toggles
  const [showChannels, setShowChannels] = useState(true);
  const [showBlockages, setShowBlockages] = useState(true);
  const [showNdwiLayer, setShowNdwiLayer] = useState(true);
  const [filterAssetType, setFilterAssetType] = useState('all');
  const [filterBlockageStatus, setFilterBlockageStatus] = useState('all');

  // Offline-tolerant map mode state
  const [isOfflineMode, setIsOfflineMode] = useState(false);
  const [tileErrorOccurred, setTileErrorOccurred] = useState(false);
  const [offlineQueuedReports, setOfflineQueuedReports] = useState([]);

  // Modals
  const [reportModalOpen, setReportModalOpen] = useState(false);
  const [reportInitialLocation, setReportInitialLocation] = useState(null);
  const [reportInitialAsset, setReportInitialAsset] = useState(null);

  const [clearModalOpen, setClearModalOpen] = useState(false);
  const [selectedBlockageForClear, setSelectedBlockageForClear] = useState(null);

  // Comparison popup state
  const [viewingProofBlockage, setViewingProofBlockage] = useState(null);

  // Fetch all map data
  const fetchData = async () => {
    try {
      setLoading(true);

      const [assetsRes, channelsRes, blockagesRes, ndwiRes] = await Promise.all([
        axios.get(`${API_BASE}/water-assets/all`).catch(() => ({ data: [] })),
        axios.get(`${API_BASE}/water-assets/channels`).catch(() => ({ data: [] })),
        axios.get(`${API_BASE}/water-assets/blockages`).catch(() => ({ data: [] })),
        axios.get(`${API_BASE}/water-assets/satellite-ndwi`).catch(() => ({ data: null }))
      ]);

      setAssets(assetsRes.data || []);
      setChannels(channelsRes.data || []);
      setBlockages(blockagesRes.data || []);
      setNdwiData(ndwiRes.data || null);

      // Check localStorage for offline queued reports
      try {
        const queued = JSON.parse(localStorage.getItem('jalsetu_offline_blockages') || '[]');
        setOfflineQueuedReports(queued);
      } catch (e) {
        console.warn('LocalStorage error', e);
      }

    } catch (err) {
      console.error('Failed to load water map data, activating offline fallback', err);
      setIsOfflineMode(true);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchData();
  }, []);

  // Handle map click for 1-tap reporting
  const handleMapClick = (latlng) => {
    setReportInitialLocation(latlng);
    setReportInitialAsset(null);
    setReportModalOpen(true);
  };

  const openReportForAsset = (asset) => {
    setReportInitialLocation({ lat: asset.latitude, lng: asset.longitude });
    setReportInitialAsset(asset);
    setReportModalOpen(true);
  };

  const openClearBlockage = (blk) => {
    setSelectedBlockageForClear(blk);
    setClearModalOpen(true);
  };

  // Sync offline queued reports when requested
  const syncOfflineReports = async () => {
    if (offlineQueuedReports.length === 0) return;
    try {
      for (const rep of offlineQueuedReports) {
        await axios.post(`${API_BASE}/water-assets/blockages`, rep);
      }
      localStorage.removeItem('jalsetu_offline_blockages');
      setOfflineQueuedReports([]);
      alert(`Synchronized ${offlineQueuedReports.length} offline blockage report(s) successfully!`);
      fetchData();
    } catch (err) {
      alert('Unable to synchronize. Please check network connectivity.');
    }
  };

  // Channel status color helper
  const getChannelColor = (status) => {
    if (status === 'flowing') return '#10b981'; // Green
    if (status === 'partially_blocked') return '#f59e0b'; // Amber
    if (status === 'severely_blocked') return '#ef4444'; // Red
    return '#0284c7';
  };

  // Filtered lists
  const filteredAssets = assets.filter(a => {
    if (filterAssetType === 'all') return true;
    if (filterAssetType === 'channels') return a.category === 'feeder_channel';
    if (filterAssetType === 'ponds') return a.category === 'water_body';
    if (filterAssetType === 'wells') return a.category === 'source';
    return true;
  });

  const filteredBlockages = blockages.filter(b => {
    if (filterBlockageStatus === 'all') return true;
    if (filterBlockageStatus === 'reported') return !b.is_cleared;
    if (filterBlockageStatus === 'cleared') return b.is_cleared;
    return true;
  });

  return (
    <div className="space-y-6">

      {/* Main Top Header */}
      <div className="bg-white dark:bg-slate-800 rounded-3xl p-6 shadow-sm border border-slate-200 dark:border-slate-700">
        <div className="flex flex-col lg:flex-row lg:items-center justify-between gap-4">
          <div>
            <div className="flex items-center space-x-2">
              <span className="px-2.5 py-0.5 rounded-full bg-sky-100 dark:bg-sky-950 text-sky-800 dark:text-sky-300 font-black text-[10px] uppercase tracking-wide">
                Geospatial Hydrology & Citizen Reporting
              </span>
              <span className="text-xs text-slate-400 font-mono">{activeGp?.gp_code || 'GP'} • LGD {activeGp?.lgd_code || ''} (Theme 4)</span>
            </div>
            <h2 className="text-2xl font-black text-slate-900 dark:text-white mt-1 flex items-center space-x-2">
              <MapPin className="w-6 h-6 text-jjm-600 dark:text-sky-400" />
              <span>{gpTitleName} Water Asset Map &bull; Feeder Channels & Choke Tracker</span>
            </h2>
            <p className="text-xs text-slate-500 dark:text-slate-400 mt-1">
              Interactive map of ponds (Eris), tanks (Ooranis), wells, and feeder channels (Varathu Vaikkal). Citizens report blockages with 1-tap GPS pins; duplicates merged within 50m; verified with officer after-clearing photo proof.
            </p>
          </div>

          {/* Action Buttons */}
          <div className="flex flex-wrap items-center gap-2.5">
            {/* Offline toggle indicator */}
            <button
              onClick={() => setIsOfflineMode(!isOfflineMode)}
              className={`px-3 py-2 rounded-xl text-xs font-bold border flex items-center space-x-1.5 transition-all ${
                isOfflineMode
                  ? 'bg-amber-100 dark:bg-amber-950 text-amber-900 dark:text-amber-200 border-amber-300'
                  : 'bg-slate-50 dark:bg-slate-900 text-slate-700 dark:text-slate-300 border-slate-200 dark:border-slate-700'
              }`}
              title="Toggle Offline-Tolerant Vector Mode"
            >
              {isOfflineMode ? <WifiOff className="w-4 h-4 text-amber-600" /> : <Wifi className="w-4 h-4 text-emerald-600" />}
              <span>{isOfflineMode ? 'Offline Vector Mode Active' : 'Online Tiles Active'}</span>
            </button>

            {/* 1-Tap Resident Report Button */}
            <button
              onClick={() => {
                setReportInitialLocation({ lat: 12.9205, lng: 80.0475 });
                setReportInitialAsset(null);
                setReportModalOpen(true);
              }}
              className="px-4 py-2 rounded-xl bg-amber-500 hover:bg-amber-600 text-slate-950 font-black text-xs shadow-md shadow-amber-500/20 transition-all flex items-center space-x-1.5"
            >
              <AlertTriangle className="w-4 h-4" />
              <span>1-Tap Report Blockage</span>
            </button>
          </div>
        </div>

        {/* Offline Queued Sync Banner */}
        {offlineQueuedReports.length > 0 && (
          <div className="mt-4 p-3 rounded-2xl bg-amber-50 dark:bg-amber-950/40 border border-amber-200 dark:border-amber-800 flex items-center justify-between text-xs text-amber-900 dark:text-amber-200">
            <div className="flex items-center space-x-2">
              <WifiOff className="w-4 h-4 text-amber-600 shrink-0" />
              <span>
                <strong>{offlineQueuedReports.length} Blockage Report(s)</strong> stored in device offline queue waiting to sync.
              </span>
            </div>
            <button
              onClick={syncOfflineReports}
              className="px-3 py-1 rounded-lg bg-amber-600 text-white font-bold text-xs hover:bg-amber-700"
            >
              Sync Now
            </button>
          </div>
        )}

        {/* Sub-Navigation Tabs */}
        <div className="flex flex-wrap items-center gap-2 mt-5 pt-4 border-t border-slate-100 dark:border-slate-700">
          {[
            { id: 'map', label: 'Interactive Map & Assets', icon: MapPin },
            { id: 'public_reports', label: `Public Blockage Feed (${blockages.length})`, icon: AlertTriangle },
            { id: 'desilting_priorities', label: 'Desilting Priority Ranking (MGNREGS NRM)', icon: Sparkles }
          ].map(tab => {
            const Icon = tab.icon;
            const active = activeSubTab === tab.id;
            return (
              <button
                key={tab.id}
                onClick={() => setActiveSubTab(tab.id)}
                className={`px-4 py-2 rounded-xl text-xs font-bold flex items-center space-x-1.5 transition-all ${
                  active
                    ? 'bg-jjm-600 dark:bg-sky-500 text-white shadow-sm'
                    : 'bg-slate-100 dark:bg-slate-700/60 text-slate-700 dark:text-slate-300 hover:bg-slate-200'
                }`}
              >
                <Icon className="w-4 h-4" />
                <span>{tab.label}</span>
              </button>
            );
          })}
        </div>
      </div>

      {/* ------------------------------------------------------------- */}
      {/* 1. INTERACTIVE MAP SUB-TAB                                    */}
      {/* ------------------------------------------------------------- */}
      {activeSubTab === 'map' && (
        <div className="bg-white dark:bg-slate-800 rounded-3xl p-6 shadow-sm border border-slate-200 dark:border-slate-700 space-y-4">
          
          {/* Layer Controls & Filter Bar */}
          <div className="flex flex-wrap items-center justify-between gap-3 text-xs">
            <div className="flex flex-wrap items-center gap-2">
              <span className="font-bold text-slate-500 dark:text-slate-400">Layer Toggles:</span>
              
              {/* Feeder Channels Switch */}
              <button
                onClick={() => setShowChannels(!showChannels)}
                className={`px-3 py-1.5 rounded-xl font-bold border transition-all ${
                  showChannels
                    ? 'bg-emerald-50 dark:bg-emerald-950/40 text-emerald-800 dark:text-emerald-300 border-emerald-300'
                    : 'bg-slate-50 dark:bg-slate-900 text-slate-400 border-slate-200'
                }`}
              >
                🌊 Feeder Channels ({channels.length})
              </button>

              {/* Blockage Pins Switch */}
              <button
                onClick={() => setShowBlockages(!showBlockages)}
                className={`px-3 py-1.5 rounded-xl font-bold border transition-all ${
                  showBlockages
                    ? 'bg-rose-50 dark:bg-rose-950/40 text-rose-800 dark:text-rose-300 border-rose-300'
                    : 'bg-slate-50 dark:bg-slate-900 text-slate-400 border-slate-200'
                }`}
              >
                ⚠️ Blockages ({blockages.length})
              </button>

              {/* Sentinel-2 NDWI Satellite Layer Toggle */}
              <button
                onClick={() => setShowNdwiLayer(!showNdwiLayer)}
                className={`px-3 py-1.5 rounded-xl font-bold border flex items-center space-x-1.5 transition-all ${
                  showNdwiLayer
                    ? 'bg-sky-50 dark:bg-sky-950/40 text-sky-800 dark:text-sky-300 border-sky-300 ring-2 ring-sky-400/30'
                    : 'bg-slate-50 dark:bg-slate-900 text-slate-400 border-slate-200'
                }`}
              >
                <Satellite className="w-3.5 h-3.5 text-sky-600" />
                <span>🛰️ Sentinel-2 Water Spread (NDWI Layer)</span>
              </button>
            </div>

            {/* Asset Type Filter Dropdown */}
            <div className="flex items-center space-x-2">
              <select
                value={filterAssetType}
                onChange={(e) => setFilterAssetType(e.target.value)}
                className="px-3 py-1.5 rounded-xl border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-900 text-slate-800 dark:text-slate-200 text-xs font-semibold"
              >
                <option value="all">All Asset Categories</option>
                <option value="ponds">Ponds & Tanks (Eris/Kulams)</option>
                <option value="channels">Feeder Channels (Varathu Vaikkal)</option>
                <option value="wells">Drinking Water Wells & OHTs</option>
              </select>
            </div>
          </div>

          {/* Sentinel-2 Satellite Info Bar (When toggled on) */}
          {showNdwiLayer && ndwiData && (
            <div className="p-3.5 rounded-2xl bg-gradient-to-r from-sky-50 to-cyan-50 dark:from-sky-950/40 dark:to-cyan-950/30 border border-sky-200 dark:border-sky-800 text-xs flex flex-col md:flex-row md:items-center justify-between gap-3">
              <div className="flex items-center space-x-2.5">
                <Satellite className="w-5 h-5 text-sky-600 shrink-0" />
                <div>
                  <span className="font-black text-sky-950 dark:text-sky-100 block">
                    {ndwiData.satellite_mission} &bull; 10m Resolution Free Satellite Layer
                  </span>
                  <span className="text-[11px] text-sky-700 dark:text-sky-300">
                    Formula: <code className="bg-sky-100 dark:bg-sky-900/60 px-1 py-0.5 rounded font-mono">{ndwiData.ndwi_formula}</code> (McFeeters NDWI Index)
                  </span>
                </div>
              </div>
              <div className="flex items-center space-x-3 shrink-0">
                <div className="px-3 py-1 rounded-xl bg-white dark:bg-slate-800 border border-sky-200 dark:border-sky-700 text-right">
                  <div className="text-[10px] text-slate-400 font-bold uppercase">Total Water Spread</div>
                  <div className="text-xs font-black font-mono text-sky-700 dark:text-sky-300">
                    {ndwiData.total_water_spread_hectares} ha ({ndwiData.saturation_percentage}% saturation)
                  </div>
                </div>
              </div>
            </div>
          )}

          {/* MAP CANVAS / CONTAINER (Offline-tolerant with SVG vector fallback) */}
          <div className="h-[550px] rounded-2xl overflow-hidden shadow-inner border border-slate-200 dark:border-slate-700 relative">
            
            {loading ? (
              <div className="absolute inset-0 flex items-center justify-center bg-slate-100 dark:bg-slate-900 z-30">
                <div className="animate-spin rounded-full h-10 w-10 border-b-2 border-jjm-600" />
              </div>
            ) : isOfflineMode || tileErrorOccurred ? (
              
              /* ------------------------------------------------------------- */
              /* OFFLINE VECTOR SCHEMATIC MAP (SVG / Vector Fallback)          */
              /* ------------------------------------------------------------- */
              <div className="w-full h-full bg-slate-900 text-white relative flex flex-col justify-between p-4 overflow-hidden select-none">
                
                {/* Offline Header Alert */}
                <div className="z-10 flex items-center justify-between bg-slate-800/90 backdrop-blur-md px-3.5 py-2 rounded-xl border border-slate-700 text-xs">
                  <div className="flex items-center space-x-2">
                    <WifiOff className="w-4 h-4 text-amber-400" />
                    <span className="font-bold text-amber-300">
                      Offline-Tolerant Vector Mode ({gpTitleName} Schema)
                    </span>
                  </div>
                  <span className="text-[11px] text-slate-400">
                    External tile servers bypassed &bull; Click anywhere to drop report pin
                  </span>
                </div>

                {/* Interactive SVG Schematic */}
                <div 
                  className="flex-1 flex items-center justify-center relative cursor-crosshair"
                  onClick={(e) => {
                    const rect = e.currentTarget.getBoundingClientRect();
                    const x = (e.clientX - rect.left) / rect.width;
                    const y = (e.clientY - rect.top) / rect.height;
                    const lat = (mapCenter[0] + 0.008) - (y * 0.016);
                    const lon = (mapCenter[1] - 0.009) + (x * 0.018);
                    handleMapClick({ lat: parseFloat(lat.toFixed(6)), lng: parseFloat(lon.toFixed(6)) });
                  }}
                >
                  <svg viewBox="0 0 800 500" className="w-full h-full max-h-[460px]">
                    {/* GP Outer Boundary */}
                    <polygon 
                      points="120,50 680,60 760,420 180,450 60,260" 
                      fill="#0f172a" 
                      stroke="#0284c7" 
                      strokeWidth="2.5" 
                      strokeDasharray="6,4"
                    />

                    {/* Ward Boundaries & Labels */}
                    <line x1="280" y1="55" x2="300" y2="445" stroke="#334155" strokeWidth="1" strokeDasharray="3,3" />
                    <line x1="500" y1="58" x2="530" y2="435" stroke="#334155" strokeWidth="1" strokeDasharray="3,3" />
                    <line x1="120" y1="250" x2="720" y2="260" stroke="#334155" strokeWidth="1" strokeDasharray="3,3" />

                    <text x="180" y="140" fill="#64748b" fontSize="12" fontWeight="bold">Ward 1</text>
                    <text x="390" y="140" fill="#64748b" fontSize="12" fontWeight="bold">Ward 2</text>
                    <text x="590" y="140" fill="#64748b" fontSize="12" fontWeight="bold">Ward 3</text>
                    <text x="180" y="340" fill="#64748b" fontSize="12" fontWeight="bold">Ward 4</text>
                    <text x="390" y="340" fill="#64748b" fontSize="12" fontWeight="bold">Ward 5</text>
                    <text x="590" y="340" fill="#64748b" fontSize="12" fontWeight="bold">Ward 6</text>

                    {/* Periya Eri (Lake) */}
                    <ellipse cx="610" cy="180" rx="90" ry="60" fill="#0369a1" fillOpacity="0.6" stroke="#38bdf8" strokeWidth="2" />
                    <text x="560" y="185" fill="#f0f9ff" fontSize="11" fontWeight="bold">Periya Eri (14.5 ha)</text>

                    {/* Chithanoor Kulam */}
                    <circle cx="240" cy="360" r="38" fill="#0f766e" fillOpacity="0.6" stroke="#2dd4bf" strokeWidth="1.5" />
                    <text x="195" y="365" fill="#f0fdfa" fontSize="10" fontWeight="bold">Chithanoor Kulam</text>

                    {/* Temple Tank */}
                    <rect x="420" y="210" width="45" height="40" rx="6" fill="#7c3aed" fillOpacity="0.5" stroke="#c084fc" strokeWidth="1.5" />
                    <text x="405" y="265" fill="#faf5ff" fontSize="9">Temple Tank</text>

                    {/* Mettu Theru Kuttai */}
                    <circle cx="210" cy="150" r="24" fill="#b45309" fillOpacity="0.5" stroke="#fbbf24" strokeWidth="1.5" />
                    <text x="180" y="185" fill="#fffbeb" fontSize="9">Mettu Kuttai</text>

                    {/* Feeder Channel 1 (North Inlet to Periya Eri) */}
                    {showChannels && (
                      <g>
                        <path d="M 520,30 Q 560,90 610,120" fill="none" stroke="#f59e0b" strokeWidth="4" strokeLinecap="round" />
                        <text x="530" y="80" fill="#fcd34d" fontSize="9" fontWeight="bold">FC-01 (Partially Blocked)</text>

                        {/* Feeder Channel 2 (Periya Eri to Chithanoor) */}
                        <path d="M 570,240 Q 400,320 280,360" fill="none" stroke="#10b981" strokeWidth="3" strokeLinecap="round" />
                        <text x="410" y="315" fill="#6ee7b7" fontSize="9" fontWeight="bold">FC-02 (Flowing Surplus)</text>

                        {/* Feeder Channel 3 (Mettu Theru to Kuttai) */}
                        <path d="M 160,90 L 205,130" fill="none" stroke="#ef4444" strokeWidth="4" strokeLinecap="round" />
                        <text x="110" y="115" fill="#fca5a5" fontSize="9" fontWeight="bold">FC-03 (Severely Blocked)</text>
                      </g>
                    )}

                    {/* Drinking Water Wells & OHTs */}
                    <circle cx="340" cy="120" r="8" fill="#0369a1" stroke="#fff" strokeWidth="1.5" />
                    <text x="352" y="124" fill="#bae6fd" fontSize="9">OHT Ward 1</text>

                    <circle cx="480" cy="380" r="8" fill="#0369a1" stroke="#fff" strokeWidth="1.5" />
                    <text x="492" y="384" fill="#bae6fd" fontSize="9">OHT Ward 5</text>

                    <circle cx="380" cy="230" r="7" fill="#d97706" stroke="#fff" strokeWidth="1.5" />
                    <text x="390" y="225" fill="#fed7aa" fontSize="9">Borewell #2</text>

                    {/* Blockage Pins on SVG */}
                    {showBlockages && blockages.map((blk, idx) => {
                      const isCl = blk.is_cleared;
                      // approximate positions on schematic
                      const cx = blk.ticket_no === 'BLK-2024-001' ? 560 : blk.ticket_no === 'BLK-2024-002' ? 190 : 360;
                      const cy = blk.ticket_no === 'BLK-2024-001' ? 95 : blk.ticket_no === 'BLK-2024-002' ? 125 : 320;

                      return (
                        <g 
                          key={blk.id} 
                          className="cursor-pointer"
                          onClick={(e) => {
                            e.stopPropagation();
                            if (isCl) {
                              setViewingProofBlockage(blk);
                            } else if (isOfficerOrAdmin) {
                              openClearBlockage(blk);
                            } else {
                              alert(`Blockage Ticket: ${blk.ticket_no}\nLocation: ${blk.location_name}\nReported by: ${blk.duplicate_count} resident(s)\nStatus: ${blk.status}`);
                            }
                          }}
                        >
                          <circle 
                            cx={cx} 
                            cy={cy} 
                            r={isCl ? "12" : "15"} 
                            fill={isCl ? "#10b981" : "#ef4444"} 
                            stroke="#ffffff" 
                            strokeWidth="2" 
                          />
                          <text x={cx} y={cy + 4} textAnchor="middle" fill="#fff" fontSize="10" fontWeight="bold">
                            {isCl ? "✓" : "!"}
                          </text>
                          {blk.duplicate_count > 1 && (
                            <circle cx={cx + 10} cy={cy - 10} r="6" fill="#1e293b" stroke="#fff" strokeWidth="1" />
                          )}
                          <text x={cx} y={cy + 22} textAnchor="middle" fill="#e2e8f0" fontSize="9" fontWeight="bold">
                            {blk.ticket_no}
                          </text>
                        </g>
                      );
                    })}
                  </svg>
                </div>

                {/* Offline Footer Hint */}
                <div className="z-10 flex items-center justify-between text-[11px] text-slate-400 bg-slate-800/80 p-2 rounded-xl border border-slate-700">
                  <span>💡 Click anywhere on the map above to drop a 1-tap resident report pin.</span>
                  <button 
                    onClick={() => { setTileErrorOccurred(false); setIsOfflineMode(false); }}
                    className="text-sky-400 hover:underline font-bold"
                  >
                    Try Reconnecting Tiles
                  </button>
                </div>
              </div>

            ) : (

              /* ------------------------------------------------------------- */
              /* ONLINE LEAFLET MAP CONTAINER                                  */
              /* ------------------------------------------------------------- */
              <MapContainer
                center={mapCenter}
                zoom={15}
                scrollWheelZoom={true}
                style={{ width: '100%', height: '100%' }}
              >
                <TileLayer
                  attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors'
                  url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png"
                  eventHandlers={{
                    tileerror: () => {
                      console.warn('Leaflet TileLayer encountered network error, switching to offline fallback');
                      setTileErrorOccurred(true);
                      setIsOfflineMode(true);
                    }
                  }}
                />

                {/* Map Click Handler for 1-Tap Pin Reporting */}
                <MapClickHandler onMapClick={handleMapClick} />

                {/* GP Guidance Boundary Circle */}
                <Circle
                  center={mapCenter}
                  radius={1350}
                  pathOptions={{ color: '#0284c7', fillColor: '#0284c7', fillOpacity: 0.03, dashArray: '6, 12' }}
                />

                {/* 1. Sentinel-2 NDWI Satellite Water Spread Layer */}
                {showNdwiLayer && ndwiData && ndwiData.features?.map(feat => (
                  <Polygon
                    key={feat.id}
                    positions={feat.coordinates}
                    pathOptions={{
                      color: feat.stroke_color || '#0284c7',
                      fillColor: feat.fill_color || '#0284c7',
                      fillOpacity: 0.45,
                      weight: 2
                    }}
                  >
                    <Popup className="custom-leaflet-popup">
                      <div className="p-1 min-w-[220px]">
                        <div className="flex items-center justify-between mb-1">
                          <span className="text-[10px] font-bold px-1.5 py-0.5 rounded bg-sky-100 text-sky-800 font-mono">
                            🛰️ SENTINEL-2 MSI
                          </span>
                          <span className="text-[10px] font-bold text-sky-700">
                            NDWI: {feat.ndwi_mean}
                          </span>
                        </div>
                        <h4 className="font-bold text-sm text-slate-900">{feat.name}</h4>
                        <p className="text-xs text-slate-600 mt-0.5">Classification: <strong>{feat.water_classification}</strong></p>
                        <div className="mt-2 pt-2 border-t border-slate-100 text-[11px] space-y-1">
                          <div>Water Spread Area: <strong>{feat.water_spread_hectares} ha</strong></div>
                          <div>Capacity Saturation: <strong>{feat.water_spread_percentage}%</strong></div>
                          <div>Estimated Depth: <strong>{feat.estimated_water_depth_m} meters</strong></div>
                        </div>
                      </div>
                    </Popup>
                  </Polygon>
                ))}

                {/* 2. Feeder Channels (Varathu Vaikkal Supply Lines) */}
                {showChannels && channels.map(channel => {
                  let polylineCoords = [];
                  if (channel.coordinates_json) {
                    try {
                      polylineCoords = JSON.parse(channel.coordinates_json);
                    } catch (e) {
                      polylineCoords = [];
                    }
                  }

                  if (!polylineCoords || polylineCoords.length === 0) return null;

                  const color = getChannelColor(channel.status);

                  return (
                    <Polyline
                      key={channel.id}
                      positions={polylineCoords}
                      pathOptions={{
                        color,
                        weight: 5,
                        opacity: 0.85,
                        dashArray: channel.status === 'severely_blocked' ? '8, 8' : undefined
                      }}
                    >
                      <Popup className="custom-leaflet-popup">
                        <div className="p-1 min-w-[240px]">
                          <div className="flex items-center justify-between mb-1.5">
                            <span className="text-[10px] font-mono font-bold px-1.5 py-0.5 rounded bg-slate-100 text-slate-700">
                              {channel.channel_code}
                            </span>
                            <span className={`text-[10px] font-bold px-2 py-0.5 rounded-full ${
                              channel.status === 'flowing' 
                                ? 'bg-emerald-100 text-emerald-800' 
                                : channel.status === 'partially_blocked'
                                ? 'bg-amber-100 text-amber-800'
                                : 'bg-rose-100 text-rose-800'
                            }`}>
                              {channel.status.replace('_', ' ').toUpperCase()}
                            </span>
                          </div>

                          <h4 className="font-bold text-sm text-slate-900">{channel.name}</h4>
                          <p className="text-xs text-slate-500 mt-0.5">Origin: {channel.origin_name}</p>

                          <div className="mt-2 pt-2 border-t border-slate-100 text-[11px] space-y-1">
                            <div>Length / Width: <strong>{channel.length_meters}m / {channel.width_meters}m</strong></div>
                            <div>Silt Depth: <strong className="text-amber-600 font-mono">{channel.silt_depth_cm} cm</strong></div>
                            <div>MGNREGS NRM Work: <strong>{channel.mgnregs_work_name || 'Eligible'}</strong></div>
                            <div>Est. Person-Days: <strong>{channel.estimated_person_days} person-days</strong></div>
                          </div>

                          <div className="mt-3 pt-2 border-t border-slate-100">
                            <button
                              onClick={() => openReportForAsset({
                                id: channel.id,
                                name: channel.name,
                                category: 'feeder_channel',
                                asset_type: 'feeder_channel',
                                latitude: polylineCoords[0][0],
                                longitude: polylineCoords[0][1]
                              })}
                              className="w-full py-1.5 rounded-lg bg-amber-500 hover:bg-amber-600 text-slate-950 font-bold text-xs flex items-center justify-center space-x-1"
                            >
                              <AlertTriangle className="w-3.5 h-3.5" />
                              <span>Report Choke Along Channel</span>
                            </button>
                          </div>
                        </div>
                      </Popup>
                    </Polyline>
                  );
                })}

                {/* 3. Water Assets (Ponds, Tanks, Wells, Sources) */}
                {filteredAssets.map(asset => (
                  <Marker
                    key={`asset-${asset.category}-${asset.id}`}
                    position={[asset.latitude, asset.longitude]}
                    icon={createAssetIcon(asset.asset_type, asset.status)}
                  >
                    <Popup className="custom-leaflet-popup">
                      <div className="p-1 min-w-[220px]">
                        <div className="flex items-center justify-between mb-1">
                          <span className="text-[10px] font-mono font-bold px-1.5 py-0.5 rounded bg-slate-100 text-slate-700">
                            {asset.asset_code}
                          </span>
                          <span className="text-[10px] font-bold px-2 py-0.5 rounded-full bg-sky-100 text-sky-800">
                            {asset.category.replace('_', ' ').toUpperCase()}
                          </span>
                        </div>

                        <h4 className="font-bold text-sm text-slate-900">{asset.name}</h4>
                        <p className="text-xs text-slate-500">{asset.description}</p>

                        <div className="mt-2 pt-2 border-t border-slate-100 text-[11px] space-y-1">
                          {asset.capacity_litres && (
                            <div>Capacity: <strong>{Math.round(asset.capacity_litres).toLocaleString()} L</strong></div>
                          )}
                          {asset.area_hectares && (
                            <div>Water Body Area: <strong>{asset.area_hectares} ha</strong></div>
                          )}
                          <div>Status: <strong>{asset.status === 'functional' || asset.status === 'good' ? '✅ Good / Functional' : '⚠️ Maintenance Needed'}</strong></div>
                          {asset.active_blockages_count > 0 && (
                            <div className="text-rose-600 font-bold">
                              🚨 {asset.active_blockages_count} Active Blockage(s) Reported
                            </div>
                          )}
                        </div>

                        <div className="mt-3 pt-2 border-t border-slate-100">
                          <button
                            onClick={() => openReportForAsset(asset)}
                            className="w-full py-1.5 rounded-lg bg-amber-500 hover:bg-amber-600 text-slate-950 font-bold text-xs flex items-center justify-center space-x-1"
                          >
                            <AlertTriangle className="w-3.5 h-3.5" />
                            <span>Report Issue Here</span>
                          </button>
                        </div>
                      </div>
                    </Popup>
                  </Marker>
                ))}

                {/* 4. Blockage Report Pins with Merged Duplicate Count Badges */}
                {showBlockages && filteredBlockages.map(blk => (
                  <Marker
                    key={`blk-${blk.id}`}
                    position={[blk.latitude, blk.longitude]}
                    icon={createBlockageIcon(blk.severity, blk.is_cleared, blk.duplicate_count)}
                  >
                    <Popup className="custom-leaflet-popup">
                      <div className="p-1 min-w-[260px]">
                        <div className="flex items-center justify-between mb-1.5">
                          <span className="text-[10px] font-mono font-bold px-1.5 py-0.5 rounded bg-slate-100 text-slate-700">
                            {blk.ticket_no}
                          </span>
                          <span className={`text-[10px] font-bold px-2 py-0.5 rounded-full ${
                            blk.is_cleared 
                              ? 'bg-emerald-100 text-emerald-800' 
                              : blk.severity === 'critical'
                              ? 'bg-rose-100 text-rose-800'
                              : 'bg-amber-100 text-amber-800'
                          }`}>
                            {blk.is_cleared ? 'CLEARED' : `${blk.severity.toUpperCase()} CHOKE`}
                          </span>
                        </div>

                        <h4 className="font-bold text-sm text-slate-900">{blk.location_name}</h4>
                        <p className="text-xs text-slate-600 mt-1">{blk.description}</p>

                        {/* Merged Duplicate Reports Pill */}
                        <div className="mt-2 p-1.5 rounded-lg bg-slate-100 text-[11px] text-slate-700 flex items-center justify-between">
                          <span className="flex items-center space-x-1 font-semibold">
                            <Users className="w-3.5 h-3.5 text-jjm-600" />
                            <span>Merged Reports:</span>
                          </span>
                          <span className="font-black font-mono bg-white px-2 py-0.5 rounded-full border border-slate-200">
                            {blk.duplicate_count || 1} Citizen(s)
                          </span>
                        </div>

                        {/* Before Photo Preview Thumbnail */}
                        {blk.photo_url && (
                          <div className="mt-2 rounded-xl overflow-hidden h-28 bg-slate-950 border border-slate-200">
                            <img src={blk.photo_url} alt="Blockage Before" className="w-full h-full object-cover" />
                          </div>
                        )}

                        {/* Action buttons */}
                        <div className="mt-3 pt-2 border-t border-slate-100 flex items-center space-x-2">
                          {blk.is_cleared ? (
                            <button
                              onClick={() => setViewingProofBlockage(blk)}
                              className="w-full py-1.5 rounded-lg bg-emerald-600 text-white font-bold text-xs flex items-center justify-center space-x-1 hover:bg-emerald-700"
                            >
                              <ShieldCheck className="w-3.5 h-3.5" />
                              <span>View Before/After Proof</span>
                            </button>
                          ) : isOfficerOrAdmin ? (
                            <button
                              onClick={() => openClearBlockage(blk)}
                              className="w-full py-1.5 rounded-lg bg-emerald-600 text-white font-bold text-xs flex items-center justify-center space-x-1 hover:bg-emerald-700"
                            >
                              <ShieldCheck className="w-3.5 h-3.5" />
                              <span>Officer Clear Blockage</span>
                            </button>
                          ) : (
                            <div className="w-full py-1 text-center text-[10px] text-amber-700 font-semibold bg-amber-50 rounded-lg">
                              Pending Panchayat Officer Field Verification
                            </div>
                          )}
                        </div>
                      </div>
                    </Popup>
                  </Marker>
                ))}

              </MapContainer>
            )}
          </div>

          {/* Interactive Legend & Metadata Bar */}
          <div className="pt-3 border-t border-slate-100 dark:border-slate-700 flex flex-wrap items-center justify-between gap-4 text-xs text-slate-600 dark:text-slate-400">
            <div className="flex flex-wrap items-center gap-4">
              <span className="flex items-center space-x-1.5">
                <span className="w-3 h-3 rounded-full bg-[#0369a1]" />
                <span>Ponds / Eris (Lakes)</span>
              </span>
              <span className="flex items-center space-x-1.5">
                <span className="w-4 h-1 bg-[#10b981] rounded" />
                <span>Flowing Channel</span>
              </span>
              <span className="flex items-center space-x-1.5">
                <span className="w-4 h-1 bg-[#ef4444] rounded" />
                <span>Blocked Channel</span>
              </span>
              <span className="flex items-center space-x-1.5">
                <span className="w-3 h-3 rounded-full bg-[#ef4444]" />
                <span>Citizen Blockage Pin</span>
              </span>
              <span className="flex items-center space-x-1.5">
                <span className="w-3 h-3 rounded-full bg-[#10b981]" />
                <span>Cleared Work (Proof)</span>
              </span>
              <span className="flex items-center space-x-1.5">
                <span className="w-3 h-3 rounded bg-sky-400/50 border border-sky-500" />
                <span>Sentinel-2 NDWI Spread</span>
              </span>
            </div>

            <div className="font-semibold text-jjm-700 dark:text-sky-300">
              Active Blockages: {blockages.filter(b => !b.is_cleared).length} &bull; Cleared: {blockages.filter(b => b.is_cleared).length}
            </div>
          </div>

        </div>
      )}

      {/* ------------------------------------------------------------- */}
      {/* 2. PUBLIC BLOCKAGE FEED SUB-TAB (Before & After Transparency)  */}
      {/* ------------------------------------------------------------- */}
      {activeSubTab === 'public_reports' && (
        <div className="bg-white dark:bg-slate-800 rounded-3xl p-6 shadow-sm border border-slate-200 dark:border-slate-700 space-y-4">
          
          <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 pb-4 border-b border-slate-100 dark:border-slate-700">
            <div>
              <h3 className="text-xl font-black text-slate-900 dark:text-white">
                Public Water Blockage Transparency Feed
              </h3>
              <p className="text-xs text-slate-500 dark:text-slate-400">
                Live citizen blockage reports, location-merged duplicate tickets, and officer before/after verified clearance proofs
              </p>
            </div>

            <div className="flex items-center space-x-2">
              <select
                value={filterBlockageStatus}
                onChange={(e) => setFilterBlockageStatus(e.target.value)}
                className="px-3 py-1.5 rounded-xl border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-900 text-xs font-bold text-slate-800 dark:text-slate-200"
              >
                <option value="all">All Statuses ({blockages.length})</option>
                <option value="reported">Open Chokes ({blockages.filter(b => !b.is_cleared).length})</option>
                <option value="cleared">Cleared Works ({blockages.filter(b => b.is_cleared).length})</option>
              </select>
            </div>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-5">
            {filteredBlockages.map((blk) => (
              <div 
                key={blk.id}
                className="rounded-3xl border border-slate-200 dark:border-slate-700 overflow-hidden bg-slate-50/50 dark:bg-slate-900/40 hover:shadow-md transition-all flex flex-col justify-between"
              >
                <div>
                  {/* Photo Header */}
                  <div className="relative h-44 bg-slate-950 overflow-hidden">
                    <img 
                      src={blk.is_cleared && blk.after_photo_url ? blk.after_photo_url : blk.photo_url || '/evidence/karasangal_blockage_silt_before.jpg'} 
                      alt="Blockage Proof" 
                      className="w-full h-full object-cover" 
                    />
                    
                    <div className="absolute top-2.5 left-2.5 flex items-center space-x-1.5">
                      <span className="px-2 py-0.5 rounded-full bg-slate-900/80 backdrop-blur-md text-white font-mono font-bold text-[10px]">
                        {blk.ticket_no}
                      </span>
                      {blk.duplicate_count > 1 && (
                        <span className="px-2 py-0.5 rounded-full bg-sky-600 text-white font-bold text-[10px] flex items-center space-x-1">
                          <Users className="w-3 h-3" />
                          <span>{blk.duplicate_count} merged</span>
                        </span>
                      )}
                    </div>

                    <div className="absolute top-2.5 right-2.5">
                      <span className={`px-2.5 py-0.5 rounded-full font-bold text-[10px] uppercase shadow ${
                        blk.is_cleared 
                          ? 'bg-emerald-500 text-white' 
                          : blk.severity === 'critical'
                          ? 'bg-rose-600 text-white'
                          : 'bg-amber-500 text-slate-950'
                      }`}>
                        {blk.is_cleared ? 'CLEARED' : `${blk.severity} SEVERITY`}
                      </span>
                    </div>

                    {blk.is_cleared && (
                      <div className="absolute bottom-2 left-2 px-2 py-0.5 rounded-lg bg-emerald-950/80 text-emerald-300 text-[10px] font-bold flex items-center space-x-1">
                        <CheckCircle2 className="w-3 h-3 text-emerald-400" />
                        <span>Showing Cleared After-Photo</span>
                      </div>
                    )}
                  </div>

                  {/* Body Content */}
                  <div className="p-4 space-y-2">
                    <h4 className="font-bold text-sm text-slate-900 dark:text-white line-clamp-1">
                      {blk.location_name}
                    </h4>

                    <p className="text-xs text-slate-600 dark:text-slate-300 line-clamp-2">
                      {blk.description}
                    </p>

                    <div className="pt-2 border-t border-slate-200 dark:border-slate-800 text-[11px] space-y-1 text-slate-500">
                      <div>Asset Type: <strong className="uppercase">{blk.asset_type.replace('_', ' ')}</strong></div>
                      <div>Blockage: <strong className="capitalize">{blk.blockage_type.replace('_', ' ')}</strong></div>
                      {blk.is_mgnregs_nrm_eligible && (
                        <div className="text-teal-700 dark:text-teal-400 font-semibold flex items-center space-x-1">
                          <Sparkles className="w-3.5 h-3.5 shrink-0" />
                          <span>MGNREGS NRM Tagged: {blk.mgnregs_person_days} person-days</span>
                        </div>
                      )}
                    </div>
                  </div>
                </div>

                {/* Footer Action */}
                <div className="p-4 pt-0">
                  {blk.is_cleared ? (
                    <button
                      onClick={() => setViewingProofBlockage(blk)}
                      className="w-full py-2 rounded-xl bg-slate-900 dark:bg-white text-white dark:text-slate-900 font-bold text-xs hover:bg-slate-800 transition-all flex items-center justify-center space-x-1.5"
                    >
                      <Eye className="w-3.5 h-3.5" />
                      <span>Compare Before & After Proof</span>
                    </button>
                  ) : isOfficerOrAdmin ? (
                    <button
                      onClick={() => openClearBlockage(blk)}
                      className="w-full py-2 rounded-xl bg-emerald-600 hover:bg-emerald-700 text-white font-bold text-xs transition-all flex items-center justify-center space-x-1.5 shadow-md shadow-emerald-600/20"
                    >
                      <ShieldCheck className="w-3.5 h-3.5" />
                      <span>Officer Clear Blockage</span>
                    </button>
                  ) : (
                    <div className="py-1.5 text-center text-[11px] text-amber-700 dark:text-amber-400 font-medium bg-amber-50 dark:bg-amber-950/40 rounded-xl">
                      Under Panchayat Inspection
                    </div>
                  )}
                </div>

              </div>
            ))}
          </div>

        </div>
      )}

      {/* ------------------------------------------------------------- */}
      {/* 3. DESILTING PRIORITIES & MGNREGS NRM SUB-TAB                 */}
      {/* ------------------------------------------------------------- */}
      {activeSubTab === 'desilting_priorities' && (
        <DesiltingPrioritiesSection 
          onSelectAsset={(item) => {
            setActiveSubTab('map');
          }}
          onOpenClearance={openClearBlockage}
        />
      )}

      {/* ------------------------------------------------------------- */}
      {/* MODALS                                                        */}
      {/* ------------------------------------------------------------- */}

      {/* 1-Tap Resident Report Blockage Modal */}
      {reportModalOpen && (
        <ReportBlockageModal
          initialLocation={reportInitialLocation}
          initialAsset={reportInitialAsset}
          onClose={() => setReportModalOpen(false)}
          onReportCreated={(newRep) => {
            fetchData();
          }}
        />
      )}

      {/* Officer Clearance Modal with Mandatory Proof */}
      {clearModalOpen && selectedBlockageForClear && (
        <ClearBlockageModal
          blockage={selectedBlockageForClear}
          onClose={() => {
            setClearModalOpen(false);
            setSelectedBlockageForClear(null);
          }}
          onBlockageCleared={(clearedRep) => {
            fetchData();
          }}
        />
      )}

      {/* Before / After Proof Comparison Modal */}
      {viewingProofBlockage && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-slate-900/75 backdrop-blur-sm overflow-y-auto">
          <div className="bg-white dark:bg-slate-800 rounded-3xl max-w-2xl w-full p-6 shadow-2xl border border-slate-200 dark:border-slate-700 my-8">
            <div className="flex items-center justify-between pb-4 border-b border-slate-100 dark:border-slate-700">
              <div className="flex items-center space-x-2">
                <CheckCircle2 className="w-6 h-6 text-emerald-600" />
                <h3 className="text-lg font-black text-slate-900 dark:text-white">
                  Before vs After Cleared Work Proof &bull; {viewingProofBlockage.ticket_no}
                </h3>
              </div>
              <button 
                onClick={() => setViewingProofBlockage(null)} 
                className="p-1.5 text-slate-400 hover:text-slate-600"
              >
                ✕
              </button>
            </div>

            <div className="grid grid-cols-1 sm:grid-cols-2 gap-4 mt-4">
              <div className="rounded-2xl border border-rose-200 overflow-hidden bg-rose-50/20">
                <div className="p-2 bg-rose-100 text-rose-900 font-bold text-xs">
                  BEFORE CLEARING (REPORTED CHOKE)
                </div>
                <div className="h-48 bg-slate-950">
                  <img src={viewingProofBlockage.photo_url} alt="Before" className="w-full h-full object-cover" />
                </div>
                <div className="p-2.5 text-[11px] text-slate-600">
                  <p className="font-semibold text-slate-800">{viewingProofBlockage.location_name}</p>
                  <p className="text-slate-500 mt-0.5">{viewingProofBlockage.description}</p>
                </div>
              </div>

              <div className="rounded-2xl border border-emerald-200 overflow-hidden bg-emerald-50/20">
                <div className="p-2 bg-emerald-100 text-emerald-900 font-bold text-xs flex items-center justify-between">
                  <span>AFTER CLEARING (OFFICER SIGN-OFF)</span>
                  <span>✅ Flow Restored</span>
                </div>
                <div className="h-48 bg-slate-950">
                  <img src={viewingProofBlockage.after_photo_url || '/evidence/karasangal_blockage_cleared_after.jpg'} alt="After" className="w-full h-full object-cover" />
                </div>
                <div className="p-2.5 text-[11px] text-slate-600">
                  <p className="font-semibold text-emerald-700">
                    Sign-off: {viewingProofBlockage.cleared_by_name || 'Panchayat Officer'}
                  </p>
                  <p className="text-slate-500 mt-0.5">{viewingProofBlockage.clearing_notes}</p>
                </div>
              </div>
            </div>

            <div className="mt-4 pt-3 border-t border-slate-100 dark:border-slate-700 flex justify-end">
              <button
                onClick={() => setViewingProofBlockage(null)}
                className="px-5 py-2 rounded-xl bg-slate-900 dark:bg-white text-white dark:text-slate-900 text-xs font-bold"
              >
                Close
              </button>
            </div>
          </div>
        </div>
      )}

    </div>
  );
}

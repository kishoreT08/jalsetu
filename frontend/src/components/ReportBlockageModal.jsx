import React, { useState, useEffect } from 'react';
import axios from 'axios';
import { useTranslation } from 'react-i18next';
import { 
  X, MapPin, Camera, AlertTriangle, CheckCircle2, 
  Upload, Layers, Info, Users, Sparkles, Navigation
} from 'lucide-react';
import { useAuth } from '../context/AuthContext';

const API_BASE = 'http://127.0.0.1:8000/api/v1';

export default function ReportBlockageModal({ 
  initialLocation = null, 
  initialAsset = null, 
  onClose, 
  onReportCreated 
}) {
  const { t } = useTranslation();
  const { user } = useAuth();

  const [latitude, setLatitude] = useState(initialLocation?.lat || 12.9205);
  const [longitude, setLongitude] = useState(initialLocation?.lng || 80.0475);
  const [locationName, setLocationName] = useState(initialAsset?.name ? `Near ${initialAsset.name}` : 'Karasangal Water Feeder / Inlet Culvert');
  const [assetType, setAssetType] = useState(initialAsset?.asset_type || 'feeder_channel');
  const [waterBodyId, setWaterBodyId] = useState(initialAsset?.category === 'water_body' ? initialAsset.id : '');
  const [feederChannelId, setFeederChannelId] = useState(initialAsset?.category === 'feeder_channel' ? initialAsset.id : '');
  const [blockageType, setBlockageType] = useState('solid_waste');
  const [severity, setSeverity] = useState('high');
  const [description, setDescription] = useState('');
  const [photoUrl, setPhotoUrl] = useState('/evidence/karasangal_blockage_sample_upload.jpg');
  const [photoPreview, setPhotoPreview] = useState(null);
  const [citizenName, setCitizenName] = useState(user?.full_name || 'Resident');
  const [citizenPhone, setCitizenPhone] = useState(user?.phone_number || '');
  
  const [detectingGps, setDetectingGps] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [mergeNotice, setMergeNotice] = useState(null);
  const [isOfflineQueued, setIsOfflineQueued] = useState(false);

  // Auto detect GPS if user taps geolocation
  const detectGps = () => {
    if (!navigator.geolocation) {
      alert('Geolocation is not supported by your browser.');
      return;
    }
    setDetectingGps(true);
    navigator.geolocation.getCurrentPosition(
      (pos) => {
        setLatitude(parseFloat(pos.coords.latitude.toFixed(6)));
        setLongitude(parseFloat(pos.coords.longitude.toFixed(6)));
        setDetectingGps(false);
      },
      (err) => {
        console.warn('GPS detection failed, fallback to Karasangal center', err);
        setLatitude(12.9205);
        setLongitude(80.0475);
        setDetectingGps(false);
      },
      { timeout: 8000 }
    );
  };

  const handlePhotoUpload = (e) => {
    const file = e.target.files[0];
    if (file) {
      const reader = new FileReader();
      reader.onloadend = () => {
        setPhotoPreview(reader.result);
        setPhotoUrl(reader.result);
      };
      reader.readAsDataURL(file);
    }
  };

  const samplePhotoMock = (sampleName) => {
    const url = `/evidence/${sampleName}`;
    setPhotoUrl(url);
    setPhotoPreview(url);
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    if (!photoUrl) {
      alert('A photo of the water blockage is required for official field verification.');
      return;
    }

    setSubmitting(true);
    setMergeNotice(null);

    const payload = {
      asset_type: assetType,
      water_body_id: waterBodyId ? parseInt(waterBodyId) : null,
      feeder_channel_id: feederChannelId ? parseInt(feederChannelId) : null,
      location_name: locationName,
      latitude: parseFloat(latitude),
      longitude: parseFloat(longitude),
      blockage_type: blockageType,
      severity: severity,
      description: description || `Reported ${blockageType.replace('_', ' ')} blockage at ${locationName}`,
      photo_url: photoUrl,
      photo_size_kb: 750,
      citizen_name: citizenName,
      citizen_phone: citizenPhone
    };

    try {
      const res = await axios.post(`${API_BASE}/water-assets/blockages`, payload);
      
      // Check if duplicate merged (<50m proximity)
      if (res.status === 200 || res.data.duplicate_count > 1) {
        setMergeNotice({
          ticketNo: res.data.ticket_no,
          count: res.data.duplicate_count,
          message: `Your report was automatically merged with existing ticket #${res.data.ticket_no} located within 50 meters. Total citizen reports on this blockage: ${res.data.duplicate_count}. Desilting priority increased!`
        });
        setTimeout(() => {
          if (onReportCreated) onReportCreated(res.data);
          onClose();
        }, 3200);
      } else {
        if (onReportCreated) onReportCreated(res.data);
        onClose();
      }
    } catch (err) {
      console.warn('Network submission failed, queueing offline in localStorage...', err);
      // Offline fallback: save to localStorage queue
      try {
        const queued = JSON.parse(localStorage.getItem('jalsetu_offline_blockages') || '[]');
        const offlineReport = {
          ...payload,
          id: Date.now(),
          ticket_no: `OFFLINE-BLK-${Date.now().toString().slice(-4)}`,
          status: 'offline_queued',
          duplicate_count: 1,
          created_at: new Date().toISOString()
        };
        queued.push(offlineReport);
        localStorage.setItem('jalsetu_offline_blockages', JSON.stringify(queued));
        setIsOfflineQueued(true);
        setTimeout(() => {
          if (onReportCreated) onReportCreated(offlineReport);
          onClose();
        }, 2500);
      } catch (storageErr) {
        alert('Failed to submit report. Please check connection.');
      }
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-slate-900/70 backdrop-blur-sm overflow-y-auto">
      <div className="bg-white dark:bg-slate-800 rounded-3xl max-w-xl w-full p-6 shadow-2xl border border-slate-200 dark:border-slate-700 my-8">
        
        {/* Modal Header */}
        <div className="flex items-center justify-between pb-4 border-b border-slate-100 dark:border-slate-700">
          <div className="flex items-center space-x-3">
            <div className="w-10 h-10 rounded-2xl bg-amber-500/10 text-amber-600 dark:text-amber-400 flex items-center justify-center">
              <AlertTriangle className="w-6 h-6" />
            </div>
            <div>
              <h3 className="text-lg font-black text-slate-900 dark:text-white">
                1-Tap Resident Blockage Report
              </h3>
              <p className="text-xs text-slate-500 dark:text-slate-400">
                Karasangal GP Water Bodies & Supply Feeder Channels (Varathu Vaikkal)
              </p>
            </div>
          </div>
          <button 
            onClick={onClose}
            className="p-2 text-slate-400 hover:text-slate-600 dark:hover:text-slate-200 rounded-xl"
            aria-label="Close modal"
          >
            <X className="w-5 h-5" />
          </button>
        </div>

        {/* Proximity Merge Notice Banner */}
        {mergeNotice && (
          <div className="mt-4 p-4 rounded-2xl bg-sky-50 dark:bg-sky-950/40 border border-sky-200 dark:border-sky-800 flex items-start space-x-3">
            <Users className="w-5 h-5 text-sky-600 mt-0.5 shrink-0" />
            <div className="text-xs text-sky-900 dark:text-sky-200">
              <span className="font-bold block mb-1">Geospatial Duplicate Merged!</span>
              {mergeNotice.message}
            </div>
          </div>
        )}

        {/* Offline Queued Notice */}
        {isOfflineQueued && (
          <div className="mt-4 p-4 rounded-2xl bg-emerald-50 dark:bg-emerald-950/40 border border-emerald-200 dark:border-emerald-800 flex items-start space-x-3">
            <CheckCircle2 className="w-5 h-5 text-emerald-600 mt-0.5 shrink-0" />
            <div className="text-xs text-emerald-900 dark:text-emerald-200">
              <span className="font-bold block mb-1">Saved to Offline Queue</span>
              Network is offline. Your blockage report has been safely queued on your device and will synchronize automatically when connection is restored.
            </div>
          </div>
        )}

        {/* Report Form */}
        <form onSubmit={handleSubmit} className="mt-5 space-y-4">
          
          {/* Location Pin Details with GPS Button */}
          <div>
            <label className="block text-xs font-bold text-slate-700 dark:text-slate-300 mb-1.5 flex items-center justify-between">
              <span className="flex items-center space-x-1.5">
                <MapPin className="w-4 h-4 text-rose-500" />
                <span>Blockage Location (GPS Pin)</span>
              </span>
              <button
                type="button"
                onClick={detectGps}
                disabled={detectingGps}
                className="inline-flex items-center space-x-1 text-[11px] font-semibold text-jjm-600 dark:text-sky-400 hover:underline"
              >
                <Navigation className="w-3 h-3" />
                <span>{detectingGps ? 'Detecting GPS...' : 'Auto-Detect GPS'}</span>
              </button>
            </label>
            <div className="grid grid-cols-2 gap-2 mb-2">
              <input
                type="number"
                step="0.000001"
                value={latitude}
                onChange={(e) => setLatitude(e.target.value)}
                placeholder="Latitude"
                required
                className="w-full text-xs font-mono px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-900 text-slate-800 dark:text-slate-200"
              />
              <input
                type="number"
                step="0.000001"
                value={longitude}
                onChange={(e) => setLongitude(e.target.value)}
                placeholder="Longitude"
                required
                className="w-full text-xs font-mono px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-900 text-slate-800 dark:text-slate-200"
              />
            </div>
            <input
              type="text"
              value={locationName}
              onChange={(e) => setLocationName(e.target.value)}
              placeholder="e.g. Periya Eri North Ring Road Culvert"
              required
              className="w-full text-xs px-3 py-2.5 rounded-xl border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-900 text-slate-800 dark:text-slate-200"
            />
          </div>

          {/* Asset Category & Severity Grid */}
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
            <div>
              <label className="block text-xs font-bold text-slate-700 dark:text-slate-300 mb-1.5">
                Water Asset Type
              </label>
              <select
                value={assetType}
                onChange={(e) => setAssetType(e.target.value)}
                className="w-full text-xs px-3 py-2.5 rounded-xl border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-900 text-slate-800 dark:text-slate-200"
              >
                <option value="feeder_channel">Supply Feeder Channel (Varathu Vaikkal)</option>
                <option value="pond">Pond / Kulam / Kuttai</option>
                <option value="tank">Temple Tank / Oorani</option>
                <option value="well">Community Well / Source Inlet</option>
              </select>
            </div>

            <div>
              <label className="block text-xs font-bold text-slate-700 dark:text-slate-300 mb-1.5">
                Severity Level
              </label>
              <select
                value={severity}
                onChange={(e) => setSeverity(e.target.value)}
                className="w-full text-xs px-3 py-2.5 rounded-xl border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-900 text-slate-800 dark:text-slate-200 font-bold"
              >
                <option value="critical" className="text-rose-600">🚨 Critical (Total flow blocked / Flood risk)</option>
                <option value="high" className="text-orange-600">⚠️ High (Major choke / Overflowing banks)</option>
                <option value="medium" className="text-amber-600">🟡 Medium (Partial silt / Restricted flow)</option>
                <option value="low" className="text-emerald-600">🟢 Low (Minor weed growth / Debris)</option>
              </select>
            </div>
          </div>

          {/* Blockage Nature */}
          <div>
            <label className="block text-xs font-bold text-slate-700 dark:text-slate-300 mb-1.5">
              Type of Obstruction
            </label>
            <div className="grid grid-cols-2 gap-2 text-xs">
              {[
                { id: 'solid_waste', label: '🗑️ Solid Waste / Plastic Dump' },
                { id: 'heavy_silt', label: '🧱 Heavy Silt & Mud Accumulation' },
                { id: 'invasive_weeds', label: '🌿 Water Hyacinth / Weed Roots' },
                { id: 'bund_breach', label: '🌊 Bund Breach / Wall Collapse' }
              ].map(item => (
                <button
                  type="button"
                  key={item.id}
                  onClick={() => setBlockageType(item.id)}
                  className={`p-2.5 text-left rounded-xl border transition-all ${
                    blockageType === item.id
                      ? 'border-amber-500 bg-amber-50 dark:bg-amber-950/40 text-amber-900 dark:text-amber-200 font-bold'
                      : 'border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-900 text-slate-700 dark:text-slate-300'
                  }`}
                >
                  {item.label}
                </button>
              ))}
            </div>
          </div>

          {/* Mandatory Photo Proof Upload */}
          <div>
            <label className="block text-xs font-bold text-slate-700 dark:text-slate-300 mb-1.5 flex items-center justify-between">
              <span className="flex items-center space-x-1.5">
                <Camera className="w-4 h-4 text-jjm-600" />
                <span>Before Photo Proof (Mandatory for Inspection)</span>
              </span>
              <span className="text-[10px] text-amber-600 dark:text-amber-400 font-bold">Required</span>
            </label>

            {photoPreview ? (
              <div className="relative rounded-2xl overflow-hidden border border-slate-200 dark:border-slate-700 max-h-48 bg-slate-900">
                <img src={photoPreview} alt="Blockage Preview" className="w-full h-44 object-cover" />
                <button
                  type="button"
                  onClick={() => { setPhotoPreview(null); setPhotoUrl(''); }}
                  className="absolute top-2 right-2 p-1.5 bg-black/60 text-white rounded-full hover:bg-black/80"
                >
                  <X className="w-4 h-4" />
                </button>
              </div>
            ) : (
              <div className="border-2 border-dashed border-slate-300 dark:border-slate-700 rounded-2xl p-4 text-center hover:border-amber-500 transition-colors">
                <input
                  type="file"
                  accept="image/*"
                  onChange={handlePhotoUpload}
                  className="hidden"
                  id="blockage-photo-input"
                />
                <label
                  htmlFor="blockage-photo-input"
                  className="cursor-pointer flex flex-col items-center justify-center space-y-1"
                >
                  <Camera className="w-8 h-8 text-slate-400" />
                  <span className="text-xs font-bold text-jjm-600 dark:text-sky-400">
                    Take Photo or Upload from Camera
                  </span>
                  <span className="text-[10px] text-slate-400">
                    JPG, PNG or WebP with GPS EXIF
                  </span>
                </label>

                {/* Demo photo chips */}
                <div className="mt-3 pt-3 border-t border-slate-100 dark:border-slate-800 flex flex-wrap items-center justify-center gap-1.5 text-[10px]">
                  <span className="text-slate-400">Use Sample Photo:</span>
                  <button
                    type="button"
                    onClick={() => samplePhotoMock('karasangal_blockage_silt_before.jpg')}
                    className="px-2 py-0.5 rounded bg-slate-100 dark:bg-slate-700 text-slate-700 dark:text-slate-300 hover:bg-amber-100"
                  >
                    Silt Choke
                  </button>
                  <button
                    type="button"
                    onClick={() => samplePhotoMock('karasangal_blockage_waste_before.jpg')}
                    className="px-2 py-0.5 rounded bg-slate-100 dark:bg-slate-700 text-slate-700 dark:text-slate-300 hover:bg-amber-100"
                  >
                    Plastic Dump
                  </button>
                  <button
                    type="button"
                    onClick={() => samplePhotoMock('karasangal_blockage_weeds_before.jpg')}
                    className="px-2 py-0.5 rounded bg-slate-100 dark:bg-slate-700 text-slate-700 dark:text-slate-300 hover:bg-amber-100"
                  >
                    Hyacinth Weeds
                  </button>
                </div>
              </div>
            )}
          </div>

          {/* Description & Citizen Info */}
          <div>
            <label className="block text-xs font-bold text-slate-700 dark:text-slate-300 mb-1.5">
              Description / Notes
            </label>
            <textarea
              rows={2}
              value={description}
              onChange={(e) => setDescription(e.target.value)}
              placeholder="Provide any additional details about the blockage or water stagnation..."
              className="w-full text-xs px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-900 text-slate-800 dark:text-slate-200"
            />
          </div>

          <div className="grid grid-cols-2 gap-2">
            <div>
              <label className="block text-[11px] font-medium text-slate-500 mb-1">
                Your Name (Optional)
              </label>
              <input
                type="text"
                value={citizenName}
                onChange={(e) => setCitizenName(e.target.value)}
                placeholder="Resident Name"
                className="w-full text-xs px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-900 text-slate-800 dark:text-slate-200"
              />
            </div>
            <div>
              <label className="block text-[11px] font-medium text-slate-500 mb-1">
                Mobile Number (SMS Updates)
              </label>
              <input
                type="tel"
                value={citizenPhone}
                onChange={(e) => setCitizenPhone(e.target.value)}
                placeholder="9840XXXXXX"
                className="w-full text-xs px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-900 text-slate-800 dark:text-slate-200"
              />
            </div>
          </div>

          {/* MGNREGS Candidate Tag Notice */}
          <div className="p-3 rounded-2xl bg-teal-50 dark:bg-teal-950/40 border border-teal-200 dark:border-teal-800 text-[11px] text-teal-800 dark:text-teal-200 flex items-center space-x-2">
            <Sparkles className="w-4 h-4 text-teal-600 shrink-0" />
            <span>
              All verified channel chokes and silt reports are automatically ranked and tagged as <strong>MGNREGS NRM Works (Category I-A)</strong> for Panchayat desilting sanctions.
            </span>
          </div>

          {/* Action Buttons */}
          <div className="flex items-center justify-end space-x-3 pt-3 border-t border-slate-100 dark:border-slate-700">
            <button
              type="button"
              onClick={onClose}
              className="px-4 py-2.5 rounded-xl border border-slate-200 dark:border-slate-700 text-slate-600 dark:text-slate-300 font-bold text-xs hover:bg-slate-100 dark:hover:bg-slate-700"
            >
              Cancel
            </button>
            <button
              type="submit"
              disabled={submitting}
              className="px-6 py-2.5 rounded-xl bg-amber-500 hover:bg-amber-600 text-slate-950 font-black text-xs shadow-lg shadow-amber-500/20 transition-all flex items-center space-x-1.5 disabled:opacity-50"
            >
              <AlertTriangle className="w-4 h-4" />
              <span>{submitting ? 'Submitting Report...' : '1-Tap Submit Report'}</span>
            </button>
          </div>

        </form>

      </div>
    </div>
  );
}

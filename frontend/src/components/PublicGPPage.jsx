import React, { useState } from 'react';
import { useAuth } from '../context/AuthContext';
import {
  MapPin, Award, Droplets, Home, ListTodo, Users, ArrowLeft, Shield, AlertTriangle, LogIn
} from 'lucide-react';

export default function PublicGPPage({ onOpenLogin }) {
  const {
    publicGpData,
    publicGpError,
    routeLgdCode,
    publicGps,
    navigateToPublicGp,
    exitPublicGpRoute,
    user,
    isHigherRole,
    allowedGps,
    switchActiveGp,
  } = useAuth();
  const [section, setSection] = useState('overview');

  if (publicGpError) {
    return (
      <div className="max-w-3xl mx-auto px-4 py-12 text-center space-y-4">
        <div className="p-6 rounded-3xl bg-rose-50 dark:bg-rose-950/30 border border-rose-200 dark:border-rose-800">
          <AlertTriangle className="w-10 h-10 text-rose-500 mx-auto mb-2" />
          <h2 className="text-lg font-black text-slate-900 dark:text-white">
            Gram Panchayat Not Available (`/gp/{routeLgdCode}`)
          </h2>
          <p className="text-xs text-slate-600 dark:text-slate-300 mt-1">{publicGpError}</p>
        </div>
        <button
          onClick={exitPublicGpRoute}
          className="px-4 py-2 rounded-xl bg-jjm-600 text-white text-xs font-bold inline-flex items-center space-x-1.5"
        >
          <ArrowLeft className="w-4 h-4" />
          <span>Return to Main Portal</span>
        </button>
      </div>
    );
  }

  if (!publicGpData) {
    return (
      <div className="max-w-5xl mx-auto px-4 py-12 text-center text-slate-400 text-sm">
        Loading public Gram Panchayat portal...
      </div>
    );
  }

  const { profile, scorecard, households = [], waterAssets = {}, tasks = [], decisions = [] } = publicGpData;
  const summary = scorecard?.summary || {};
  const indicators = scorecard?.indicators || [];
  const sources = waterAssets?.water_sources || [];
  const bodies = waterAssets?.water_bodies || [];
  const canEnterThisGp = !isHigherRole && user && allowedGps.some((g) => g.id === profile.id);

  return (
    <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-6 space-y-6">
      {/* Public GP Header & Directory Switcher */}
      <div className="bg-gradient-to-r from-jjm-900 via-jjm-800 to-water-dark rounded-3xl p-6 text-white shadow-xl">
        <div className="flex flex-col md:flex-row md:items-center justify-between gap-4">
          <div>
            <div className="flex flex-wrap items-center gap-2 text-xs">
              <span className="px-2.5 py-0.5 rounded-full bg-white/15 font-bold">
                Public Panchayat Portal • /gp/{profile.lgd_code}
              </span>
              {profile.is_pilot && (
                <span className="px-2.5 py-0.5 rounded-full bg-emerald-400/20 text-emerald-200 font-bold">
                  Pilot GP
                </span>
              )}
              {profile.name?.includes('Sample Data') && (
                <span className="px-2.5 py-0.5 rounded-full bg-amber-400/25 text-amber-200 font-bold">
                  Sample Seed Data
                </span>
              )}
            </div>
            <h1 className="text-2xl sm:text-3xl font-black mt-2">{profile.name}</h1>
            <p className="text-xs text-sky-200 mt-1">
              LGD {profile.lgd_code} ({profile.gp_code}) • {profile.block_name} Block • {profile.district_name},{' '}
              {profile.state_name} • {profile.total_wards} Wards • Pop: {profile.total_population}
            </p>
          </div>

          <div className="flex flex-wrap items-center gap-2.5">
            {publicGps.length > 0 && (
              <select
                aria-label="Switch Public Gram Panchayat"
                value={profile.lgd_code}
                onChange={(e) => navigateToPublicGp(e.target.value)}
                className="px-3 py-2 rounded-xl bg-white/15 text-white border border-white/25 text-xs font-bold focus:outline-none"
              >
                {publicGps.map((g) => (
                  <option key={g.id} value={g.lgd_code} className="text-slate-900">
                    {g.name} ({g.gp_code})
                  </option>
                ))}
              </select>
            )}

            {canEnterThisGp ? (
              <button
                onClick={() => switchActiveGp(profile.id)}
                className="px-3.5 py-2 rounded-xl bg-emerald-500 hover:bg-emerald-600 text-white text-xs font-bold"
              >
                Open Full GP Workspace
              </button>
            ) : (
              <button
                onClick={onOpenLogin}
                className="px-3.5 py-2 rounded-xl bg-white text-jjm-900 text-xs font-bold inline-flex items-center space-x-1"
              >
                <LogIn className="w-3.5 h-3.5" />
                <span>Sign In</span>
              </button>
            )}

            <button
              onClick={exitPublicGpRoute}
              className="px-3 py-2 rounded-xl bg-white/10 hover:bg-white/20 text-white text-xs font-bold inline-flex items-center space-x-1"
            >
              <ArrowLeft className="w-3.5 h-3.5" />
              <span>Workspace</span>
            </button>
          </div>
        </div>

        {/* Summary KPI Strip */}
        <div className="grid grid-cols-2 sm:grid-cols-5 gap-3 mt-5 pt-4 border-t border-white/15 text-center">
          <div className="bg-white/10 rounded-2xl p-3">
            <span className="text-[10px] uppercase text-sky-200 block font-bold">PAI Score</span>
            <span className="text-xl font-black">{summary.normalized_score ?? 0}/100</span>
          </div>
          <div className="bg-white/10 rounded-2xl p-3">
            <span className="text-[10px] uppercase text-sky-200 block font-bold">Households</span>
            <span className="text-xl font-black">{households.length}</span>
          </div>
          <div className="bg-white/10 rounded-2xl p-3">
            <span className="text-[10px] uppercase text-sky-200 block font-bold">Water Assets</span>
            <span className="text-xl font-black">{sources.length + bodies.length}</span>
          </div>
          <div className="bg-white/10 rounded-2xl p-3">
            <span className="text-[10px] uppercase text-sky-200 block font-bold">Tasks</span>
            <span className="text-xl font-black">{tasks.length}</span>
          </div>
          <div className="bg-white/10 rounded-2xl p-3">
            <span className="text-[10px] uppercase text-sky-200 block font-bold">Decisions</span>
            <span className="text-xl font-black">{decisions.length}</span>
          </div>
        </div>
      </div>

      {/* Section Tabs */}
      <div className="flex flex-wrap gap-2">
        {[
          { id: 'overview', label: 'PAI Indicators', icon: Award },
          { id: 'assets', label: `Water Assets (${sources.length + bodies.length})`, icon: Droplets },
          ...(!isHigherRole ? [{ id: 'households', label: `Masked Households (${households.length})`, icon: Home }] : []),
          { id: 'tasks', label: `Tasks (${tasks.length})`, icon: ListTodo },
          { id: 'decisions', label: `Gram Sabha (${decisions.length})`, icon: Users },
        ].map((t) => {
          const Icon = t.icon;
          return (
            <button
              key={t.id}
              onClick={() => setSection(t.id)}
              className={`px-4 py-2 rounded-xl text-xs font-bold flex items-center space-x-1.5 border ${
                section === t.id
                  ? 'bg-jjm-600 text-white border-jjm-600'
                  : 'bg-white dark:bg-slate-800 text-slate-700 dark:text-slate-300 border-slate-200 dark:border-slate-700'
              }`}
            >
              <Icon className="w-3.5 h-3.5" />
              <span>{t.label}</span>
            </button>
          );
        })}
      </div>

      {/* Section Content */}
      {section === 'overview' && (
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          {indicators.length === 0 ? (
            <div className="col-span-2 p-8 text-center bg-white dark:bg-slate-800 rounded-2xl border border-slate-200 dark:border-slate-700 text-xs text-slate-500">
              No indicator data points recorded yet for {profile.name}.
            </div>
          ) : (
            indicators.map((ind) => (
              <div
                key={ind.code}
                className="p-4 rounded-2xl bg-white dark:bg-slate-800 border border-slate-200 dark:border-slate-700 flex items-center justify-between"
              >
                <div>
                  <span className="text-[11px] font-mono font-bold text-slate-400">{ind.code}</span>
                  <h3 className="text-sm font-bold text-slate-900 dark:text-white">{ind.name_en}</h3>
                  {ind.remarks && <p className="text-xs text-slate-500 mt-0.5">{ind.remarks}</p>}
                </div>
                <div className="text-right">
                  <span className="text-lg font-black text-jjm-700 dark:text-sky-400">
                    {ind.calculated_percentage}%
                  </span>
                  <span className="block text-[10px] uppercase font-bold text-slate-400">{ind.status}</span>
                </div>
              </div>
            ))
          )}
        </div>
      )}

      {section === 'assets' && (
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          {sources.length + bodies.length === 0 ? (
            <div className="col-span-2 p-8 text-center bg-white dark:bg-slate-800 rounded-2xl border text-xs text-slate-500">
              No water sources or water bodies registered for {profile.name} yet.
            </div>
          ) : (
            <>
              {sources.map((s) => (
                <div key={`s-${s.id}`} className="p-4 rounded-2xl bg-white dark:bg-slate-800 border border-slate-200 dark:border-slate-700">
                  <span className="text-[11px] font-mono font-bold text-sky-600">{s.source_code}</span>
                  <h4 className="font-bold text-sm">{s.name}</h4>
                  <p className="text-xs text-slate-500 mt-1">
                    Ward {s.ward_no} • {s.source_type} • {s.is_functional ? 'Functional' : 'Non-functional'}
                  </p>
                </div>
              ))}
              {bodies.map((b) => (
                <div key={`b-${b.id}`} className="p-4 rounded-2xl bg-white dark:bg-slate-800 border border-slate-200 dark:border-slate-700">
                  <span className="text-[11px] font-mono font-bold text-teal-600">{b.body_code}</span>
                  <h4 className="font-bold text-sm">{b.name}</h4>
                  <p className="text-xs text-slate-500 mt-1">
                    {b.area_hectares} ha • {b.is_desilted ? 'Desilted' : 'Desilting needed'}
                  </p>
                </div>
              ))}
            </>
          )}
        </div>
      )}

      {section === 'households' && (
        <div className="bg-white dark:bg-slate-800 rounded-2xl border border-slate-200 dark:border-slate-700 overflow-hidden">
          <div className="p-3 bg-sky-50 dark:bg-sky-950/30 border-b text-xs text-sky-800 dark:text-sky-200 flex items-center space-x-2">
            <Shield className="w-4 h-4" />
            <span>DPDP Privacy Shield: Resident names are masked in public view; House IDs only.</span>
          </div>
          <div className="divide-y divide-slate-100 dark:divide-slate-700">
            {households.length === 0 ? (
              <p className="p-6 text-center text-xs text-slate-500">No households recorded for {profile.name}.</p>
            ) : (
              households.map((h) => (
                <div key={h.id} className="p-3.5 flex items-center justify-between text-xs">
                  <div>
                    <span className="font-mono font-bold text-slate-900 dark:text-white">{h.house_id}</span>
                    <span className="ml-2 text-slate-500">Ward {h.ward_no} • {h.resident_name}</span>
                  </div>
                  <span className={`font-bold ${h.tap_functional ? 'text-emerald-600' : 'text-amber-600'}`}>
                    {h.has_tap_connection ? (h.tap_functional ? 'Tap Active' : 'Tap Faulty') : 'No Tap'}
                  </span>
                </div>
              ))
            )}
          </div>
        </div>
      )}

      {section === 'tasks' && (
        <div className="space-y-2.5">
          {tasks.length === 0 ? (
            <div className="p-6 text-center bg-white dark:bg-slate-800 rounded-2xl border text-xs text-slate-500">
              No remedial tasks recorded yet.
            </div>
          ) : (
            tasks.map((t) => (
              <div key={t.id} className="p-4 rounded-2xl bg-white dark:bg-slate-800 border border-slate-200 dark:border-slate-700 flex items-center justify-between text-xs">
                <div>
                  <span className="font-mono font-bold text-sky-600">{t.indicator_code || 'TASK'}</span>
                  <h4 className="font-bold text-sm text-slate-900 dark:text-white">{t.title}</h4>
                </div>
                <span className="px-2.5 py-1 rounded-full bg-slate-100 dark:bg-slate-700 font-bold uppercase">{t.status}</span>
              </div>
            ))
          )}
        </div>
      )}

      {section === 'decisions' && (
        <div className="space-y-2.5">
          {decisions.length === 0 ? (
            <div className="p-6 text-center bg-white dark:bg-slate-800 rounded-2xl border text-xs text-slate-500">
              No Gram Sabha decisions recorded yet.
            </div>
          ) : (
            decisions.map((d) => (
              <div key={d.id} className="p-4 rounded-2xl bg-white dark:bg-slate-800 border border-slate-200 dark:border-slate-700 text-xs">
                <div className="flex items-center justify-between">
                  <span className="font-mono font-bold text-purple-600">{d.resolution_number}</span>
                  <span className="uppercase font-bold text-slate-400">{d.status}</span>
                </div>
                <h4 className="font-bold text-sm mt-1">{d.agenda_topic}</h4>
                <p className="text-slate-500 mt-1">{d.decision_summary}</p>
              </div>
            ))
          )}
        </div>
      )}
    </div>
  );
}

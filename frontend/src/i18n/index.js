import i18n from 'i18next';
import { initReactI18next } from 'react-i18next';

// Auto-discover ALL language resource plugins dropped into ./locales/*.json with zero code edits
const localeModules = import.meta.glob('./locales/*.json', { eager: true });

const resources = {};
const discoveredLanguages = [];

for (const [filePath, mod] of Object.entries(localeModules)) {
  const payload = mod.default || mod;
  const filenameCode = filePath.split('/').pop().replace(/\.json$/i, '').toLowerCase();
  const meta = payload._meta || {};
  const code = (meta.code || filenameCode).toLowerCase();
  const translation = payload.translation || {};

  resources[code] = { translation };
  discoveredLanguages.push({
    code,
    label: meta.label || code.toUpperCase(),
    nativeName: meta.nativeName || meta.label || code.toUpperCase(),
    isMachineTranslated: Boolean(meta.isMachineTranslated),
    needsReview: Boolean(meta.needsReview),
  });
}

// Deterministic order: en, ta, hi first, then any newly dropped language plugins alphabetically
const PRIORITY = { en: 0, ta: 1, hi: 2 };
discoveredLanguages.sort((a, b) => {
  const pa = PRIORITY[a.code] ?? 99;
  const pb = PRIORITY[b.code] ?? 99;
  if (pa !== pb) return pa - pb;
  return a.code.localeCompare(b.code);
});

export const AVAILABLE_LANGUAGES = discoveredLanguages;

export function applyTranslationOverrides(mergedByLang) {
  if (!mergedByLang || typeof mergedByLang !== 'object') return;
  for (const [langCode, flatMap] of Object.entries(mergedByLang)) {
    if (!flatMap || typeof flatMap !== 'object') continue;
    for (const [dottedKey, value] of Object.entries(flatMap)) {
      i18n.addResource(langCode, 'translation', dottedKey, value);
    }
  }
}

i18n
  .use(initReactI18next)
  .init({
    resources,
    lng: 'en',
    fallbackLng: 'en',
    interpolation: {
      escapeValue: false,
    },
  });

export default i18n;

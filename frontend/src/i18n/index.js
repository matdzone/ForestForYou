import en from "./en.js";
import lt from "./lt.js";

export const DEFAULT_LANGUAGE = "lt";

const TRANSLATIONS = { lt, en };

export function getTranslations(language) {
  return TRANSLATIONS[language] || TRANSLATIONS[DEFAULT_LANGUAGE];
}

export function translate(language, key) {
  return getTranslations(language)[key] || TRANSLATIONS[DEFAULT_LANGUAGE][key] || key;
}

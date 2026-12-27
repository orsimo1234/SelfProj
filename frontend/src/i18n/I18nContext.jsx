import { createContext, useCallback, useContext, useEffect, useMemo, useRef, useState } from "react";
import en from "./en.json";
import he from "./he.json";

const DICTIONARIES = { he, en };

function normalizeLang(value) {
  return value === "en" ? "en" : "he";
}

function getInitialLang() {
  const envLang = import.meta.env.VITE_DEFAULT_LANG;
  if (envLang === "he" || envLang === "en") {
    return envLang;
  }
  return "he";
}

const I18nContext = createContext(null);

export function I18nProvider({ children, initialLang }) {
  const hasExplicitEnvLang =
    import.meta.env.VITE_DEFAULT_LANG === "he" || import.meta.env.VITE_DEFAULT_LANG === "en";
  const userOverriddenRef = useRef(Boolean(initialLang));

  const [lang, setLangState] = useState(() =>
    initialLang ? normalizeLang(initialLang) : getInitialLang()
  );

  const dir = lang === "he" ? "rtl" : "ltr";
  const isRtl = dir === "rtl";

  useEffect(() => {
    document.documentElement.lang = lang;
    document.documentElement.dir = dir;
  }, [lang, dir]);

  const setLang = useCallback((nextLang) => {
    userOverriddenRef.current = true;
    setLangState(normalizeLang(nextLang));
  }, []);

  const toggleLang = useCallback(() => {
    userOverriddenRef.current = true;
    setLangState((prev) => (prev === "he" ? "en" : "he"));
  }, []);

  // Priority: manual user toggle > VITE_DEFAULT_LANG > /api/config default_lang > "he".
  const applyServerDefaultLang = useCallback(
    (serverLang) => {
      if (userOverriddenRef.current || hasExplicitEnvLang) {
        return;
      }
      if (serverLang === "he" || serverLang === "en") {
        setLangState(serverLang);
      }
    },
    [hasExplicitEnvLang]
  );

  const t = useCallback(
    (key, params) => {
      const dict = DICTIONARIES[lang] || DICTIONARIES.he;
      let text = Object.prototype.hasOwnProperty.call(dict, key) ? dict[key] : key;
      if (params && typeof text === "string") {
        Object.entries(params).forEach(([paramKey, paramValue]) => {
          text = text.replaceAll(`{${paramKey}}`, String(paramValue));
        });
      }
      return text;
    },
    [lang]
  );

  const value = useMemo(
    () => ({
      lang,
      dir,
      isRtl,
      setLang,
      toggleLang,
      applyServerDefaultLang,
      t,
    }),
    [lang, dir, isRtl, setLang, toggleLang, applyServerDefaultLang, t]
  );

  return <I18nContext.Provider value={value}>{children}</I18nContext.Provider>;
}

export function useI18n() {
  const ctx = useContext(I18nContext);
  if (!ctx) {
    throw new Error("useI18n must be used within an I18nProvider.");
  }
  return ctx;
}

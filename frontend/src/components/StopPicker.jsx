import { useEffect, useId, useRef, useState } from "react";
import { Loader2, MapPin, Navigation } from "lucide-react";
import { useDebounce } from "../hooks/useDebounce";
import { useI18n } from "../i18n/I18nContext";
import { getLocalizedPlaceName, getLocalizedStopName, searchTransit } from "../services/api";
import {
  getEndpointKey,
  getEndpointLabel,
  isPlaceEndpoint,
  toPlaceEndpoint,
  toStopEndpoint,
} from "../utils/endpoints";

export default function StopPicker({
  label,
  placeholder,
  value,
  selectedStopFallback,
  quickAction,
  onSelect,
}) {
  const { lang, t } = useI18n();
  const inputId = useId();
  const blurTimerRef = useRef(null);
  const [text, setText] = useState(() => getEndpointLabel(value, lang));
  const [open, setOpen] = useState(false);
  const [options, setOptions] = useState({ stops: [], places: [] });
  const [loading, setLoading] = useState(false);
  const debouncedText = useDebounce(text.trim(), 220);

  useEffect(() => {
    setText(getEndpointLabel(value, lang));
  }, [value, lang]);

  useEffect(() => () => {
    if (blurTimerRef.current !== null) {
      window.clearTimeout(blurTimerRef.current);
    }
  }, []);

  useEffect(() => {
    if (!open || !debouncedText) {
      setOptions({ stops: [], places: [] });
      setLoading(false);
      return undefined;
    }

    const controller = new AbortController();
    setLoading(true);
    searchTransit(debouncedText, 8, controller.signal)
      .then((payload) => {
        setOptions({
          stops: Array.isArray(payload.stops) ? payload.stops : [],
          places: Array.isArray(payload.places) ? payload.places : [],
        });
        setLoading(false);
      })
      .catch((err) => {
        if (err.name !== "AbortError") {
          setOptions({ stops: [], places: [] });
          setLoading(false);
        }
      });
    return () => controller.abort();
  }, [open, debouncedText]);

  const clearBlurTimer = () => {
    if (blurTimerRef.current !== null) {
      window.clearTimeout(blurTimerRef.current);
      blurTimerRef.current = null;
    }
  };

  const hasOptions = options.places.length > 0 || options.stops.length > 0;
  const fallbackEndpoint = toStopEndpoint(selectedStopFallback);

  return (
    <div className="relative">
      <div className="mb-1 flex flex-wrap items-center justify-between gap-2">
        <label htmlFor={inputId} className="text-[11px] font-semibold text-slate-600">
          {label}
        </label>
        <div className="flex items-center gap-2">
          {quickAction}
          {fallbackEndpoint && getEndpointKey(fallbackEndpoint) !== getEndpointKey(value) && (
            <button
              type="button"
              onClick={() => {
                onSelect(fallbackEndpoint);
                setOpen(false);
              }}
              className="text-[11px] font-medium text-blue-600 hover:underline"
            >
              {t("useSelectedStop")}
            </button>
          )}
        </div>
      </div>

      <div className="flex items-center gap-2 rounded-xl border border-slate-200 bg-slate-50 px-3 py-2 focus-within:border-blue-400 focus-within:bg-white focus-within:ring-2 focus-within:ring-blue-100">
        {isPlaceEndpoint(value) ? (
          <Navigation className="h-3.5 w-3.5 shrink-0 text-emerald-600" aria-hidden="true" />
        ) : (
          <MapPin className="h-3.5 w-3.5 shrink-0 text-blue-600" aria-hidden="true" />
        )}
        <input
          id={inputId}
          type="text"
          value={text}
          onFocus={() => {
            clearBlurTimer();
            setOpen(true);
          }}
          onBlur={() => {
            clearBlurTimer();
            blurTimerRef.current = window.setTimeout(() => {
              setOpen(false);
              blurTimerRef.current = null;
            }, 150);
          }}
          onChange={(e) => {
            setText(e.target.value);
            if (value) {
              onSelect(null);
            }
            setOpen(true);
          }}
          placeholder={placeholder}
          className="w-full bg-transparent text-start text-sm text-slate-800 placeholder:text-slate-500 focus:outline-none"
        />
        {loading && <Loader2 className="h-3.5 w-3.5 animate-spin text-blue-600" aria-hidden="true" />}
      </div>

      {open && hasOptions && (
        <div className="absolute inset-x-0 top-full z-[1050] mt-1 max-h-56 overflow-y-auto rounded-xl border border-slate-200 bg-white p-1 shadow-lg">
          {options.places.length > 0 && (
            <div className="mb-1 border-b border-slate-100 pb-1">
              <p className="px-2.5 py-0.5 text-[10px] font-semibold uppercase text-slate-600">
                {t("placesSection")}
              </p>
              {options.places.map((place) => (
                <button
                  key={place.place_id}
                  type="button"
                  onMouseDown={(e) => {
                    e.preventDefault();
                    onSelect(toPlaceEndpoint(place));
                    setOpen(false);
                  }}
                  className="flex w-full items-center gap-2 rounded-lg px-2.5 py-1.5 text-start text-xs hover:bg-slate-50"
                >
                  <Navigation className="h-3.5 w-3.5 shrink-0 text-emerald-600" aria-hidden="true" />
                  <div className="min-w-0 flex-1">
                    <p className="truncate font-medium text-slate-800">
                      {getLocalizedPlaceName(place, lang)}
                    </p>
                    {place.address && (
                      <p className="truncate text-[10px] text-slate-600">{place.address}</p>
                    )}
                  </div>
                </button>
              ))}
            </div>
          )}

          {options.stops.length > 0 && (
            <div>
              <p className="px-2.5 py-0.5 text-[10px] font-semibold uppercase text-slate-600">
                {t("stopsSection")}
              </p>
              {options.stops.map((stop) => (
                <button
                  key={stop.stop_id}
                  type="button"
                  onMouseDown={(e) => {
                    e.preventDefault();
                    onSelect(toStopEndpoint(stop));
                    setOpen(false);
                  }}
                  className="flex w-full items-center justify-between gap-2 rounded-lg px-2.5 py-1.5 text-start text-xs hover:bg-slate-50"
                >
                  <span className="truncate font-medium text-slate-800">
                    {getLocalizedStopName(stop, lang)}
                  </span>
                  {stop.stop_code && (
                    <span className="shrink-0 font-mono text-[10px] text-slate-600">
                      {stop.stop_code}
                    </span>
                  )}
                </button>
              ))}
            </div>
          )}
        </div>
      )}
    </div>
  );
}

import { useCallback, useEffect, useState } from "react";
import {
  AlertTriangle,
  ArrowLeft,
  ArrowRight,
  Clock,
  RefreshCw,
  Route,
  Star,
} from "lucide-react";
import { useI18n } from "../i18n/I18nContext";
import {
  fetchStopArrivals,
  getLocalizedHeadsign,
  getLocalizedStopName,
} from "../services/api";

function formatShortTime(gtfsTime) {
  if (!gtfsTime || typeof gtfsTime !== "string") {
    return "";
  }
  const parts = gtfsTime.split(":");
  if (parts.length < 2) {
    return gtfsTime;
  }
  return `${parts[0].padStart(2, "0")}:${parts[1].padStart(2, "0")}`;
}

export default function ArrivalsBoard({
  stop,
  dataMode,
  isFavorite = false,
  onToggleFavorite,
  onPlanFromStop,
  onSelectRouteById,
  onDataSourceChange,
  onBack,
}) {
  const { lang, isRtl, t } = useI18n();
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [refreshTick, setRefreshTick] = useState(0);

  const loadArrivals = useCallback(
    (signal) => {
      if (!stop?.stop_id) {
        return;
      }
      setLoading(true);
      setError(null);
      fetchStopArrivals(stop.stop_id, { mode: dataMode, limit: 12 }, signal)
        .then((payload) => {
          setData(payload);
          setLoading(false);
          onDataSourceChange?.({
            dataSource: payload.data_source || "static",
            fallbackReason: payload.fallback_reason || null,
          });
        })
        .catch((err) => {
          if (err.name === "AbortError") {
            return;
          }
          setError(err.message || t("arrivalsError"));
          setLoading(false);
        });
    },
    [stop?.stop_id, dataMode, onDataSourceChange, t]
  );

  useEffect(() => {
    const controller = new AbortController();
    loadArrivals(controller.signal);
    return () => controller.abort();
  }, [loadArrivals, refreshTick]);

  const BackIcon = isRtl ? ArrowRight : ArrowLeft;
  const source = data?.data_source || "static";
  const fallbackReason = data?.fallback_reason || null;
  const fallbackKey = fallbackReason ? `fallbackReason_${fallbackReason}` : null;
  const translatedReason = fallbackKey ? t(fallbackKey) : null;
  const fallbackReasonText =
    translatedReason && translatedReason !== fallbackKey ? translatedReason : fallbackReason;

  let badgeClass = "bg-slate-100 text-slate-700";
  let badgeText = t("sourceStatic");
  if (source === "live") {
    badgeClass = "bg-emerald-50 text-emerald-700 border border-emerald-200";
    badgeText = t("sourceLive");
  } else if (source === "fallback") {
    badgeClass = "bg-amber-50 text-amber-800 border border-amber-200";
    badgeText = fallbackReasonText
      ? `${t("sourceFallback")} (${fallbackReasonText})`
      : t("sourceFallback");
  }

  return (
    <div className="flex flex-col gap-3 text-start">
      <div className="flex items-start justify-between gap-2">
        <div className="flex min-w-0 items-start gap-2">
          {onBack && (
            <button
              type="button"
              onClick={onBack}
              aria-label={t("back")}
              className="mt-0.5 rounded-lg p-1 text-slate-500 transition hover:bg-slate-100 hover:text-slate-800"
            >
              <BackIcon className="h-4 w-4" aria-hidden="true" />
            </button>
          )}
          <div className="min-w-0">
            <h2 className="truncate text-base font-bold text-slate-900">
              {getLocalizedStopName(stop, lang)}
            </h2>
            {stop.stop_code && (
              <p className="text-xs text-slate-500">
                {t("stopCodeLabel")} {stop.stop_code}
              </p>
            )}
          </div>
        </div>

        <div className="flex shrink-0 items-center gap-1">
          {onToggleFavorite && (
            <button
              type="button"
              onClick={() => onToggleFavorite(stop)}
              aria-label={isFavorite ? t("removeFavorite") : t("addFavorite")}
              className={`rounded-lg p-1.5 transition ${
                isFavorite
                  ? "bg-amber-50 text-amber-500 hover:bg-amber-100"
                  : "text-slate-400 hover:bg-slate-100 hover:text-slate-700"
              }`}
            >
              <Star
                className="h-4 w-4"
                fill={isFavorite ? "currentColor" : "none"}
                aria-hidden="true"
              />
            </button>
          )}

          <button
            type="button"
            onClick={() => setRefreshTick((tick) => tick + 1)}
            aria-label={t("refresh")}
            className="rounded-lg p-1.5 text-slate-500 transition hover:bg-slate-100 hover:text-slate-800"
          >
            <RefreshCw
              className={`h-4 w-4 ${loading ? "animate-spin" : ""}`}
              aria-hidden="true"
            />
          </button>
        </div>
      </div>

      <div className="flex flex-wrap items-center justify-between gap-2">
        <span
          className={`inline-flex items-center gap-1.5 rounded-full px-2.5 py-1 text-[11px] font-semibold ${badgeClass}`}
        >
          {source === "fallback" && <AlertTriangle className="h-3.5 w-3.5" aria-hidden="true" />}
          <span>{badgeText}</span>
        </span>

        {onPlanFromStop && (
          <button
            type="button"
            onClick={() => onPlanFromStop(stop)}
            className="inline-flex items-center gap-1 rounded-full border border-blue-200 bg-blue-50 px-2.5 py-1 text-[11px] font-semibold text-blue-700 transition hover:bg-blue-100"
          >
            <Route className="h-3 w-3" aria-hidden="true" />
            <span>{t("planFromHere")}</span>
          </button>
        )}
      </div>

      {loading && !data && (
        <div className="space-y-2 py-2">
          {[0, 1, 2].map((idx) => (
            <div key={idx} className="h-12 animate-pulse rounded-xl bg-slate-100" />
          ))}
        </div>
      )}

      {error && (
        <div className="rounded-xl border border-rose-200 bg-rose-50 px-3 py-2.5 text-xs text-rose-700">
          {error}
        </div>
      )}

      {!loading && !error && data?.arrivals?.length === 0 && (
        <div className="flex items-center gap-2 rounded-xl border border-slate-200 bg-slate-50 px-3 py-4 text-xs text-slate-600">
          <Clock className="h-4 w-4 shrink-0 text-slate-400" aria-hidden="true" />
          <span>{t("noArrivals")}</span>
        </div>
      )}

      {data?.arrivals?.length > 0 && (
        <ul className="divide-y divide-slate-100 rounded-xl border border-slate-200 bg-white">
          {data.arrivals.map((item) => {
            const color = `#${(item.route_color || "2563EB").replace("#", "")}`;
            const minsLabel =
              item.minutes_until <= 0
                ? t("arrivingNow")
                : t("arrivingInMin", { n: item.minutes_until });

            return (
              <li key={`${item.trip_id}-${item.arrival_time}`}>
                <button
                  type="button"
                  onClick={() => onSelectRouteById?.(item.route_id)}
                  className="flex w-full items-center justify-between gap-2.5 px-3 py-2.5 text-start transition hover:bg-slate-50"
                >
                  <div className="flex min-w-0 items-center gap-2.5">
                    <span
                      className="inline-flex min-w-10 shrink-0 items-center justify-center rounded-lg px-2 py-1 text-xs font-bold text-white shadow-sm"
                      style={{ backgroundColor: color }}
                    >
                      {item.route_short_name}
                    </span>
                    <div className="min-w-0">
                      <p className="truncate text-sm font-medium text-slate-800">
                        {getLocalizedHeadsign(item, lang)}
                      </p>
                      <p className="font-mono text-[11px] text-slate-500">
                        {formatShortTime(item.arrival_time)}
                      </p>
                    </div>
                  </div>
                  <span
                    className={`shrink-0 text-xs font-bold ${
                      item.minutes_until <= 2 ? "text-emerald-600" : "text-slate-900"
                    }`}
                  >
                    {minsLabel}
                  </span>
                </button>
              </li>
            );
          })}
        </ul>
      )}
    </div>
  );
}

import { ArrowLeft, ArrowRight, Loader2, MapPin, X } from "lucide-react";
import { useI18n } from "../i18n/I18nContext";
import {
  getLocalizedHeadsign,
  getLocalizedRouteName,
  getLocalizedStopName,
} from "../services/api";

export default function RouteDetailView({
  routeDetail,
  loading,
  error,
  activeDirectionIndex,
  onChangeDirection,
  onSelectStop,
  onClose,
}) {
  const { lang, isRtl, t } = useI18n();
  const BackIcon = isRtl ? ArrowRight : ArrowLeft;
  const route = routeDetail?.route;
  const directions = routeDetail?.directions || [];
  const activeDirection = directions[activeDirectionIndex] || directions[0] || null;
  const badgeColor = `#${(route?.route_color || "2563EB").replace("#", "")}`;

  return (
    <div className="flex flex-col gap-3 text-start">
      <div className="flex items-start justify-between gap-2">
        <div className="flex min-w-0 items-center gap-2">
          <button
            type="button"
            onClick={onClose}
            aria-label={t("back")}
            className="rounded-lg p-1 text-slate-500 transition hover:bg-slate-100 hover:text-slate-800"
          >
            <BackIcon className="h-4 w-4" aria-hidden="true" />
          </button>

          {route && (
            <span
              className="inline-flex min-w-10 shrink-0 items-center justify-center rounded-lg px-2 py-1 text-xs font-bold text-white"
              style={{ backgroundColor: badgeColor }}
            >
              {route.route_short_name}
            </span>
          )}

          <div className="min-w-0">
            <h2 className="truncate text-sm font-bold text-slate-900">
              {route ? getLocalizedRouteName(route, lang) : t("loadingRoute")}
            </h2>
            {activeDirection && (
              <p className="truncate text-xs text-slate-500">
                {getLocalizedHeadsign(activeDirection, lang)}
              </p>
            )}
          </div>
        </div>

        <button
          type="button"
          onClick={onClose}
          aria-label={t("close")}
          className="rounded-lg p-1 text-slate-400 transition hover:bg-slate-100 hover:text-slate-700"
        >
          <X className="h-4 w-4" aria-hidden="true" />
        </button>
      </div>

      {loading && (
        <div className="flex items-center gap-2 py-4 text-xs text-slate-500">
          <Loader2 className="h-4 w-4 animate-spin text-blue-600" aria-hidden="true" />
          <span>{t("loadingRoute")}</span>
        </div>
      )}

      {error && (
        <div className="rounded-xl border border-rose-200 bg-rose-50 px-3 py-2.5 text-xs text-rose-700">
          {error}
        </div>
      )}

      {directions.length > 1 && (
        <div className="flex gap-1.5 rounded-xl bg-slate-100 p-1">
          {directions.map((dir, idx) => (
            <button
              key={dir.direction_id}
              type="button"
              onClick={() => onChangeDirection(idx)}
              className={`flex-1 truncate rounded-lg px-2.5 py-1.5 text-xs font-semibold transition ${
                idx === activeDirectionIndex
                  ? "bg-white text-slate-900 shadow-sm"
                  : "text-slate-600 hover:text-slate-900"
              }`}
            >
              {getLocalizedHeadsign(dir, lang) || `${t("directionLabel")} ${dir.direction_id + 1}`}
            </button>
          ))}
        </div>
      )}

      {activeDirection?.stops?.length > 0 && (
        <ol className="divide-y divide-slate-100 rounded-xl border border-slate-200 bg-white">
          {activeDirection.stops.map((stop, idx) => (
            <li key={`${stop.stop_id}-${idx}`}>
              <button
                type="button"
                onClick={() => onSelectStop(stop)}
                className="flex w-full items-center gap-2.5 px-3 py-2 text-start transition hover:bg-slate-50"
              >
                <span
                  className="h-2.5 w-2.5 shrink-0 rounded-full border-2 bg-white"
                  style={{ borderColor: badgeColor }}
                  aria-hidden="true"
                />
                <span className="min-w-0 flex-1 truncate text-sm text-slate-800">
                  {getLocalizedStopName(stop, lang)}
                </span>
                <MapPin className="h-3.5 w-3.5 shrink-0 text-slate-400" aria-hidden="true" />
              </button>
            </li>
          ))}
        </ol>
      )}
    </div>
  );
}

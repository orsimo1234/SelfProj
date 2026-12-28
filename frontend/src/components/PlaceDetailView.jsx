import { ArrowLeft, ArrowRight, MapPin, Navigation, Route } from "lucide-react";
import { useI18n } from "../i18n/I18nContext";
import { getLocalizedPlaceName, getLocalizedStopName } from "../services/api";

export default function PlaceDetailView({
  place,
  nearbyStops = [],
  onBack,
  onPlanToPlace,
  onPlanFromPlace,
  onSelectStop,
}) {
  const { lang, isRtl, t } = useI18n();
  const BackIcon = isRtl ? ArrowRight : ArrowLeft;

  return (
    <div className="flex flex-col gap-3 text-start">
      <div className="flex items-start gap-2">
        <button
          type="button"
          onClick={onBack}
          aria-label={t("back")}
          className="mt-0.5 rounded-lg p-1 text-slate-500 transition hover:bg-slate-100 hover:text-slate-800"
        >
          <BackIcon className="h-4 w-4" aria-hidden="true" />
        </button>
        <div className="min-w-0 flex-1">
          <div className="flex items-center gap-1.5">
            <Navigation className="h-4 w-4 shrink-0 text-emerald-600" aria-hidden="true" />
            <h2 className="truncate text-base font-bold text-slate-900">
              {getLocalizedPlaceName(place, lang)}
            </h2>
          </div>
          {place.address && <p className="mt-0.5 text-xs text-slate-600">{place.address}</p>}
        </div>
      </div>

      <div className="grid grid-cols-2 gap-2">
        <button
          type="button"
          onClick={() => onPlanToPlace(place)}
          className="inline-flex items-center justify-center gap-1.5 rounded-xl bg-blue-600 px-3 py-2 text-xs font-semibold text-white transition hover:bg-blue-700"
        >
          <Route className="h-3.5 w-3.5" aria-hidden="true" />
          <span>{t("planToHere")}</span>
        </button>
        <button
          type="button"
          onClick={() => onPlanFromPlace(place)}
          className="inline-flex items-center justify-center gap-1.5 rounded-xl border border-slate-200 bg-white px-3 py-2 text-xs font-semibold text-slate-700 transition hover:bg-slate-50"
        >
          <Navigation className="h-3.5 w-3.5" aria-hidden="true" />
          <span>{t("planFromHere")}</span>
        </button>
      </div>

      {nearbyStops.length > 0 && (
        <div>
          <h3 className="mb-1.5 text-xs font-semibold text-slate-700">
            {t("nearbyStopsHint")}
          </h3>
          <ul className="divide-y divide-slate-100 rounded-xl border border-slate-200 bg-white">
            {nearbyStops.map(({ stop, distance }) => (
              <li key={stop.stop_id}>
                <button
                  type="button"
                  onClick={() => onSelectStop(stop)}
                  className="flex w-full items-center justify-between gap-2 px-3 py-2 text-start transition hover:bg-slate-50"
                >
                  <span className="flex min-w-0 items-center gap-2">
                    <MapPin className="h-4 w-4 shrink-0 text-blue-600" aria-hidden="true" />
                    <span className="truncate text-sm text-slate-800">
                      {getLocalizedStopName(stop, lang)}
                    </span>
                  </span>
                  <span className="shrink-0 text-xs text-slate-600">
                    {t("walkDistance", { m: distance })}
                  </span>
                </button>
              </li>
            ))}
          </ul>
        </div>
      )}
    </div>
  );
}

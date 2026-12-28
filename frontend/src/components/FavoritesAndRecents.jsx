import { History, MapPin, Star, Trash2 } from "lucide-react";
import { useI18n } from "../i18n/I18nContext";
import { getLocalizedRouteName, getLocalizedStopName } from "../services/api";
import { normalizeRouteColor } from "../utils/format";

export default function FavoritesAndRecents({
  favorites = [],
  recents = [],
  onSelectStop,
  onSelectRoute,
  onRemoveFavorite,
  onClearRecents,
}) {
  const { lang, t } = useI18n();

  return (
    <div className="mt-4 space-y-4 text-start">
      <section>
        <div className="mb-2 flex items-center gap-1.5 text-xs font-semibold text-slate-700">
          <Star className="h-3.5 w-3.5 text-amber-500" fill="currentColor" aria-hidden="true" />
          <h3>{t("favoritesTitle")}</h3>
        </div>

        {favorites.length === 0 ? (
          <p className="rounded-xl border border-dashed border-slate-200 bg-slate-50 px-3 py-2.5 text-xs text-slate-600">
            {t("favoritesEmpty")}
          </p>
        ) : (
          <ul className="divide-y divide-slate-100 rounded-xl border border-slate-200 bg-white">
            {favorites.map((stop) => (
              <li key={stop.stop_id} className="flex items-center gap-1 pe-1.5">
                <button
                  type="button"
                  onClick={() => onSelectStop?.(stop)}
                  className="flex min-w-0 flex-1 items-center gap-2.5 px-3 py-2 text-start transition hover:bg-slate-50"
                >
                  <MapPin className="h-4 w-4 shrink-0 text-blue-600" aria-hidden="true" />
                  <div className="min-w-0 flex-1">
                    <p className="truncate text-sm font-medium text-slate-800">
                      {getLocalizedStopName(stop, lang)}
                    </p>
                    {stop.stop_code && (
                      <p className="text-[11px] text-slate-500">
                        {t("stopCodeLabel")} {stop.stop_code}
                      </p>
                    )}
                  </div>
                </button>
                <button
                  type="button"
                  onClick={() => onRemoveFavorite?.(stop)}
                  aria-label={t("removeFavorite")}
                  className="rounded-lg p-1.5 text-amber-500 transition hover:bg-amber-50"
                >
                  <Star className="h-3.5 w-3.5" fill="currentColor" aria-hidden="true" />
                </button>
              </li>
            ))}
          </ul>
        )}
      </section>

      <section>
        <div className="mb-2 flex items-center justify-between gap-2">
          <div className="flex items-center gap-1.5 text-xs font-semibold text-slate-700">
            <History className="h-3.5 w-3.5 text-slate-500" aria-hidden="true" />
            <h3>{t("recentsTitle")}</h3>
          </div>
          {recents.length > 0 && (
            <button
              type="button"
              onClick={onClearRecents}
              className="inline-flex items-center gap-1 rounded-md px-1.5 py-0.5 text-[11px] font-medium text-slate-500 transition hover:bg-slate-100 hover:text-rose-600"
            >
              <Trash2 className="h-3 w-3" aria-hidden="true" />
              <span>{t("clearRecents")}</span>
            </button>
          )}
        </div>

        {recents.length === 0 ? (
          <p className="rounded-xl border border-dashed border-slate-200 bg-slate-50 px-3 py-2.5 text-xs text-slate-600">
            {t("recentsEmpty")}
          </p>
        ) : (
          <ul className="divide-y divide-slate-100 rounded-xl border border-slate-200 bg-white">
            {recents.map((entry) => {
              if (entry.type === "route") {
                const route = entry.item;
                const badgeColor = normalizeRouteColor(route.route_color);
                return (
                  <li key={`route-${route.route_id}`}>
                    <button
                      type="button"
                      onClick={() => onSelectRoute?.(route)}
                      className="flex w-full items-center gap-2.5 px-3 py-2 text-start transition hover:bg-slate-50"
                    >
                      <span
                        className="inline-flex min-w-9 shrink-0 items-center justify-center rounded-md px-1.5 py-0.5 text-xs font-bold text-white"
                        style={{ backgroundColor: badgeColor }}
                      >
                        {route.route_short_name}
                      </span>
                      <span className="truncate text-sm text-slate-800">
                        {getLocalizedRouteName(route, lang)}
                      </span>
                    </button>
                  </li>
                );
              }

              const stop = entry.item;
              return (
                <li key={`stop-${stop.stop_id}`}>
                  <button
                    type="button"
                    onClick={() => onSelectStop?.(stop)}
                    className="flex w-full items-center gap-2.5 px-3 py-2 text-start transition hover:bg-slate-50"
                  >
                    <MapPin className="h-4 w-4 shrink-0 text-slate-500" aria-hidden="true" />
                    <span className="truncate text-sm text-slate-800">
                      {getLocalizedStopName(stop, lang)}
                    </span>
                  </button>
                </li>
              );
            })}
          </ul>
        )}
      </section>
    </div>
  );
}

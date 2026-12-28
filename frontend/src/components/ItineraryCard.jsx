import { ChevronDown, ChevronUp, Footprints } from "lucide-react";
import { useI18n } from "../i18n/I18nContext";
import { getLocalizedStopName } from "../services/api";
import { formatShortTime, normalizeRouteColor } from "../utils/format";

export default function ItineraryCard({
  itinerary,
  idx,
  isSelected,
  isFastest,
  expandedLegs,
  onSelect,
  onToggleLeg,
  onSelectRouteById,
  onFocusStop,
}) {
  const { lang, t } = useI18n();
  const walkMinutes = itinerary.legs.reduce(
    (sum, leg) => (leg.type === "walk" ? sum + (leg.duration_minutes || 0) : sum),
    0
  );

  const handleCardKeyDown = (event) => {
    if (event.target === event.currentTarget && (event.key === "Enter" || event.key === " ")) {
      event.preventDefault();
      onSelect();
    }
  };

  return (
    <article
      role="button"
      tabIndex={0}
      onClick={onSelect}
      onKeyDown={handleCardKeyDown}
      className={`cursor-pointer rounded-xl border bg-white p-3 shadow-sm transition focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-blue-500 ${
        isSelected
          ? "border-blue-500 ring-2 ring-blue-100"
          : "border-slate-200 hover:border-blue-300"
      }`}
    >
      <div className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-100 pb-2">
        <div className="flex items-center gap-1.5">
          <div dir="ltr" className="font-mono text-sm font-bold text-slate-900">
            {formatShortTime(itinerary.departure_time)} →{" "}
            {formatShortTime(itinerary.arrival_time)}
          </div>
          {isFastest && (
            <span className="rounded-full bg-emerald-50 px-2 py-0.5 text-[10px] font-bold text-emerald-700">
              {t("fastestBadge")}
            </span>
          )}
        </div>
        <div className="flex flex-wrap items-center gap-1.5">
          {walkMinutes > 0 && (
            <span className="inline-flex items-center gap-1 rounded-full bg-emerald-50 px-2 py-0.5 text-[11px] font-medium text-emerald-700">
              <Footprints className="h-3 w-3" aria-hidden="true" />
              <span>{t("totalWalkBadge", { n: walkMinutes })}</span>
            </span>
          )}
          <span className="rounded-full bg-slate-100 px-2 py-0.5 text-[11px] font-medium text-slate-700">
            {itinerary.transfers === 0 ? t("directTrip") : t("oneTransfer")}
          </span>
          <span className="rounded-full bg-blue-50 px-2 py-0.5 text-[11px] font-bold text-blue-700">
            {t("durationMin", { n: itinerary.total_minutes })}
          </span>
        </div>
      </div>

      <div className="mt-2.5 space-y-2">
        {itinerary.legs.map((leg, legIdx) => {
          if (leg.type === "walk") {
            const isAccess = legIdx === 0;
            const isEgress = legIdx === itinerary.legs.length - 1;
            let walkText = t("walkLeg", {
              m: leg.distance_meters,
              n: leg.duration_minutes,
            });
            if (isAccess) {
              walkText = t("walkToStop", {
                stop: getLocalizedStopName(leg.to_stop, lang),
                m: leg.distance_meters,
                n: leg.duration_minutes,
              });
            } else if (isEgress) {
              walkText = t("walkToDest", {
                dest: getLocalizedStopName(leg.to_stop, lang),
                m: leg.distance_meters,
                n: leg.duration_minutes,
              });
            }
            return (
              <div
                key={`walk-${legIdx}`}
                className="flex items-start gap-2 rounded-lg bg-slate-50 px-2.5 py-1.5 text-xs text-slate-700"
              >
                <Footprints className="mt-0.5 h-3.5 w-3.5 shrink-0 text-emerald-600" aria-hidden="true" />
                <span>{walkText}</span>
              </div>
            );
          }

          const color = normalizeRouteColor(leg.route_color);
          const legKey = `${idx}-${leg.trip_id}-${legIdx}`;
          const hasStops = Array.isArray(leg.stops) && leg.stops.length >= 2;
          const isExpanded = Boolean(expandedLegs[legKey]);

          return (
            <div key={`transit-${leg.trip_id}-${legIdx}`} className="rounded-lg p-1.5">
              <button
                type="button"
                onClick={(e) => {
                  e.stopPropagation();
                  onSelectRouteById?.(leg.route_id);
                }}
                className="flex w-full items-start gap-2.5 rounded-lg p-1 text-start transition hover:bg-slate-50"
              >
                <span
                  className="mt-0.5 inline-flex min-w-10 shrink-0 items-center justify-center rounded-md px-2 py-0.5 text-xs font-bold text-white"
                  style={{ backgroundColor: color }}
                >
                  {leg.route_short_name}
                </span>
                <div className="min-w-0 flex-1 text-xs">
                  <p className="font-semibold text-slate-800">
                    {t("boardAndAlight", {
                      from: getLocalizedStopName(leg.from_stop, lang),
                      to: getLocalizedStopName(leg.to_stop, lang),
                    })}
                  </p>
                  <p className="mt-0.5 text-[11px] text-slate-600">
                    <span dir="ltr">
                      {formatShortTime(leg.departure_time)}–{formatShortTime(leg.arrival_time)}
                    </span>
                    {!hasStops && <> · {t("stopsLegCount", { n: leg.stops_count })}</>}
                  </p>
                </div>
              </button>

              {hasStops && (
                <div className="mt-0.5 ps-12">
                  <button
                    type="button"
                    onClick={(e) => {
                      e.stopPropagation();
                      onToggleLeg(legKey);
                    }}
                    aria-expanded={isExpanded}
                    className="inline-flex items-center gap-1 rounded-md px-1.5 py-0.5 text-[11px] font-medium text-blue-700 transition hover:bg-blue-50"
                  >
                    {isExpanded ? (
                      <ChevronUp className="h-3.5 w-3.5" aria-hidden="true" />
                    ) : (
                      <ChevronDown className="h-3.5 w-3.5" aria-hidden="true" />
                    )}
                    <span>
                      {isExpanded ? t("hideLegStops") : t("showLegStops", { n: leg.stops_count })}
                    </span>
                  </button>

                  {isExpanded && (
                    <ol
                      className="ms-2 mt-1.5 space-y-1 border-s-2 ps-3"
                      style={{ borderColor: color }}
                    >
                      {leg.stops.map((stop, sIdx) => {
                        const isEndpoint = sIdx === 0 || sIdx === leg.stops.length - 1;
                        return (
                          <li key={`${stop.stop_id}-${stop.stop_sequence}`}>
                            <button
                              type="button"
                              onClick={(e) => {
                                e.stopPropagation();
                                onSelect();
                                onFocusStop?.(stop);
                              }}
                              className="flex w-full items-center justify-between gap-2 rounded px-1 py-0.5 text-start text-[11px] transition hover:bg-slate-100"
                            >
                              <span
                                className={`truncate ${
                                  isEndpoint ? "font-semibold text-slate-900" : "text-slate-700"
                                }`}
                              >
                                {getLocalizedStopName(stop, lang)}
                              </span>
                              <span dir="ltr" className="shrink-0 font-mono text-[10px] text-slate-600">
                                {formatShortTime(stop.arrival_time || stop.departure_time)}
                              </span>
                            </button>
                          </li>
                        );
                      })}
                    </ol>
                  )}
                </div>
              )}
            </div>
          );
        })}
      </div>
    </article>
  );
}

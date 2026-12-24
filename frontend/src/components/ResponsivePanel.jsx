import { ChevronDown, ChevronUp, MapPin, Server } from "lucide-react";

export default function ResponsivePanel({
  labels,
  expanded,
  onToggleExpand,
  health,
  hasError,
  dataMode,
}) {
  const isConnected = Boolean(health && health.status === "ok");

  return (
    <aside
      className={`fixed inset-x-0 bottom-0 z-[1000] flex flex-col rounded-t-3xl border-t border-slate-200 bg-white/95 shadow-2xl backdrop-blur-md transition-[height] duration-200 ease-out md:inset-x-auto md:bottom-4 md:start-4 md:top-32 md:h-auto md:w-96 md:rounded-2xl md:border ${
        expanded ? "h-[56dvh]" : "h-28"
      }`}
    >
      <button
        type="button"
        onClick={onToggleExpand}
        className="flex w-full shrink-0 flex-col items-center gap-1 px-4 pb-2 pt-2.5 md:hidden"
        aria-expanded={expanded}
        aria-label={expanded ? labels.collapsePanel : labels.expandPanel}
      >
        <span className="h-1 w-10 rounded-full bg-slate-300" aria-hidden="true" />
        <span className="flex items-center gap-1 text-xs font-medium text-slate-500">
          {expanded ? (
            <ChevronDown className="h-3.5 w-3.5" aria-hidden="true" />
          ) : (
            <ChevronUp className="h-3.5 w-3.5" aria-hidden="true" />
          )}
          {expanded ? labels.collapsePanel : labels.expandPanel}
        </span>
      </button>

      <div className="flex-1 overflow-y-auto px-4 pb-4 pt-1 md:pt-4">
        <div className="text-start">
          <h1 className="text-lg font-bold tracking-tight text-slate-900">{labels.title}</h1>
          <p className="mt-0.5 text-xs text-slate-600">{labels.subtitle}</p>
        </div>

        <div className="mt-4 flex flex-wrap items-center gap-2 text-xs">
          <span
            className={`inline-flex items-center gap-1.5 rounded-full px-2.5 py-1 font-medium ${
              isConnected
                ? "bg-emerald-50 text-emerald-700"
                : hasError
                  ? "bg-rose-50 text-rose-700"
                  : "bg-slate-100 text-slate-600"
            }`}
          >
            <Server className="h-3.5 w-3.5" aria-hidden="true" />
            <span>
              {isConnected
                ? labels.connected
                : hasError
                  ? labels.offline
                  : labels.checking}
            </span>
          </span>

          <span className="inline-flex items-center gap-1.5 rounded-full bg-blue-50 px-2.5 py-1 font-medium text-blue-700">
            <MapPin className="h-3.5 w-3.5" aria-hidden="true" />
            <span>
              {labels.stopsCountLabel}: {health?.stops_count ?? "—"}
            </span>
          </span>
        </div>

        <div className="mt-4 rounded-xl border border-dashed border-slate-200 bg-slate-50/80 p-3.5 text-start">
          <p className="text-sm font-semibold text-slate-800">{labels.shellReadyTitle}</p>
          <p className="mt-1 text-xs leading-relaxed text-slate-600">{labels.shellReadyBody}</p>
          <div className="mt-3 flex items-center justify-between border-t border-slate-200 pt-2.5 text-xs text-slate-500">
            <span>{labels.dataModeLabel}</span>
            <span className="font-mono uppercase text-slate-700">{dataMode}</span>
          </div>
        </div>
      </div>
    </aside>
  );
}

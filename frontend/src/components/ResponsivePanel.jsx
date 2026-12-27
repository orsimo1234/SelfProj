import { ChevronDown, ChevronUp } from "lucide-react";
import { useI18n } from "../i18n/I18nContext";

export default function ResponsivePanel({ expanded, onToggleExpand, children }) {
  const { t } = useI18n();

  return (
    <aside
      className={`fixed inset-x-0 bottom-0 z-[1000] flex flex-col rounded-t-3xl border-t border-slate-200 bg-white/95 shadow-2xl backdrop-blur-md transition-[height] duration-200 ease-out md:inset-x-auto md:bottom-4 md:start-4 md:top-32 md:h-auto md:w-96 md:rounded-2xl md:border ${
        expanded ? "h-[60dvh]" : "h-28"
      }`}
    >
      <button
        type="button"
        onClick={onToggleExpand}
        className="flex w-full shrink-0 flex-col items-center gap-1 px-4 pb-2 pt-2.5 md:hidden"
        aria-expanded={expanded}
        aria-label={expanded ? t("collapsePanel") : t("expandPanel")}
      >
        <span className="h-1 w-10 rounded-full bg-slate-300" aria-hidden="true" />
        <span className="flex items-center gap-1 text-xs font-medium text-slate-500">
          {expanded ? (
            <ChevronDown className="h-3.5 w-3.5" aria-hidden="true" />
          ) : (
            <ChevronUp className="h-3.5 w-3.5" aria-hidden="true" />
          )}
          {expanded ? t("collapsePanel") : t("expandPanel")}
        </span>
      </button>

      <div className="flex-1 overflow-y-auto px-4 pb-4 pt-1 md:pt-4">{children}</div>
    </aside>
  );
}

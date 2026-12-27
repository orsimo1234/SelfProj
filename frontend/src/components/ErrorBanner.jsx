import { AlertCircle, RefreshCw, X } from "lucide-react";
import { useI18n } from "../i18n/I18nContext";

export default function ErrorBanner({ message, onRetry, onDismiss, className = "" }) {
  const { t } = useI18n();

  if (!message) {
    return null;
  }

  return (
    <div
      role="alert"
      className={`flex items-start gap-2 rounded-xl border border-rose-200 bg-rose-50 px-3 py-2.5 text-start text-xs text-rose-800 ${className}`}
    >
      <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-rose-600" aria-hidden="true" />
      <div className="min-w-0 flex-1">
        <p className="leading-relaxed">{message}</p>
        {onRetry && (
          <button
            type="button"
            onClick={onRetry}
            className="mt-1.5 inline-flex items-center gap-1 rounded-md border border-rose-300 bg-white px-2 py-0.5 text-[11px] font-semibold text-rose-700 transition hover:bg-rose-100"
          >
            <RefreshCw className="h-3 w-3" aria-hidden="true" />
            <span>{t("retry")}</span>
          </button>
        )}
      </div>
      {onDismiss && (
        <button
          type="button"
          onClick={onDismiss}
          aria-label={t("dismiss")}
          className="rounded-md p-0.5 text-rose-500 transition hover:bg-rose-100 hover:text-rose-700"
        >
          <X className="h-3.5 w-3.5" aria-hidden="true" />
        </button>
      )}
    </div>
  );
}

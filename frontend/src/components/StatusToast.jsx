import { AlertTriangle, CheckCircle2, Info, X } from 'lucide-react';

export default function StatusToast({ toasts, onDismiss }) {
  if (!toasts.length) return null;

  return (
    <div className="fixed bottom-5 right-5 z-50 flex flex-col gap-2.5 max-w-sm w-full pointer-events-none">
      {toasts.map((toast) => {
        const tone =
          toast.type === 'error'
            ? 'border-rose-500/40 bg-rose-950/90 text-rose-100'
            : toast.type === 'warning'
              ? 'border-amber-500/40 bg-amber-950/90 text-amber-100'
              : 'border-emerald-500/40 bg-emerald-950/90 text-emerald-100';

        const Icon =
          toast.type === 'error'
            ? AlertTriangle
            : toast.type === 'warning'
              ? Info
              : CheckCircle2;

        return (
          <div
            key={toast.id}
            className={`pointer-events-auto flex items-start gap-3 rounded-2xl border px-4 py-3 shadow-2xl backdrop-blur-md animate-message-in ${tone}`}
          >
            <Icon className="w-5 h-5 shrink-0 mt-0.5" />
            <p className="text-sm leading-snug flex-1">{toast.message}</p>
            <button
              onClick={() => onDismiss(toast.id)}
              className="opacity-70 hover:opacity-100 transition-opacity"
              aria-label="Dismiss notification"
            >
              <X className="w-4 h-4" />
            </button>
          </div>
        );
      })}
    </div>
  );
}

import { AlertEvent } from "../types";

type Props = {
  alerts: AlertEvent[];
};

function formatLocalDateTime(value?: string): string {
  if (!value) return new Date().toLocaleString();
  const parsed = new Date(value);
  if (Number.isNaN(parsed.getTime())) return value;
  return parsed.toLocaleString([], {
    year: "numeric",
    month: "short",
    day: "2-digit",
    hour: "2-digit",
    minute: "2-digit",
    second: "2-digit",
    hour12: true,
    timeZoneName: "short",
  });
}

export function AlertPanel({ alerts }: Props) {
  return (
    <div className="rounded-3xl bg-white p-5 shadow-card ring-1 ring-black/5">
      <div className="flex items-center justify-between"><p className="font-mono text-xs uppercase text-black/50">Verified alerts</p><span className="rounded-full bg-danger/10 px-2 py-1 text-[10px] font-bold text-danger">LIVE</span></div>
      <div className="mt-3 space-y-2">
        {alerts.length === 0 && <p className="text-sm text-black/60">No alerts yet.</p>}
        {alerts.slice(0, 10).map((alert, idx) => (
          <div key={`${alert.title}-${idx}`} className="rounded-2xl border border-danger/20 bg-danger/5 p-3">
            <div className="flex items-center justify-between gap-2">
              <p className="text-sm font-semibold text-danger">{alert.title}</p>
              <span className="font-mono text-[11px] uppercase text-danger/80">{alert.severity || "info"}</span>
            </div>
            {alert.camera_name && <p className="text-xs text-danger/80">Camera: {alert.camera_name}</p>}
            {alert.prolonged && <p className="text-xs text-danger/80">Prolonged activity: user phone escalation triggered</p>}
            {alert.delivery_detail && <p className="text-xs text-danger/80">Phone: {alert.delivery_detail}</p>}
            <p className="font-mono text-xs text-danger/70">{formatLocalDateTime(alert.timestamp)}</p>
          </div>
        ))}
      </div>
    </div>
  );
}

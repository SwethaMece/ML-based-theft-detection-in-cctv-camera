import { DetectionLog } from "../types";

type Props = {
  rows: DetectionLog[];
};

function formatLocalDateTime(value: string): string {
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

export function HistoryTable({ rows }: Props) {
  return (
    <div className="rounded-3xl bg-white p-5 shadow-card ring-1 ring-black/5">
      <p className="font-mono text-xs uppercase text-black/50">Activity history</p>
      <div className="mt-3 overflow-auto">
        <table className="min-w-full text-sm">
          <thead>
            <tr className="text-left text-black/60">
              <th className="py-2 pr-4">Time</th>
              <th className="py-2 pr-4">Camera</th>
              <th className="py-2 pr-4">Label</th>
              <th className="py-2 pr-4">Confidence</th>
              <th className="py-2 pr-4">Context</th>
            </tr>
          </thead>
          <tbody>
            {rows.map((row) => (
              <tr key={row._id} className="border-t border-black/10">
                <td className="py-2 pr-4 font-mono text-xs">{formatLocalDateTime(row.created_at)}</td>
                <td className="py-2 pr-4">{row.camera_name}</td>
                <td className="py-2 pr-4 uppercase">{row.label}</td>
                <td className="py-2 pr-4">{Math.round(row.confidence * 100)}%</td>
                <td className="py-2 pr-4 text-xs text-black/60">{row.behavior || "—"}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}

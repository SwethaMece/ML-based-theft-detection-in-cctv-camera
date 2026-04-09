import { DetectionLog } from "../types";

type Props = {
  current: DetectionLog | null;
};

export function PredictionCard({ current }: Props) {
  const confidence = current ? Math.round(current.confidence * 100) : 0;
  return (
    <div className="rounded-2xl bg-white p-4 shadow-sm ring-1 ring-black/5">
      <p className="font-mono text-xs uppercase text-black/50">Prediction</p>
      <h2 className="mt-2 text-2xl font-semibold text-ink">{current?.label || "No data"}</h2>
      {current?.camera_name && <p className="mt-1 text-sm text-black/65">Camera: {current.camera_name}</p>}
      <div className="mt-4">
        <div className="mb-1 flex justify-between font-mono text-xs">
          <span>Confidence</span>
          <span>{confidence}%</span>
        </div>
        <div className="h-3 w-full overflow-hidden rounded-full bg-black/10">
          <div
            className="h-full bg-accent transition-all"
            style={{ width: `${confidence}%` }}
          />
        </div>
      </div>
    </div>
  );
}

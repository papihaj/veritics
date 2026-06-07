import { CheckCircle2, Circle } from "lucide-react";

const PHASES = [
  { label: "Phase 1", key: "phase 1" },
  { label: "Phase 2", key: "phase 2" },
  { label: "Phase 2b", key: "phase 2b" },
  { label: "Phase 3", key: "phase 3" },
  { label: "NDA / BLA", key: "nda" },
];

function getPhaseIndex(phase: string): number {
  const lower = phase.toLowerCase();
  if (lower.includes("nda") || lower.includes("bla") || lower.includes("approved")) return 4;
  if (lower.includes("3")) return 3;
  if (lower.includes("2b")) return 2;
  if (lower.includes("2")) return 1;
  if (lower.includes("1")) return 0;
  return -1;
}

interface PhaseTimelineProps {
  phase: string;
}

export function PhaseTimeline({ phase }: PhaseTimelineProps) {
  const currentIndex = getPhaseIndex(phase);
  if (currentIndex === -1) return null;

  return (
    <div className="w-full">
      <p className="text-xs font-semibold uppercase tracking-widest text-muted-foreground mb-3">
        Development Stage
      </p>
      <div className="flex items-center gap-0">
        {PHASES.map((p, idx) => {
          const isCompleted = idx < currentIndex;
          const isCurrent = idx === currentIndex;
          const isUpcoming = idx > currentIndex;
          const isLast = idx === PHASES.length - 1;

          return (
            <div key={p.key} className="flex items-center flex-1 last:flex-none">
              <div className="flex flex-col items-center">
                {isCompleted ? (
                  <CheckCircle2 className="w-5 h-5 text-indigo-500 shrink-0" />
                ) : isCurrent ? (
                  <div className="relative">
                    <div className="w-5 h-5 rounded-full bg-indigo-600 ring-4 ring-indigo-200 shrink-0" />
                    <span className="absolute -top-0.5 -right-0.5 w-2.5 h-2.5 rounded-full bg-indigo-400 animate-ping" />
                  </div>
                ) : (
                  <Circle className="w-5 h-5 text-slate-300 shrink-0" />
                )}
                <span
                  className={`mt-1.5 text-xs font-medium whitespace-nowrap ${
                    isCurrent
                      ? "text-indigo-700"
                      : isCompleted
                      ? "text-indigo-400"
                      : "text-slate-400"
                  }`}
                >
                  {p.label}
                </span>
              </div>
              {!isLast && (
                <div
                  className={`h-0.5 flex-1 mx-2 mb-4 rounded-full ${
                    idx < currentIndex ? "bg-indigo-400" : "bg-slate-200"
                  }`}
                />
              )}
            </div>
          );
        })}
      </div>
    </div>
  );
}

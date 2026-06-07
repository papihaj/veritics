import { useCountUp } from "@/hooks/useCountUp";

interface MetricCardProps {
  label: string;
  value: number;
  prefix?: string;
  suffix?: string;
  decimals?: number;
  accent?: "indigo" | "emerald" | "violet" | "cyan";
  description?: string;
}

const accentStyles = {
  indigo: "from-indigo-500/10 to-indigo-500/5 border-indigo-200 text-indigo-700",
  emerald: "from-emerald-500/10 to-emerald-500/5 border-emerald-200 text-emerald-700",
  violet: "from-violet-500/10 to-violet-500/5 border-violet-200 text-violet-700",
  cyan: "from-cyan-500/10 to-cyan-500/5 border-cyan-200 text-cyan-700",
};

const valueStyles = {
  indigo: "text-indigo-700",
  emerald: "text-emerald-700",
  violet: "text-violet-700",
  cyan: "text-cyan-700",
};

export function MetricCard({
  label,
  value,
  prefix = "",
  suffix = "",
  decimals = 0,
  accent = "indigo",
  description,
}: MetricCardProps) {
  const scaledTarget = decimals > 0 ? Math.round(value * Math.pow(10, decimals)) : value;
  const animated = useCountUp(scaledTarget);
  const display = decimals > 0
    ? (animated / Math.pow(10, decimals)).toFixed(decimals)
    : animated.toLocaleString();

  return (
    <div
      className={`relative rounded-xl border bg-gradient-to-br ${accentStyles[accent]} p-5 flex flex-col gap-1 overflow-hidden`}
    >
      <p className="text-xs font-semibold uppercase tracking-widest opacity-60">{label}</p>
      <p className={`text-3xl font-bold tabular-nums leading-none ${valueStyles[accent]}`}>
        {prefix}{display}{suffix}
      </p>
      {description && (
        <p className="text-xs opacity-60 mt-1 leading-snug">{description}</p>
      )}
    </div>
  );
}

import { ReactNode, CSSProperties } from "react";
import { cn } from "@/lib/utils";

interface GlassCardProps {
  children: ReactNode;
  className?: string;
  hover?: boolean;
  onClick?: () => void;
  style?: CSSProperties;
}

export function GlassCard({ children, className, hover = true, onClick, style }: GlassCardProps) {
  return (
    <div 
      className={cn(
        "glass-panel p-8 md:p-12",
        hover && "cursor-pointer",
        className
      )}
      onClick={onClick}
      style={style}
    >
      {children}
    </div>
  );
}

interface GlassIconProps {
  icon: ReactNode;
  className?: string;
  variant?: "default" | "primary" | "success" | "warning" | "destructive";
}

export function GlassIcon({ icon, className, variant = "default" }: GlassIconProps) {
  const variantStyles = {
    default: "bg-background/60 text-muted-foreground",
    primary: "bg-primary/20 text-primary border-primary/30",
    success: "bg-success-muted text-success border-success/30",
    warning: "bg-warning-muted text-warning border-warning/30",
    destructive: "bg-destructive-muted text-destructive border-destructive/30",
  };

  return (
    <div className={cn("glass-icon", variantStyles[variant], className)}>
      {icon}
    </div>
  );
}

interface StatusBadgeProps {
  status: "high" | "medium" | "low" | "warning" | "done";
  children: ReactNode;
}

export function StatusBadge({ status, children }: StatusBadgeProps) {
  const statusStyles = {
    high: "glass-badge-high",
    medium: "glass-badge-medium",
    low: "glass-badge-low",
    warning: "glass-badge-warning",
    done: "glass-badge-done",
  };

  return (
    <span className={statusStyles[status]}>
      {children}
    </span>
  );
}

interface ProgressBarProps {
  value: number;
  className?: string;
  showLabel?: boolean;
}

export function ProgressBar({ value, className, showLabel = false }: ProgressBarProps) {
  return (
    <div className={cn("flex items-center gap-4", className)}>
      <div className="glass-progress flex-1">
        <div 
          className="glass-progress-bar" 
          style={{ width: `${Math.min(100, Math.max(0, value))}%` }}
        />
      </div>
      {showLabel && (
        <span className="text-sm font-semibold text-primary min-w-[3rem] text-right">
          {value}%
        </span>
      )}
    </div>
  );
}

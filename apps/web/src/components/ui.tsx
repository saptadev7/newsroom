import type { ReactNode } from "react";

/* ---------------------------------------------------------------- helpers */

export function relTime(iso: string | null | undefined): string {
  if (!iso) return "never";
  const diff = (Date.now() - new Date(iso).getTime()) / 1000;
  if (diff < 0) return "now";
  if (diff < 60) return `${Math.round(diff)}s ago`;
  if (diff < 3600) return `${Math.round(diff / 60)}m ago`;
  if (diff < 86400) return `${Math.round(diff / 3600)}h ago`;
  return `${Math.round(diff / 86400)}d ago`;
}

export function istTime(iso: string | null | undefined): string {
  if (!iso) return "—";
  return new Intl.DateTimeFormat("en-GB", {
    day: "2-digit",
    month: "short",
    hour: "2-digit",
    minute: "2-digit",
    timeZone: "Asia/Kolkata",
  }).format(new Date(iso));
}

export function istDate(iso?: string | null): string {
  return new Intl.DateTimeFormat("en-GB", {
    weekday: "short",
    day: "numeric",
    month: "short",
    timeZone: "Asia/Kolkata",
  }).format(iso ? new Date(iso) : new Date());
}

export function pct(part: number, total: number): string {
  if (!total) return "0%";
  return `${Math.round((part / total) * 100)}%`;
}

/* ------------------------------------------------------------ status chip */

const STATUS_TONE: Record<string, string> = {
  published: "border-emerald-500/40 bg-emerald-500/10 text-emerald-300",
  approved: "border-emerald-500/30 bg-emerald-500/10 text-emerald-300",
  awaiting_approval: "border-amber-500/40 bg-amber-500/10 text-amber-300",
  revision_required: "border-rose-500/40 bg-rose-500/10 text-rose-300",
  needs_revision: "border-rose-500/40 bg-rose-500/10 text-rose-300",
  rejected: "border-rose-500/40 bg-rose-500/10 text-rose-300",
  verification_failed: "border-rose-500/40 bg-rose-500/10 text-rose-300",
  publication_failed: "border-rose-500/40 bg-rose-500/10 text-rose-300",
  publishing_blocked: "border-rose-500/40 bg-rose-500/10 text-rose-300",
  quality_check_failed: "border-rose-500/40 bg-rose-500/10 text-rose-300",
  image_generated: "border-violet-500/40 bg-violet-500/10 text-violet-300",
  design_pending: "border-violet-500/30 bg-violet-500/10 text-violet-300",
  editorial_review: "border-sky-500/40 bg-sky-500/10 text-sky-300",
  writing_pending: "border-amber-500/30 bg-amber-500/10 text-amber-300",
  draft_generated: "border-amber-500/30 bg-amber-500/10 text-amber-300",
  researching: "border-blue-500/40 bg-blue-500/10 text-blue-300",
  research_pending: "border-blue-500/30 bg-blue-500/10 text-blue-300",
  verified: "border-indigo-500/40 bg-indigo-500/10 text-indigo-300",
  archived: "border-neutral-700 bg-neutral-800/40 text-neutral-500",
  running: "border-blue-500/40 bg-blue-500/10 text-blue-300",
  pending: "border-neutral-700 bg-neutral-800/40 text-neutral-400",
  dead: "border-rose-500/50 bg-rose-500/10 text-rose-300",
  done: "border-emerald-500/30 bg-emerald-500/5 text-emerald-300",
  parked: "border-amber-500/40 bg-amber-500/10 text-amber-300",
};

export function StatusBadge({ status, className = "" }: { status: string; className?: string }) {
  const tone = STATUS_TONE[status] ?? "border-neutral-700 bg-neutral-800/40 text-neutral-400";
  return (
    <span className={`chip ${tone} ${className}`}>
      <span className="h-1 w-1 rounded-full bg-current" />
      {status.replaceAll("_", " ")}
    </span>
  );
}

/* ----------------------------------------------------------------- layout */

export function PageHeader({
  eyebrow,
  title,
  subtitle,
  right,
}: {
  eyebrow?: string;
  title: string;
  subtitle?: ReactNode;
  right?: ReactNode;
}) {
  return (
    <header className="flex flex-wrap items-start justify-between gap-3">
      <div>
        {eyebrow ? (
          <p className="text-[11px] font-medium uppercase tracking-[0.2em] text-neutral-600">
            {eyebrow}
          </p>
        ) : null}
        <h1 className="mt-1 text-[26px] font-semibold leading-tight tracking-tight text-neutral-50">
          {title}
        </h1>
        {subtitle ? <div className="mt-1.5 text-[13px] text-neutral-500">{subtitle}</div> : null}
      </div>
      {right ? <div className="flex items-center gap-2">{right}</div> : null}
    </header>
  );
}

export function SectionHeading({
  title,
  hint,
  right,
}: {
  title: string;
  hint?: string;
  right?: ReactNode;
}) {
  return (
    <div className="mb-3 flex items-end justify-between gap-3">
      <div>
        <h2 className="text-[11px] font-semibold uppercase tracking-[0.18em] text-neutral-500">
          {title}
        </h2>
        {hint ? <p className="mt-0.5 text-[11px] text-neutral-600">{hint}</p> : null}
      </div>
      {right}
    </div>
  );
}

export function Panel({
  children,
  className = "",
  as: Tag = "section",
}: {
  children: ReactNode;
  className?: string;
  as?: "section" | "div" | "article";
}) {
  return <Tag className={`panel ${className}`}>{children}</Tag>;
}

export function EmptyState({ title, hint }: { title: string; hint?: string }) {
  return (
    <div className="rounded-lg border border-dashed border-line/80 px-4 py-8 text-center">
      <p className="text-sm text-neutral-400">{title}</p>
      {hint ? <p className="mt-1 text-[11px] text-neutral-600">{hint}</p> : null}
    </div>
  );
}

/* ------------------------------------------------------------------- KPIs */

export function KpiCard({
  label,
  value,
  hint,
  tone = "default",
  spark,
}: {
  label: string;
  value: string;
  hint?: string;
  tone?: "default" | "good" | "warn" | "bad";
  spark?: number[];
}) {
  const ring =
    tone === "good"
      ? "border-emerald-500/30"
      : tone === "warn"
        ? "border-amber-500/30"
        : tone === "bad"
          ? "border-rose-500/40"
          : "border-line";
  const inkTone =
    tone === "good"
      ? "text-emerald-300"
      : tone === "warn"
        ? "text-amber-300"
        : tone === "bad"
          ? "text-rose-300"
          : "text-neutral-100";
  const stroke =
    tone === "good"
      ? "#34d399"
      : tone === "warn"
        ? "#fbbf24"
        : tone === "bad"
          ? "#fb7185"
          : "#94a3b8";

  return (
    <div className={`panel relative overflow-hidden border ${ring} px-4 py-3.5`}>
      <p className="text-[10px] font-semibold uppercase tracking-[0.16em] text-neutral-500">
        {label}
      </p>
      <p className={`mt-1.5 text-[26px] font-semibold leading-none tabular ${inkTone}`}>{value}</p>
      {hint ? <p className="mt-1.5 text-[11px] text-neutral-500">{hint}</p> : null}
      {spark && spark.length > 1 ? (
        <div className="pointer-events-none absolute bottom-2 right-2 opacity-70">
          <Sparkline values={spark} stroke={stroke} width={78} height={26} />
        </div>
      ) : null}
    </div>
  );
}

/* ----------------------------------------------------------------- charts */

export function Sparkline({
  values,
  stroke = "#e11d48",
  width = 120,
  height = 36,
}: {
  values: number[];
  stroke?: string;
  width?: number;
  height?: number;
}) {
  const max = Math.max(...values, 1);
  const min = Math.min(...values, 0);
  const span = max - min || 1;
  const step = values.length > 1 ? width / (values.length - 1) : width;
  const points = values.map((v, i) => {
    const x = i * step;
    const y = height - 2 - ((v - min) / span) * (height - 4);
    return `${x.toFixed(1)},${y.toFixed(1)}`;
  });
  return (
    <svg width={width} height={height} viewBox={`0 0 ${width} ${height}`} aria-hidden="true">
      <polyline
        points={points.join(" ")}
        fill="none"
        stroke={stroke}
        strokeWidth="1.6"
        strokeLinecap="round"
        strokeLinejoin="round"
      />
    </svg>
  );
}

export function ChartCard({
  title,
  hint,
  right,
  children,
  className = "",
}: {
  title: string;
  hint?: string;
  right?: ReactNode;
  children: ReactNode;
  className?: string;
}) {
  return (
    <section className={`panel p-4 ${className}`}>
      <div className="mb-4 flex items-start justify-between gap-3">
        <div>
          <h2 className="text-[12px] font-semibold uppercase tracking-[0.14em] text-neutral-400">
            {title}
          </h2>
          {hint ? <p className="mt-0.5 text-[11px] text-neutral-600">{hint}</p> : null}
        </div>
        {right}
      </div>
      {children}
    </section>
  );
}

const PALETTE = ["#38bdf8", "#e11d48", "#34d399", "#f59e0b", "#a78bfa", "#22d3ee", "#f472b6"];

export function BarChart({
  data,
  series,
  height = 170,
}: {
  data: { label: string; values: number[] }[];
  series: { name: string; color: string }[];
  height?: number;
}) {
  const padL = 4;
  const padB = 20;
  const padT = 8;
  const width = 640;
  const innerW = width - padL * 2;
  const innerH = height - padB - padT;
  const max = Math.max(1, ...data.flatMap((d) => d.values));
  const groupW = innerW / Math.max(data.length, 1);
  const barW = Math.max(3, Math.min(14, (groupW * 0.62) / series.length));
  const labelEvery = Math.ceil(data.length / 10);

  return (
    <div>
      <svg
        viewBox={`0 0 ${width} ${height}`}
        className="h-auto w-full"
        role="img"
        aria-label="bar chart"
      >
        {[0.25, 0.5, 0.75, 1].map((f) => (
          <line
            key={f}
            x1={padL}
            x2={width - padL}
            y1={padT + innerH * (1 - f)}
            y2={padT + innerH * (1 - f)}
            stroke="#222a33"
            strokeWidth="1"
            strokeDasharray={f === 1 ? undefined : "3 5"}
          />
        ))}
        {data.map((d, i) => {
          const groupX = padL + i * groupW;
          const totalW = barW * series.length + 2 * (series.length - 1);
          const startX = groupX + (groupW - totalW) / 2;
          return (
            <g key={d.label}>
              {d.values.map((v, si) => {
                const h = (v / max) * innerH;
                return (
                  <rect
                    key={si}
                    x={startX + si * (barW + 2)}
                    y={padT + innerH - h}
                    width={barW}
                    height={Math.max(v > 0 ? 1.5 : 0, h)}
                    rx="1.5"
                    fill={series[si]?.color ?? PALETTE[si % PALETTE.length]}
                  >
                    <title>{`${d.label} · ${series[si]?.name ?? ""}: ${v}`}</title>
                  </rect>
                );
              })}
              {i % labelEvery === 0 ? (
                <text
                  x={groupX + groupW / 2}
                  y={height - 5}
                  textAnchor="middle"
                  fontSize="9"
                  fill="#5b6672"
                >
                  {d.label}
                </text>
              ) : null}
            </g>
          );
        })}
      </svg>
      <div className="mt-1 flex flex-wrap gap-4">
        {series.map((s) => (
          <span key={s.name} className="flex items-center gap-1.5 text-[11px] text-neutral-500">
            <span className="h-2 w-2 rounded-sm" style={{ background: s.color }} />
            {s.name}
          </span>
        ))}
      </div>
    </div>
  );
}

export function HBar({
  items,
  color = "#e11d48",
  empty = "No data in this range.",
}: {
  items: { label: string; value: number; hint?: string }[];
  color?: string;
  empty?: string;
}) {
  if (items.length === 0) {
    return <p className="py-6 text-center text-sm text-neutral-600">{empty}</p>;
  }
  const max = Math.max(...items.map((i) => i.value), 1);
  return (
    <ul className="space-y-2.5">
      {items.map((item) => (
        <li key={item.label}>
          <div className="mb-1 flex items-baseline justify-between gap-3">
            <span className="truncate text-[12px] text-neutral-300" title={item.label}>
              {item.label}
            </span>
            <span className="tabular text-[11px] text-neutral-500">
              {item.hint ? <span className="mr-2 text-neutral-600">{item.hint}</span> : null}
              {item.value}
            </span>
          </div>
          <div className="h-1.5 overflow-hidden rounded-full bg-panel2">
            <div
              className="h-full rounded-full"
              style={{ width: `${Math.max(2, (item.value / max) * 100)}%`, background: color }}
            />
          </div>
        </li>
      ))}
    </ul>
  );
}

export function Funnel({
  stages,
}: {
  stages: { label: string; count: number; color: string }[];
}) {
  const top = Math.max(stages[0]?.count ?? 0, 1);
  return (
    <div className="space-y-2">
      {stages.map((s, i) => {
        const prev = i === 0 ? s.count : stages[i - 1].count;
        const drop = prev > 0 ? Math.round((s.count / prev) * 100) : 0;
        return (
          <div key={s.label} className="flex items-center gap-3">
            <span className="w-[86px] shrink-0 text-[11px] uppercase tracking-wide text-neutral-500">
              {s.label}
            </span>
            <div className="h-6 flex-1 overflow-hidden rounded-md bg-panel2/70">
              <div
                className="flex h-full items-center justify-end rounded-md pr-2 text-[10px] font-semibold text-ink/90 transition-all"
                style={{
                  width: `${Math.max((s.count / top) * 100, s.count > 0 ? 4 : 0)}%`,
                  background: s.color,
                  opacity: 0.9 - i * 0.07,
                }}
              >
                {s.count > 0 ? s.count : ""}
              </div>
            </div>
            <span className="w-[52px] shrink-0 text-right text-[11px] tabular text-neutral-600">
              {i === 0 ? "100%" : `${drop}%`}
            </span>
          </div>
        );
      })}
    </div>
  );
}

export function Donut({
  segments,
  centerLabel,
  centerValue,
}: {
  segments: { label: string; value: number; color: string }[];
  centerLabel: string;
  centerValue: string;
}) {
  const total = segments.reduce((a, s) => a + s.value, 0);
  const radius = 42;
  const circumference = 2 * Math.PI * radius;
  let offset = 0;

  return (
    <div className="flex flex-wrap items-center gap-6">
      <svg viewBox="0 0 120 120" className="h-[136px] w-[136px] shrink-0" role="img">
        <circle cx="60" cy="60" r={radius} fill="none" stroke="#171d24" strokeWidth="14" />
        {total > 0 &&
          segments.map((s) => {
            const len = (s.value / total) * circumference;
            const el = (
              <circle
                key={s.label}
                cx="60"
                cy="60"
                r={radius}
                fill="none"
                stroke={s.color}
                strokeWidth="14"
                strokeDasharray={`${len} ${circumference - len}`}
                strokeDashoffset={-offset}
                transform="rotate(-90 60 60)"
                strokeLinecap="butt"
              >
                <title>{`${s.label}: ${s.value}`}</title>
              </circle>
            );
            offset += len;
            return el;
          })}
        <text x="60" y="57" textAnchor="middle" fontSize="16" fontWeight="700" fill="#e7ecef">
          {centerValue}
        </text>
        <text x="60" y="71" textAnchor="middle" fontSize="8" fill="#5b6672">
          {centerLabel}
        </text>
      </svg>
      <ul className="min-w-[140px] flex-1 space-y-2">
        {segments.map((s) => (
          <li key={s.label} className="flex items-center justify-between gap-3 text-[12px]">
            <span className="flex items-center gap-2 text-neutral-400">
              <span className="h-2 w-2 rounded-sm" style={{ background: s.color }} />
              {s.label}
            </span>
            <span className="tabular text-neutral-500">
              {s.value} <span className="text-neutral-700">·</span> {pct(s.value, total)}
            </span>
          </li>
        ))}
      </ul>
    </div>
  );
}

export const chartPalette = PALETTE;

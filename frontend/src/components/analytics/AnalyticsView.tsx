import type {
  CategoryBreakdown,
  OverviewStats,
  StatusBreakdown,
  TrendPoint,
} from "../../lib/types";
import { niceLabel } from "../../lib/utils";

interface Props {
  overview: OverviewStats;
  categories: CategoryBreakdown[];
  statuses: StatusBreakdown[];
  trends: TrendPoint[];
}

export default function AnalyticsView({ overview, categories, statuses, trends }: Props) {
  const maxCategory = Math.max(1, ...categories.map((c) => c.count));

  return (
    <div className="analytics-grid">
      <article className="card">
        <h3>Operational Snapshot</h3>
        <p>Total: {overview.total_complaints}</p>
        <p>In Progress: {overview.in_progress}</p>
        <p>Resolved + Closed: {overview.resolved + overview.closed}</p>
        <p>Critical Open: {overview.critical_open}</p>
      </article>

      <article className="card">
        <h3>By Category</h3>
        {categories.map((c) => (
          <div key={c.category} className="bar-row">
            <span>{niceLabel(c.category)}</span>
            <div className="bar-track">
              <div
                className="bar-fill"
                style={{ width: `${(c.count / maxCategory) * 100}%` }}
              />
            </div>
            <b>{c.count}</b>
          </div>
        ))}
        {categories.length === 0 && <p className="muted">No data yet.</p>}
      </article>

      <article className="card">
        <h3>Status Mix</h3>
        {statuses.map((s) => (
          <p key={s.status}>
            {niceLabel(s.status)}: {s.count}
          </p>
        ))}
        {statuses.length === 0 && <p className="muted">No data yet.</p>}
      </article>

      <article className="card">
        <h3>12-Week Trend</h3>
        {trends.map((t) => (
          <p key={t.period}>
            {t.period}: Submitted {t.submitted}, Resolved {t.resolved}
          </p>
        ))}
        {trends.length === 0 && <p className="muted">No trend data yet.</p>}
      </article>
    </div>
  );
}

import type { OverviewStats } from "../../lib/types";

interface Props {
  overview: OverviewStats;
  departments: number;
  complaints: number;
}

export default function DashboardCards({ overview, departments, complaints }: Props) {
  const stats: [string, number][] = [
    ["Total Complaints", overview.total_complaints],
    ["In Progress", overview.in_progress],
    ["Resolved", overview.resolved + overview.closed],
    ["Critical Open", overview.critical_open],
    ["Departments", departments],
    ["Loaded Queue", complaints],
  ];

  return (
    <div className="stats-grid">
      {stats.map(([label, value], idx) => (
        <article
          key={label}
          className="stat-card"
          style={{ animationDelay: `${idx * 70}ms` }}
        >
          <p>{label}</p>
          <h3>{value}</h3>
        </article>
      ))}
    </div>
  );
}

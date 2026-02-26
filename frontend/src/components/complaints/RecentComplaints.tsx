import type { ComplaintSummary } from "../../lib/types";
import { getId, niceLabel } from "../../lib/utils";

const progressByStatus: Record<string, number> = {
  submitted: 15,
  routed: 30,
  assigned: 45,
  in_progress: 70,
  resolved: 100,
  closed: 100,
  escalated: 55,
  rejected: 100,
};

export default function RecentComplaints({ complaints }: { complaints: ComplaintSummary[] }) {
  if (!complaints.length) {
    return <p className="muted">No recent complaints yet.</p>;
  }

  return (
    <div className="recent-list">
      {complaints.map((c) => {
        const progress = progressByStatus[c.status] ?? 20;
        const pendingDays = c.created_at
          ? Math.max(
              0,
              Math.floor(
                (Date.now() - new Date(c.created_at).getTime()) / (1000 * 60 * 60 * 24)
              )
            )
          : 0;

        return (
          <article key={getId(c)} className="recent-card">
            <p className={`status-badge status-${c.status}`}>{niceLabel(c.status)}</p>
            <h4>{c.title}</h4>
            <p>Department: {c.department_id ?? "Pending Assignment"}</p>
            <p>Days pending: {pendingDays}</p>
            <div className="progress-track">
              <div className="progress-fill" style={{ width: `${progress}%` }} />
            </div>
          </article>
        );
      })}
    </div>
  );
}

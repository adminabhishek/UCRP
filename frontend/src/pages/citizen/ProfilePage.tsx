import { useEffect, useMemo, useState } from "react";
import type { ComplaintSummary, OverviewStats, UserProfile } from "../../lib/types";
import type { ApiRequestOptions } from "../../contexts/AuthContext";
import { getId, mergeComplaints, niceLabel } from "../../lib/utils";

interface Props {
  user: UserProfile;
  apiRequest: <T>(path: string, options?: ApiRequestOptions) => Promise<T>;
  localComplaints: ComplaintSummary[];
  onLogout?: () => Promise<void>;
}

export default function ProfilePage({
  user,
  apiRequest,
  localComplaints,
  onLogout,
}: Props) {
  const [apiComplaints, setApiComplaints] = useState<ComplaintSummary[]>([]);
  const [overview, setOverview] = useState<OverviewStats | null>(null);

  useEffect(() => {
    Promise.all([
      apiRequest<{ items: ComplaintSummary[] }>("/api/v1/complaints/my"),
      apiRequest<OverviewStats>("/api/v1/analytics/overview"),
    ])
      .then(([res, ov]) => {
        setApiComplaints(res.items ?? []);
        setOverview(ov);
      })
      .catch(() => {});
  }, []);

  const complaints = useMemo(
    () => mergeComplaints(apiComplaints, localComplaints),
    [apiComplaints, localComplaints]
  );

  const civicPulse = useMemo(() => {
    const today = new Date().toISOString().slice(0, 10);
    const reportedToday = complaints.filter((c) => c.created_at?.startsWith(today)).length;
    const resolved = complaints.filter((c) => c.status === "resolved" || c.status === "closed").length;
    const resolutionRate = complaints.length
      ? Math.round((resolved / complaints.length) * 100)
      : 0;
    const durations = complaints
      .filter((c) => (c.status === "resolved" || c.status === "closed") && c.created_at && c.updated_at)
      .map((c) => {
        const diff = new Date(c.updated_at as string).getTime() - new Date(c.created_at as string).getTime();
        return Math.max(0, diff / (1000 * 60 * 60 * 24));
      });
    const avgDays = durations.length
      ? (durations.reduce((s, v) => s + v, 0) / durations.length).toFixed(1)
      : "-";
    const counts = new Map<string, number>();
    for (const c of complaints) counts.set(c.category, (counts.get(c.category) ?? 0) + 1);
    const topCategory = Array.from(counts.entries()).sort((a, b) => b[1] - a[1])[0]?.[0] ?? "N/A";
    return { reportedToday, resolutionRate, avgDays, topCategory };
  }, [complaints]);

  return (
    <div className="citizen-page">
      {/* ── Civic Pulse ─────────────────────────────── */}
      <section className="civic-hero card">
        <div className="hero-main">
          <h2>Civic Pulse — Your Area at a Glance</h2>
          <div className="pulse-grid">
            <article className="pulse-card">
              <p>Issues Reported Today</p>
              <h3>{civicPulse.reportedToday}</h3>
            </article>
            <article className="pulse-card">
              <p>Resolution Rate (This Month)</p>
              <h3>{civicPulse.resolutionRate}%</h3>
            </article>
            <article className="pulse-card">
              <p>Avg Resolution Time</p>
              <h3>{civicPulse.avgDays === "-" ? "-" : `${civicPulse.avgDays} days`}</h3>
            </article>
            <article className="pulse-card">
              <p>Most Common Issue Category</p>
              <h3>{niceLabel(civicPulse.topCategory)}</h3>
            </article>
          </div>
        </div>
        {overview && (
          <div className="hero-cta-wrap" style={{ display: "grid", gap: 8 }}>
            <div className="pulse-card" style={{ textAlign: "center" }}>
              <p>Total Complaints</p>
              <h3>{overview.total_complaints}</h3>
            </div>
            <div className="pulse-card" style={{ textAlign: "center" }}>
              <p>Resolved</p>
              <h3 style={{ color: "var(--india-green)" }}>{overview.resolved}</h3>
            </div>
          </div>
        )}
      </section>

      {/* ── Profile & History ───────────────────────── */}
      <div className="profile-layout">
        <article className="card">
          <h2>My Profile</h2>
          <p><strong>Name:</strong> {user.full_name}</p>
          <p><strong>Email:</strong> {user.email}</p>
          <p><strong>Role:</strong> {niceLabel(user.role)}</p>
          <p><strong>Phone:</strong> {user.phone ?? "-"}</p>
          <button className="danger-btn" style={{ marginTop: 12 }} onClick={() => void onLogout?.()}>
            Logout
          </button>
        </article>

        <article className="card">
          <h3>Complaint History</h3>
          {complaints.length === 0 && <p className="muted">No complaints yet.</p>}
          {complaints.map((c) => (
            <div key={getId(c)} className="history-row">
              <p>{c.ticket_number}</p>
              <p>{c.title}</p>
              <p className={`status-badge status-${c.status}`}>{niceLabel(c.status)}</p>
            </div>
          ))}
        </article>
      </div>
    </div>
  );
}

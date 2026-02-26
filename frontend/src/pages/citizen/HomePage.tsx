import { useEffect, useMemo, useState } from "react";
import type { ComplaintSummary, OverviewStats, UserProfile } from "../../lib/types";
import type { ApiRequestOptions } from "../../contexts/AuthContext";
import { mergeComplaints, niceLabel } from "../../lib/utils";
import RecentComplaints from "../../components/complaints/RecentComplaints";

interface Props {
  user: UserProfile;
  apiRequest: <T>(path: string, options?: ApiRequestOptions) => Promise<T>;
  onNavigate: (tab: string) => void;
  localComplaints: ComplaintSummary[];
}

export default function HomePage({
  apiRequest,
  onNavigate,
  localComplaints,
}: Props) {
  const [overview, setOverview] = useState<OverviewStats | null>(null);
  const [apiComplaints, setApiComplaints] = useState<ComplaintSummary[]>([]);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    setBusy(true);
    Promise.all([
      apiRequest<OverviewStats>("/api/v1/analytics/overview"),
      apiRequest<{ items: ComplaintSummary[] }>("/api/v1/complaints/my"),
    ])
      .then(([ov, res]) => {
        setOverview(ov);
        setApiComplaints(res.items ?? []);
      })
      .catch((e) => setError(e instanceof Error ? e.message : "Failed to load"))
      .finally(() => setBusy(false));
  }, []);

  const complaints = useMemo(
    () => mergeComplaints(apiComplaints, localComplaints),
    [apiComplaints, localComplaints]
  );

  const civicPulse = useMemo(() => {
    const today = new Date().toISOString().slice(0, 10);
    const reportedToday = complaints.filter(
      (c) => c.created_at?.startsWith(today)
    ).length;
    const resolved = complaints.filter(
      (c) => c.status === "resolved" || c.status === "closed"
    ).length;
    const resolutionRate = complaints.length
      ? Math.round((resolved / complaints.length) * 100)
      : 0;

    const durations = complaints
      .filter(
        (c) =>
          (c.status === "resolved" || c.status === "closed") &&
          c.created_at &&
          c.updated_at
      )
      .map((c) => {
        const diff =
          new Date(c.updated_at as string).getTime() -
          new Date(c.created_at as string).getTime();
        return Math.max(0, diff / (1000 * 60 * 60 * 24));
      });
    const avgDays = durations.length
      ? (durations.reduce((s, v) => s + v, 0) / durations.length).toFixed(1)
      : "-";

    const counts = new Map<string, number>();
    for (const c of complaints) counts.set(c.category, (counts.get(c.category) ?? 0) + 1);
    const topCategory =
      Array.from(counts.entries()).sort((a, b) => b[1] - a[1])[0]?.[0] ?? "N/A";

    return { reportedToday, resolutionRate, avgDays, topCategory };
  }, [complaints]);

  return (
    <div className="citizen-page">
      {error && <div className="error-box">{error}</div>}
      {busy && <p className="muted">Loading...</p>}

      {/* Civic Pulse hero */}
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
              <h3>
                {civicPulse.avgDays === "-"
                  ? "-"
                  : `${civicPulse.avgDays} days`}
              </h3>
            </article>
            <article className="pulse-card">
              <p>Most Common Issue Category</p>
              <h3>{niceLabel(civicPulse.topCategory)}</h3>
            </article>
          </div>
        </div>
        <div className="hero-cta-wrap">
          <button
            className="report-cta"
            onClick={() => onNavigate("new_complaint")}
          >
            Report an Issue
          </button>
        </div>
      </section>

      {/* Recent complaints */}
      <section className="recent-strip card">
        <h3>My Recent Complaints</h3>
        <RecentComplaints complaints={complaints.slice(0, 8)} />
      </section>
    </div>
  );
}

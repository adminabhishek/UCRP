import { useEffect, useState } from "react";
import type {
  CategoryBreakdown,
  OverviewStats,
  StatusBreakdown,
  TrendPoint,
} from "../../lib/types";
import type { ApiRequestOptions } from "../../contexts/AuthContext";
import AnalyticsView from "../../components/analytics/AnalyticsView";

interface Props {
  apiRequest: <T>(path: string, options?: ApiRequestOptions) => Promise<T>;
}

export default function InsightsPage({ apiRequest }: Props) {
  const [overview, setOverview] = useState<OverviewStats | null>(null);
  const [categories, setCategories] = useState<CategoryBreakdown[]>([]);
  const [statuses, setStatuses] = useState<StatusBreakdown[]>([]);
  const [trends, setTrends] = useState<TrendPoint[]>([]);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    setBusy(true);
    Promise.all([
      apiRequest<OverviewStats>("/api/v1/analytics/overview"),
      apiRequest<CategoryBreakdown[]>("/api/v1/analytics/by-category"),
      apiRequest<StatusBreakdown[]>("/api/v1/analytics/by-status"),
      apiRequest<TrendPoint[]>("/api/v1/analytics/trends"),
    ])
      .then(([ov, cat, stat, tr]) => {
        setOverview(ov);
        setCategories(cat);
        setStatuses(stat);
        setTrends(tr);
      })
      .catch((e) =>
        setError(e instanceof Error ? e.message : "Failed to load analytics")
      )
      .finally(() => setBusy(false));
  }, []);

  return (
    <div className="citizen-page">
      <h2>Development & Resolution Insights</h2>
      {error && <div className="error-box">{error}</div>}
      {busy && <p className="muted">Loading analytics...</p>}
      {overview && (
        <AnalyticsView
          overview={overview}
          categories={categories}
          statuses={statuses}
          trends={trends}
        />
      )}
    </div>
  );
}

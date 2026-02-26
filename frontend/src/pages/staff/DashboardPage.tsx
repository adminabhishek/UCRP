import { useEffect, useState } from "react";
import type { ComplaintSummary, Department, OverviewStats } from "../../lib/types";
import type { ApiRequestOptions } from "../../contexts/AuthContext";
import DashboardCards from "../../components/analytics/DashboardCards";

interface Props {
  apiRequest: <T>(path: string, options?: ApiRequestOptions) => Promise<T>;
}

export default function DashboardPage({ apiRequest }: Props) {
  const [overview, setOverview] = useState<OverviewStats | null>(null);
  const [deptCount, setDeptCount] = useState(0);
  const [complaintCount, setComplaintCount] = useState(0);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    setBusy(true);
    Promise.all([
      apiRequest<OverviewStats>("/api/v1/analytics/overview"),
      apiRequest<Department[]>("/api/v1/departments"),
      apiRequest<{ items: ComplaintSummary[] }>("/api/v1/complaints"),
    ])
      .then(([ov, depts, res]) => {
        setOverview(ov);
        setDeptCount(depts.length);
        setComplaintCount((res.items ?? []).length);
      })
      .catch((e) =>
        setError(e instanceof Error ? e.message : "Failed to load dashboard")
      )
      .finally(() => setBusy(false));
  }, []);

  return (
    <div>
      {error && <div className="error-box">{error}</div>}
      {busy && <p className="muted">Loading...</p>}
      {overview && (
        <DashboardCards
          overview={overview}
          departments={deptCount}
          complaints={complaintCount}
        />
      )}
    </div>
  );
}

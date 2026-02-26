import { useEffect, useMemo, useState } from "react";
import type { ComplaintSummary, UserProfile } from "../../lib/types";
import type { ApiRequestOptions } from "../../contexts/AuthContext";
import { getId, mergeComplaints, niceLabel } from "../../lib/utils";
import ComplaintTable from "../../components/complaints/ComplaintTable";

interface Props {
  user: UserProfile;
  apiRequest: <T>(path: string, options?: ApiRequestOptions) => Promise<T>;
  localComplaints: ComplaintSummary[];
}

export default function MyComplaintsPage({ user, apiRequest, localComplaints }: Props) {
  const [apiComplaints, setApiComplaints] = useState<ComplaintSummary[]>([]);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    setBusy(true);
    setError("");
    apiRequest<{ items: ComplaintSummary[] }>("/api/v1/complaints/my")
      .then((res) => setApiComplaints(res.items ?? []))
      .catch((e) =>
        setError(e instanceof Error ? e.message : "Failed to load complaints")
      )
      .finally(() => setBusy(false));
  }, []);

  const complaints = useMemo(
    () => mergeComplaints(apiComplaints, localComplaints),
    [apiComplaints, localComplaints]
  );

  return (
    <div className="citizen-page">
      <h2>My Complaints</h2>
      {error && <div className="error-box">{error}</div>}
      {busy && <p className="muted">Loading...</p>}
      <ComplaintTable
        complaints={complaints}
        staffMode={false}
        onUpdate={async () => {}}
      />
    </div>
  );
}

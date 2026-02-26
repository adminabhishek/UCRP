import { useEffect, useMemo, useState } from "react";
import type { ComplaintSummary, UserProfile } from "../../lib/types";
import type { ApiRequestOptions } from "../../contexts/AuthContext";
import ComplaintTable from "../../components/complaints/ComplaintTable";

interface Props {
  user: UserProfile;
  apiRequest: <T>(path: string, options?: ApiRequestOptions) => Promise<T>;
  setNotice: (msg: string) => void;
}

export default function QueuePage({ user, apiRequest, setNotice }: Props) {
  const [complaints, setComplaints] = useState<ComplaintSummary[]>([]);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  const load = () => {
    setBusy(true);
    setError("");
    apiRequest<{ items: ComplaintSummary[] }>("/api/v1/complaints")
      .then((res) => setComplaints(res.items ?? []))
      .catch((e) =>
        setError(e instanceof Error ? e.message : "Failed to load complaints")
      )
      .finally(() => setBusy(false));
  };

  useEffect(() => {
    load();
  }, []);

  const updateComplaint = async (
    complaintId: string,
    nextStatus: string,
    nextPriority: string,
    note: string
  ) => {
    await apiRequest(`/api/v1/complaints/${complaintId}`, {
      method: "PATCH",
      body: { status: nextStatus, priority: nextPriority, note },
    });
    setNotice("Complaint updated successfully.");
    load();
  };

  return (
    <div>
      {error && <div className="error-box">{error}</div>}
      {busy && <p className="muted">Loading...</p>}
      <ComplaintTable
        complaints={complaints}
        staffMode={true}
        onUpdate={updateComplaint}
      />
    </div>
  );
}

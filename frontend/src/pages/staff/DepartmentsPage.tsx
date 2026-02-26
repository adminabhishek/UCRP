import { useEffect, useState } from "react";
import type { Department } from "../../lib/types";
import type { ApiRequestOptions } from "../../contexts/AuthContext";
import DepartmentsTable from "../../components/departments/DepartmentsTable";

interface Props {
  apiRequest: <T>(path: string, options?: ApiRequestOptions) => Promise<T>;
}

export default function DepartmentsPage({ apiRequest }: Props) {
  const [departments, setDepartments] = useState<Department[]>([]);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    setBusy(true);
    apiRequest<Department[]>("/api/v1/departments")
      .then(setDepartments)
      .catch((e) =>
        setError(e instanceof Error ? e.message : "Failed to load departments")
      )
      .finally(() => setBusy(false));
  }, []);

  return (
    <div>
      {error && <div className="error-box">{error}</div>}
      {busy && <p className="muted">Loading...</p>}
      <DepartmentsTable departments={departments} />
    </div>
  );
}

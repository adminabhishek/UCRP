import { useEffect, useState } from "react";
import type { UserProfile } from "../../lib/types";
import type { ApiRequestOptions } from "../../contexts/AuthContext";
import UsersTable from "../../components/users/UsersTable";

interface Props {
  apiRequest: <T>(path: string, options?: ApiRequestOptions) => Promise<T>;
}

export default function UsersPage({ apiRequest }: Props) {
  const [users, setUsers] = useState<UserProfile[]>([]);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    setBusy(true);
    apiRequest<UserProfile[]>("/api/v1/users")
      .then(setUsers)
      .catch((e) =>
        setError(e instanceof Error ? e.message : "Failed to load users")
      )
      .finally(() => setBusy(false));
  }, []);

  return (
    <div>
      {error && <div className="error-box">{error}</div>}
      {busy && <p className="muted">Loading...</p>}
      <UsersTable users={users} />
    </div>
  );
}

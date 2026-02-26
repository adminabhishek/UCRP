import type { UserProfile } from "../../lib/types";
import { niceLabel } from "../../lib/utils";

interface Props {
  user: UserProfile;
  onLogout: () => Promise<void>;
}

export default function StaffProfilePage({ user, onLogout }: Props) {
  return (
    <div className="card" style={{ maxWidth: 480 }}>
      <h2>Profile</h2>
      <p>
        <strong>Name:</strong> {user.full_name}
      </p>
      <p>
        <strong>Email:</strong> {user.email}
      </p>
      <p>
        <strong>Role:</strong> {niceLabel(user.role)}
      </p>
      <p>
        <strong>Phone:</strong> {user.phone ?? "-"}
      </p>
      {user.department_id && (
        <p>
          <strong>Department ID:</strong> {user.department_id}
        </p>
      )}
      <button className="danger-btn" style={{ marginTop: 16 }} onClick={() => void onLogout()}>
        Logout
      </button>
    </div>
  );
}

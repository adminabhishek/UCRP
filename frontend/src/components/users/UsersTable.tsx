import type { UserProfile } from "../../lib/types";
import { getId, niceLabel } from "../../lib/utils";

export default function UsersTable({ users }: { users: UserProfile[] }) {
  if (!users.length) {
    return <p className="muted">No users available for your scope.</p>;
  }

  return (
    <div className="table-wrap">
      <table>
        <thead>
          <tr>
            <th>Name</th>
            <th>Email</th>
            <th>Role</th>
            <th>Phone</th>
          </tr>
        </thead>
        <tbody>
          {users.map((u) => (
            <tr key={getId(u)}>
              <td>{u.full_name}</td>
              <td>{u.email}</td>
              <td>{niceLabel(u.role)}</td>
              <td>{u.phone ?? "-"}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

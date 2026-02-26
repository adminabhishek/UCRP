import type { Department } from "../../lib/types";
import { getId, niceLabel } from "../../lib/utils";

export default function DepartmentsTable({ departments }: { departments: Department[] }) {
  if (!departments.length) {
    return <p className="muted">No departments available.</p>;
  }

  return (
    <div className="table-wrap">
      <table>
        <thead>
          <tr>
            <th>Name</th>
            <th>Category</th>
            <th>SLA (hours)</th>
            <th>Status</th>
          </tr>
        </thead>
        <tbody>
          {departments.map((d) => (
            <tr key={getId(d)}>
              <td>{d.name}</td>
              <td>{niceLabel(d.category)}</td>
              <td>{d.sla_hours}</td>
              <td>{niceLabel(d.status)}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

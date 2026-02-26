import { useEffect, useState } from "react";
import type { ComplaintSummary } from "../../lib/types";
import { getId, niceLabel, priorityOptions, statusOptions } from "../../lib/utils";

interface Props {
  complaints: ComplaintSummary[];
  staffMode: boolean;
  onUpdate: (
    complaintId: string,
    nextStatus: string,
    nextPriority: string,
    note: string
  ) => Promise<void>;
}

export default function ComplaintTable({ complaints, staffMode, onUpdate }: Props) {
  const [drafts, setDrafts] = useState<
    Record<string, { status: string; priority: string; note: string }>
  >({});

  useEffect(() => {
    const initial: Record<string, { status: string; priority: string; note: string }> = {};
    for (const c of complaints) {
      const id = getId(c);
      initial[id] = { status: c.status, priority: c.priority, note: "" };
    }
    setDrafts(initial);
  }, [complaints]);

  if (!complaints.length) {
    return <p className="muted">No complaints found yet.</p>;
  }

  return (
    <div className="table-wrap">
      <table>
        <thead>
          <tr>
            <th>Ticket</th>
            <th>Title</th>
            <th>Category</th>
            <th>Status</th>
            <th>Priority</th>
            <th>Updated</th>
            {staffMode && <th>Action</th>}
          </tr>
        </thead>
        <tbody>
          {complaints.map((c) => {
            const id = getId(c);
            const draft = drafts[id] ?? { status: c.status, priority: c.priority, note: "" };
            return (
              <tr key={id}>
                <td>{c.ticket_number}</td>
                <td>{c.title}</td>
                <td>{niceLabel(c.category)}</td>
                <td>
                  {staffMode ? (
                    <select
                      value={draft.status}
                      onChange={(e) =>
                        setDrafts((s) => ({ ...s, [id]: { ...draft, status: e.target.value } }))
                      }
                    >
                      {statusOptions.map((s) => (
                        <option key={s} value={s}>
                          {niceLabel(s)}
                        </option>
                      ))}
                    </select>
                  ) : (
                    niceLabel(c.status)
                  )}
                </td>
                <td>
                  {staffMode ? (
                    <select
                      value={draft.priority}
                      onChange={(e) =>
                        setDrafts((s) => ({ ...s, [id]: { ...draft, priority: e.target.value } }))
                      }
                    >
                      {priorityOptions.map((p) => (
                        <option key={p} value={p}>
                          {niceLabel(p)}
                        </option>
                      ))}
                    </select>
                  ) : (
                    niceLabel(c.priority)
                  )}
                </td>
                <td>
                  {c.updated_at ? new Date(c.updated_at).toLocaleString("en-IN") : "-"}
                </td>
                {staffMode && (
                  <td>
                    <input
                      placeholder="Note"
                      value={draft.note}
                      onChange={(e) =>
                        setDrafts((s) => ({ ...s, [id]: { ...draft, note: e.target.value } }))
                      }
                    />
                    <button
                      className="small-btn"
                      onClick={() =>
                        void onUpdate(id, draft.status, draft.priority, draft.note)
                      }
                    >
                      Save
                    </button>
                  </td>
                )}
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}

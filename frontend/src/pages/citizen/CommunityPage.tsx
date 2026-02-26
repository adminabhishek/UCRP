import { useEffect, useMemo, useState } from "react";
import type { ComplaintSummary } from "../../lib/types";
import type { ApiRequestOptions } from "../../contexts/AuthContext";
import { getId, mergeComplaints, niceLabel, statusOptions } from "../../lib/utils";

interface Props {
  apiRequest: <T>(path: string, options?: ApiRequestOptions) => Promise<T>;
  localComplaints: ComplaintSummary[];
}

export default function CommunityPage({ apiRequest, localComplaints }: Props) {
  const [apiComplaints, setApiComplaints] = useState<ComplaintSummary[]>([]);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [filtersOpen, setFiltersOpen] = useState(false);
  const [categoryFilter, setCategoryFilter] = useState("all");
  const [statusFilter, setStatusFilter] = useState("all");
  const [locationFilter, setLocationFilter] = useState("all");

  useEffect(() => {
    setBusy(true);
    setError("");
    apiRequest<{ items: ComplaintSummary[] }>("/api/v1/complaints")
      .catch(() =>
        apiRequest<{ items: ComplaintSummary[] }>("/api/v1/complaints/my")
      )
      .then((res) => setApiComplaints(res.items ?? []))
      .catch((e) =>
        setError(e instanceof Error ? e.message : "Failed to load community issues")
      )
      .finally(() => setBusy(false));
  }, []);

  const allComplaints = useMemo(
    () => mergeComplaints(apiComplaints, localComplaints),
    [apiComplaints, localComplaints]
  );

  const categories = useMemo(
    () => Array.from(new Set(allComplaints.map((c) => c.category).filter(Boolean))),
    [allComplaints]
  );
  const locations = useMemo(
    () => Array.from(new Set(allComplaints.map((c) => c.city_id).filter(Boolean))),
    [allComplaints]
  );

  const filtered = useMemo(
    () =>
      allComplaints.filter((c) => {
        const matchCat = categoryFilter === "all" || c.category === categoryFilter;
        const matchStatus = statusFilter === "all" || c.status === statusFilter;
        const matchLoc = locationFilter === "all" || c.city_id === locationFilter;
        return matchCat && matchStatus && matchLoc;
      }),
    [allComplaints, categoryFilter, statusFilter, locationFilter]
  );

  return (
    <div className="citizen-page">
      <div className="community-header">
        <h2>Public Issues Near You</h2>
        <button
          className="small-btn community-filter-toggle"
          onClick={() => setFiltersOpen((v) => !v)}
        >
          {filtersOpen ? "Hide Filters" : "Show Filters"}
        </button>
      </div>

      {error && <div className="error-box">{error}</div>}
      {busy && <p className="muted">Loading...</p>}

      <div className="community-layout">
        <aside className={filtersOpen ? "community-filters card open" : "community-filters card"}>
          <h3>Filters</h3>
          <label>
            Category
            <select value={categoryFilter} onChange={(e) => setCategoryFilter(e.target.value)}>
              <option value="all">All</option>
              {categories.map((c) => (
                <option key={c} value={c}>{niceLabel(c)}</option>
              ))}
            </select>
          </label>
          <label>
            Status
            <select value={statusFilter} onChange={(e) => setStatusFilter(e.target.value)}>
              <option value="all">All</option>
              {statusOptions.map((s) => (
                <option key={s} value={s}>{niceLabel(s)}</option>
              ))}
            </select>
          </label>
          <label>
            Location
            <select value={locationFilter} onChange={(e) => setLocationFilter(e.target.value)}>
              <option value="all">All</option>
              {locations.map((loc) => (
                <option key={loc} value={loc}>{loc}</option>
              ))}
            </select>
          </label>
        </aside>

        <section className="community-grid">
          {filtered.length === 0 && !busy && (
            <article className="community-card">
              <h4>No issues found</h4>
            </article>
          )}
          {filtered.map((c) => {
            const daysPending = c.created_at
              ? Math.max(
                  0,
                  Math.floor(
                    (Date.now() - new Date(c.created_at).getTime()) /
                      (1000 * 60 * 60 * 24)
                  )
                )
              : 0;
            return (
              <article key={getId(c)} className="community-card">
                <div className="community-top-row">
                  <span className={`status-badge status-${c.status}`}>
                    {niceLabel(c.status)}
                  </span>
                  <span>{daysPending}d pending</span>
                </div>
                <h4>{c.title}</h4>
                <p>
                  {niceLabel(c.category)} | {c.city_id}
                </p>
                <div className="community-bottom-row">
                  <span>{c.department_id ?? "Dept Pending"}</span>
                  <button className="small-btn" type="button">Support</button>
                  <button className="small-btn" type="button">View</button>
                </div>
              </article>
            );
          })}
        </section>
      </div>
    </div>
  );
}

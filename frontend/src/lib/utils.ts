import type { ComplaintSummary } from "./types";

// ─── Constants ───────────────────────────────────────────────────────────────

export const categoryOptions = [
  { value: "auto", label: "Auto detect (AI)" },
  { value: "garbage_sanitation", label: "Garbage & Sanitation" },
  { value: "water_leakage", label: "Water Leakage" },
  { value: "electricity_streetlight", label: "Electricity & Streetlight" },
  { value: "road_pothole", label: "Road & Pothole" },
  { value: "sewer_blockage", label: "Sewer Blockage" },
  { value: "police_safety", label: "Police & Safety" },
  { value: "other", label: "Other" },
];

export const statusOptions = [
  "submitted",
  "routed",
  "assigned",
  "in_progress",
  "resolved",
  "closed",
  "rejected",
  "escalated",
];

export const priorityOptions = ["low", "medium", "high", "critical"];

// ─── Formatting helpers ───────────────────────────────────────────────────────

export function niceLabel(value: string): string {
  return value
    .replace(/_/g, " ")
    .replace(/\b\w/g, (m: string) => m.toUpperCase());
}

export function getId<T extends { _id?: string; id?: string }>(obj: T): string {
  return obj._id ?? obj.id ?? "";
}

// ─── Complaint helpers ────────────────────────────────────────────────────────

export function normalizeComplaint(
  raw: Partial<ComplaintSummary> & Record<string, unknown>,
  fallback?: {
    title: string;
    description: string;
    category: string;
    city_id: string;
    state_id: string;
  }
): ComplaintSummary {
  const ticketNumber = (raw.ticket_number as string) || `LOCAL-${Date.now()}`;
  const createdAt = (raw.created_at as string) || new Date().toISOString();
  return {
    _id: (raw._id as string) ?? undefined,
    id: (raw.id as string) ?? undefined,
    ticket_number: ticketNumber,
    title: (raw.title as string) || fallback?.title || "Complaint",
    category: (raw.category as string) || fallback?.category || "other",
    status: (raw.status as string) || "routed",
    priority: (raw.priority as string) || "medium",
    city_id: (raw.city_id as string) || fallback?.city_id || "",
    state_id: (raw.state_id as string) || fallback?.state_id || "",
    department_id: (raw.department_id as string) ?? null,
    created_at: createdAt,
    updated_at: (raw.updated_at as string) || createdAt,
  };
}

export function mergeComplaints(
  primary: ComplaintSummary[],
  fallback: ComplaintSummary[]
): ComplaintSummary[] {
  const byTicket = new Map<string, ComplaintSummary>();
  for (const c of [...primary, ...fallback]) {
    byTicket.set(c.ticket_number, c);
  }
  return Array.from(byTicket.values()).sort((a, b) => {
    const aTime = a.created_at ? new Date(a.created_at).getTime() : 0;
    const bTime = b.created_at ? new Date(b.created_at).getTime() : 0;
    return bTime - aTime;
  });
}

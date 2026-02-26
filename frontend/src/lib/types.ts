export type UserRole = "citizen" | "department_officer" | "department_admin" | "super_admin";

export interface AuthTokens {
  access_token: string;
  refresh_token: string;
  token_type: string;
  expires_in: number;
}

export interface UserProfile {
  _id?: string;
  id?: string;
  email: string;
  full_name: string;
  role: UserRole;
  phone?: string | null;
  state_id?: string | null;
  city_id?: string | null;
  department_id?: string | null;
  is_active?: boolean;
}

export interface ComplaintSummary {
  _id?: string;
  id?: string;
  ticket_number: string;
  title: string;
  category: string;
  status: string;
  priority: string;
  city_id: string;
  state_id: string;
  department_id?: string | null;
  created_at?: string;
  updated_at?: string;
}

export interface PaginatedComplaints {
  total: number;
  page: number;
  page_size: number;
  items: ComplaintSummary[];
}

export interface Department {
  _id?: string;
  id?: string;
  name: string;
  category: string;
  state_id: string;
  city_id?: string | null;
  sla_hours: number;
  status: string;
}

export interface OverviewStats {
  total_complaints: number;
  submitted: number;
  routed: number;
  assigned: number;
  in_progress: number;
  resolved: number;
  closed: number;
  rejected: number;
  escalated: number;
  critical_open: number;
}

export interface CategoryBreakdown {
  category: string;
  count: number;
  resolved: number;
  resolution_rate: number;
}

export interface StatusBreakdown {
  status: string;
  count: number;
}

export interface TrendPoint {
  period: string;
  submitted: number;
  resolved: number;
}

export interface AIVisionResult {
  detected_objects: string[];
  scene_type: string;
  caption: string;
}

export interface AIDuplicateInfo {
  is_duplicate: boolean;
  similarity_score: number;
  similar_ids: string[];
}

export interface AISuggestionPayload {
  category: string;
  sub_category: string;
  severity: "low" | "medium" | "high" | "critical";
  suggested_department_id?: string | null;
  suggested_department_name?: string | null;
  summary: string;
  confidence: number;
  vision: AIVisionResult;
}

export interface ComplaintAIResponse {
  status: "ok" | "fallback";
  request_id: string;
  ai_suggestions: AISuggestionPayload;
  routing_validation: {
    suggested_department_raw: string;
    final_department_id?: string | null;
    final_department_name?: string | null;
    was_overridden: boolean;
    reason: string;
  };
  requires_user_confirmation: boolean;
  duplicate_info: AIDuplicateInfo;
  risk_flags: string[];
  warnings: string[];
}

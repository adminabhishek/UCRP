import { useEffect, useMemo, useState } from "react";
import type { ComplaintSummary, Department, UserProfile } from "../../lib/types";
import type { ApiRequestOptions } from "../../contexts/AuthContext";
import { mergeComplaints, normalizeComplaint } from "../../lib/utils";
import CommunityPage from "./CommunityPage";
import MyComplaintsPage from "./MyComplaintsPage";
import InsightsPage from "./InsightsPage";
import ProfilePage from "./ProfilePage";
import SubmitComplaintPage from "../SubmitComplaintPage";

type CitizenTab =
  | "home"
  | "community"
  | "my_complaints"
  | "new_complaint"
  | "insights"
  | "profile";

const NAV_ITEMS: { key: CitizenTab; label: string }[] = [
  { key: "home", label: "Home" },
  { key: "community", label: "Community" },
  { key: "my_complaints", label: "My Complaints" },
  { key: "insights", label: "Insights" },
];

interface SubmitPayload {
  title: string;
  description: string;
  category: string;
  city_id: string;
  state_id: string;
  files: File[];
  videos?: File[];
  ai_meta?: Record<string, unknown>;
  location?: {
    latitude: number;
    longitude: number;
    address_text?: string;
    state?: string;
    city?: string;
    ward?: string;
    pincode?: string;
  };
}

interface Props {
  user: UserProfile;
  onLogout: () => Promise<void>;
  notice: string;
  setNotice: (msg: string) => void;
  apiRequest: <T>(path: string, options?: ApiRequestOptions) => Promise<T>;
}

export default function CitizenShell({
  user,
  onLogout,
  notice,
  setNotice,
  apiRequest,
}: Props) {
  const [activeTab, setActiveTab] = useState<CitizenTab>("home");
  const [departments, setDepartments] = useState<Department[]>([]);

  // ─── Local shadow complaints (persist across tabs) ────────────────────────
  const localKey = `ucrp_local_complaints_${user._id ?? user.id ?? user.email}`;

  const [localComplaints, setLocalComplaints] = useState<ComplaintSummary[]>(() => {
    try {
      const raw = localStorage.getItem(localKey);
      if (!raw) return [];
      return JSON.parse(raw) as ComplaintSummary[];
    } catch {
      return [];
    }
  });

  const addLocalComplaint = (c: ComplaintSummary) => {
    setLocalComplaints((prev) => {
      const merged = mergeComplaints([c], prev).slice(0, 30);
      localStorage.setItem(localKey, JSON.stringify(merged));
      return merged;
    });
  };

  // ─── Departments (city choices) ───────────────────────────────────────────
  useEffect(() => {
    apiRequest<Department[]>("/api/v1/departments")
      .then(setDepartments)
      .catch(() => {});
  }, []);

  const cityChoices = useMemo(() => {
    const map = new Map<string, { city_id: string; state_id: string; label: string }>();
    for (const d of departments) {
      const cityId = d.city_id ?? "";
      if (!cityId || map.has(cityId)) continue;
      const deptLabel = d.name.split("-")[0]?.trim() || d.name;
      map.set(cityId, { city_id: cityId, state_id: d.state_id, label: deptLabel });
    }
    return Array.from(map.values());
  }, [departments]);

  const effectiveCityChoices = useMemo(() => {
    if (cityChoices.length > 0) return cityChoices;
    if (user.city_id && user.state_id) {
      return [
        {
          city_id: user.city_id,
          state_id: user.state_id,
          label: "Registered City",
        },
      ];
    }
    return [];
  }, [cityChoices, user.city_id, user.state_id]);

  // ─── Submit complaint ─────────────────────────────────────────────────────
  const submitComplaint = async (payload: SubmitPayload) => {
    const formData = new FormData();
    const data = {
      title: payload.title,
      description: payload.description,
      state_id: payload.state_id,
      city_id: payload.city_id,
      ...(payload.ai_meta ? { ai_meta: payload.ai_meta } : {}),
      ...(payload.category !== "auto" ? { category: payload.category } : {}),
      ...(payload.location
        ? {
            location: {
              type: "Point",
              coordinates: [
                payload.location.longitude,
                payload.location.latitude,
              ],
              address_text: payload.location.address_text,
              state: payload.location.state,
              city: payload.location.city,
              ward: payload.location.ward,
              pincode: payload.location.pincode,
            },
          }
        : {}),
    };
    formData.append("data", JSON.stringify(data));
    for (const file of payload.files) formData.append("images", file);
    for (const video of payload.videos ?? []) formData.append("videos", video);

    const created = await apiRequest<
      Partial<ComplaintSummary> & Record<string, unknown>
    >("/api/v1/complaints", { method: "POST", formData });

    const normalized = normalizeComplaint(created, {
      title: payload.title,
      description: payload.description,
      category: payload.category,
      city_id: payload.city_id,
      state_id: payload.state_id,
    });

    addLocalComplaint(normalized);
    setNotice(`Complaint submitted. Ticket: ${normalized.ticket_number}`);
    setActiveTab("my_complaints");
  };
  // ─── Navigation wrapper ───────────────────────────────────────────────────
  const navigate = (tab: string) => setActiveTab(tab as CitizenTab);
  // ─── Render active page ───────────────────────────────────────────────────
  const renderPage = () => {
    switch (activeTab) {
      case "home":
        return (
          <SubmitComplaintPage
            cityChoices={effectiveCityChoices}
            complaints={localComplaints}
            overview={null}
            apiRequest={apiRequest}
            onSubmit={submitComplaint}
          />
        );
      case "new_complaint":
        return (
          <SubmitComplaintPage
            cityChoices={effectiveCityChoices}
            complaints={localComplaints}
            overview={null}
            apiRequest={apiRequest}
            onSubmit={submitComplaint}
          />
        );
      case "community":
        return (
          <CommunityPage
            apiRequest={apiRequest}
            localComplaints={localComplaints}
          />
        );
      case "my_complaints":
        return (
          <MyComplaintsPage
            user={user}
            apiRequest={apiRequest}
            localComplaints={localComplaints}
          />
        );
      case "insights":
        return <InsightsPage apiRequest={apiRequest} />;
      case "profile":
        return (
          <ProfilePage
            user={user}
            apiRequest={apiRequest}
            localComplaints={localComplaints}
            onLogout={onLogout}
          />
        );
      default:
        return null;
    }
  };

  return (
    <div className="citizen-shell">
      {/* Top navbar */}
      <header className="citizen-topbar" style={{ position: "relative" }}>
        {/* Tricolor bottom border */}
        <div className="citizen-topbar-tricolor" />

        <div className="citizen-brand">
          <strong>🇮🇳 UCRP</strong>
          <span>Unified Civic Response · जनसेवा पोर्टल</span>
        </div>

        <nav className="citizen-main-nav">
          {NAV_ITEMS.map((item) => (
            <button
              key={item.key}
              type="button"
              className={item.key === activeTab ? "citizen-nav-btn active" : "citizen-nav-btn"}
              onClick={() => setActiveTab(item.key)}
            >
              {item.label}
            </button>
          ))}
        </nav>

        <div className="citizen-right-actions">
          <button className="icon-btn" type="button" aria-label="Notifications">
            🔔
          </button>
          <button
            type="button"
            className="avatar-chip"
            onClick={() => setActiveTab("profile")}
            title={user.full_name}
          >
            {user.full_name.slice(0, 1).toUpperCase()}
          </button>
        </div>
      </header>

      {/* Content */}
      <main className="citizen-content-wrap">
        {notice && (
          <div className="notice-box" onClick={() => setNotice("")}>
            ✅ {notice} &nbsp;<small style={{ opacity: 0.6 }}>(click to dismiss)</small>
          </div>
        )}
        <section className="panel fade-in">{renderPage()}</section>
      </main>

      {/* AI assistant floating button */}
      <button
        type="button"
        className="ai-float"
        onClick={() =>
          setNotice(
            "Smart civic assistant will suggest next actions in complaint forms."
          )
        }
        title="AI Civic Assistant"
      >
        AI
      </button>

      {/* Bottom nav (mobile) */}
      <nav className="citizen-bottom-nav">
        {NAV_ITEMS.map((item) => (
          <button
            key={item.key}
            type="button"
            className={
              item.key === activeTab ? "citizen-bottom-btn active" : "citizen-bottom-btn"
            }
            onClick={() => setActiveTab(item.key)}
          >
            {item.label}
          </button>
        ))}
      </nav>
    </div>
  );
}

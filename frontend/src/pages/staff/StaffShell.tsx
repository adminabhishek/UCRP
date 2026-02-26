import { useState } from "react";
import type { UserProfile } from "../../lib/types";
import type { ApiRequestOptions } from "../../contexts/AuthContext";
import { niceLabel } from "../../lib/utils";
import DashboardPage from "./DashboardPage";
import QueuePage from "./QueuePage";
import DepartmentsPage from "./DepartmentsPage";
import UsersPage from "./UsersPage";
import AnalyticsPage from "./AnalyticsPage";
import StaffProfilePage from "./StaffProfilePage";

type StaffTab =
  | "dashboard"
  | "queue"
  | "departments"
  | "users"
  | "analytics"
  | "profile";

function getNavItems(role: UserProfile["role"]): { key: StaffTab; label: string }[] {
  const base: { key: StaffTab; label: string }[] = [
    { key: "dashboard", label: "Dashboard" },
    { key: "queue", label: "Complaint Queue" },
    { key: "departments", label: "Departments" },
  ];
  if (role !== "department_officer") {
    base.push({ key: "users", label: "Users" });
  }
  base.push({ key: "analytics", label: "Analytics" });
  base.push({ key: "profile", label: "Profile" });
  return base;
}

interface Props {
  user: UserProfile;
  onLogout: () => Promise<void>;
  notice: string;
  setNotice: (msg: string) => void;
  apiRequest: <T>(path: string, options?: ApiRequestOptions) => Promise<T>;
}

export default function StaffShell({
  user,
  onLogout,
  notice,
  setNotice,
  apiRequest,
}: Props) {
  const navItems = getNavItems(user.role);
  const [activeTab, setActiveTab] = useState<StaffTab>("dashboard");

  const renderPage = () => {
    switch (activeTab) {
      case "dashboard":
        return <DashboardPage apiRequest={apiRequest} />;
      case "queue":
        return (
          <QueuePage
            user={user}
            apiRequest={apiRequest}
            setNotice={setNotice}
          />
        );
      case "departments":
        return <DepartmentsPage apiRequest={apiRequest} />;
      case "users":
        return <UsersPage apiRequest={apiRequest} />;
      case "analytics":
        return <AnalyticsPage apiRequest={apiRequest} />;
      case "profile":
        return <StaffProfilePage user={user} onLogout={onLogout} />;
      default:
        return null;
    }
  };

  return (
    <div className="portal-shell">
      <aside className="sidebar slide-in">
        {/* Tricolor top stripe */}
        <div className="sidebar-tricolor" />

        <div style={{ flex: 1, display: "flex", flexDirection: "column", overflow: "hidden" }}>
          {/* Brand */}
          <div className="sidebar-header">
            <div style={{ display: "flex", alignItems: "center", gap: 12 }}>
              {/* Mini Ashoka Chakra */}
              <svg width="32" height="32" viewBox="0 0 64 64" fill="none" xmlns="http://www.w3.org/2000/svg" style={{ flexShrink: 0, opacity: 0.9 }}>
                <circle cx="32" cy="32" r="30" stroke="rgba(255,255,255,0.6)" strokeWidth="2.5" />
                <circle cx="32" cy="32" r="10" stroke="rgba(255,255,255,0.5)" strokeWidth="2" fill="none" />
                {Array.from({ length: 24 }, (_, i) => {
                  const angle = (i * 360) / 24;
                  const rad = (angle * Math.PI) / 180;
                  return (
                    <line
                      key={i}
                      x1={32 + 10 * Math.sin(rad)}
                      y1={32 - 10 * Math.cos(rad)}
                      x2={32 + 28 * Math.sin(rad)}
                      y2={32 - 28 * Math.cos(rad)}
                      stroke="rgba(255,255,255,0.45)"
                      strokeWidth="1.5"
                    />
                  );
                })}
                <circle cx="32" cy="32" r="3" fill="rgba(255,255,255,0.7)" />
              </svg>
              <div>
                <div className="sidebar-brand-name">UCRP</div>
                <div className="sidebar-brand-sub">राज्य संचालन केंद्र</div>
              </div>
            </div>
          </div>

          {/* Nav items */}
          <nav className="sidebar-nav">
            {navItems.map((item) => (
              <button
                key={item.key}
                type="button"
                className={item.key === activeTab ? "nav-btn active" : "nav-btn"}
                onClick={() => setActiveTab(item.key)}
              >
                {item.label}
              </button>
            ))}
          </nav>
        </div>

        {/* Logout */}
        <div className="sidebar-footer">
          <button type="button" className="danger-btn" style={{ width: "100%" }} onClick={() => void onLogout()}>
            Logout
          </button>
        </div>
      </aside>

      <main className="content-area">
        <header className="top-strip">
          <div>
            <h1>🇮🇳 &nbsp;Welcome, {user.full_name}</h1>
            <p className="muted">
              {niceLabel(user.role)} &nbsp;·&nbsp; UCRP State Operations Console &nbsp;·&nbsp; शासन सेवा
            </p>
          </div>
          <span className="role-pill">{niceLabel(user.role)}</span>
        </header>

        {notice && (
          <div className="notice-box" onClick={() => setNotice("")}>
            ✅ {notice} &nbsp;<small style={{ opacity: 0.6 }}>(click to dismiss)</small>
          </div>
        )}

        <section className="panel fade-in">{renderPage()}</section>
      </main>
    </div>
  );
}

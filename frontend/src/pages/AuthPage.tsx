import { useState, type FormEvent } from "react";

interface AuthPageProps {
  onLogin: (email: string, password: string) => Promise<void>;
  onRegister: (payload: {
    full_name: string;
    email: string;
    password: string;
    phone: string;
  }) => Promise<void>;
  loading: boolean;
  error: string;
  notice: string;
}

/** Minimal Ashoka Chakra SVG (24-spoke wheel) */
function AshokaChakra({ size = 64, className = "" }: { size?: number; className?: string }) {
  const spokes = Array.from({ length: 24 }, (_, i) => {
    const angle = (i * 360) / 24;
    const rad = (angle * Math.PI) / 180;
    const r1 = 10, r2 = 28;
    const x1 = 32 + r1 * Math.sin(rad);
    const y1 = 32 - r1 * Math.cos(rad);
    const x2 = 32 + r2 * Math.sin(rad);
    const y2 = 32 - r2 * Math.cos(rad);
    return { x1, y1, x2, y2 };
  });
  return (
    <svg
      width={size}
      height={size}
      viewBox="0 0 64 64"
      fill="none"
      xmlns="http://www.w3.org/2000/svg"
      className={className}
    >
      <circle cx="32" cy="32" r="30" stroke="#001489" strokeWidth="2.2" />
      <circle cx="32" cy="32" r="10" stroke="#001489" strokeWidth="1.8" fill="none" />
      {spokes.map((s, i) => (
        <line key={i} x1={s.x1} y1={s.y1} x2={s.x2} y2={s.y2} stroke="#001489" strokeWidth="1.4" />
      ))}
      <circle cx="32" cy="32" r="3" fill="#001489" />
    </svg>
  );
}

export default function AuthPage({
  onLogin,
  onRegister,
  loading,
  error,
  notice,
}: AuthPageProps) {
  const [mode, setMode] = useState<"login" | "register">("login");
  const [form, setForm] = useState({
    full_name: "",
    email: "",
    password: "",
    phone: "",
  });

  const handleChange = (field: keyof typeof form, value: string) => {
    setForm((f) => ({ ...f, [field]: value }));
  };

  const submit = async (e: FormEvent) => {
    e.preventDefault();
    if (mode === "login") {
      await onLogin(form.email, form.password);
    } else {
      await onRegister(form);
    }
  };

  return (
    <div className="auth-wrap">
      <div className="auth-backdrop" />

      <div className="auth-card float-in" style={{ display: "flex", flexDirection: "column" }}>
        {/* Tricolor stripe at top */}
        <div className="auth-card-tricolor" />

        <div className="auth-card-body" style={{ flex: 1 }}>
          {/* Header */}
          <div style={{ display: "flex", alignItems: "flex-start", justifyContent: "space-between", marginBottom: 18 }}>
            <div style={{ flex: 1 }}>
              <p className="badge">
                <span style={{ fontSize: 16 }}>🇮🇳</span>
                UCRP &nbsp;·&nbsp; एकीकृत शिकायत समाधान मंच
              </p>
              <h1>Unified Complaint<br />Resolution Platform</h1>
              <p className="subtitle">
                Fast, transparent digital grievance handling for every Indian city and state.
                File, track &amp; escalate — your voice, resolved.
              </p>
            </div>
            <AshokaChakra size={72} className="fade-in" />
          </div>

          {/* Tricolor accent bar */}
          <div style={{
            height: 3,
            borderRadius: 999,
            background: "linear-gradient(90deg, #FF6B00 33%, #fff 33%, #fff 66%, #128807 66%)",
            border: "1px solid #DDE2EE",
            marginBottom: 22,
          }} />

          {/* Mode switch */}
          <div className="auth-switch">
            <button
              type="button"
              className={mode === "login" ? "active" : ""}
              onClick={() => setMode("login")}
            >
              🔐 &nbsp;Login
            </button>
            <button
              type="button"
              className={mode === "register" ? "active" : ""}
              onClick={() => setMode("register")}
            >
              📝 &nbsp;Register
            </button>
          </div>

          <form onSubmit={submit} className="form-grid">
            {mode === "register" && (
              <label>
                Full Name
                <input
                  value={form.full_name}
                  onChange={(e) => handleChange("full_name", e.target.value)}
                  placeholder="As per Aadhaar / ID"
                  required
                />
              </label>
            )}
            <label>
              Email Address
              <input
                type="email"
                value={form.email}
                onChange={(e) => handleChange("email", e.target.value)}
                placeholder="you@example.com"
                required
              />
            </label>
            {mode === "register" && (
              <label>
                Mobile Number
                <input
                  value={form.phone}
                  onChange={(e) => handleChange("phone", e.target.value)}
                  placeholder="+91 98765 43210"
                  required
                />
              </label>
            )}
            <label>
              Password
              <input
                type="password"
                value={form.password}
                onChange={(e) => handleChange("password", e.target.value)}
                placeholder="••••••••"
                required
              />
            </label>

            <button
              type="submit"
              className="primary-btn"
              disabled={loading}
              style={{ marginTop: 4 }}
            >
              {loading
                ? "Please wait…"
                : mode === "login"
                ? "Login Securely →"
                : "Create My Account →"}
            </button>

            {notice && <p className="notice">✅ {notice}</p>}
            {error && <p className="error">⚠ {error}</p>}
          </form>

          {/* Footer trust strip */}
          <div style={{
            marginTop: 22,
            paddingTop: 14,
            borderTop: "1px solid #EEF0F8",
            display: "flex",
            gap: 16,
            flexWrap: "wrap",
            fontSize: 12,
            color: "#8090A8",
            fontWeight: 500,
          }}>
            <span>🔒 256-bit SSL Encrypted</span>
            <span>🏛️ Government of India Initiative</span>
            <span>♻️ ISO 27001 Compliant</span>
          </div>
        </div>
      </div>
    </div>
  );
}

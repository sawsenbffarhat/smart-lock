import { useState, useEffect, useRef, useCallback } from "react";
import axios from "axios";
import mqtt from "mqtt";
import {
  LineChart, Line, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer
} from "recharts";

const API = "http://localhost:5000/api";
const MQTT_URL = "wss://fff3ee6e50da4b1db9eed783b4a72b85.s1.eu.hivemq.cloud:8884/mqtt";
const MQTT_USER = "esp32_device";
const MQTT_PASS = "@p6ERgjf9wuhPA!";

const api = (token) => axios.create({
  baseURL: API,
  headers: token ? { Authorization: `Bearer ${token}` } : {}
});

// ─── Icons ────────────────────────────────────────────────────────────────
const Icon = ({ name, size = 18, color = "currentColor" }) => {
  const paths = {
    lock: "M12 1C8.676 1 6 3.676 6 7v1H4v14h16V8h-2V7c0-3.324-2.676-6-6-6zm0 2c2.276 0 4 1.724 4 4v1H8V7c0-2.276 1.724-4 4-4zm0 9a2 2 0 1 1 0 4 2 2 0 0 1 0-4z",
    unlock: "M12 1C8.676 1 6 3.676 6 7v1H4v14h16V8H8V7c0-2.276 1.724-4 4-4s4 1.724 4 4h2c0-3.324-2.676-6-6-6zm0 11a2 2 0 1 1 0 4 2 2 0 0 1 0-4z",
    camera: "M12 9a3 3 0 1 0 0 6 3 3 0 0 0 0-6zm0 2a1 1 0 1 1 0 2 1 1 0 0 1 0-2zM2 6l2-3h3l2 3h10a2 2 0 0 1 2 2v11a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V8a2 2 0 0 1-1-2zm3.17 0L4.5 5h-.83L3 6h2.17z",
    history: "M13 3a9 9 0 0 0-9 9H1l3.89 3.89.07.14L9 12H6a7 7 0 1 1 2.08 5L6.66 18.41A9 9 0 1 0 13 3zm-1 5v5.25l4.52 2.69-.77 1.28L11 14.5V8h1z",
    users: "M16 11c1.66 0 2.99-1.34 2.99-3S17.66 5 16 5c-1.66 0-3 1.34-3 3s1.34 3 3 3zm-8 0c1.66 0 2.99-1.34 2.99-3S9.66 5 8 5C6.34 5 5 6.34 5 8s1.34 3 3 3zm0 2c-2.33 0-7 1.17-7 3.5V19h14v-2.5c0-2.33-4.67-3.5-7-3.5zm8 0c-.29 0-.62.02-.97.05 1.16.84 1.97 1.97 1.97 3.45V19h6v-2.5c0-2.33-4.67-3.5-7-3.5z",
    drop: "M12 2C6.48 2 2 6.48 2 12s4.48 10 10 10 10-4.48 10-10S17.52 2 12 2zm0 18c-4.42 0-8-3.58-8-8s3.58-8 8-8 8 3.58 8 8-3.58 8-8 8zm-1-13h2v6h-2zm0 8h2v2h-2z",
    dash: "M3 13h8V3H3v10zm0 8h8v-6H3v6zm10 0h8V11h-8v10zm0-18v6h8V3h-8z",
    logout: "M17 7l-1.41 1.41L18.17 11H8v2h10.17l-2.58 2.58L17 17l5-5zM4 5h8V3H4c-1.1 0-2 .9-2 2v14c0 1.1.9 2 2 2h8v-2H4V5z",
    face: "M9 11.75A1.25 1.25 0 1 0 9 14.25 1.25 1.25 0 0 0 9 11.75zm6 0a1.25 1.25 0 1 0 0 2.5 1.25 1.25 0 0 0 0-2.5zM12 2C6.48 2 2 6.48 2 12s4.48 10 10 10 10-4.48 10-10S17.52 2 12 2zm0 18c-4.41 0-8-3.59-8-8 0-.29.02-.58.05-.86 2.36-1.05 4.23-2.98 5.21-5.37C11.07 8.33 14.05 10 17.42 10c.78 0 1.53-.09 2.25-.26.21.71.33 1.47.33 2.26 0 4.41-3.59 8-8 8z",
    add: "M19 3H5c-1.1 0-2 .9-2 2v14c0 1.1.9 2 2 2h14c1.1 0 2-.9 2-2V5c0-1.1-.9-2-2-2zm-2 10h-4v4h-2v-4H7v-2h4V7h2v4h4v2z",
    trash: "M6 19c0 1.1.9 2 2 2h8c1.1 0 2-.9 2-2V7H6v12zM19 4h-3.5l-1-1h-5l-1 1H5v2h14V4z",
    check: "M9 16.17L4.83 12l-1.42 1.41L9 19 21 7l-1.41-1.41L9 16.17z",
    x: "M19 6.41L17.59 5 12 10.59 6.41 5 5 6.41 10.59 12 5 17.59 6.41 19 12 13.41 17.59 19 19 17.59 13.41 12 19 6.41z",
    warning: "M1 21h22L12 2 1 21zm12-3h-2v-2h2v2zm0-4h-2v-4h2v4z",
    upload: "M9 16h6v-6h4l-7-7-7 7h4zm-4 2h14v2H5z",
    photo: "M21 19V5c0-1.1-.9-2-2-2H5c-1.1 0-2 .9-2 2v14c0 1.1.9 2 2 2h14c1.1 0 2-.9 2-2zM8.5 13.5l2.5 3.01L14.5 12l4.5 6H5l3.5-4.5z",
    refresh: "M17.65 6.35A7.958 7.958 0 0 0 12 4c-4.42 0-7.99 3.58-7.99 8s3.57 8 7.99 8c3.73 0 6.84-2.55 7.73-6h-2.08A5.99 5.99 0 0 1 12 18c-3.31 0-6-2.69-6-6s2.69-6 6-6c1.66 0 3.14.69 4.22 1.78L13 11h7V4l-2.35 2.35z",
  };
  return (
    <svg width={size} height={size} viewBox="0 0 24 24" fill={color}
      style={{ display: "inline-block", verticalAlign: "middle", flexShrink: 0 }}>
      <path d={paths[name] || ""} />
    </svg>
  );
};

// ─── Humidity thresholds (must match app.py) ─────────────────────────────
const HUMIDITY_WARNING  = 65;
const HUMIDITY_CRITICAL = 75;

// ─── Humidity Alert Banner ────────────────────────────────────────────────
function HumidityAlertBanner({ humidity }) {
  const [dismissed, setDismissed] = useState(null);

  if (!humidity || humidity < HUMIDITY_WARNING) return null;

  const isCritical = humidity >= HUMIDITY_CRITICAL;
  const level = isCritical ? "critical" : "warning";
  const key   = `${level}-${Math.floor(humidity)}`;

  if (dismissed === key) return null;

  const border = isCritical ? "#dc2626" : "#f59e0b";
  const color  = isCritical ? "#fca5a5" : "#fde68a";
  const msg    = isCritical
    ? `🚨 CRITICAL ${humidity.toFixed(1)}% — mold & corrosion risk. Replace desiccant immediately.`
    : `⚠️ WARNING ${humidity.toFixed(1)}% — check desiccant bag soon.`;

  return (
    <div style={{
      position: "fixed", top: 10, left: "50%", transform: "translateX(-50%)",
      zIndex: 2000, display: "flex", alignItems: "center", gap: 8,
      background: isCritical ? "#1a0505" : "#1a1200",
      border: `1px solid ${border}`,
      borderRadius: 20, padding: "5px 12px 5px 12px",
      fontFamily: "'Courier New', monospace",
      boxShadow: `0 0 10px ${border}50`,
      animation: "hBannerIn .25s ease", whiteSpace: "nowrap",
    }}>
      <style>{`@keyframes hBannerIn { from{opacity:0;transform:translateX(-50%) translateY(-6px)} to{opacity:1;transform:translateX(-50%) translateY(0)} }`}</style>
      <span style={{ color, fontSize: 11, fontWeight: 700, letterSpacing: 0.4 }}>{msg}</span>
      <button onClick={() => setDismissed(key)} style={{
        background: "none", border: "none", color: `${color}70`,
        cursor: "pointer", fontSize: 14, lineHeight: 1, padding: 0,
      }}>×</button>
    </div>
  );
}

// ─── Toast ────────────────────────────────────────────────────────────────
function Toast({ toasts }) {
  return (
    <div style={{ position: "fixed", bottom: 24, right: 24, zIndex: 1000, display: "flex", flexDirection: "column", gap: 8 }}>
      {toasts.map(t => (
        <div key={t.id} style={{
          background: t.type === "success" ? "#1a3d2b" : t.type === "error" ? "#3d1a1a" : "#1a2d3d",
          border: `1px solid ${t.type === "success" ? "#2d7a4f" : t.type === "error" ? "#7a2d2d" : "#2d4f7a"}`,
          color: t.type === "success" ? "#4ade80" : t.type === "error" ? "#f87171" : "#60a5fa",
          padding: "10px 16px", borderRadius: 8, fontSize: 13, fontFamily: "inherit",
          animation: "fadeIn .2s ease", maxWidth: 320, display: "flex", alignItems: "center", gap: 8
        }}>
          <Icon name={t.type === "success" ? "check" : t.type === "error" ? "x" : "warning"} size={14} />
          {t.msg}
        </div>
      ))}
    </div>
  );
}

// ─── Login ────────────────────────────────────────────────────────────────
function Login({ onLogin }) {
  const [form, setForm] = useState({ username: "admin", password: "admin123" });
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const submit = async (e) => {
    e.preventDefault();
    setLoading(true); setError("");
    try {
      const res = await axios.post(`${API}/login`, form);
      onLogin(res.data);
    } catch {
      setError("Invalid credentials");
    } finally { setLoading(false); }
  };
  return (
    <div style={{ minHeight: "100vh", background: "#0a0e17", display: "flex", alignItems: "center", justifyContent: "center", fontFamily: "'Courier New', monospace" }}>
      <style>{`
        @keyframes fadeIn { from{opacity:0;transform:translateY(8px)} to{opacity:1;transform:none} }
        .inp { background:#111827; border:1px solid #2d3748; color:#e2e8f0; padding:10px 14px; border-radius:6px; font-size:14px; font-family:inherit; outline:none; width:100%; box-sizing:border-box; }
        .inp:focus { border-color:#3b82f6; }
        .btn-primary { background:#1d4ed8; color:#fff; border:none; padding:11px 20px; border-radius:6px; font-size:14px; cursor:pointer; font-family:inherit; width:100%; transition:background .2s; }
        .btn-primary:hover { background:#2563eb; }
        .btn-primary:disabled { opacity:.5; cursor:not-allowed; }
      `}</style>
      <div style={{ animation: "fadeIn .4s ease", width: 360 }}>
        <div style={{ textAlign: "center", marginBottom: 32 }}>
          <div style={{ width: 64, height: 64, borderRadius: "50%", background: "#1d4ed820", border: "1px solid #1d4ed860", display: "flex", alignItems: "center", justifyContent: "center", margin: "0 auto 16px" }}>
            <Icon name="lock" size={28} color="#3b82f6" />
          </div>
          <div style={{ color: "#e2e8f0", fontSize: 20, fontWeight: 700, letterSpacing: 2 }}>SMART SAFE</div>
          <div style={{ color: "#4b5563", fontSize: 11, marginTop: 4, letterSpacing: 3 }}>SECURE ACCESS CONTROL</div>
        </div>
        <div style={{ background: "#111827", border: "1px solid #1f2937", borderRadius: 10, padding: 28 }}>
          <form onSubmit={submit} style={{ display: "flex", flexDirection: "column", gap: 14 }}>
            <div>
              <label style={{ color: "#9ca3af", fontSize: 11, letterSpacing: 1, display: "block", marginBottom: 6 }}>USERNAME</label>
              <input className="inp" value={form.username} onChange={e => setForm(f => ({ ...f, username: e.target.value }))} />
            </div>
            <div>
              <label style={{ color: "#9ca3af", fontSize: 11, letterSpacing: 1, display: "block", marginBottom: 6 }}>PASSWORD</label>
              <input className="inp" type="password" value={form.password} onChange={e => setForm(f => ({ ...f, password: e.target.value }))} />
            </div>
            {error && <div style={{ color: "#f87171", fontSize: 12 }}>{error}</div>}
            <button className="btn-primary" disabled={loading}>{loading ? "Authenticating..." : "Access System"}</button>
          </form>
          <div style={{ marginTop: 16, color: "#374151", fontSize: 11, textAlign: "center" }}>Admin: admin/admin123 | User: user1/pass123</div>
        </div>
      </div>
    </div>
  );
}

// ─── Sidebar (role‑based) ─────────────────────────────────────────────────
const NAV = [
  { id: "dashboard", label: "Dashboard",  icon: "dash", adminOnly: false },
  { id: "camera",    label: "Face Auth",  icon: "camera", adminOnly: false },
  { id: "control",   label: "Control",    icon: "lock", adminOnly: false },
  { id: "history",   label: "History",    icon: "history", adminOnly: true },
  { id: "unauthorized", label: "Failed Attempts", icon: "warning", adminOnly: true },
  { id: "users",     label: "Users",      icon: "users", adminOnly: true },
  { id: "faces",     label: "Enroll",     icon: "face", adminOnly: true },
];

function Sidebar({ page, setPage, user, onLogout, safeState }) {
  const isAdmin = user?.role === "admin";
  const visibleNav = NAV.filter(item => !item.adminOnly || isAdmin);
  return (
    <div style={{ width: 220, minHeight: "100vh", background: "#0d1117", borderRight: "1px solid #161b22", display: "flex", flexDirection: "column", fontFamily: "'Courier New', monospace", flexShrink: 0 }}>
      <div style={{ padding: "20px 18px 16px", borderBottom: "1px solid #161b22" }}>
        <div style={{ display: "flex", alignItems: "center", gap: 10 }}>
          <div style={{ width: 32, height: 32, borderRadius: 6, background: "#1d4ed820", border: "1px solid #1d4ed860", display: "flex", alignItems: "center", justifyContent: "center" }}>
            <Icon name={safeState === "open" ? "unlock" : "lock"} size={16} color="#3b82f6" />
          </div>
          <div>
            <div style={{ color: "#e2e8f0", fontSize: 13, fontWeight: 700, letterSpacing: 1 }}>SMART SAFE</div>
            <div style={{ fontSize: 10, letterSpacing: 1, color: safeState === "open" ? "#4ade80" : "#6b7280" }}>● {safeState.toUpperCase()}</div>
          </div>
        </div>
      </div>
      <nav style={{ flex: 1, padding: "10px 10px" }}>
        {visibleNav.map(n => (
          <button key={n.id} onClick={() => setPage(n.id)} style={{
            width: "100%", display: "flex", alignItems: "center", gap: 10,
            padding: "9px 10px", borderRadius: 6, border: "none", cursor: "pointer",
            background: page === n.id ? "#1d4ed820" : "transparent",
            color: page === n.id ? "#3b82f6" : "#6b7280",
            fontSize: 13, fontFamily: "inherit", marginBottom: 2, textAlign: "left"
          }}>
            <Icon name={n.icon} size={16} />
            {n.label}
          </button>
        ))}
      </nav>
      <div style={{ padding: "12px 14px", borderTop: "1px solid #161b22" }}>
        <div style={{ color: "#4b5563", fontSize: 11, marginBottom: 2 }}>{user.role.toUpperCase()}</div>
        <div style={{ color: "#9ca3af", fontSize: 13, marginBottom: 10 }}>{user.username}</div>
        <button onClick={onLogout} style={{ background: "none", border: "none", color: "#6b7280", cursor: "pointer", fontSize: 12, fontFamily: "inherit", display: "flex", alignItems: "center", gap: 6, padding: 0 }}>
          <Icon name="logout" size={14} /> Sign out
        </button>
      </div>
    </div>
  );
}

// ─── Dashboard (with humidity chart) ──────────────────────────────────────
function Dashboard({ sensor, safeState, toast, humidityHistory }) {
  const humid = sensor.humidity ?? 0;

  // Colour follows the three-zone model
  const humidColor =
    humid >= HUMIDITY_CRITICAL ? "#dc2626" :
    humid >= HUMIDITY_WARNING  ? "#f59e0b" : "#4ade80";

  const humidLabel =
    humid >= HUMIDITY_CRITICAL ? "CRITICAL" :
    humid >= HUMIDITY_WARNING  ? "WARNING"  : "SAFE";

  const humidDesc =
    humid >= HUMIDITY_CRITICAL
      ? `>${HUMIDITY_CRITICAL}% — mold, corrosion & electronics risk`
      : humid >= HUMIDITY_WARNING
      ? `>${HUMIDITY_WARNING}% — oxidation & document degradation risk`
      : `<${HUMIDITY_WARNING}% — no damage risk`;

  return (
    <div>
      <h2 style={{ color: "#e2e8f0", fontSize: 18, fontWeight: 600, marginBottom: 20 }}>Dashboard</h2>
      <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(200px,1fr))", gap: 16, marginBottom: 24 }}>

        {/* Safe status */}
        <div style={{ background: "#0d1117", border: "1px solid #161b22", borderRadius: 10, padding: 18 }}>
          <div style={{ color: "#4b5563", fontSize: 11, letterSpacing: 2 }}>SAFE STATUS</div>
          <div style={{ display: "flex", alignItems: "center", gap: 12, marginTop: 8 }}>
            <Icon name={safeState === "open" ? "unlock" : "lock"} size={32} color={safeState === "open" ? "#4ade80" : "#3b82f6"} />
            <div style={{ fontSize: 22, fontWeight: 700, color: safeState === "open" ? "#4ade80" : "#3b82f6" }}>{safeState.toUpperCase()}</div>
          </div>
          <div style={{ color: "#4b5563", fontSize: 11, marginTop: 8 }}>Updated {sensor.last_updated ? new Date(sensor.last_updated).toLocaleTimeString() : "—"}</div>
        </div>

        {/* Humidity card — now with 3-zone gauge */}
        <div style={{
          background: "#0d1117",
          border: `1px solid ${humid >= HUMIDITY_CRITICAL ? "#dc262640" : humid >= HUMIDITY_WARNING ? "#f59e0b40" : "#161b22"}`,
          borderRadius: 10, padding: 18,
          boxShadow: humid >= HUMIDITY_CRITICAL ? "0 0 16px #dc262620" : humid >= HUMIDITY_WARNING ? "0 0 12px #f59e0b15" : "none",
        }}>
          <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
            <div style={{ color: "#4b5563", fontSize: 11, letterSpacing: 2 }}>HUMIDITY</div>
            <div style={{
              fontSize: 10, fontWeight: 700, letterSpacing: 1,
              color: humidColor,
              background: `${humidColor}15`,
              border: `1px solid ${humidColor}40`,
              borderRadius: 4, padding: "2px 7px",
            }}>{humidLabel}</div>
          </div>
          <div style={{ fontSize: 36, fontWeight: 700, color: humidColor, marginTop: 8 }}>
            {humid.toFixed(1)}<span style={{ fontSize: 16 }}>%</span>
          </div>
          {/* 3-zone segmented bar */}
          <div style={{ marginTop: 10, position: "relative", height: 6, borderRadius: 3, overflow: "hidden",
            background: "linear-gradient(to right, #4ade80 0%, #4ade80 60%, #f59e0b 60%, #f59e0b 75%, #dc2626 75%, #dc2626 100%)" }}>
            {/* indicator */}
            <div style={{
              position: "absolute", top: -2, bottom: -2,
              left: `${Math.min(humid, 100)}%`, transform: "translateX(-50%)",
              width: 3, background: "#fff", borderRadius: 2,
              boxShadow: `0 0 4px ${humidColor}`,
              transition: "left .5s",
            }} />
          </div>
          <div style={{ display: "flex", justifyContent: "space-between", marginTop: 4, fontSize: 9, color: "#4b5563" }}>
            <span>0%</span><span style={{ color: "#4ade8080" }}>Safe &lt;{HUMIDITY_WARNING}%</span>
            <span style={{ color: "#f59e0b80" }}>{HUMIDITY_WARNING}%</span>
            <span style={{ color: "#dc262680" }}>{HUMIDITY_CRITICAL}%</span>
            <span>100%</span>
          </div>
          <div style={{ color: `${humidColor}bb`, fontSize: 11, marginTop: 6 }}>{humidDesc}</div>
        </div>

        {/* MQTT feed */}
        <div style={{ background: "#0d1117", border: "1px solid #161b22", borderRadius: 10, padding: 18 }}>
          <div style={{ color: "#4b5563", fontSize: 11, letterSpacing: 2 }}>MQTT FEED</div>
          <div style={{ color: "#4ade80", fontSize: 12, marginTop: 8, display: "flex", alignItems: "center", gap: 6 }}>
            <span style={{ display: "inline-block", width: 7, height: 7, borderRadius: "50%", background: "#4ade80", animation: "pulse 2s infinite" }} /> Live
          </div>
        </div>
      </div>

      {/* Humidity history chart */}
      <div style={{ background: "#0d1117", border: "1px solid #161b22", borderRadius: 10, padding: 18 }}>
        <div style={{ color: "#4b5563", fontSize: 11, letterSpacing: 2, marginBottom: 12 }}>HUMIDITY OVER TIME (LAST 10 READINGS)</div>
        <div style={{ height: 200 }}>
          {humidityHistory.length > 1 ? (
            <ResponsiveContainer width="100%" height="100%">
              <LineChart data={humidityHistory}>
                <CartesianGrid strokeDasharray="3 3" stroke="#1f2937" />
                <XAxis dataKey="t" tick={{ fill: "#4b5563", fontSize: 10 }} />
                <YAxis domain={[0, 100]} tick={{ fill: "#4b5563", fontSize: 10 }} />
                {/* Reference lines for thresholds */}
                <Tooltip contentStyle={{ background: "#111827", border: "1px solid #1f2937", color: "#e2e8f0", fontSize: 12 }} />
                <Line type="monotone" dataKey="v" stroke="#3b82f6" dot={false} strokeWidth={2} />
              </LineChart>
            </ResponsiveContainer>
          ) : (
            <div style={{ color: "#374151", fontSize: 13, textAlign: "center", paddingTop: 60 }}>Waiting for humidity data...</div>
          )}
        </div>
        {/* Legend */}
        <div style={{ display: "flex", gap: 16, marginTop: 10, fontSize: 11 }}>
          <span style={{ color: "#4ade80" }}>■ Safe (&lt;{HUMIDITY_WARNING}%)</span>
          <span style={{ color: "#f59e0b" }}>■ Warning ({HUMIDITY_WARNING}–{HUMIDITY_CRITICAL}%)</span>
          <span style={{ color: "#dc2626" }}>■ Critical (&gt;{HUMIDITY_CRITICAL}%)</span>
        </div>
      </div>
    </div>
  );
}

// ─── CameraAuth ──────────────────────────────────────────────────────────
function CameraAuth({ token, toast }) {
  const videoRef = useRef(null);
  const canvasRef = useRef(null);
  const [streaming, setStreaming] = useState(false);
  const [loading, setLoading] = useState(false);
  const [result, setResult] = useState(null);
  const [preview, setPreview] = useState(null);
  const startCamera = async () => {
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ video: true });
      videoRef.current.srcObject = stream;
      setStreaming(true);
    } catch { toast("Camera access denied", "error"); }
  };
  const stopCamera = () => {
    videoRef.current?.srcObject?.getTracks().forEach(t => t.stop());
    setStreaming(false);
  };
  useEffect(() => () => stopCamera(), []);
  const capture = async () => {
    if (!canvasRef.current || !videoRef.current) return;
    const ctx = canvasRef.current.getContext("2d");
    ctx.drawImage(videoRef.current, 0, 0, 320, 240);
    const base64 = canvasRef.current.toDataURL("image/jpeg", 0.85);
    setPreview(base64);
    setLoading(true); setResult(null);
    try {
      const res = await api(token).post("/verify", { image: base64 });
      setResult(res.data);
      if (res.data.authorized) {
        toast(`Access granted — ${res.data.name}`, "success");
      } else if (!res.data.face_found) {
        toast("No face detected", "error");
      } else {
        toast(`Access denied (confidence: ${(res.data.confidence * 100).toFixed(1)}%)`, "error");
      }
    } catch { toast("Verification failed", "error"); }
    finally { setLoading(false); }
  };
  return (
    <div>
      <h2 style={{ color: "#e2e8f0", fontSize: 18, fontWeight: 600, marginBottom: 20 }}>Face Authentication</h2>
      <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 20 }}>
        <div style={{ background: "#0d1117", border: "1px solid #161b22", borderRadius: 10, padding: 18 }}>
          <div style={{ color: "#4b5563", fontSize: 11, letterSpacing: 2 }}>LIVE CAMERA</div>
          <div style={{ marginTop: 12, background: "#070b11", borderRadius: 8, overflow: "hidden", aspectRatio: "4/3", position: "relative" }}>
            <video ref={videoRef} autoPlay playsInline style={{ width: "100%", height: "100%", objectFit: "cover", display: streaming ? "block" : "none" }} />
            {!streaming && <div style={{ textAlign: "center", color: "#374151", padding: "40px 0" }}><Icon name="camera" size={40} /></div>}
            {streaming && (
              <div style={{ position: "absolute", top: "50%", left: "50%", transform: "translate(-50%, -50%)", width: 120, height: 140, border: "2px solid #3b82f660", borderRadius: 4, pointerEvents: "none" }}>
                <div style={{ position: "absolute", top: -1, left: -1, width: 14, height: 14, borderTop: "2px solid #3b82f6", borderLeft: "2px solid #3b82f6" }} />
                <div style={{ position: "absolute", top: -1, right: -1, width: 14, height: 14, borderTop: "2px solid #3b82f6", borderRight: "2px solid #3b82f6" }} />
                <div style={{ position: "absolute", bottom: -1, left: -1, width: 14, height: 14, borderBottom: "2px solid #3b82f6", borderLeft: "2px solid #3b82f6" }} />
                <div style={{ position: "absolute", bottom: -1, right: -1, width: 14, height: 14, borderBottom: "2px solid #3b82f6", borderRight: "2px solid #3b82f6" }} />
              </div>
            )}
            <canvas ref={canvasRef} width={320} height={240} style={{ display: "none" }} />
          </div>
          <div style={{ display: "flex", gap: 10, marginTop: 12 }}>
            {!streaming ? <button style={{ background: "#1f2937", color: "#9ca3af", border: "1px solid #374151", padding: "9px 14px", borderRadius: 6, cursor: "pointer" }} onClick={startCamera}>Start Camera</button>
                       : <button style={{ background: "#7f1d1d30", color: "#f87171", border: "1px solid #7f1d1d", padding: "9px 14px", borderRadius: 6, cursor: "pointer" }} onClick={stopCamera}>Stop</button>}
            <button style={{ background: "#1d4ed8", color: "#fff", border: "none", padding: "9px 14px", borderRadius: 6, cursor: "pointer", flex: 1, opacity: (!streaming || loading) ? 0.4 : 1 }} disabled={!streaming || loading} onClick={capture}>{loading ? "Verifying..." : "Authenticate"}</button>
          </div>
        </div>
        <div style={{ background: "#0d1117", border: "1px solid #161b22", borderRadius: 10, padding: 18 }}>
          <div style={{ color: "#4b5563", fontSize: 11, letterSpacing: 2 }}>RESULT</div>
          {result ? (
            <div style={{ marginTop: 10 }}>
              {preview && <img src={preview} alt="captured" style={{ width: "100%", borderRadius: 6, marginBottom: 12, border: "1px solid #1f2937" }} />}
              <div style={{ display: "flex", alignItems: "center", justifyContent: "center", gap: 10, padding: "14px 0", background: result.authorized ? "#14532d20" : "#450a0a20", borderRadius: 8, border: `1px solid ${result.authorized ? "#14532d" : "#450a0a"}`, marginBottom: 12 }}>
                <Icon name={result.authorized ? "check" : "x"} size={24} color={result.authorized ? "#4ade80" : "#f87171"} />
                <span style={{ fontSize: 15, fontWeight: 700, color: result.authorized ? "#4ade80" : "#f87171" }}>{result.authorized ? "ACCESS GRANTED" : "ACCESS DENIED"}</span>
              </div>
              <div style={{ display: "flex", flexDirection: "column", gap: 6 }}>
                {result.name && <div style={{ display: "flex", justifyContent: "space-between", fontSize: 12 }}><span style={{ color: "#4b5563" }}>Matched user</span><span style={{ color: "#e2e8f0" }}>{result.name}</span></div>}
                <div style={{ display: "flex", justifyContent: "space-between", fontSize: 12 }}><span style={{ color: "#4b5563" }}>Face detected</span><span>{result.face_found ? "Yes" : "No"}</span></div>
                <div style={{ display: "flex", justifyContent: "space-between", fontSize: 12 }}><span style={{ color: "#4b5563" }}>Confidence</span><span style={{ color: result.authorized ? "#4ade80" : "#f87171" }}>{(result.confidence * 100).toFixed(1)}%</span></div>
              </div>
              {result.message && <div style={{ color: "#fbbf24", fontSize: 12, marginTop: 10 }}>⚠ {result.message}</div>}
            </div>
          ) : (
            <div style={{ color: "#374151", fontSize: 13, marginTop: 40, textAlign: "center" }}><Icon name="face" size={36} /><br />Start camera and authenticate</div>
          )}
        </div>
      </div>
    </div>
  );
}

// ─── Control (manual open/close) ─────────────────────────────────────────
function Control({ token, safeState, toast }) {
  const [loading, setLoading] = useState(false);
  const sendCmd = async (cmd) => {
    setLoading(true);
    try {
      await api(token).post("/open", { command: cmd });
      toast(`Command sent: ${cmd}`, "success");
    } catch { toast("Command failed", "error"); }
    finally { setLoading(false); }
  };
  return (
    <div>
      <h2 style={{ color: "#e2e8f0", fontSize: 18, fontWeight: 600, marginBottom: 20 }}>Manual Control</h2>
      <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 20, maxWidth: 600 }}>
        <div style={{ background: "#0d1117", border: "1px solid #161b22", borderRadius: 10, padding: 18, textAlign: "center" }}>
          <Icon name="unlock" size={48} color="#4ade80" />
          <div style={{ color: "#9ca3af", fontSize: 13, margin: "12px 0 16px" }}>Unlock the safe remotely</div>
          <button style={{ background: "#14532d30", color: "#4ade80", border: "1px solid #14532d", padding: "9px 14px", borderRadius: 6, cursor: "pointer", width: "100%" }} disabled={loading || safeState === "open"} onClick={() => sendCmd("open")}>{safeState === "open" ? "Already Open" : "Open Safe"}</button>
        </div>
        <div style={{ background: "#0d1117", border: "1px solid #161b22", borderRadius: 10, padding: 18, textAlign: "center" }}>
          <Icon name="lock" size={48} color="#3b82f6" />
          <div style={{ color: "#9ca3af", fontSize: 13, margin: "12px 0 16px" }}>Lock the safe remotely</div>
          <button style={{ background: "#1d4ed8", color: "#fff", border: "none", padding: "9px 14px", borderRadius: 6, cursor: "pointer", width: "100%" }} disabled={loading || safeState === "closed"} onClick={() => sendCmd("close")}>{safeState === "closed" ? "Already Closed" : "Close Safe"}</button>
        </div>
      </div>
      <div style={{ background: "#0d1117", border: "1px solid #161b22", borderRadius: 10, padding: 18, marginTop: 20, maxWidth: 600 }}>
        <div style={{ color: "#4b5563", fontSize: 11, letterSpacing: 2 }}>CURRENT STATE</div>
        <div style={{ display: "flex", alignItems: "center", gap: 12, marginTop: 12 }}>
          <div style={{ width: 12, height: 12, borderRadius: "50%", background: safeState === "open" ? "#4ade80" : "#3b82f6", boxShadow: `0 0 8px ${safeState === "open" ? "#4ade8060" : "#3b82f660"}` }} />
          <span style={{ color: "#e2e8f0", fontSize: 16, fontWeight: 600 }}>Safe is {safeState.toUpperCase()}</span>
        </div>
      </div>
    </div>
  );
}

// ─── History (admin only) – FIXED closing <tr>
function History({ token, toast }) {
  const [rows, setRows] = useState([]);
  const [loading, setLoading] = useState(true);
  const load = useCallback(async () => {
    try {
      const res = await api(token).get("/history");
      setRows(res.data);
    } catch { toast("Failed to load history", "error"); }
    finally { setLoading(false); }
  }, [token]);
  useEffect(() => { load(); }, [load]);
  return (
    <div>
      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 20 }}>
        <h2 style={{ color: "#e2e8f0", fontSize: 18, fontWeight: 600, margin: 0 }}>Access History</h2>
        <button onClick={load} style={{ background: "#1f2937", color: "#9ca3af", border: "1px solid #374151", padding: "6px 12px", borderRadius: 6, cursor: "pointer" }}><Icon name="refresh" size={14} /> Refresh</button>
      </div>
      <div style={{ background: "#0d1117", border: "1px solid #161b22", borderRadius: 10, padding: 18, overflowX: "auto" }}>
        {loading ? <div>Loading...</div> : (
          <table style={{ width: "100%", borderCollapse: "collapse", fontSize: 13 }}>
            <thead>
              <tr>
                {["User", "Method", "Result", "Timestamp"].map(h => <th key={h} style={{ textAlign: "left", padding: "8px 12px", color: "#4b5563", borderBottom: "1px solid #1f2937" }}>{h}</th>)}
              </tr>
            </thead>
            <tbody>
              {rows.map((r, idx) => (
                <tr key={idx} style={{ borderBottom: "1px solid #111827" }}>
                  <td style={{ padding: "8px 12px", color: "#9ca3af" }}>{r.user}</td>
                  <td style={{ padding: "8px 12px", color: "#9ca3af" }}>{r.method}</td>
                  <td style={{ padding: "8px 12px", color: "#9ca3af" }}><span style={{ background: r.result === "authorized" ? "#14532d30" : "#450a0a30", color: r.result === "authorized" ? "#4ade80" : "#f87171", padding: "2px 7px", borderRadius: 4 }}>{r.result}</span></td>
                  <td style={{ padding: "8px 12px", color: "#4b5563" }}>{new Date(r.timestamp).toLocaleString()}</td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </div>
    </div>
  );
}

// ─── Unauthorized (admin only) ───────────────────────────────────────────
function Unauthorized({ token, toast }) {
  const [items, setItems] = useState([]);
  const [loading, setLoading] = useState(true);
  const load = useCallback(async () => {
    try {
      const res = await api(token).get("/unauthorized");
      setItems(res.data);
    } catch { toast("Failed to load", "error"); }
    finally { setLoading(false); }
  }, [token]);
  useEffect(() => { load(); }, [load]);
  return (
    <div>
      <h2 style={{ color: "#e2e8f0", fontSize: 18, fontWeight: 600, marginBottom: 20 }}>Failed Face Attempts</h2>
      <div style={{ background: "#0d1117", border: "1px solid #161b22", borderRadius: 10, padding: 18 }}>
        {loading ? <div>Loading...</div> : (
          <div style={{ display: "flex", flexDirection: "column", gap: 12 }}>
            {items.length === 0 && <div style={{ color: "#4b5563" }}>No unauthorized attempts recorded.</div>}
            {items.map(item => (
              <div key={item._id} style={{ display: "flex", gap: 12, borderBottom: "1px solid #1f2937", paddingBottom: 10 }}>
                {item.thumbnail && <img src={item.thumbnail} alt="face" style={{ width: 60, height: 60, borderRadius: 8, objectFit: "cover" }} />}
                <div>
                  <div><strong>{item.name || "Unknown"}</strong> – confidence {Math.round(item.confidence * 100)}%</div>
                  <div style={{ fontSize: 12, color: "#6b7280" }}>{new Date(item.timestamp).toLocaleString()}</div>
                  <div style={{ fontSize: 12, color: "#9ca3af" }}>Verified by: {item.verified_by}</div>
                </div>
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}

// ─── Users (admin only) ──────────────────────────────────────────────────
function Users({ token, toast }) {
  const [users, setUsers] = useState([]);
  const [form, setForm] = useState({ username: "", password: "", role: "user" });
  const [loading, setLoading] = useState(false);
  const load = useCallback(async () => {
    try { const res = await api(token).get("/users"); setUsers(res.data); }
    catch { toast("Failed to load users", "error"); }
  }, [token]);
  useEffect(() => { load(); }, [load]);
  const add = async () => {
    if (!form.username || !form.password) return toast("Fill all fields", "error");
    setLoading(true);
    try {
      await api(token).post("/users", form);
      toast("User created", "success");
      setForm({ username: "", password: "", role: "user" });
      load();
    } catch (e) { toast(e.response?.data?.error || "Error", "error"); }
    finally { setLoading(false); }
  };
  const del = async (id) => {
    await api(token).delete(`/users/${id}`);
    toast("User deleted", "success"); load();
  };
  return (
    <div>
      <h2 style={{ color: "#e2e8f0", fontSize: 18, fontWeight: 600, marginBottom: 20 }}>User Management</h2>
      <div style={{ display: "grid", gridTemplateColumns: "1fr 1.5fr", gap: 20 }}>
        <div style={{ background: "#0d1117", border: "1px solid #161b22", borderRadius: 10, padding: 18 }}>
          <div style={{ color: "#4b5563", fontSize: 11, letterSpacing: 2 }}>ADD USER</div>
          <div style={{ display: "flex", flexDirection: "column", gap: 10, marginTop: 12 }}>
            <input style={{ background: "#0d1117", border: "1px solid #1f2937", color: "#e2e8f0", padding: "9px 12px", borderRadius: 6 }} placeholder="Username" value={form.username} onChange={e => setForm(f => ({ ...f, username: e.target.value }))} />
            <input style={{ background: "#0d1117", border: "1px solid #1f2937", color: "#e2e8f0", padding: "9px 12px", borderRadius: 6 }} placeholder="Password" type="password" value={form.password} onChange={e => setForm(f => ({ ...f, password: e.target.value }))} />
            <select style={{ background: "#0d1117", border: "1px solid #1f2937", color: "#e2e8f0", padding: "9px 12px", borderRadius: 6 }} value={form.role} onChange={e => setForm(f => ({ ...f, role: e.target.value }))}>
              <option value="user">user</option>
              <option value="admin">admin</option>
            </select>
            <button style={{ background: "#1d4ed8", color: "#fff", border: "none", padding: "9px 14px", borderRadius: 6, cursor: "pointer", display: "flex", alignItems: "center", gap: 6 }} onClick={add} disabled={loading}><Icon name="add" size={14} /> Add User</button>
          </div>
        </div>
        <div style={{ background: "#0d1117", border: "1px solid #161b22", borderRadius: 10, padding: 18, overflowX: "auto" }}>
          <div style={{ color: "#4b5563", fontSize: 11, letterSpacing: 2 }}>ALL USERS</div>
          <table style={{ width: "100%", borderCollapse: "collapse", fontSize: 13, marginTop: 12 }}>
            <thead>
              <tr>
                {["ID", "Username", "Role", ""].map(h => <th key={h} style={{ textAlign: "left", padding: "6px 10px", color: "#4b5563" }}>{h}</th>)}
              </tr>
            </thead>
            <tbody>
              {users.map(u => (
                <tr key={u._id} style={{ borderBottom: "1px solid #111827" }}>
                  <td style={{ padding: "6px 10px", color: "#9ca3af" }}>{u._id}</td>
                  <td style={{ padding: "6px 10px", color: "#9ca3af" }}>{u.username}</td>
                  <td style={{ padding: "6px 10px", color: "#9ca3af" }}>{u.role}</td>
                  <td style={{ padding: "6px 10px" }}><button onClick={() => del(u._id)} style={{ background: "none", border: "none", cursor: "pointer", color: "#6b7280" }}><Icon name="trash" size={14} /></button></td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}

// ─── Enroll Faces (admin only) – FIXED closing <tr>
function Faces({ token, toast }) {
  const videoRef = useRef(null);
  const canvasRef = useRef(null);
  const fileRef = useRef(null);
  const [faces, setFaces] = useState([]);
  const [name, setName] = useState("");
  const [streaming, setStreaming] = useState(false);
  const [loading, setLoading] = useState(false);
  const [captures, setCaptures] = useState([]);
  const [uploadPrev, setUploadPrev] = useState(null);
  const [mode, setMode] = useState("camera");
  const load = useCallback(async () => {
    try { const res = await api(token).get("/faces"); setFaces(res.data); }
    catch { toast("Failed to load faces", "error"); }
  }, [token]);
  useEffect(() => { load(); }, [load]);
  const startCamera = async () => {
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ video: true });
      videoRef.current.srcObject = stream;
      setStreaming(true);
    } catch { toast("Camera denied", "error"); }
  };
  const stopCamera = () => {
    videoRef.current?.srcObject?.getTracks().forEach(t => t.stop());
    setStreaming(false);
  };
  useEffect(() => () => stopCamera(), []);
  const addCapture = () => {
    if (!streaming || !canvasRef.current) return;
    const ctx = canvasRef.current.getContext("2d");
    ctx.drawImage(videoRef.current, 0, 0, 320, 240);
    const b64 = canvasRef.current.toDataURL("image/jpeg", 0.85);
    setCaptures(c => c.length < 5 ? [...c, b64] : c);
    toast(`Frame ${Math.min(captures.length + 1, 5)}/5 captured`, "info");
  };
  const onFileChange = (e) => {
    const file = e.target.files[0];
    if (!file) return;
    const reader = new FileReader();
    reader.onload = ev => setUploadPrev(ev.target.result);
    reader.readAsDataURL(file);
    e.target.value = "";
  };
  const enroll = async () => {
    if (!name.trim()) return toast("Enter a name", "error");
    let images = mode === "camera" ? captures : (uploadPrev ? [uploadPrev] : []);
    if (images.length === 0) return toast("No image captured/uploaded", "error");
    setLoading(true);
    try {
      const res = await api(token).post("/faces", { name: name.trim(), images });
      toast(`Enrolled "${res.data.name}" (${res.data.frames_used} frames)`, "success");
      setName(""); setCaptures([]); setUploadPrev(null);
      load();
    } catch (e) { toast(e.response?.data?.error || "Enrollment failed", "error"); }
    finally { setLoading(false); }
  };
  const del = async (id) => {
    await api(token).delete(`/faces/${id}`);
    toast("Face removed", "success"); load();
  };
  return (
    <div>
      <h2 style={{ color: "#e2e8f0", fontSize: 18, fontWeight: 600, marginBottom: 20 }}>Enroll Faces (Admin Only)</h2>
      <div style={{ display: "grid", gridTemplateColumns: "1.1fr 0.9fr", gap: 20 }}>
        <div style={{ background: "#0d1117", border: "1px solid #161b22", borderRadius: 10, padding: 18 }}>
          <div style={{ color: "#4b5563", fontSize: 11, letterSpacing: 2 }}>ADD NEW FACE</div>
          <input style={{ background: "#0d1117", border: "1px solid #1f2937", color: "#e2e8f0", padding: "9px 12px", borderRadius: 6, width: "100%", marginTop: 12, marginBottom: 12 }} placeholder="Person's name" value={name} onChange={e => setName(e.target.value)} />
          <div style={{ display: "flex", gap: 6, marginBottom: 14 }}>
            {["camera", "upload"].map(m => (
              <button key={m} onClick={() => { setMode(m); setCaptures([]); setUploadPrev(null); stopCamera(); }} style={{ flex: 1, padding: "7px 0", borderRadius: 6, border: "1px solid", background: mode === m ? "#1d4ed820" : "transparent", borderColor: mode === m ? "#3b82f6" : "#1f2937", color: mode === m ? "#3b82f6" : "#6b7280", cursor: "pointer" }}>
                <Icon name={m === "camera" ? "camera" : "photo"} size={13} /> {m === "camera" ? "Live Camera" : "Photo Upload"}
              </button>
            ))}
          </div>
          {mode === "camera" && (
            <>
              <div style={{ background: "#070b11", borderRadius: 8, aspectRatio: "4/3", position: "relative", marginBottom: 10 }}>
                <video ref={videoRef} autoPlay playsInline style={{ width: "100%", display: streaming ? "block" : "none" }} />
                {!streaming && <div style={{ textAlign: "center", padding: "40px 0" }}><Icon name="camera" size={48} color="#374151" /></div>}
                <canvas ref={canvasRef} width={320} height={240} style={{ display: "none" }} />
                {streaming && <div style={{ position: "absolute", top: 8, right: 8, background: "#0009", border: "1px solid #3b82f660", color: captures.length >= 3 ? "#4ade80" : "#60a5fa", padding: "3px 8px", borderRadius: 4, fontSize: 11 }}>{captures.length}/5 frames</div>}
              </div>
              <div style={{ display: "flex", gap: 8, marginBottom: 10 }}>
                {!streaming ? <button style={{ background: "#1f2937", color: "#9ca3af", border: "1px solid #374151", padding: "9px 14px", borderRadius: 6, cursor: "pointer" }} onClick={startCamera}>Start Camera</button>
                           : <button style={{ background: "#7f1d1d30", color: "#f87171", border: "1px solid #7f1d1d", padding: "9px 14px", borderRadius: 6, cursor: "pointer" }} onClick={stopCamera}>Stop</button>}
                <button style={{ background: "#1f2937", color: "#9ca3af", border: "1px solid #374151", padding: "9px 14px", borderRadius: 6, cursor: "pointer", flex: 1 }} disabled={!streaming || captures.length >= 5} onClick={addCapture}>Capture Frame</button>
                {captures.length > 0 && <button style={{ background: "#7f1d1d30", color: "#f87171", border: "1px solid #7f1d1d", padding: "9px 14px", borderRadius: 6, cursor: "pointer" }} onClick={() => setCaptures([])}><Icon name="trash" size={13} /></button>}
              </div>
              {captures.length > 0 && (
                <div style={{ display: "flex", gap: 6, flexWrap: "wrap", marginBottom: 10 }}>
                  {captures.map((b, i) => <img key={i} src={b} alt={`frame ${i+1}`} style={{ width: 56, height: 42, objectFit: "cover", borderRadius: 4, border: "1px solid #1f2937" }} />)}
                </div>
              )}
            </>
          )}
          {mode === "upload" && (
            <>
              <div onClick={() => fileRef.current?.click()} style={{ background: "#070b11", borderRadius: 8, aspectRatio: "4/3", display: "flex", flexDirection: "column", alignItems: "center", justifyContent: "center", cursor: "pointer", border: "2px dashed #1f2937", marginBottom: 10 }}>
                {uploadPrev ? <img src={uploadPrev} alt="preview" style={{ width: "100%", height: "100%", objectFit: "cover" }} /> : <><Icon name="upload" size={36} color="#374151" /><div style={{ color: "#4b5563", fontSize: 13, marginTop: 8 }}>Click to select a photo</div></>}
              </div>
              <input ref={fileRef} type="file" accept="image/*" style={{ display: "none" }} onChange={onFileChange} />
              {uploadPrev && <button style={{ background: "#1f2937", color: "#9ca3af", border: "1px solid #374151", padding: "9px 14px", borderRadius: 6, cursor: "pointer", width: "100%", marginBottom: 10 }} onClick={() => setUploadPrev(null)}>Remove Photo</button>}
            </>
          )}
          <button style={{ background: "#1d4ed8", color: "#fff", border: "none", padding: "9px 14px", borderRadius: 6, cursor: "pointer", width: "100%", display: "flex", alignItems: "center", justifyContent: "center", gap: 6 }} onClick={enroll} disabled={loading}>{loading ? "Processing..." : "Enroll Face"}</button>
        </div>
        <div style={{ background: "#0d1117", border: "1px solid #161b22", borderRadius: 10, padding: 18 }}>
          <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}><div style={{ color: "#4b5563", fontSize: 11, letterSpacing: 2 }}>ENROLLED ({faces.length})</div><button onClick={load} style={{ background: "#1f2937", color: "#9ca3af", border: "1px solid #374151", padding: "4px 8px", borderRadius: 6, cursor: "pointer" }}><Icon name="refresh" size={12} /></button></div>
          <div style={{ marginTop: 12, display: "flex", flexDirection: "column", gap: 8, maxHeight: 480, overflowY: "auto" }}>
            {faces.map((f, idx) => (
              <div key={idx} style={{ display: "flex", alignItems: "center", justifyContent: "space-between", padding: "8px 10px", background: "#0d1117", borderRadius: 8, border: "1px solid #161b22" }}>
                <div style={{ display: "flex", alignItems: "center", gap: 10 }}>
                  {f.thumbnail ? <img src={f.thumbnail} alt={f.name} style={{ width: 40, height: 40, borderRadius: "50%", objectFit: "cover", border: "1px solid #1f2937" }} /> : <div style={{ width: 40, height: 40, borderRadius: "50%", background: "#1f2937", display: "flex", alignItems: "center", justifyContent: "center" }}><Icon name="face" size={20} color="#3b82f6" /></div>}
                  <div><div style={{ color: "#e2e8f0", fontSize: 13, fontWeight: 600 }}>{f.name}</div><div style={{ color: "#4b5563", fontSize: 10 }}>{new Date(f.created).toLocaleDateString()}</div></div>
                </div>
                <button onClick={() => del(f._id)} style={{ background: "none", border: "none", cursor: "pointer", color: "#6b7280" }}><Icon name="trash" size={14} /></button>
              </div>
            ))}
          </div>
        </div>
      </div>
    </div>
  );
}

// ─── App Root ─────────────────────────────────────────────────────────────
export default function App() {
  const [auth, setAuth] = useState(() => JSON.parse(localStorage.getItem("safe_auth") || "null"));
  const [page, setPage] = useState("dashboard");
  const [toasts, setToasts] = useState([]);
  const [sensor, setSensor] = useState({ humidity: 0, state: "closed", last_updated: null });
  const [safeState, setSafeState] = useState("closed");
  const [humidityHistory, setHumidityHistory] = useState([]);

  const toast = useCallback((msg, type = "info") => {
    const id = Date.now();
    setToasts(t => [...t, { id, msg, type }]);
    setTimeout(() => setToasts(t => t.filter(x => x.id !== id)), 3500);
  }, []);

  // Redirect non‑admin away from admin pages
  useEffect(() => {
    const adminOnlyPages = ["history", "unauthorized", "users", "faces"];
    if (auth && auth.role !== "admin" && adminOnlyPages.includes(page)) {
      setPage("dashboard");
    }
  }, [auth, page]);

  // Fetch historical humidity data after login
  useEffect(() => {
    if (!auth) return;
    const fetchHistory = async () => {
      try {
        const res = await api(auth.token).get("/humidity/history?limit=10");
        const formatted = res.data.map(h => ({
          t: new Date(h.timestamp).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit", second: "2-digit" }),
          v: h.value
        }));
        setHumidityHistory(formatted.slice(-10));
      } catch (err) {
        console.error("Failed to load humidity history", err);
      }
    };
    fetchHistory();
  }, [auth]);

  // MQTT subscription (real‑time updates)
  useEffect(() => {
  const client = mqtt.connect(MQTT_URL, {
    username: MQTT_USER,
    password: MQTT_PASS,
    protocol: 'wss',
    rejectUnauthorized: false,
  });
  client.on("connect", () => {
    console.log("MQTT connected to HiveMQ Cloud");
    client.subscribe("safe/lock/status");
    client.subscribe("safe/sensor/humidity");
  });
  client.on("message", (topic, message) => {
    const val = message.toString();
    if (topic === "safe/lock/status") {
      // ESP32 sends "Locked" or "Unlocked"
      const newState = val.toLowerCase() === "unlocked" ? "open" : "closed";
      setSafeState(newState);
      setSensor(s => ({ ...s, state: newState, last_updated: new Date().toISOString() }));
    } else if (topic === "safe/sensor/humidity") {
      const v = parseFloat(val);
      if (!isNaN(v)) {
        setSensor(s => {
          // Fire toast only when crossing a threshold (not on every reading)
          const prev = s.humidity ?? 0;
          if (v >= HUMIDITY_CRITICAL && prev < HUMIDITY_CRITICAL) {
            toast(`🚨 CRITICAL humidity: ${v.toFixed(1)}% — contents at immediate risk!`, "error");
          } else if (v >= HUMIDITY_WARNING && prev < HUMIDITY_WARNING) {
            toast(`⚠️ WARNING humidity: ${v.toFixed(1)}% — check desiccant bag`, "info");
          } else if (v < HUMIDITY_WARNING && prev >= HUMIDITY_WARNING) {
            toast(`✅ Humidity back to safe level: ${v.toFixed(1)}%`, "success");
          }
          return { ...s, humidity: v, last_updated: new Date().toISOString() };
        });
        setHumidityHistory(prev => {
          const newEntry = { t: new Date().toLocaleTimeString(), v };
          const updated = [...prev, newEntry];
          return updated.slice(-10);
        });
      }
    }
  });
  return () => client.end();
}, []);

  // Poll sensor state from backend (fallback)
  useEffect(() => {
    if (!auth) return;
    const poll = async () => {
      try {
        const res = await api(auth.token).get("/sensor");
        setSensor(res.data);
        setSafeState(res.data.state);
      } catch (e) {
        if (e.response?.status === 401) {
          setAuth(null);
          localStorage.removeItem("safe_auth");
        }
      }
    };
    poll();
    const t = setInterval(poll, 10000);
    return () => clearInterval(t);
  }, [auth]);

  const login = (data) => { setAuth(data); localStorage.setItem("safe_auth", JSON.stringify(data)); };
  const logout = () => {
  setAuth(null);
  localStorage.removeItem("safe_auth");
  setPage("dashboard");
  setHumidityHistory([]);
  setSensor({ humidity: 0, state: "closed", last_updated: null });
  setSafeState("closed");
};

  if (!auth) return <Login onLogin={login} />;

  const pageProps = { token: auth.token, toast, safeState, sensor, humidityHistory };

  return (
    <div style={{ display: "flex", minHeight: "100vh", background: "#070b11", fontFamily: "'Courier New', monospace", color: "#e2e8f0" }}>
      <style>{`@keyframes fadeIn { from{opacity:0;transform:translateY(6px)} to{opacity:1;transform:none} } @keyframes pulse { 0%,100%{opacity:.5} 50%{opacity:1} } * { box-sizing: border-box; }`}</style>
      <HumidityAlertBanner humidity={sensor.humidity} />
      <Sidebar page={page} setPage={setPage} user={auth} onLogout={logout} safeState={safeState} />
      <main style={{ flex: 1, padding: "28px 32px", overflowY: "auto", animation: "fadeIn .3s ease" }}>
        {page === "dashboard" && <Dashboard {...pageProps} toast={toast} />}
        {page === "camera" && <CameraAuth {...pageProps} />}
        {page === "control" && <Control {...pageProps} />}
        {page === "history" && <History {...pageProps} />}
        {page === "unauthorized" && <Unauthorized {...pageProps} />}
        {page === "users" && <Users {...pageProps} />}
        {page === "faces" && <Faces {...pageProps} />}
      </main>
      <Toast toasts={toasts} />
    </div>
  );
}
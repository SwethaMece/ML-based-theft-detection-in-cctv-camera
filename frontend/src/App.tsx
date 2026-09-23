import { FormEvent, useEffect, useMemo, useRef, useState } from "react";

import { AlertPanel } from "./components/AlertPanel";
import { HistoryTable } from "./components/HistoryTable";
import { PredictionCard } from "./components/PredictionCard";
import { api, getAuthToken, setAuthToken } from "./lib/api";
import { socket } from "./lib/socket";
import { AlertEvent, AuthResponse, DetectionLog, SensitivityLevel, UserProfile } from "./types";

function alertFromPrediction(event: DetectionLog): AlertEvent | null {
  const label = event.label.toLowerCase();
  if (label === "normal") return null;
  return {
    type: "auto",
    title: `${event.label} detected`,
    camera_name: event.camera_name,
    confidence: event.confidence,
    severity: label === "theft" || label === "fight" ? "high" : "medium",
    timestamp: event.created_at,
  };
}

const DEFAULT_CAMERA_NAMES = ["Entrance Camera", "Billing Area Camera", "Storage Camera", "Parking Camera"];

export default function App() {
  const videoRefs = useRef<Record<string, HTMLVideoElement | null>>({});
  const canvasRefs = useRef<Record<string, HTMLCanvasElement | null>>({});
  const mediaStreamsRef = useRef<Record<string, MediaStream>>({});
  const pollingTimersRef = useRef<Record<string, number>>({});
  const [user, setUser] = useState<UserProfile | null>(null);
  const [authMode, setAuthMode] = useState<"login" | "register">("login");
  const [authError, setAuthError] = useState("");
  const [authLoading, setAuthLoading] = useState(false);
  const [loginEmail, setLoginEmail] = useState("");
  const [loginPassword, setLoginPassword] = useState("");
  const [registerName, setRegisterName] = useState("");
  const [registerEmail, setRegisterEmail] = useState("");
  const [registerPassword, setRegisterPassword] = useState("");
  const [registerLocation, setRegisterLocation] = useState("");
  const [registerCameraType, setRegisterCameraType] = useState("");
  const [registerPhoneNumber, setRegisterPhoneNumber] = useState("");
  const [registerCameraCount, setRegisterCameraCount] = useState(4);
  const [registerCameraNames, setRegisterCameraNames] = useState<string[]>(DEFAULT_CAMERA_NAMES);
  const [availableDevices, setAvailableDevices] = useState<MediaDeviceInfo[]>([]);
  const [cameraDeviceMap, setCameraDeviceMap] = useState<Record<string, string>>({});
  const [logs, setLogs] = useState<DetectionLog[]>([]);
  const [alerts, setAlerts] = useState<AlertEvent[]>([]);
  const [sensitivity, setSensitivity] = useState<SensitivityLevel>("medium");
  const [notification, setNotification] = useState<{ ready: boolean; call_ready?: boolean; reason: string; missing?: string[] } | null>(null);
  const [notificationResult, setNotificationResult] = useState("");
  const [telegramDraft, setTelegramDraft] = useState("");
  const [booting, setBooting] = useState(true);

  const current = useMemo(() => logs[0] || null, [logs]);

  const stopAllMonitoring = () => {
    Object.values(pollingTimersRef.current).forEach((timer) => clearInterval(timer));
    pollingTimersRef.current = {};
    Object.values(mediaStreamsRef.current).forEach((stream) => {
      stream.getTracks().forEach((track) => track.stop());
    });
    mediaStreamsRef.current = {};
    Object.values(videoRefs.current).forEach((video) => {
      if (video) video.srcObject = null;
    });
  };

  const resetDashboardData = () => {
    setLogs([]);
    setAlerts([]);
    stopAllMonitoring();
  };

  const logout = () => {
    setAuthToken(null);
    setUser(null);
    resetDashboardData();
  };

  const completeAuth = (payload: AuthResponse) => {
    setAuthToken(payload.access_token);
    setUser(payload.user);
    setAuthError("");
  };

  const updateRegisterCameraCount = (count: number) => {
    const clamped = Math.max(1, Math.min(16, count));
    setRegisterCameraCount(clamped);
    setRegisterCameraNames((prev) => {
      const next = [...prev];
      while (next.length < clamped) {
        next.push(DEFAULT_CAMERA_NAMES[next.length] || `Camera ${next.length + 1}`);
      }
      return next.slice(0, clamped);
    });
  };

  const handleRegister = async (e: FormEvent) => {
    e.preventDefault();
    setAuthLoading(true);
    setAuthError("");
    const cameras = registerCameraNames.map((name) => name.trim()).filter((name) => name.length > 0);
    if (cameras.length !== registerCameraCount) {
      setAuthError("Please provide a valid name for each camera.");
      setAuthLoading(false);
      return;
    }

    try {
      const res = await api.post<AuthResponse>("/api/auth/register", {
        name: registerName,
        email: registerEmail,
        password: registerPassword,
        install_location: registerLocation,
        camera_type: registerCameraType,
        cameras,
        phone_number: registerPhoneNumber,
      });
      completeAuth(res.data);
      setRegisterPassword("");
    } catch (error: any) {
      setAuthError(error?.response?.data?.detail || "Registration failed.");
    } finally {
      setAuthLoading(false);
    }
  };

  const handleLogin = async (e: FormEvent) => {
    e.preventDefault();
    setAuthLoading(true);
    setAuthError("");
    try {
      const res = await api.post<AuthResponse>("/api/auth/login", {
        email: loginEmail,
        password: loginPassword,
      });
      completeAuth(res.data);
      setLoginPassword("");
    } catch (error: any) {
      setAuthError(error?.response?.data?.detail || "Login failed.");
    } finally {
      setAuthLoading(false);
    }
  };

  useEffect(() => {
    const token = getAuthToken();
    if (!token) {
      setBooting(false);
      return;
    }

    api
      .get<UserProfile>("/api/auth/me")
      .then((res) => {
        setUser(res.data);
      })
      .catch(() => {
        setAuthToken(null);
        setUser(null);
      })
      .finally(() => setBooting(false));
  }, []);

  useEffect(() => {
    if (!user) return;

    socket.connect();

    const syncDevices = async () => {
      const devices = await navigator.mediaDevices.enumerateDevices();
      setAvailableDevices(devices.filter((device) => device.kind === "videoinput"));
    };

    syncDevices().catch(console.error);
    navigator.mediaDevices.addEventListener("devicechange", syncDevices);

    api
      .get("/api/logs?limit=50")
      .then((res) => {
        const items: DetectionLog[] = res.data.items || [];
        setLogs(items);
        setAlerts([]);
      })
      .catch(console.error);

    api
      .get("/api/sensitivity")
      .then((res) => {
        setSensitivity((res.data.level as SensitivityLevel) || "medium");
      })
      .catch(console.error);

    api.get("/api/notification-status").then((res) => setNotification(res.data)).catch(console.error);

    socket.on("alert", (event: AlertEvent) => {
      setAlerts((prev) => [event, ...prev].slice(0, 40));
    });

    socket.on("prediction", (event: DetectionLog) => {
      setLogs((prev) => [event, ...prev].slice(0, 200));
    });

    return () => {
      navigator.mediaDevices.removeEventListener("devicechange", syncDevices);
      socket.off("alert");
      socket.off("prediction");
      socket.disconnect();
    };
  }, [user]);

  useEffect(() => {
    if (!user) return;

    setCameraDeviceMap((prev) => {
      const next: Record<string, string> = {};
      user.cameras.forEach((cameraName, idx) => {
        next[cameraName] = prev[cameraName] || availableDevices[idx]?.deviceId || "";
      });
      return next;
    });
  }, [availableDevices, user]);

  useEffect(() => {
    if (!user) return;
    stopAllMonitoring();

    const startMonitoring = async (cameraName: string, selectedDeviceId: string) => {
      const constraints: MediaStreamConstraints = {
        video: selectedDeviceId ? { deviceId: { exact: selectedDeviceId } } : true,
        audio: false,
      };
      const stream = await navigator.mediaDevices.getUserMedia(constraints);
      mediaStreamsRef.current[cameraName] = stream;
      const video = videoRefs.current[cameraName];
      if (video) {
        video.srcObject = stream;
      }

      pollingTimersRef.current[cameraName] = window.setInterval(async () => {
        const targetVideo = videoRefs.current[cameraName];
        const canvas = canvasRefs.current[cameraName];
        if (!targetVideo || !canvas || targetVideo.readyState < 2) return;

        canvas.width = targetVideo.videoWidth || 1280;
        canvas.height = targetVideo.videoHeight || 720;
        const ctx = canvas.getContext("2d");
        if (!ctx) return;
        ctx.drawImage(targetVideo, 0, 0, canvas.width, canvas.height);

        const blob = await new Promise<Blob | null>((resolve) => canvas.toBlob(resolve, "image/jpeg", 0.82));
        if (!blob) return;

        const formData = new FormData();
        formData.append("file", blob, `${cameraName.replace(/\s+/g, "_").toLowerCase()}.jpg`);
        formData.append("camera_name", cameraName);

        try {
          await api.post("/api/predict-frame", formData, {
            headers: { "Content-Type": "multipart/form-data" },
          });
        } catch (error: any) {
          if (error?.response?.status === 401) {
            logout();
          }
        }
      }, 2200);
    };

    user.cameras.forEach((cameraName) => {
      startMonitoring(cameraName, cameraDeviceMap[cameraName] || "").catch(console.error);
    });

    return () => {
      stopAllMonitoring();
    };
  }, [cameraDeviceMap, user]);

  const updateSensitivity = async (level: SensitivityLevel) => {
    setSensitivity(level);
    try {
      await api.post("/api/sensitivity", { level });
    } catch (error) {
      console.error(error);
    }
  };

  const sendTestNotification = async () => {
    setNotificationResult("Sending test…");
    try {
      const res = await api.post("/api/test-notification");
      setNotificationResult(res.data.telegram_sent ? "Test Telegram alert accepted." : res.data.delivery_detail || "Test could not be delivered.");
    } catch {
      setNotificationResult("Could not contact the notification service.");
    }
  };

  const saveTelegramChat = async () => {
    try {
      const res = await api.put<UserProfile>("/api/auth/telegram", { telegram_chat_id: telegramDraft });
      setUser(res.data);
      setNotificationResult("Telegram chat ID updated. You can now send a test alert.");
      const status = await api.get("/api/notification-status");
      setNotification(status.data);
    } catch (error: any) {
      setNotificationResult(error?.response?.data?.detail || "Enter a valid Telegram chat ID.");
    }
  };

  if (booting) {
    return (
      <div className="grid min-h-screen place-items-center bg-bg px-4 text-ink">
        <p className="font-mono text-sm text-black/70">Loading secure dashboard...</p>
      </div>
    );
  }

  if (!user) {
    return (
      <div className="min-h-screen bg-uber px-4 py-5 text-ink md:px-8">
        <nav className="mx-auto flex max-w-7xl items-center justify-end py-4"><span className="rounded-full bg-white px-3 py-1 text-xs font-semibold ring-1 ring-black/10">CCTV intelligence</span></nav>
        <div className="mx-auto grid max-w-7xl gap-8 py-10 lg:grid-cols-[1.2fr_.8fr] lg:py-20">
          <section className="max-w-3xl">
            <p className="mb-5 inline-flex rounded-full bg-lime px-3 py-1 font-mono text-xs font-bold uppercase tracking-wider">Always aware. Never noisy.</p>
            <h1 className="text-5xl font-black leading-[.95] tracking-[-.06em] md:text-7xl">Security that understands what happens next.</h1>
            <p className="mt-7 max-w-xl text-lg leading-relaxed text-black/65">Sentinel analyses live camera context—not isolated frames—to spot possible pickup-and-flee behavior while reducing false alarms from ordinary group activity.</p>
            <div className="mt-10 grid gap-3 sm:grid-cols-3">
              {[["01", "Context aware", "People, movement and scene history."], ["02", "Escalates clearly", "Dashboard, SMS and critical calls."], ["03", "Built for review", "Evidence and camera-specific history."]].map(([n, title, copy]) => <div key={n} className="rounded-2xl bg-white p-4 shadow-card"><p className="font-mono text-xs text-black/45">{n}</p><p className="mt-5 font-bold">{title}</p><p className="mt-1 text-sm text-black/55">{copy}</p></div>)}
            </div>
            <div className="mt-12 rounded-3xl bg-ink p-6 text-white"><p className="text-xl font-semibold">From activity to a verified phone alert.</p><ol className="mt-4 grid gap-2 text-sm text-white/70 md:grid-cols-2"><li>1. Your camera captures live activity.</li><li>2. The ML service analyses motion, people and context.</li><li>3. Defined suspicious conditions are evaluated over time.</li><li>4. The backend validates, records and processes the detection.</li><li>5. An alert is generated only after the configured persistence threshold.</li><li>6. Your registered phone receives SMS; critical cases also receive a call.</li></ol></div>
          </section>
          <section className="self-start rounded-3xl bg-white p-6 shadow-card ring-1 ring-black/5 md:p-7">
            <p className="text-lg font-bold">Start monitoring</p><p className="mt-1 text-sm text-black/55">Secure access to your cameras and alerts.</p>
            <div className="mb-4 flex rounded-xl bg-white p-1 ring-1 ring-black/10">
              <button
                onClick={() => setAuthMode("login")}
                className={`flex-1 rounded-xl px-3 py-2 text-sm font-semibold ${authMode === "login" ? "bg-ink text-white" : "text-black/70"}`}
              >
                Login
              </button>
              <button
                onClick={() => setAuthMode("register")}
                className={`flex-1 rounded-xl px-3 py-2 text-sm font-semibold ${authMode === "register" ? "bg-ink text-white" : "text-black/70"}`}
              >
                Register
              </button>
            </div>

            {authMode === "login" ? (
              <form onSubmit={handleLogin} className="space-y-3">
                <label className="block text-sm">
                  <span className="mb-1 block font-medium">Email</span>
                  <input
                    type="email"
                    value={loginEmail}
                    onChange={(e) => setLoginEmail(e.target.value)}
                    required
                    className="w-full rounded-lg border border-black/20 bg-white px-3 py-2"
                  />
                </label>
                <label className="block text-sm">
                  <span className="mb-1 block font-medium">Password</span>
                  <input
                    type="password"
                    value={loginPassword}
                    onChange={(e) => setLoginPassword(e.target.value)}
                    required
                    className="w-full rounded-lg border border-black/20 bg-white px-3 py-2"
                  />
                </label>
                <button
                  type="submit"
                  disabled={authLoading}
                  className="w-full rounded-lg bg-ink px-4 py-2 text-sm font-semibold text-white disabled:opacity-60"
                >
                  {authLoading ? "Signing in..." : "Sign In"}
                </button>
              </form>
            ) : (
              <form onSubmit={handleRegister} className="space-y-3">
                <label className="block text-sm">
                  <span className="mb-1 block font-medium">Full Name</span>
                  <input
                    type="text"
                    value={registerName}
                    onChange={(e) => setRegisterName(e.target.value)}
                    required
                    className="w-full rounded-lg border border-black/20 bg-white px-3 py-2"
                  />
                </label>
                <label className="block text-sm">
                  <span className="mb-1 block font-medium">Email</span>
                  <input
                    type="email"
                    value={registerEmail}
                    onChange={(e) => setRegisterEmail(e.target.value)}
                    required
                    className="w-full rounded-lg border border-black/20 bg-white px-3 py-2"
                  />
                </label>
                <label className="block text-sm">
                  <span className="mb-1 block font-medium">Password</span>
                  <input
                    type="password"
                    value={registerPassword}
                    onChange={(e) => setRegisterPassword(e.target.value)}
                    required
                    minLength={8}
                    className="w-full rounded-lg border border-black/20 bg-white px-3 py-2"
                  />
                </label>
                <label className="block text-sm">
                  <span className="mb-1 block font-medium">Installation Location</span>
                  <input
                    type="text"
                    value={registerLocation}
                    onChange={(e) => setRegisterLocation(e.target.value)}
                    required
                    placeholder="e.g., Chennai - Main Entrance"
                    className="w-full rounded-lg border border-black/20 bg-white px-3 py-2"
                  />
                </label>
                <label className="block text-sm">
                  <span className="mb-1 block font-medium">Camera Model / Type</span>
                  <input
                    type="text"
                    value={registerCameraType}
                    onChange={(e) => setRegisterCameraType(e.target.value)}
                    required
                    placeholder="e.g., IP Bullet Camera"
                    className="w-full rounded-lg border border-black/20 bg-white px-3 py-2"
                  />
                </label>
                <label className="block text-sm">
                  <span className="mb-1 block font-medium">Alert Phone Number</span>
                  <input
                    type="tel"
                    value={registerPhoneNumber}
                    onChange={(e) => setRegisterPhoneNumber(e.target.value)}
                    required
                    placeholder="e.g., +919876543210"
                    className="w-full rounded-lg border border-black/20 bg-white px-3 py-2"
                  />
                </label>
                <label className="block text-sm">
                  <span className="mb-1 block font-medium">Number of Cameras</span>
                  <input
                    type="number"
                    min={1}
                    max={16}
                    value={registerCameraCount}
                    onChange={(e) => updateRegisterCameraCount(Number(e.target.value))}
                    required
                    className="w-full rounded-lg border border-black/20 bg-white px-3 py-2"
                  />
                </label>
                <div className="space-y-2 rounded-lg border border-black/10 bg-white/70 p-3">
                  <p className="text-sm font-medium">Camera Names</p>
                  {registerCameraNames.map((cameraName, idx) => (
                    <input
                      key={idx}
                      type="text"
                      value={cameraName}
                      onChange={(e) => {
                        const next = [...registerCameraNames];
                        next[idx] = e.target.value;
                        setRegisterCameraNames(next);
                      }}
                      required
                      placeholder={`Camera ${idx + 1}`}
                      className="w-full rounded-lg border border-black/20 bg-white px-3 py-2 text-sm"
                    />
                  ))}
                </div>
                <button
                  type="submit"
                  disabled={authLoading}
                  className="w-full rounded-lg bg-ink px-4 py-2 text-sm font-semibold text-white disabled:opacity-60"
                >
                  {authLoading ? "Creating account..." : "Create Account"}
                </button>
              </form>
            )}
            {authError && <p className="mt-3 text-sm text-danger">{authError}</p>}
          </section>
        </div>
        <footer className="mx-auto max-w-7xl border-t border-black/10 py-6 text-sm text-black/50">Sentinel security monitoring · Real-time awareness with human review in mind.</footer>
      </div>
    );
  }

  return (
    <div className="min-h-screen bg-uber px-4 py-5 text-ink md:px-8">
      <div className="mx-auto max-w-[96rem]">
        <header className="mb-6 rounded-3xl bg-ink p-6 text-white shadow-card">
          <div className="flex flex-wrap items-center justify-between gap-4">
            <div>
              <p className="font-mono text-xs uppercase tracking-widest text-lime">Live security operations</p><h1 className="mt-2 text-3xl font-black tracking-tight">Good to see you, {user.name.split(" ")[0]}.</h1>
              <p className="mt-2 font-mono text-sm text-white/60">Live multi-camera monitoring with contextual ML inference</p>
              <p className="mt-1 text-sm text-white/75">
                {user.name} | {user.install_location} | {user.camera_count} cameras
              </p>
            </div>
            <div className="flex items-end gap-3">
              <div className="rounded-xl bg-white/10 p-3 ring-1 ring-white/15">
                <label className="font-mono text-xs uppercase text-white/60" htmlFor="sensitivity-select">
                  Alert Sensitivity
                </label>
                <select
                  id="sensitivity-select"
                  value={sensitivity}
                  onChange={(e) => updateSensitivity(e.target.value as SensitivityLevel)}
                  className="mt-1 block w-40 rounded-lg border border-black/15 bg-white px-3 py-2 text-sm font-medium text-ink"
                >
                  <option value="low">Low</option>
                  <option value="medium">Medium</option>
                  <option value="high">High</option>
                </select>
              </div>
              <div className="hidden rounded-xl bg-white/10 p-3 text-xs lg:block"><p className="font-semibold">Telegram alerts</p><p className={notification?.ready ? "mt-1 text-lime" : "mt-1 text-amber-200"}>{notification?.reason || "Checking…"}</p>{notification?.missing?.length ? <ul className="mt-1 max-w-56 list-disc pl-4 text-[10px] leading-relaxed text-amber-100">{notification.missing.map((item) => <li key={item}>{item}</li>)}</ul> : null}<div className="mt-2 flex gap-1"><input aria-label="Telegram chat ID" value={telegramDraft || user.telegram_chat_id} onChange={(e) => setTelegramDraft(e.target.value)} placeholder="Telegram chat ID" className="min-w-0 rounded bg-white px-2 py-1 text-black"/><button onClick={saveTelegramChat} className="rounded bg-lime px-2 font-bold text-black">Save</button></div><button onClick={sendTestNotification} className="mt-2 underline underline-offset-4">Send test Telegram alert</button>{notificationResult && <p className="mt-1 max-w-56 text-white/60">{notificationResult}</p>}</div>
              <button
                onClick={logout}
                className="rounded-xl bg-white px-4 py-2 text-sm font-semibold text-black"
                type="button"
              >
                Logout
              </button>
            </div>
          </div>
        </header>

        <div className="grid gap-4 xl:grid-cols-4">
          <div className="space-y-4 xl:col-span-3">
            <div className="grid gap-4 md:grid-cols-2">
              {user.cameras.map((cameraName) => (
                <div key={cameraName} className="overflow-hidden rounded-2xl bg-black shadow-sm ring-1 ring-black/20">
                  <div className="flex items-center justify-between gap-3 bg-white/95 px-3 py-2">
                    <p className="text-sm font-semibold text-black">{cameraName}</p>
                    <select
                      value={cameraDeviceMap[cameraName] || ""}
                      onChange={(e) => {
                        setCameraDeviceMap((prev) => ({ ...prev, [cameraName]: e.target.value }));
                      }}
                      className="max-w-[14rem] rounded-lg border border-black/20 bg-white px-2 py-1 text-xs"
                    >
                      <option value="">Default Device</option>
                      {availableDevices.map((device, idx) => (
                        <option key={device.deviceId} value={device.deviceId}>
                          {device.label || `Camera Device ${idx + 1}`}
                        </option>
                      ))}
                    </select>
                  </div>
                  <video
                    ref={(el) => {
                      videoRefs.current[cameraName] = el;
                      const stream = mediaStreamsRef.current[cameraName];
                      if (el && stream && el.srcObject !== stream) {
                        el.srcObject = stream;
                      }
                    }}
                    autoPlay
                    playsInline
                    muted
                    className="h-[34vh] min-h-[240px] w-full object-cover"
                  />
                  <canvas
                    ref={(el) => {
                      canvasRefs.current[cameraName] = el;
                    }}
                    className="hidden"
                  />
                </div>
              ))}
            </div>
            <HistoryTable rows={logs} />
          </div>
          <div className="space-y-4 xl:col-span-1">
            <PredictionCard current={current} />
            <AlertPanel alerts={alerts} />
          </div>
        </div>
      </div>
    </div>
  );
}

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
  const [registerCameraCount, setRegisterCameraCount] = useState(4);
  const [registerCameraNames, setRegisterCameraNames] = useState<string[]>(DEFAULT_CAMERA_NAMES);
  const [availableDevices, setAvailableDevices] = useState<MediaDeviceInfo[]>([]);
  const [cameraDeviceMap, setCameraDeviceMap] = useState<Record<string, string>>({});
  const [logs, setLogs] = useState<DetectionLog[]>([]);
  const [alerts, setAlerts] = useState<AlertEvent[]>([]);
  const [sensitivity, setSensitivity] = useState<SensitivityLevel>("medium");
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
        const seededAlerts = items
          .map(alertFromPrediction)
          .filter((x): x is AlertEvent => x !== null)
          .slice(0, 20);
        setAlerts(seededAlerts);
      })
      .catch(console.error);

    api
      .get("/api/sensitivity")
      .then((res) => {
        setSensitivity((res.data.level as SensitivityLevel) || "medium");
      })
      .catch(console.error);

    socket.on("alert", (event: AlertEvent) => {
      setAlerts((prev) => [event, ...prev].slice(0, 40));
    });

    socket.on("prediction", (event: DetectionLog) => {
      setLogs((prev) => [event, ...prev].slice(0, 200));
      const fallbackAlert = alertFromPrediction(event);
      if (fallbackAlert) {
        setAlerts((prev) => [fallbackAlert, ...prev].slice(0, 40));
      }
    });

    return () => {
      navigator.mediaDevices.removeEventListener("devicechange", syncDevices);
      socket.off("alert");
      socket.off("prediction");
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

  if (booting) {
    return (
      <div className="grid min-h-screen place-items-center bg-bg px-4 text-ink">
        <p className="font-mono text-sm text-black/70">Loading secure dashboard...</p>
      </div>
    );
  }

  if (!user) {
    return (
      <div className="min-h-screen bg-bg px-4 py-10 text-ink md:px-8">
        <div className="mx-auto grid max-w-5xl gap-6 rounded-3xl bg-white p-6 ring-1 ring-black/10 md:grid-cols-2 md:p-10">
          <section>
            <p className="font-mono text-xs uppercase tracking-[0.2em] text-black/60">Secure Monitoring</p>
            <h1 className="mt-3 text-4xl font-bold leading-tight">Theft Detection Control Center</h1>
            <p className="mt-4 text-black/70">
              Sign in to access live CCTV monitoring. Register camera names to track alerts by location.
            </p>
            <ul className="mt-6 space-y-2 text-sm text-black/80">
              <li>Supports multi-camera monitoring from one dashboard</li>
              <li>Camera-specific alerts and detection logs</li>
              <li>Sensitivity controls for different sites</li>
            </ul>
          </section>
          <section className="rounded-2xl bg-black/[0.03] p-5 ring-1 ring-black/10">
            <div className="mb-4 flex rounded-xl bg-white p-1 ring-1 ring-black/10">
              <button
                onClick={() => setAuthMode("login")}
                className={`flex-1 rounded-lg px-3 py-2 text-sm font-semibold ${authMode === "login" ? "bg-ink text-white" : "text-black/70"}`}
              >
                Login
              </button>
              <button
                onClick={() => setAuthMode("register")}
                className={`flex-1 rounded-lg px-3 py-2 text-sm font-semibold ${authMode === "register" ? "bg-ink text-white" : "text-black/70"}`}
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
      </div>
    );
  }

  return (
    <div className="min-h-screen bg-bg px-4 py-6 text-ink md:px-8">
      <div className="mx-auto max-w-[96rem]">
        <header className="mb-6 rounded-2xl bg-[radial-gradient(circle_at_top_left,_#fcd34d,_#f2efe8_65%)] p-6 ring-1 ring-black/10">
          <div className="flex flex-wrap items-center justify-between gap-4">
            <div>
              <h1 className="text-3xl font-bold">Theft Detection Dashboard</h1>
              <p className="mt-2 font-mono text-sm text-black/70">Live multi-camera monitoring with ML inference and realtime alerts</p>
              <p className="mt-1 text-sm text-black/75">
                {user.name} | {user.install_location} | {user.camera_count} cameras
              </p>
            </div>
            <div className="flex items-end gap-3">
              <div className="rounded-xl bg-white/80 p-3 ring-1 ring-black/10">
                <label className="font-mono text-xs uppercase text-black/60" htmlFor="sensitivity-select">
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
              <button
                onClick={logout}
                className="rounded-xl bg-ink px-4 py-2 text-sm font-semibold text-white"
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

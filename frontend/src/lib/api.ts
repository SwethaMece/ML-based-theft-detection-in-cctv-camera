import axios from "axios";

function normalizeBaseUrl(baseUrl: string | undefined): string {
  const value = (baseUrl || "").trim();
  if (!value) return "";

  try {
    const parsed = new URL(value);
    parsed.pathname = parsed.pathname.replace(/\/+$/, "").replace(/\/api$/, "");
    return parsed.toString().replace(/\/+$/, "");
  } catch {
    return value.replace(/\/+$/, "").replace(/\/api$/, "");
  }
}

export const api = axios.create({
  baseURL: normalizeBaseUrl(import.meta.env.VITE_API_BASE_URL),
});

export const AUTH_TOKEN_KEY = "theft_detection_auth_token";

export function getAuthToken(): string | null {
  return localStorage.getItem(AUTH_TOKEN_KEY);
}

export function setAuthToken(token: string | null): void {
  if (!token) {
    localStorage.removeItem(AUTH_TOKEN_KEY);
    return;
  }
  localStorage.setItem(AUTH_TOKEN_KEY, token);
}

api.interceptors.request.use((config) => {
  const token = getAuthToken();
  if (token) {
    if (config.headers && typeof (config.headers as { set?: (name: string, value: string) => void }).set === "function") {
      (config.headers as { set: (name: string, value: string) => void }).set("Authorization", `Bearer ${token}`);
    } else {
      config.headers = {
        ...(config.headers || {}),
        Authorization: `Bearer ${token}`,
      };
    }
  }
  return config;
});

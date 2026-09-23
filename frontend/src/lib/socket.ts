import { io } from "socket.io-client";
import { getAuthToken } from "./api";

const base = import.meta.env.VITE_API_BASE_URL || "http://localhost:8000";
export const socket = io(base, {
  autoConnect: false,
  transports: ["websocket", "polling"],
  auth: (callback) => callback({ token: getAuthToken() || "" }),
});

import { io } from "socket.io-client";

const base = import.meta.env.VITE_API_BASE_URL || "http://localhost:8000";
export const socket = io(base, { transports: ["websocket", "polling"] });

export type DetectionLog = {
  _id: string;
  label: string;
  confidence: number;
  model_version: string;
  source: string;
  camera_name: string;
  created_at: string;
  people_count?: number;
  behavior?: string;
  evidence?: string[];
  suspicious_duration_seconds?: number;
};

export type AlertEvent = {
  type: "auto" | "manual";
  title: string;
  camera_name?: string;
  confidence?: number;
  severity?: string;
  timestamp?: string;
  duration_seconds?: number;
  prolonged?: boolean;
  sms_sent?: boolean;
  call_placed?: boolean;
  telegram_sent?: boolean;
  delivery_detail?: string;
};

export type SensitivityLevel = "low" | "medium" | "high";

export type UserProfile = {
  id: string;
  name: string;
  email: string;
  install_location: string;
  camera_type: string;
  cameras: string[];
  camera_count: number;
  phone_number: string;
  telegram_chat_id: string;
  created_at: string;
};

export type AuthResponse = {
  access_token: string;
  token_type: "bearer";
  user: UserProfile;
};

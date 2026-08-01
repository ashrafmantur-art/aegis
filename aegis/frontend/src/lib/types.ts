// Mirrors backend/app/schemas/user.py and backend/app/schemas/scan.py
// field-for-field. If those schemas change, update this file to match --
// there is deliberately no runtime validation layer between them, so
// keeping this in sync by hand is the contract.

export interface User {
  id: string;
  email: string;
  username: string;
  full_name: string | null;
  role: "user" | "admin" | string;
  is_active: boolean;
  created_at: string;
}

export interface TokenResponse {
  access_token: string;
  token_type: string;
}

export type RiskLevel = "benign" | "low" | "medium" | "high" | "critical";
export type ScanStatus = "pending" | "processing" | "completed" | "failed";

export interface ScanResultSummary {
  id: string;
  file_name: string;
  file_type: string | null;
  file_size_bytes: number | null;
  md5: string | null;
  sha1: string | null;
  sha256: string | null;
  entropy: number | null;
  predicted_family: string | null;
  confidence_score: number | null;
  risk_level: RiskLevel | null;
  status: ScanStatus;
  created_at: string;
}

export interface MitreTechnique {
  id: string;
  name: string;
}

export interface PeSection {
  name: string;
  virtual_size: number;
  raw_size: number;
  entropy: number;
  md5: string;
  executable: boolean;
  writable: boolean;
}

export interface DigitalSignature {
  is_signed: boolean;
  signer: string | null;
  issuer: string | null;
  note: string | null;
}

export interface CompilerInfo {
  linker_version: string;
  rich_header_hash: string | null;
  compiler_guess: string;
}

export interface PeInfo {
  machine: string;
  subsystem: string;
  entry_point: string;
  image_base: string;
  compile_timestamp: string | null;
  is_dll: boolean;
  is_exe: boolean;
  is_driver: boolean;
  compiler_info: CompilerInfo;
  sections: PeSection[];
  imported_dlls: string[];
  imported_apis_by_dll: Record<string, string[]>;
  imported_apis_flat: string[];
  exports: string[];
  has_debug_dir: boolean;
  has_resources: boolean;
  has_tls: boolean;
  digital_signature: DigitalSignature;
}

export interface StringsInfo {
  ascii_count: number;
  unicode_count: number;
  top_strings: string[];
  iocs: {
    urls: string[];
    ips: string[];
    registry_keys: string[];
    ransom_note_keywords_found: string[];
  };
}

export interface PackingIndicators {
  likely_packed: boolean;
  high_entropy_sections: string[];
  reasons: string[];
}

export interface StaticAnalysis {
  pe: PeInfo | null;
  strings: StringsInfo;
  packing_indicators: PackingIndicators;
  parser_warnings: string[];
  model_name: string | null;
}

export interface SuspiciousApiHit {
  api: string;
  category: string;
  mitre: string;
}

export interface YaraMatch {
  rule: string;
  tags: string[];
  meta: {
    description?: string;
    category?: string;
    severity?: string;
    mitre_technique?: string;
    [key: string]: unknown;
  };
}

export interface ScanDetail extends ScanResultSummary {
  prediction_method: "ml_model" | "heuristic" | "unknown" | string;
  class_probabilities: Record<string, number> | null;
  yara_matches: YaraMatch[];
  suspicious_apis: SuspiciousApiHit[];
  static_analysis: StaticAnalysis;
  mitre_attack: MitreTechnique[];
  recommended_action: string;
  ai_explanation: string;
}

export interface ScanListResponse {
  items: ScanResultSummary[];
  total: number;
  page: number;
  page_size: number;
}

export interface ApiErrorBody {
  detail?: string | { msg: string; loc?: (string | number)[] }[];
  // Present on every error response from the backend's exception handlers
  // (app/main.py) -- not surfaced in the UI today, but useful to have typed
  // for anyone wiring up a "copy error details" support flow later.
  request_id?: string;
}

// ---------------------------------------------------------------------------
// Admin panel -- mirrors backend/app/schemas/admin.py
// ---------------------------------------------------------------------------
export interface AdminUser {
  id: string;
  email: string;
  username: string;
  full_name: string | null;
  role: "user" | "admin" | string;
  is_active: boolean;
  created_at: string;
  scan_count: number;
}

export interface AdminUserListResponse {
  items: AdminUser[];
  total: number;
  page: number;
  page_size: number;
}

export interface AdminScanListResponse {
  items: ScanResultSummary[];
  total: number;
  page: number;
  page_size: number;
}

export interface AdminStats {
  total_users: number;
  active_users: number;
  admin_users: number;
  total_scans: number;
  scans_last_24h: number;
  scans_by_status: Record<string, number>;
  scans_by_risk_level: Record<string, number>;
  scans_by_family: Record<string, number>;
  rate_limiting_enabled: boolean;
  ml_model_loaded: boolean;
}

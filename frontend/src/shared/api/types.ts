export type AdminApiKeyOut = {
  id: string;
  name: string;
  key: string;
  created_at: string;
  last_used_at: string | null;
  is_active: boolean;
  email: string;
}

export type LoginResponse = {
  access_token: string;
  token_type: string;
};

export type RegisterResponse = {
  id: string;
  email: string;
};

export type ApiErrorBody = {
  code: string;
  message: string;
  requestId: string;
};

export type ApiErrorResponse = {
  error: ApiErrorBody;
};

export type TotpSetupResponse = {
  totp_url: string;
  refresh_token: string;
  token_type: string;
  reserve_codes: string[];
};

export type TotpVerifyResponse = {
  access_token: string;
  token_type: string;
};

export type TotpRecoverResponse = {
  access_token: string;
  token_type: string;
  totp_enabled: boolean;
};

export type ApiKeyOut = {
  id: string;
  name: string;
  public_id: string;
  secret_hint: string;
  created_at: string;
  last_used_at: string | null;
};

export type KeysGetResponse = {
  status: string;
  keys: ApiKeyOut[];
};

export type KeysCreateRequest = {
  name: string;
};

export type KeysCreateResponse = {
  status: string;
  api_key: string;
};

export type KeysDeleteResponse = {
  status: string;
  message: string;
};

export type FingerprintRegisterRequest = {
  user_id: string;
  app_id: string;
  fingerprint: string;
  key_id: string;
};

export type FingerprintRegisterResponse = {
  status: string;
  device_id: string | null;
  challenge: string | null;
};

export type FingerprintChallengeRequest = {
  app_id: string;
  email: string;
  fingerprint: string;
  ip_address: string;
};

export type FingerprintChallengeResponse = {
  status: string;
  device_id: string | null;
  token: string | null;
  challenge: string | null;
};

export type DeviceStatus = "PENDING" | "ACTIVE";

export type DeviceOut = {
  id: string;
  user_id: string;
  api_key_id: string;
  fingerprint_hash: string;
  status: DeviceStatus;
  pending_expires_at: string | null;
  created_at: string;
  last_used: string | null;
};

export type FingerprintGetDevicesResponse = {
  status: string;
  devices: DeviceOut[];
};

export type MeResponse = {
  id: string;
  email: string;
  role: string;
  is_active: boolean;
  two_factor_enabled: boolean;
  avatar_url: string | null;
};

export type DocumentOut = {
  id: string;
  name: string;
  size_bytes: number;
  created_at: string;
};

export type DocumentsListResponse = {
  status: string;
  documents: DocumentOut[];
};

export type AdminUserOut = {
  id: string;
  email: string;
  password_hash?: string | null;
  is_active: boolean;
  role?: string;
  created_at?: string;
  last_login_at?: string | null;
  has_active_session?: boolean;
  active_sessions_count?: number;
};

export type AdminUsersResponse = {
  users: AdminUserOut[];
};

export type AdminIpLocationOut = {
  id: string;
  user_id: string;
  email: string;
  role: string;
  is_active: boolean;
  last_login_at: string | null;
  ip: string;
  country: string | null;
  latitude: number | null;
  longitude: number | null;
};

export type AdminIpLocationsResponse = {
  locations: AdminIpLocationOut[];
};

export type AdminIncidentOut = {
  id: string;
  user_id: string;
  email: string;
  incident_type: string;
  weight: number;
  timestamp: string;
  notification_type: string;
  message: string;
  details: Record<string, unknown> | string | null;
};

export type AdminIncidentsResponse = {
  incidents: AdminIncidentOut[];
};

export type AdminBanRequest = {
  ban_reason: string;
  message: string;
  time_ban: number;
};

export type AdminBanResponse = {
  status: string;
  message: string;
};

export type AdminRoleResponse = {
  status: string;
  message: string;
};

export type AdminDeleteResponse = {
  status: string;
  message: string;
};

export type AdminSessionsRevokeResponse = {
  status: string;
  message: string;
  revoked_sessions_count: number;
};

// ---------------------------------------------------------------------------
// OAuth IDP: third-party application registry + redirect flow.
// ---------------------------------------------------------------------------

export type OAuthAppOut = {
  id: string;
  client_id: string;
  name: string;
  description: string | null;
  homepage_url: string | null;
  redirect_uris: string[];
  allowed_origins: string[];
  client_secret_hint: string;
  created_at: string;
  revoked_at: string | null;
};

export type OAuthAppsListResponse = {
  status: string;
  apps: OAuthAppOut[];
};

export type OAuthAppCreateRequest = {
  name: string;
  description?: string | null;
  homepage_url?: string | null;
  redirect_uris: string[];
  allowed_origins?: string[];
};

export type OAuthAppUpdateRequest = {
  name?: string;
  description?: string | null;
  homepage_url?: string | null;
  redirect_uris?: string[];
  allowed_origins?: string[];
};

export type OAuthAppCreatedResponse = {
  status: string;
  app: OAuthAppOut;
  client_secret: string;
};

export type OAuthAppActionResponse = {
  status: string;
  message: string;
};

export type IdpIntent = "register" | "verify";

export type IdpAppPublic = {
  client_id: string;
  name: string;
  description: string | null;
  homepage_url: string | null;
};

export type IdpAuthorizeRequest = {
  client_id: string;
  redirect_uri: string;
  login: string;
  intent: IdpIntent;
  state?: string | null;
};

export type IdpAuthorizeResponse = {
  status: string;
  request_id: string;
  intent: IdpIntent;
  external_login: string;
  app: IdpAppPublic;
  expires_at: string;
};

export type IdpConsentRequest = {
  request_id: string;
  fingerprint: string;
  consent?: boolean;
  link_to_account?: boolean;
};

export type IdpConsentResponse = {
  status: string;
  redirect_url: string;
};

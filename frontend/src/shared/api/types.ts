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

export type MeResponse = {
  id: string;
  email: string;
  role: string;
  is_active: boolean;
  two_factor_enabled: boolean;
  avatar_url: string | null;
};

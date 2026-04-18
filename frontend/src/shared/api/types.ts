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

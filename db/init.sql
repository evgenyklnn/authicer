CREATE TYPE user_role AS ENUM ('user', 'admin');

CREATE TABLE users (
    id UUID PRIMARY KEY,
    email VARCHAR(320) NOT NULL,
    password_hash VARCHAR(255),
    role user_role NOT NULL DEFAULT 'user'::user_role,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    last_login_at TIMESTAMPTZ,
    is_active BOOLEAN NOT NULL DEFAULT true,
    ban_until TIMESTAMPTZ,
    two_factor_enabled BOOLEAN NOT NULL DEFAULT false,
    totp_secret VARCHAR(255),
    recovery_codes TEXT
);

CREATE UNIQUE INDEX ix_users_email ON users (email);

CREATE TABLE user_ip_addresses (
    id UUID PRIMARY KEY,
    user_id UUID NOT NULL UNIQUE,
    ip VARCHAR(255) NOT NULL,
    country VARCHAR(255),
    latitude DOUBLE PRECISION,
    longitude DOUBLE PRECISION,
    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
);

CREATE INDEX ix_user_ip_addresses_user_id ON user_ip_addresses(user_id);

CREATE EXTENSION IF NOT EXISTS "pgcrypto";

CREATE TABLE api_keys (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID NOT NULL,
    name VARCHAR(255) NOT NULL,
    public_id VARCHAR(32) NOT NULL,
    secret_hash VARCHAR(255) NOT NULL,
    secret_hint VARCHAR(8) NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    last_used_at TIMESTAMPTZ,
    revoked_at TIMESTAMPTZ,
    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
);

CREATE UNIQUE INDEX ix_api_keys_public_id ON api_keys (public_id);
CREATE INDEX ix_api_keys_user_id ON api_keys(user_id);
CREATE INDEX ix_api_keys_revoked_at ON api_keys(revoked_at);

CREATE TYPE device_status AS ENUM ('PENDING', 'ACTIVE');

CREATE TABLE devices (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID NOT NULL,
    api_key_id UUID NOT NULL,
    fingerprint_hash BYTEA NOT NULL,
    status device_status NOT NULL DEFAULT 'ACTIVE',
    pending_expires_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    last_used TIMESTAMPTZ,
    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
    FOREIGN KEY (api_key_id) REFERENCES api_keys(id) ON DELETE CASCADE
);

CREATE INDEX ix_devices_user_id ON devices(user_id);
CREATE INDEX ix_devices_api_key_id ON devices(api_key_id);
CREATE INDEX ix_devices_status ON devices(status);
CREATE INDEX ix_devices_pending_expires_at ON devices(pending_expires_at);

CREATE TYPE notification_type AS ENUM ('info', 'warning', 'critical', 'admin');

CREATE TABLE incidents (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID NOT NULL,
    incident_type VARCHAR(100) NOT NULL,
    weight INTEGER NOT NULL,
    timestamp TIMESTAMPTZ NOT NULL DEFAULT now(),
    notification_type notification_type NOT NULL,
    message VARCHAR(100),
    details JSONB,
    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
);

CREATE INDEX ix_incidents_user_id ON incidents(user_id);
CREATE INDEX ix_incidents_timestamp ON incidents(timestamp);

-- User sessions (refresh token store + revocation)
CREATE TABLE user_sessions (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID NOT NULL,
    refresh_token_hash BYTEA NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    expires_at TIMESTAMPTZ NOT NULL,
    revoked_at TIMESTAMPTZ,
    last_used_at TIMESTAMPTZ,
    ip VARCHAR(255),
    user_agent VARCHAR(512),
    device_id UUID,
    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
    FOREIGN KEY (device_id) REFERENCES devices(id) ON DELETE SET NULL
);

CREATE INDEX ix_user_sessions_user_id ON user_sessions(user_id);
CREATE UNIQUE INDEX ux_user_sessions_refresh_token_hash ON user_sessions(refresh_token_hash);
CREATE INDEX ix_user_sessions_expires_at ON user_sessions(expires_at);
CREATE INDEX ix_user_sessions_revoked_at ON user_sessions(revoked_at);

-- OAuth IDP: registered third-party applications (App B)
CREATE TABLE oauth_idp_apps (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    owner_user_id UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    client_id VARCHAR(64) NOT NULL UNIQUE,
    client_secret_hash VARCHAR(255) NOT NULL,
    client_secret_hint VARCHAR(8) NOT NULL,
    name VARCHAR(120) NOT NULL,
    description TEXT,
    homepage_url TEXT,
    redirect_uris TEXT[] NOT NULL,
    allowed_origins TEXT[] NOT NULL DEFAULT '{}',
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    revoked_at TIMESTAMPTZ
);
CREATE INDEX ix_oauth_idp_apps_owner ON oauth_idp_apps(owner_user_id);

-- OAuth IDP: identity = (app_id, external_login) optionally linked to Authicer user
CREATE TABLE oauth_idp_identities (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    app_id UUID NOT NULL REFERENCES oauth_idp_apps(id) ON DELETE CASCADE,
    external_login VARCHAR(320) NOT NULL,
    linked_user_id UUID REFERENCES users(id) ON DELETE SET NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (app_id, external_login)
);
CREATE INDEX ix_oauth_idp_identities_user ON oauth_idp_identities(linked_user_id);

-- OAuth IDP: fingerprints bound to identity
CREATE TABLE oauth_idp_devices (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    identity_id UUID NOT NULL REFERENCES oauth_idp_identities(id) ON DELETE CASCADE,
    fingerprint_hash BYTEA NOT NULL,
    status device_status NOT NULL DEFAULT 'ACTIVE',
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    last_used_at TIMESTAMPTZ,
    UNIQUE (identity_id, fingerprint_hash)
);
CREATE INDEX ix_oauth_idp_devices_identity ON oauth_idp_devices(identity_id);

-- OAuth IDP: one-time authorization codes exchanged for register/verify result
CREATE TYPE oauth_idp_code_kind AS ENUM ('register', 'verify');
CREATE TABLE oauth_idp_codes (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    app_id UUID NOT NULL REFERENCES oauth_idp_apps(id) ON DELETE CASCADE,
    code_hash BYTEA NOT NULL UNIQUE,
    kind oauth_idp_code_kind NOT NULL,
    external_login VARCHAR(320) NOT NULL,
    redirect_uri TEXT NOT NULL,
    state TEXT,
    -- Result is set when the code is finalized (after consent submission).
    -- For register: {"device_id": "...", "fingerprint_registered": true}
    -- For verify:   {"verified": true|false, "device_id": "..."}
    result JSONB,
    expires_at TIMESTAMPTZ NOT NULL,
    redeemed_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX ix_oauth_idp_codes_app ON oauth_idp_codes(app_id);
CREATE INDEX ix_oauth_idp_codes_expires ON oauth_idp_codes(expires_at);

-- OAuth IDP schema for existing Authicer databases.
-- init.sql runs only on first empty Postgres volume; this file upgrades old deployments.
--
-- Apply (from repo root on the server):
--   docker exec -i authicer-postgres psql -U "$POSTGRES_USER" -d "$POSTGRES_DB" < db/migrations/001_oauth_idp_upgrade.sql
--
-- Safe to run multiple times (idempotent).

CREATE EXTENSION IF NOT EXISTS "pgcrypto";

DO $$ BEGIN
    CREATE TYPE oauth_idp_code_kind AS ENUM ('register', 'verify');
EXCEPTION
    WHEN duplicate_object THEN NULL;
END $$;

CREATE TABLE IF NOT EXISTS oauth_idp_apps (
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

CREATE INDEX IF NOT EXISTS ix_oauth_idp_apps_owner ON oauth_idp_apps(owner_user_id);

CREATE TABLE IF NOT EXISTS oauth_idp_identities (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    app_id UUID NOT NULL REFERENCES oauth_idp_apps(id) ON DELETE CASCADE,
    external_login VARCHAR(320) NOT NULL,
    linked_user_id UUID REFERENCES users(id) ON DELETE SET NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    CONSTRAINT ux_oauth_idp_identities_app_login UNIQUE (app_id, external_login)
);

CREATE INDEX IF NOT EXISTS ix_oauth_idp_identities_user ON oauth_idp_identities(linked_user_id);

CREATE TABLE IF NOT EXISTS oauth_idp_devices (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    identity_id UUID NOT NULL REFERENCES oauth_idp_identities(id) ON DELETE CASCADE,
    fingerprint_hash BYTEA NOT NULL,
    status device_status NOT NULL DEFAULT 'ACTIVE',
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    last_used_at TIMESTAMPTZ,
    CONSTRAINT ux_oauth_idp_devices_identity_fp UNIQUE (identity_id, fingerprint_hash)
);

CREATE INDEX IF NOT EXISTS ix_oauth_idp_devices_identity ON oauth_idp_devices(identity_id);

CREATE TABLE IF NOT EXISTS oauth_idp_codes (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    app_id UUID NOT NULL REFERENCES oauth_idp_apps(id) ON DELETE CASCADE,
    code_hash BYTEA NOT NULL UNIQUE,
    kind oauth_idp_code_kind NOT NULL,
    external_login VARCHAR(320) NOT NULL,
    redirect_uri TEXT NOT NULL,
    state TEXT,
    result JSONB,
    expires_at TIMESTAMPTZ NOT NULL,
    redeemed_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS ix_oauth_idp_codes_app ON oauth_idp_codes(app_id);
CREATE INDEX IF NOT EXISTS ix_oauth_idp_codes_expires ON oauth_idp_codes(expires_at);

CREATE TYPE user_role AS ENUM ('user', 'admin');

CREATE TABLE users (
    id UUID PRIMARY KEY,
    email VARCHAR(320) NOT NULL,
    password_hash VARCHAR(255),
    role user_role NOT NULL DEFAULT 'user'::user_role,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    is_active BOOLEAN NOT NULL DEFAULT true,
    two_factor_enabled BOOLEAN NOT NULL DEFAULT false,
    totp_secret VARCHAR(255),
    recovery_codes TEXT
);

CREATE UNIQUE INDEX ix_users_email ON users (email);

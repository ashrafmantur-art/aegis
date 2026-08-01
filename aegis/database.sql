-- AI Based Malware Detection — Database Schema
-- PostgreSQL 15+
-- This file doubles as the docker-compose Postgres init script.

CREATE EXTENSION IF NOT EXISTS "uuid-ossp";

-- ===================================================================
-- Users
-- ===================================================================
CREATE TABLE IF NOT EXISTS users (
    id              UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    email           VARCHAR(255) UNIQUE NOT NULL,
    username        VARCHAR(100) UNIQUE NOT NULL,
    hashed_password VARCHAR(255) NOT NULL,
    full_name       VARCHAR(255),
    role            VARCHAR(20) NOT NULL DEFAULT 'user' CHECK (role IN ('user', 'admin')),
    is_active       BOOLEAN NOT NULL DEFAULT TRUE,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at      TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- ===================================================================
-- Scan results
-- ===================================================================
CREATE TABLE IF NOT EXISTS scan_results (
    id                UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    user_id           UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,

    file_name         VARCHAR(500) NOT NULL,
    file_type         VARCHAR(50),
    file_size_bytes   BIGINT,
    stored_path       VARCHAR(500),

    md5               VARCHAR(32),
    sha1              VARCHAR(40),
    sha256            VARCHAR(64),
    entropy           FLOAT,

    predicted_family  VARCHAR(100),
    confidence_score  FLOAT,
    risk_level        VARCHAR(20) CHECK (risk_level IN ('benign', 'low', 'medium', 'high', 'critical')),

    yara_matches      JSONB,
    suspicious_apis   JSONB,
    static_analysis   JSONB,

    status            VARCHAR(20) NOT NULL DEFAULT 'pending' CHECK (status IN ('pending', 'processing', 'completed', 'failed')),
    created_at        TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    completed_at      TIMESTAMPTZ
);

-- ===================================================================
-- Reports
-- ===================================================================
CREATE TABLE IF NOT EXISTS reports (
    id           UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    scan_id      UUID NOT NULL UNIQUE REFERENCES scan_results(id) ON DELETE CASCADE,
    file_path    VARCHAR(500),
    generated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_scan_results_user_id ON scan_results(user_id);
CREATE INDEX IF NOT EXISTS idx_scan_results_sha256  ON scan_results(sha256);
CREATE INDEX IF NOT EXISTS idx_scan_results_status  ON scan_results(status);

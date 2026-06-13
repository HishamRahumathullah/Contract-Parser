-- Enable extensions
CREATE EXTENSION IF NOT EXISTS pg_trgm;
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";

-- Organizations
CREATE TABLE organizations (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    name TEXT NOT NULL,
    plan_tier TEXT NOT NULL DEFAULT 'free',
    created_at TIMESTAMPTZ DEFAULT NOW(),
    deleted_at TIMESTAMPTZ
);

-- Users (Clerk external auth)
CREATE TABLE users (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    org_id UUID NOT NULL REFERENCES organizations(id),
    clerk_id TEXT UNIQUE NOT NULL,
    email TEXT NOT NULL,
    role TEXT NOT NULL DEFAULT 'viewer',
    created_at TIMESTAMPTZ DEFAULT NOW(),
    deleted_at TIMESTAMPTZ
);

-- Contracts
CREATE TABLE contracts (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    org_id UUID NOT NULL REFERENCES organizations(id),
    uploaded_by UUID NOT NULL REFERENCES users(id),
    r2_key TEXT NOT NULL,
    file_hash_sha256 TEXT NOT NULL UNIQUE,
    file_size_bytes BIGINT NOT NULL,
    page_count INT,
    is_scanned BOOLEAN NOT NULL DEFAULT FALSE,
    status TEXT NOT NULL DEFAULT 'uploaded',
    risk_score DECIMAL(3,2),
    parsed_data_r2_key TEXT,
    parsed_data_version INT DEFAULT 1,
    ai_model_version TEXT,
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW(),
    deleted_at TIMESTAMPTZ,
    CONSTRAINT valid_status CHECK (status IN ('uploaded','processing','analyzed','failed','deleted'))
);

-- Parsed data (separate table to prevent heap bloat)
CREATE TABLE contract_parsed_data (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    contract_id UUID NOT NULL REFERENCES contracts(id) ON DELETE CASCADE,
    version INT NOT NULL DEFAULT 1,
    parsed_json JSONB NOT NULL,
    extracted_at TIMESTAMPTZ DEFAULT NOW(),
    ai_model_version TEXT NOT NULL,
    UNIQUE(contract_id, version)
);

-- Clauses
CREATE TABLE clauses (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    contract_id UUID NOT NULL REFERENCES contracts(id) ON DELETE CASCADE,
    clause_type TEXT NOT NULL,
    text_content TEXT NOT NULL,
    risk_level TEXT NOT NULL CHECK (risk_level IN ('low','medium','high','critical')),
    page_number INT,
    bounding_box JSONB,
    confidence_score DECIMAL(3,2) NOT NULL CHECK (confidence_score BETWEEN 0 AND 1),
    ai_model_version TEXT,
    created_at TIMESTAMPTZ DEFAULT NOW(),
    deleted_at TIMESTAMPTZ
);

-- Full-text search index
CREATE INDEX idx_clauses_fts ON clauses USING GIN (to_tsvector('english', text_content));

-- Entities
CREATE TABLE entities (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    contract_id UUID NOT NULL REFERENCES contracts(id) ON DELETE CASCADE,
    clause_id UUID REFERENCES clauses(id) ON DELETE SET NULL,
    entity_type TEXT NOT NULL,
    raw_value TEXT NOT NULL,
    normalized_value TEXT,
    confidence_score DECIMAL(3,2),
    verified_by_human BOOLEAN DEFAULT FALSE,
    created_at TIMESTAMPTZ DEFAULT NOW(),
    deleted_at TIMESTAMPTZ
);

-- Annotations
CREATE TABLE annotations (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    contract_id UUID NOT NULL REFERENCES contracts(id) ON DELETE CASCADE,
    created_by UUID NOT NULL REFERENCES users(id),
    page_number INT NOT NULL,
    bounding_box JSONB,
    selected_text TEXT,
    content TEXT NOT NULL,
    annotation_type TEXT DEFAULT 'comment',
    parent_id UUID REFERENCES annotations(id),
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW(),
    deleted_at TIMESTAMPTZ
);

-- Access control
CREATE TABLE contract_access (
    contract_id UUID NOT NULL REFERENCES contracts(id) ON DELETE CASCADE,
    user_id UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    permission_level TEXT NOT NULL CHECK (permission_level IN ('owner','editor','viewer')),
    granted_by UUID NOT NULL REFERENCES users(id),
    expires_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ DEFAULT NOW(),
    PRIMARY KEY (contract_id, user_id)
);

-- AI usage tracking
CREATE TABLE ai_usage (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    org_id UUID NOT NULL REFERENCES organizations(id),
    user_id UUID REFERENCES users(id),
    contract_id UUID REFERENCES contracts(id),
    provider TEXT NOT NULL,
    model TEXT NOT NULL,
    input_tokens INT NOT NULL,
    output_tokens INT NOT NULL,
    cost_usd DECIMAL(10,6) NOT NULL,
    created_at TIMESTAMPTZ DEFAULT NOW()
);

-- Daily cost rollup
CREATE TABLE daily_cost (
    date TEXT PRIMARY KEY,
    total_cost REAL DEFAULT 0
);

-- Soft delete trigger
CREATE OR REPLACE FUNCTION soft_delete_contract()
RETURNS TRIGGER AS $$
BEGIN
    UPDATE contracts SET deleted_at = NOW() WHERE id = OLD.id;
    UPDATE clauses SET deleted_at = NOW() WHERE contract_id = OLD.id;
    UPDATE entities SET deleted_at = NOW() WHERE contract_id = OLD.id;
    UPDATE annotations SET deleted_at = NOW() WHERE contract_id = OLD.id;
    DELETE FROM contract_parsed_data
    WHERE contract_id = OLD.id
    AND version < (SELECT MAX(version) FROM contract_parsed_data WHERE contract_id = OLD.id);
    RETURN OLD;
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER trigger_soft_delete_contract
    BEFORE DELETE ON contracts
    FOR EACH ROW
    EXECUTE FUNCTION soft_delete_contract();

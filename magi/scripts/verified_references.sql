-- verified_references.sql

CREATE TABLE IF NOT EXISTS ai.verified_references (
    id VARCHAR(255) PRIMARY KEY,
    repository VARCHAR(255) NOT NULL,
    doi VARCHAR(255),
    title TEXT,
    authors TEXT,
    year INT,
    citation TEXT,
    abstract TEXT,
    summary TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE (id, repository)
);
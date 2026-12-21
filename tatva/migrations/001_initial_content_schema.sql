-- Tatva's canonical content schema. Legacy databases are not modified by this migration.
CREATE TABLE IF NOT EXISTS periods (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    slug TEXT NOT NULL UNIQUE,
    name TEXT NOT NULL,
    start_year INTEGER,
    end_year INTEGER,
    chronology_note TEXT,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS dynasties (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    slug TEXT NOT NULL UNIQUE,
    name TEXT NOT NULL,
    start_year INTEGER,
    end_year INTEGER,
    region TEXT,
    overview TEXT,
    publication_status TEXT NOT NULL DEFAULT 'draft'
        CHECK (publication_status IN ('draft', 'in_review', 'published', 'archived')),
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS people (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    slug TEXT NOT NULL UNIQUE,
    name TEXT NOT NULL,
    name_variants TEXT,
    role TEXT,
    birth_year INTEGER,
    death_year INTEGER,
    biography TEXT,
    evidence_status TEXT NOT NULL DEFAULT 'uncertain'
        CHECK (evidence_status IN (
            'archaeological_evidence', 'primary_source', 'scholarly_consensus',
            'debated', 'literary_tradition', 'religious_tradition', 'uncertain'
        )),
    publication_status TEXT NOT NULL DEFAULT 'draft'
        CHECK (publication_status IN ('draft', 'in_review', 'published', 'archived')),
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS places (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    slug TEXT NOT NULL UNIQUE,
    name TEXT NOT NULL,
    place_type TEXT,
    modern_location TEXT,
    latitude REAL,
    longitude REAL,
    description TEXT,
    evidence_status TEXT NOT NULL DEFAULT 'uncertain'
        CHECK (evidence_status IN (
            'archaeological_evidence', 'primary_source', 'scholarly_consensus',
            'debated', 'literary_tradition', 'religious_tradition', 'uncertain'
        )),
    publication_status TEXT NOT NULL DEFAULT 'draft'
        CHECK (publication_status IN ('draft', 'in_review', 'published', 'archived')),
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS events (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    slug TEXT NOT NULL UNIQUE,
    title TEXT NOT NULL,
    summary TEXT,
    description TEXT,
    start_year INTEGER,
    end_year INTEGER,
    date_label TEXT,
    event_type TEXT,
    evidence_status TEXT NOT NULL DEFAULT 'uncertain'
        CHECK (evidence_status IN (
            'archaeological_evidence', 'primary_source', 'scholarly_consensus',
            'debated', 'literary_tradition', 'religious_tradition', 'uncertain'
        )),
    publication_status TEXT NOT NULL DEFAULT 'draft'
        CHECK (publication_status IN ('draft', 'in_review', 'published', 'archived')),
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS artifacts (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    slug TEXT NOT NULL UNIQUE,
    name TEXT NOT NULL,
    artifact_type TEXT,
    material TEXT,
    period_id INTEGER REFERENCES periods(id) ON DELETE SET NULL,
    description TEXT,
    current_location TEXT,
    provenance_note TEXT,
    evidence_status TEXT NOT NULL DEFAULT 'uncertain'
        CHECK (evidence_status IN (
            'archaeological_evidence', 'primary_source', 'scholarly_consensus',
            'debated', 'literary_tradition', 'religious_tradition', 'uncertain'
        )),
    publication_status TEXT NOT NULL DEFAULT 'draft'
        CHECK (publication_status IN ('draft', 'in_review', 'published', 'archived')),
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS sources (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    source_type TEXT NOT NULL DEFAULT 'secondary'
        CHECK (source_type IN ('primary', 'secondary', 'archaeological_report', 'catalogue', 'other')),
    title TEXT NOT NULL,
    authors TEXT,
    publisher TEXT,
    publication_year INTEGER,
    doi TEXT,
    source_url TEXT,
    access_status TEXT NOT NULL DEFAULT 'unknown'
        CHECK (access_status IN ('open_access', 'restricted', 'print_only', 'unknown')),
    rights_note TEXT,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS media (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    entity_type TEXT NOT NULL,
    entity_id INTEGER NOT NULL,
    media_type TEXT NOT NULL DEFAULT 'image',
    file_url TEXT NOT NULL,
    alt_text TEXT,
    creator TEXT,
    attribution TEXT,
    licence TEXT,
    rights_url TEXT,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS period_events (
    period_id INTEGER NOT NULL REFERENCES periods(id) ON DELETE CASCADE,
    event_id INTEGER NOT NULL REFERENCES events(id) ON DELETE CASCADE,
    PRIMARY KEY (period_id, event_id)
);

CREATE TABLE IF NOT EXISTS dynasty_people (
    dynasty_id INTEGER NOT NULL REFERENCES dynasties(id) ON DELETE CASCADE,
    person_id INTEGER NOT NULL REFERENCES people(id) ON DELETE CASCADE,
    relationship TEXT,
    PRIMARY KEY (dynasty_id, person_id)
);

CREATE TABLE IF NOT EXISTS event_places (
    event_id INTEGER NOT NULL REFERENCES events(id) ON DELETE CASCADE,
    place_id INTEGER NOT NULL REFERENCES places(id) ON DELETE CASCADE,
    relationship TEXT,
    PRIMARY KEY (event_id, place_id)
);

CREATE TABLE IF NOT EXISTS place_artifacts (
    place_id INTEGER NOT NULL REFERENCES places(id) ON DELETE CASCADE,
    artifact_id INTEGER NOT NULL REFERENCES artifacts(id) ON DELETE CASCADE,
    relationship TEXT,
    PRIMARY KEY (place_id, artifact_id)
);

CREATE TABLE IF NOT EXISTS content_sources (
    entity_type TEXT NOT NULL,
    entity_id INTEGER NOT NULL,
    source_id INTEGER NOT NULL REFERENCES sources(id) ON DELETE CASCADE,
    page_reference TEXT,
    relevance_note TEXT,
    PRIMARY KEY (entity_type, entity_id, source_id)
);

CREATE INDEX IF NOT EXISTS idx_events_year ON events(start_year, end_year);
CREATE INDEX IF NOT EXISTS idx_places_coordinates ON places(latitude, longitude);
CREATE INDEX IF NOT EXISTS idx_sources_doi ON sources(doi);
CREATE INDEX IF NOT EXISTS idx_content_sources_entity ON content_sources(entity_type, entity_id);

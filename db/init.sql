-- MaxTotalSec schema. Runs automatically the first time Postgres starts with an empty volume.

-- Monitored things: users, devices, zones (contract: entity.type + entity.id)
CREATE TABLE entities (
    type          TEXT NOT NULL CHECK (type IN ('user', 'device', 'zone')),
    id            TEXT NOT NULL,
    display_name  TEXT,
    role          TEXT,                 -- e.g. engineer, admin, executive
    home_city     TEXT,
    home_country  TEXT,
    risk_score    INT  NOT NULL DEFAULT 0,
    updated_at    TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (type, id)
);

-- Physical zones (doors/rooms) with their live status
CREATE TABLE zones (
    id           TEXT PRIMARY KEY,
    name         TEXT NOT NULL,
    city         TEXT NOT NULL,
    lat          DOUBLE PRECISION,
    lon          DOUBLE PRECISION,
    locked       BOOLEAN NOT NULL DEFAULT false,
    occupied     BOOLEAN NOT NULL DEFAULT false,
    alert_state  TEXT NOT NULL DEFAULT 'normal' CHECK (alert_state IN ('normal', 'warning', 'alert'))
);

CREATE TABLE badges (
    badge_id    TEXT PRIMARY KEY,
    user_id     TEXT NOT NULL,
    status      TEXT NOT NULL DEFAULT 'active' CHECK (status IN ('active', 'disabled')),
    updated_at  TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- Every normalized event from every layer
CREATE TABLE events (
    id            UUID PRIMARY KEY,
    timestamp     TIMESTAMPTZ NOT NULL,
    source_layer  TEXT NOT NULL CHECK (source_layer IN ('digital', 'ai', 'physical')),
    source_id     TEXT NOT NULL,
    entity_type   TEXT NOT NULL,
    entity_id     TEXT NOT NULL,
    event_type    TEXT NOT NULL,
    severity      INT  NOT NULL DEFAULT 0 CHECK (severity BETWEEN 0 AND 100),
    risk_score    INT,                  -- filled by the AI
    reasons       JSONB NOT NULL DEFAULT '[]',   -- ai.explain() output
    details       JSONB NOT NULL DEFAULT '{}',
    ingested_at   TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX idx_events_entity_time ON events (entity_type, entity_id, timestamp DESC);
CREATE INDEX idx_events_type_time   ON events (event_type, timestamp DESC);

CREATE TABLE incidents (
    id               UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    created_at       TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at       TIMESTAMPTZ NOT NULL DEFAULT now(),
    title            TEXT NOT NULL,
    status           TEXT NOT NULL DEFAULT 'open' CHECK (status IN ('open', 'acknowledged', 'resolved')),
    severity         INT  NOT NULL CHECK (severity BETWEEN 0 AND 100),
    entity_type      TEXT NOT NULL,
    entity_id        TEXT NOT NULL,
    layers           TEXT[] NOT NULL DEFAULT '{}',  -- which layers are involved
    summary          TEXT,                          -- ai.summarize(), advisory
    resolution_note  TEXT
);
CREATE INDEX idx_incidents_status ON incidents (status, severity DESC);

CREATE TABLE incident_events (
    incident_id  UUID NOT NULL REFERENCES incidents(id) ON DELETE CASCADE,
    event_id     UUID NOT NULL REFERENCES events(id)    ON DELETE CASCADE,
    PRIMARY KEY (incident_id, event_id)
);

-- Response actions + human approval flow
CREATE TABLE actions (
    id            UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    created_at    TIMESTAMPTZ NOT NULL DEFAULT now(),
    type          TEXT NOT NULL CHECK (type IN ('revoke_session', 'block_ip', 'disable_badge', 'lock_zone')),
    target        TEXT NOT NULL,
    incident_id   UUID REFERENCES incidents(id) ON DELETE SET NULL,
    reason        TEXT,
    status        TEXT NOT NULL CHECK (status IN ('executed', 'pending_approval', 'rejected', 'reversed')),
    high_impact   BOOLEAN NOT NULL DEFAULT false,
    reversible    BOOLEAN NOT NULL DEFAULT true,
    requested_by  TEXT NOT NULL,        -- username or 'system'
    decided_by    TEXT,
    decided_at    TIMESTAMPTZ
);

CREATE TABLE honeytokens (
    id                 TEXT PRIMARY KEY,
    name               TEXT NOT NULL,
    kind               TEXT NOT NULL,   -- api_key, file, credential
    status             TEXT NOT NULL DEFAULT 'armed' CHECK (status IN ('armed', 'triggered', 'rotated')),
    last_triggered_at  TIMESTAMPTZ
);

CREATE TABLE push_tokens (
    token       TEXT PRIMARY KEY,
    username    TEXT NOT NULL,
    created_at  TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- ---------- Demo seed data (synthetic only) ----------
INSERT INTO zones (id, name, city, lat, lon) VALUES
    ('lobby',          'Main Entrance',  'Cluj-Napoca', 46.7712, 23.6236),
    ('office',         'Open Office',    'Cluj-Napoca', 46.7712, 23.6236),
    ('server_room',    'Server Room',    'Cluj-Napoca', 46.7712, 23.6236),
    ('executive_wing', 'Executive Wing', 'Cluj-Napoca', 46.7712, 23.6236);

INSERT INTO entities (type, id, display_name, role, home_city, home_country) VALUES
    ('user', 'u-andrei', 'Andrei Pop',     'sysadmin',  'Cluj-Napoca', 'RO'),
    ('user', 'u-maria',  'Maria Ionescu',  'engineer',  'Cluj-Napoca', 'RO'),
    ('user', 'u-radu',   'Radu Stan',      'executive', 'Cluj-Napoca', 'RO'),
    ('user', 'u-ioana',  'Ioana Matei',    'finance',   'Cluj-Napoca', 'RO'),
    ('user', 'u-vlad',   'Vlad Georgescu', 'engineer',  'Cluj-Napoca', 'RO');

INSERT INTO entities (type, id, display_name)
SELECT 'zone', id, name FROM zones;

INSERT INTO badges (badge_id, user_id) VALUES
    ('b-andrei', 'u-andrei'), ('b-maria', 'u-maria'), ('b-radu', 'u-radu'),
    ('b-ioana', 'u-ioana'),   ('b-vlad', 'u-vlad');

INSERT INTO honeytokens (id, name, kind) VALUES
    ('ht-aws-key',    'AWS_SECRET_ACCESS_KEY in decoy .env', 'api_key'),
    ('ht-clients-csv','clients_2026_full.csv on decoy share', 'file'),
    ('ht-admin-cred', 'svc_backup / decoy admin credential',  'credential');
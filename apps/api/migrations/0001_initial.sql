-- Phase 1 schema. docs/architecture/data-model.md describes it.

CREATE EXTENSION IF NOT EXISTS vector;

CREATE TABLE users (
    id            uuid PRIMARY KEY,
    email         text NOT NULL UNIQUE CHECK (email = lower(email)),
    password_hash text NOT NULL,
    created_at    timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE events (
    id               uuid PRIMARY KEY,
    owner_id         uuid NOT NULL REFERENCES users (id) ON DELETE CASCADE,
    name             text NOT NULL CHECK (length(name) BETWEEN 1 AND 200),
    event_date       date NOT NULL,
    slug             text NOT NULL UNIQUE,
    status           text NOT NULL DEFAULT 'draft' CHECK (status IN ('draft', 'published')),
    browse_public    boolean NOT NULL DEFAULT true,
    unlock_code_hash text,
    unlock_version   integer NOT NULL DEFAULT 0,
    max_distance     real NOT NULL DEFAULT 0.5 CHECK (max_distance BETWEEN 0.2 AND 0.8),
    -- Validated by the API against its list of presets, so a new preset needs no migration.
    theme            text NOT NULL DEFAULT 'classic',
    delete_after     date,
    purged_at        timestamptz,
    created_at       timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX events_owner_idx ON events (owner_id, created_at, id);

CREATE TABLE folders (
    id         uuid PRIMARY KEY,
    event_id   uuid NOT NULL REFERENCES events (id) ON DELETE CASCADE,
    name       text NOT NULL CHECK (length(name) BETWEEN 1 AND 100),
    visibility text NOT NULL DEFAULT 'private' CHECK (visibility IN ('public', 'private')),
    position   integer NOT NULL DEFAULT 0,
    created_at timestamptz NOT NULL DEFAULT now(),
    UNIQUE (event_id, name),
    UNIQUE (id, event_id)
);

CREATE TABLE photos (
    id             uuid PRIMARY KEY,
    event_id       uuid NOT NULL REFERENCES events (id) ON DELETE CASCADE,
    folder_id      uuid NOT NULL,
    filename       text NOT NULL,
    sha256         text NOT NULL CHECK (sha256 ~ '^[0-9a-f]{64}$'),
    content_type   text NOT NULL CHECK (content_type IN ('image/jpeg', 'image/png', 'image/webp')),
    status         text NOT NULL DEFAULT 'pending_upload'
                   CHECK (status IN ('pending_upload', 'uploaded', 'processing', 'ready', 'failed')),
    width          integer CHECK (width > 0),
    height         integer CHECK (height > 0),
    taken_at       timestamptz,
    bytes_original bigint NOT NULL CHECK (bytes_original > 0),
    bytes_preview  bigint,
    bytes_thumb    bigint,
    face_count     integer,
    face_model     text,
    timings        jsonb,
    error          text,
    created_at     timestamptz NOT NULL DEFAULT now(),
    -- Upload accepted, and first time searchable: their difference is a phase 1 measurement.
    uploaded_at    timestamptz,
    ready_at       timestamptz,
    UNIQUE (event_id, sha256),
    UNIQUE (id, event_id),
    -- A photo's folder always belongs to the photo's event. NO ACTION lets an event delete cascade to both.
    FOREIGN KEY (folder_id, event_id) REFERENCES folders (id, event_id) ON DELETE NO ACTION
);
CREATE INDEX photos_folder_idx ON photos (folder_id, event_id);
CREATE INDEX photos_gallery_idx ON photos (event_id, (coalesce(taken_at, created_at)), id);

-- No HNSW or IVFFlat index: search is an exact scan (docs/decisions.md).
CREATE TABLE faces (
    id        uuid PRIMARY KEY,
    event_id  uuid NOT NULL,
    photo_id  uuid NOT NULL,
    model     text NOT NULL,
    embedding halfvec(512) NOT NULL,
    bbox      real[] NOT NULL CHECK (cardinality(bbox) = 4),
    det_score real NOT NULL,
    FOREIGN KEY (photo_id, event_id) REFERENCES photos (id, event_id) ON DELETE CASCADE
);
CREATE INDEX faces_photo_idx ON faces (photo_id, event_id);
CREATE INDEX faces_event_model_idx ON faces (event_id, model);

CREATE TABLE guests (
    id              uuid PRIMARY KEY,
    event_id        uuid NOT NULL REFERENCES events (id) ON DELETE CASCADE,
    name            text NOT NULL CHECK (length(name) BETWEEN 1 AND 100),
    phone           text NOT NULL,
    consent_version text,
    consented_at    timestamptz,
    created_at      timestamptz NOT NULL DEFAULT now(),
    UNIQUE (event_id, phone)
);

CREATE TABLE sessions (
    id              uuid PRIMARY KEY,
    token_hash      text NOT NULL UNIQUE,
    kind            text NOT NULL CHECK (kind IN ('user', 'guest')),
    user_id         uuid REFERENCES users (id) ON DELETE CASCADE,
    guest_id        uuid REFERENCES guests (id) ON DELETE CASCADE,
    event_id        uuid REFERENCES events (id) ON DELETE CASCADE,
    visitor_id      uuid,
    -- What this session itself typed and agreed to. A shared phone number grants nothing.
    guest_name      text,
    consent_version text,
    consented_at    timestamptz,
    unlocked_at     timestamptz,
    unlock_version  integer,
    expires_at      timestamptz NOT NULL,
    created_at      timestamptz NOT NULL DEFAULT now(),
    CHECK (
        (kind = 'user' AND user_id IS NOT NULL AND guest_id IS NULL AND event_id IS NULL)
        OR (kind = 'guest' AND user_id IS NULL AND guest_id IS NOT NULL AND event_id IS NOT NULL
            AND guest_name IS NOT NULL)
    )
);
CREATE INDEX sessions_user_idx ON sessions (user_id);
CREATE INDEX sessions_guest_idx ON sessions (guest_id);
CREATE INDEX sessions_event_idx ON sessions (event_id);

CREATE TABLE searches (
    id            uuid PRIMARY KEY,
    event_id      uuid NOT NULL REFERENCES events (id) ON DELETE CASCADE,
    session_id    uuid REFERENCES sessions (id) ON DELETE SET NULL,
    guest_id      uuid REFERENCES guests (id) ON DELETE SET NULL,
    status        text NOT NULL
                  CHECK (status IN ('completed', 'no_face', 'multiple_faces', 'face_too_small', 'unreadable')),
    match_count   integer NOT NULL DEFAULT 0,
    best_distance real,
    embed_ms      integer,
    query_ms      integer,
    created_at    timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX searches_event_idx ON searches (event_id);
CREATE INDEX searches_session_idx ON searches (session_id, created_at);
CREATE INDEX searches_guest_idx ON searches (guest_id);

CREATE TABLE search_matches (
    search_id uuid NOT NULL REFERENCES searches (id) ON DELETE CASCADE,
    photo_id  uuid NOT NULL REFERENCES photos (id) ON DELETE CASCADE,
    distance  real NOT NULL,
    -- false for candidates beyond the event's threshold, kept to judge a looser one.
    shown     boolean NOT NULL,
    PRIMARY KEY (search_id, photo_id)
);
CREATE INDEX search_matches_photo_idx ON search_matches (photo_id);

CREATE TABLE match_feedback (
    id         uuid PRIMARY KEY,
    search_id  uuid NOT NULL REFERENCES searches (id) ON DELETE CASCADE,
    photo_id   uuid REFERENCES photos (id) ON DELETE CASCADE,
    verdict    text NOT NULL CHECK (verdict IN ('not_me', 'missing_photos')),
    created_at timestamptz NOT NULL DEFAULT now(),
    CHECK ((verdict = 'not_me') = (photo_id IS NOT NULL)),
    UNIQUE NULLS NOT DISTINCT (search_id, photo_id, verdict)
);
CREATE INDEX match_feedback_photo_idx ON match_feedback (photo_id);

CREATE TABLE jobs (
    id          uuid PRIMARY KEY,
    kind        text NOT NULL CHECK (kind IN ('process_photo')),
    photo_id    uuid NOT NULL REFERENCES photos (id) ON DELETE CASCADE,
    status      text NOT NULL DEFAULT 'queued' CHECK (status IN ('queued', 'running', 'done', 'failed')),
    -- Also the fencing token: a worker may only finish the attempt it claimed.
    attempts    integer NOT NULL DEFAULT 0,
    run_after   timestamptz NOT NULL DEFAULT now(),
    lease_until timestamptz,
    last_error  text,
    created_at  timestamptz NOT NULL DEFAULT now(),
    finished_at timestamptz
);
CREATE INDEX jobs_photo_idx ON jobs (photo_id);
CREATE INDEX jobs_claim_idx ON jobs (run_after) WHERE status IN ('queued', 'running');
CREATE UNIQUE INDEX jobs_one_active_idx ON jobs (kind, photo_id) WHERE status IN ('queued', 'running');

CREATE TABLE analytics_events (
    id         uuid PRIMARY KEY,
    event_id   uuid NOT NULL REFERENCES events (id) ON DELETE CASCADE,
    visitor_id uuid,
    session_id uuid REFERENCES sessions (id) ON DELETE SET NULL,
    name       text NOT NULL,
    properties jsonb NOT NULL DEFAULT '{}'::jsonb,
    created_at timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX analytics_events_event_idx ON analytics_events (event_id, name);
CREATE INDEX analytics_events_session_idx ON analytics_events (session_id);

-- Counters live here so limits survive restarts. Keys are hashes, never an email or phone.
CREATE TABLE rate_limits (
    key          text PRIMARY KEY,
    window_start timestamptz NOT NULL,
    count        integer NOT NULL
);

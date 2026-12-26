CREATE TABLE development_jobs (
 photo_id TEXT PRIMARY KEY NOT NULL,
 request_ref TEXT NOT NULL UNIQUE,
 revision INTEGER NOT NULL,
 expires INTEGER NOT NULL,
 claimed_until INTEGER NOT NULL DEFAULT 0,
 owner_hash TEXT,
 phase TEXT NOT NULL DEFAULT 'queued'
);

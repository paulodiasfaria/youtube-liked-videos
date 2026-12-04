-- SQLite schema for youtube-liked-videos (AI-related archive)

CREATE TABLE IF NOT EXISTS videos (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    video_id TEXT UNIQUE NOT NULL,          -- YouTube video id (e.g. dQw4w9WgXcQ)
    title TEXT NOT NULL,
    channel TEXT,                           -- channel/author name
    published_at TEXT,                      -- ISO date: when the video was published on YouTube
    liked_at TEXT,                          -- ISO date: when the user liked it (playlistItems.snippet.publishedAt)
    description TEXT,                       -- raw YouTube description, kept for re-generating summary/tags later
    summary TEXT,                           -- LLM summary from title+description
    transcript_summary TEXT,                -- LLM summary from transcript/captions; '' / NULL if unavailable
    tags TEXT,                              -- free-text, comma-separated; LLM-suggested, user-editable
    relevant_urls TEXT,                     -- newline-separated URLs extracted by LLM from description/transcript
    thumbnail_url TEXT,
    comments TEXT,                          -- comentário pessoal do utilizador (max 1000 chars, aplicado na app), nunca escrito pelo LLM
    source TEXT NOT NULL DEFAULT 'sync',    -- 'sync' (import/incremental cron) or 'manual_link' (added by URL)
    pending_enrichment INTEGER NOT NULL DEFAULT 0, -- 1 = waiting for cron to fill LLM-derived fields
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    updated_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE INDEX IF NOT EXISTS idx_videos_liked_at ON videos(liked_at);

-- Small key/value table for sync cursor state (e.g. last_sync_at for incremental sync)
CREATE TABLE IF NOT EXISTS settings (
    key TEXT PRIMARY KEY,
    value TEXT
);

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

-- Playbooks: dicas unicas extraidas dos videos, agrupadas por tema/seccao (geradas por LLM, ver docs/playbooks.md)
CREATE TABLE IF NOT EXISTS themes (
    slug TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    position INTEGER NOT NULL DEFAULT 0,
    sections TEXT,                          -- nomes das seccoes, um por linha, pela ordem de apresentacao
    generated_at TEXT
);

CREATE TABLE IF NOT EXISTS tips (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    theme TEXT NOT NULL,
    section TEXT,
    title TEXT NOT NULL,
    how TEXT,
    agreement TEXT,                         -- 'concordam' | 'divergem' | NULL
    note TEXT,
    position INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);
CREATE INDEX IF NOT EXISTS idx_tips_theme ON tips(theme);

CREATE TABLE IF NOT EXISTS tip_videos (
    tip_id INTEGER NOT NULL,
    video_row_id INTEGER NOT NULL,
    PRIMARY KEY (tip_id, video_row_id)
);

-- Backlog de experiencias: estados open | ok | nok | discarded
CREATE TABLE IF NOT EXISTS tasks (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    tip_id INTEGER,
    title TEXT NOT NULL,
    steps TEXT,                             -- um passo por linha
    apps TEXT,                              -- apps do utilizador que beneficiam, separadas por virgula
    status TEXT NOT NULL DEFAULT 'open',
    status_changed_at TEXT,                 -- ISO UTC da ultima mudanca de estado
    note TEXT,                              -- nota livre do utilizador (max 1000 chars)
    source TEXT NOT NULL DEFAULT 'playbook',-- 'playbook' | 'digest' | 'manual'
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);
CREATE INDEX IF NOT EXISTS idx_tasks_status ON tasks(status);

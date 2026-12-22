"""
youtube-liked-videos (AI-related) -- Flask app.

Arquivo pessoal e consultavel dos Liked Videos do YouTube classificados como
AI-related por LLM, com resumo, resumo de transcricao, tags e URLs relevantes.

Ver GLOSSARY.md e docs/adr/ na raiz do repo para o vocabulario e as decisoes
de design (ambito, retencao, alojamento).

Env vars (definidas no WSGI de producao, ver docs/deploy.md):
    YT_DB_PATH   - caminho para o ficheiro SQLite (default: ./youtube_videos.db)
    YT_API_KEY   - chave exigida (header X-API-Key) nos endpoints de escrita
"""
import os
import sqlite3
from datetime import datetime, timezone

from flask import Flask, g, jsonify, redirect, render_template, request, url_for

DB_PATH = os.environ.get("YT_DB_PATH", os.path.join(os.path.dirname(__file__), "youtube_videos.db"))
API_KEY = os.environ.get("YT_API_KEY", "")

app = Flask(__name__)


# ---------------------------------------------------------------------------
# DB helpers
# ---------------------------------------------------------------------------

def get_db():
    if "db" not in g:
        g.db = sqlite3.connect(DB_PATH)
        g.db.row_factory = sqlite3.Row
    return g.db


@app.teardown_appcontext
def close_db(_exc):
    db = g.pop("db", None)
    if db is not None:
        db.close()


def init_db():
    schema_path = os.path.join(os.path.dirname(__file__), "schema.sql")
    conn = sqlite3.connect(DB_PATH)
    with open(schema_path, "r", encoding="utf-8") as f:
        conn.executescript(f.read())
    migrate_schema(conn)
    conn.commit()
    conn.close()


def migrate_schema(conn):
    """Add columns that CREATE TABLE IF NOT EXISTS can't retrofit onto an
    existing deployed DB. Safe to call on every startup -- ignores the
    'duplicate column' error when the column already exists."""
    for ddl in ("ALTER TABLE videos ADD COLUMN comments TEXT",):
        try:
            conn.execute(ddl)
        except sqlite3.OperationalError:
            pass  # column already exists


init_db()


def require_api_key():
    key = request.headers.get("X-API-Key", "")
    if not API_KEY or key != API_KEY:
        return jsonify({"error": "unauthorized"}), 401
    return None


def now_iso():
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def row_to_dict(row):
    d = dict(row)
    d["relevant_urls"] = [u for u in (d.get("relevant_urls") or "").split("\n") if u.strip()]
    d["tags"] = [t.strip() for t in (d.get("tags") or "").split(",") if t.strip()]
    return d


VIDEO_WRITABLE_FIELDS = (
    "video_id", "title", "channel", "published_at", "liked_at",
    "description", "summary", "transcript_summary", "tags",
    "relevant_urls", "thumbnail_url", "source", "pending_enrichment",
    "comments",
)


def extract_youtube_id(url_or_id: str) -> str:
    """Best-effort extraction of a YouTube video id from a URL or bare id."""
    s = url_or_id.strip()
    if "watch?v=" in s:
        return s.split("watch?v=")[1].split("&")[0]
    if "youtu.be/" in s:
        return s.split("youtu.be/")[1].split("?")[0]
    return s


# ---------------------------------------------------------------------------
# UI
# ---------------------------------------------------------------------------

@app.route("/")
def dashboard():
    q = request.args.get("q", "").strip()
    tag = request.args.get("tag", "").strip()
    sort = request.args.get("sort", "liked_desc")

    sql = "SELECT * FROM videos WHERE pending_enrichment = 0"
    params = []
    if q:
        sql += " AND (title LIKE ? OR summary LIKE ? OR transcript_summary LIKE ? OR tags LIKE ? OR comments LIKE ? OR channel LIKE ?)"
        like = f"%{q}%"
        params += [like, like, like, like, like, like]
    if tag:
        sql += " AND (',' || tags || ',') LIKE ?"
        params.append(f"%,{tag},%")

    order = {
        "liked_desc": "liked_at DESC",
        "liked_asc": "liked_at ASC",
        "published_desc": "published_at DESC",
        "title_asc": "title ASC",
    }.get(sort, "liked_at DESC")
    sql += f" ORDER BY {order}"

    db = get_db()
    rows = [row_to_dict(r) for r in db.execute(sql, params).fetchall()]

    total_count = db.execute(
        "SELECT COUNT(*) AS c FROM videos WHERE pending_enrichment = 0"
    ).fetchone()["c"]

    all_tags = set()
    for r in db.execute("SELECT tags FROM videos WHERE pending_enrichment = 0").fetchall():
        all_tags.update(t.strip() for t in (r["tags"] or "").split(",") if t.strip())

    return render_template(
        "index.html", videos=rows, q=q, tag=tag, sort=sort, all_tags=sorted(all_tags),
        total_count=total_count,
    )


@app.route("/videos/<int:video_row_id>/comment", methods=["POST"])
def save_comment(video_row_id):
    """Personal comment field -- always user-written, never touched by the
    LLM/cron. No API key: this is a public-facing form on the dashboard
    itself (same no-auth convention as the rest of this read/write page)."""
    comments = request.form.get("comments", "")[:1000]
    db = get_db()
    db.execute(
        "UPDATE videos SET comments = ?, updated_at = ? WHERE id = ?",
        (comments, now_iso(), video_row_id),
    )
    db.commit()
    return redirect(request.referrer or url_for("dashboard"))


@app.route("/videos/by-link", methods=["POST"])
def add_by_link():
    """Manual add: user pastes a YouTube URL for a video the LLM missed.
    Inserts a placeholder row; the enrichment cron fills it in later."""
    url = request.form.get("url", "").strip()
    video_id = extract_youtube_id(url)
    if not video_id:
        return redirect(url_for("dashboard"))

    db = get_db()
    existing = db.execute("SELECT id FROM videos WHERE video_id = ?", (video_id,)).fetchone()
    if not existing:
        db.execute(
            """INSERT INTO videos (video_id, title, source, pending_enrichment, created_at, updated_at)
               VALUES (?, ?, 'manual_link', 1, ?, ?)""",
            (video_id, "(a preencher)", now_iso(), now_iso()),
        )
        db.commit()
    return redirect(url_for("dashboard"))


# ---------------------------------------------------------------------------
# API (cron + manual correction)
# ---------------------------------------------------------------------------

@app.route("/api/videos", methods=["GET"])
def api_list_videos():
    db = get_db()
    rows = [row_to_dict(r) for r in db.execute("SELECT * FROM videos ORDER BY liked_at DESC").fetchall()]
    return jsonify(rows)


@app.route("/api/videos", methods=["POST"])
def api_upsert_video():
    auth_err = require_api_key()
    if auth_err:
        return auth_err

    payload = request.get_json(force=True, silent=True) or {}
    video_id = payload.get("video_id")
    if not video_id:
        return jsonify({"error": "video_id is required"}), 400

    if not payload.get("title"):
        return jsonify({"error": "title is required"}), 400

    data = {k: payload.get(k) for k in VIDEO_WRITABLE_FIELDS}
    if isinstance(data.get("tags"), list):
        data["tags"] = ",".join(data["tags"])
    if isinstance(data.get("relevant_urls"), list):
        data["relevant_urls"] = "\n".join(data["relevant_urls"])
    data["pending_enrichment"] = int(data.get("pending_enrichment") or 0)
    data["source"] = data.get("source") or "sync"

    db = get_db()
    existing = db.execute("SELECT id FROM videos WHERE video_id = ?", (video_id,)).fetchone()
    if existing:
        sets = ", ".join(f"{k} = ?" for k in VIDEO_WRITABLE_FIELDS if k != "video_id")
        values = [data[k] for k in VIDEO_WRITABLE_FIELDS if k != "video_id"]
        db.execute(
            f"UPDATE videos SET {sets}, updated_at = ? WHERE video_id = ?",
            values + [now_iso(), video_id],
        )
    else:
        cols = ", ".join(VIDEO_WRITABLE_FIELDS)
        placeholders = ", ".join(["?"] * len(VIDEO_WRITABLE_FIELDS))
        db.execute(
            f"INSERT INTO videos ({cols}, created_at, updated_at) VALUES ({placeholders}, ?, ?)",
            [data[k] for k in VIDEO_WRITABLE_FIELDS] + [now_iso(), now_iso()],
        )
    db.commit()
    return jsonify({"status": "ok", "video_id": video_id})


@app.route("/api/videos/pending_links", methods=["GET"])
def api_pending_links():
    """Videos added via 'add by link' still awaiting cron enrichment."""
    db = get_db()
    rows = db.execute(
        "SELECT id, video_id, created_at FROM videos WHERE pending_enrichment = 1"
    ).fetchall()
    return jsonify([dict(r) for r in rows])


@app.route("/api/videos/<int:video_row_id>", methods=["PATCH"])
def api_patch_video(video_row_id):
    auth_err = require_api_key()
    if auth_err:
        return auth_err

    payload = request.get_json(force=True, silent=True) or {}
    fields = [f for f in VIDEO_WRITABLE_FIELDS if f in payload and f != "video_id"]
    if not fields:
        return jsonify({"error": "no editable fields provided"}), 400

    values = []
    for f in fields:
        v = payload[f]
        if f == "tags" and isinstance(v, list):
            v = ",".join(v)
        if f == "relevant_urls" and isinstance(v, list):
            v = "\n".join(v)
        values.append(v)

    sets = ", ".join(f"{f} = ?" for f in fields)
    db = get_db()
    cur = db.execute(
        f"UPDATE videos SET {sets}, updated_at = ? WHERE id = ?",
        values + [now_iso(), video_row_id],
    )
    db.commit()
    if cur.rowcount == 0:
        return jsonify({"error": "not found"}), 404
    return jsonify({"status": "ok"})


@app.route("/api/videos/<int:video_row_id>", methods=["DELETE"])
def api_delete_video(video_row_id):
    """Remove a video the LLM classified as AI-related by mistake (false positive)."""
    auth_err = require_api_key()
    if auth_err:
        return auth_err

    db = get_db()
    cur = db.execute("DELETE FROM videos WHERE id = ?", (video_row_id,))
    db.commit()
    if cur.rowcount == 0:
        return jsonify({"error": "not found"}), 404
    return jsonify({"status": "ok"})


@app.route("/api/tags", methods=["GET"])
def api_tags():
    """Distinct tag vocabulary already in use, so the classifier cron can
    reuse existing tags for consistency instead of inventing new ones."""
    db = get_db()
    all_tags = set()
    for r in db.execute("SELECT tags FROM videos").fetchall():
        all_tags.update(t.strip() for t in (r["tags"] or "").split(",") if t.strip())
    return jsonify(sorted(all_tags))


@app.route("/api/sync/state", methods=["GET"])
def api_get_sync_state():
    db = get_db()
    row = db.execute("SELECT value FROM settings WHERE key = 'last_sync_at'").fetchone()
    return jsonify({"last_sync_at": row["value"] if row else None})


@app.route("/api/sync/state", methods=["POST"])
def api_set_sync_state():
    auth_err = require_api_key()
    if auth_err:
        return auth_err
    payload = request.get_json(force=True, silent=True) or {}
    last_sync_at = payload.get("last_sync_at")
    if not last_sync_at:
        return jsonify({"error": "last_sync_at is required"}), 400
    db = get_db()
    db.execute(
        "INSERT INTO settings (key, value) VALUES ('last_sync_at', ?) "
        "ON CONFLICT(key) DO UPDATE SET value = excluded.value",
        (last_sync_at,),
    )
    db.commit()
    return jsonify({"status": "ok"})


# ---------------------------------------------------------------------------
# Playbooks + Backlog (dicas unicas por tema e experiencias a testar)
# ---------------------------------------------------------------------------

TASK_STATUSES = (
    ("open", "Aberto"),
    ("ok", "Testado ok"),
    ("nok", "Testado nok"),
    ("discarded", "Descartado"),
)
STATUS_LABEL = dict(TASK_STATUSES)


def fmt_day(iso):
    """'2026-12-18T10:00:00Z' -> '18/12'."""
    try:
        return f"{iso[8:10]}/{iso[5:7]}"
    except (TypeError, IndexError):
        return ""


def tips_with_links(db, theme=None):
    """Tips (optionally of one theme) with their videos and their task, if any."""
    sql = "SELECT * FROM tips"
    params = []
    if theme:
        sql += " WHERE theme = ?"
        params.append(theme)
    sql += " ORDER BY position, id"
    tips = [dict(r) for r in db.execute(sql, params).fetchall()]
    if not tips:
        return tips
    ids = [t["id"] for t in tips]
    q = ",".join("?" * len(ids))
    vids = {}
    for r in db.execute(
        f"SELECT tv.tip_id, v.id, v.video_id, v.title, v.channel FROM tip_videos tv "
        f"JOIN videos v ON v.id = tv.video_row_id WHERE tv.tip_id IN ({q}) ORDER BY v.liked_at DESC", ids
    ).fetchall():
        vids.setdefault(r["tip_id"], []).append(dict(r))
    tasks = {r["tip_id"]: dict(r) for r in db.execute(
        f"SELECT * FROM tasks WHERE tip_id IN ({q}) ORDER BY id", ids).fetchall()}
    for t in tips:
        t["videos"] = vids.get(t["id"], [])
        t["task"] = tasks.get(t["id"])
    return tips


def task_row_to_dict(r):
    d = dict(r)
    d["steps"] = [s for s in (d.get("steps") or "").split("\n") if s.strip()]
    d["apps"] = [s.strip() for s in (d.get("apps") or "").split(",") if s.strip()]
    d["status_label"] = STATUS_LABEL.get(d["status"], d["status"])
    d["day"] = fmt_day(d.get("status_changed_at") or d.get("created_at"))
    return d


@app.route("/playbooks")
def playbooks_index():
    db = get_db()
    themes = [dict(r) for r in db.execute("SELECT * FROM themes ORDER BY position, name").fetchall()]
    for t in themes:
        t["tip_count"] = db.execute("SELECT COUNT(*) c FROM tips WHERE theme = ?", (t["slug"],)).fetchone()["c"]
        t["video_count"] = db.execute(
            "SELECT COUNT(DISTINCT tv.video_row_id) c FROM tip_videos tv JOIN tips ON tips.id = tv.tip_id "
            "WHERE tips.theme = ?", (t["slug"],)).fetchone()["c"]
        t["task_count"] = db.execute(
            "SELECT COUNT(*) c FROM tasks JOIN tips ON tips.id = tasks.tip_id WHERE tips.theme = ?",
            (t["slug"],)).fetchone()["c"]
    return render_template("playbooks_index.html", active="playbooks", themes=themes)


@app.route("/playbooks/<slug>")
def playbook(slug):
    db = get_db()
    theme = db.execute("SELECT * FROM themes WHERE slug = ?", (slug,)).fetchone()
    if theme is None:
        return redirect(url_for("playbooks_index"))
    theme = dict(theme)
    sections = [s for s in (theme["sections"] or "").split("\n") if s.strip()]
    tips = tips_with_links(db, slug)
    for t in tips:
        if t["task"]:
            t["task"] = task_row_to_dict(t["task"])
    for t in tips:
        if t["section"] and t["section"] not in sections:
            sections.append(t["section"])
    sec = request.args.get("sec", "").strip()
    shown = [t for t in tips if not sec or t["section"] == sec]
    counts = {s: sum(1 for t in tips if t["section"] == s) for s in sections}
    video_count = len({v["id"] for t in tips for v in t["videos"]})
    return render_template(
        "playbook.html", active="playbooks", theme=theme, sections=sections, counts=counts, sec=sec,
        tips=shown, total=len(tips), video_count=video_count, statuses=TASK_STATUSES,
    )


@app.route("/backlog")
def backlog():
    db = get_db()
    status = request.args.get("status", "open")
    if status not in STATUS_LABEL and status != "all":
        status = "open"
    q = request.args.get("q", "").strip()
    theme = request.args.get("theme", "").strip()
    app_f = request.args.get("app", "").strip()
    sort = request.args.get("sort", "recent")

    base_where, base_params = [], []
    if q:
        base_where.append("(tasks.title LIKE ? OR tasks.steps LIKE ? OR tasks.note LIKE ? OR tips.how LIKE ?)")
        base_params += [f"%{q}%"] * 4
    if theme == "manual":
        base_where.append("tasks.tip_id IS NULL")
    elif theme:
        base_where.append("tips.theme = ?")
        base_params.append(theme)
    if app_f:
        base_where.append("(',' || COALESCE(tasks.apps, '') || ',') LIKE ?")
        base_params.append(f"%,{app_f},%")
    join = "FROM tasks LEFT JOIN tips ON tips.id = tasks.tip_id"
    where = (" WHERE " + " AND ".join(base_where)) if base_where else ""

    # contadores respeitam os filtros de pesquisa/tema/app (nao o de estado)
    counts = {s: 0 for s, _ in TASK_STATUSES}
    for r in db.execute(f"SELECT tasks.status AS status, COUNT(*) c {join}{where} GROUP BY tasks.status", base_params).fetchall():
        counts[r["status"]] = r["c"]

    sql = f"SELECT tasks.*, tips.theme AS theme, tips.section AS section, tips.title AS tip_title {join}"
    cond, params = list(base_where), list(base_params)
    if status != "all":
        cond.append("tasks.status = ?")
        params.append(status)
    if cond:
        sql += " WHERE " + " AND ".join(cond)
    order = {
        "recent": "COALESCE(tasks.status_changed_at, tasks.created_at) DESC, tasks.id DESC",
        "oldest": "COALESCE(tasks.status_changed_at, tasks.created_at) ASC, tasks.id ASC",
        "title": "tasks.title COLLATE NOCASE ASC",
        "theme": "tips.theme ASC, tips.position ASC, tasks.id ASC",
    }.get(sort, "COALESCE(tasks.status_changed_at, tasks.created_at) DESC, tasks.id DESC")
    sql += f" ORDER BY {order}"
    tasks = [task_row_to_dict(r) for r in db.execute(sql, params).fetchall()]
    for t in tasks:
        t["videos"] = []
        if t.get("tip_id"):
            t["videos"] = [dict(v) for v in db.execute(
                "SELECT v.id, v.video_id, v.title, v.channel FROM tip_videos tv JOIN videos v "
                "ON v.id = tv.video_row_id WHERE tv.tip_id = ?", (t["tip_id"],)).fetchall()]
    theme_rows = db.execute("SELECT slug, name FROM themes ORDER BY position, name").fetchall()
    theme_names = {r["slug"]: r["name"] for r in theme_rows}
    all_apps = set()
    for r in db.execute("SELECT apps FROM tasks").fetchall():
        all_apps.update(x.strip() for x in (r["apps"] or "").split(",") if x.strip())
    filters = {"q": q, "theme": theme, "app": app_f, "sort": sort}
    return render_template(
        "backlog.html", active="backlog", tasks=tasks, status=status, counts=counts,
        total=sum(counts.values()), statuses=TASK_STATUSES, theme_names=theme_names,
        theme_list=[dict(r) for r in theme_rows], app_list=sorted(all_apps), f=filters,
        filtered=bool(q or theme or app_f),
    )


@app.route("/tips/<int:tip_id>/task", methods=["POST"])
def create_task_from_tip(tip_id):
    """'+ Criar tarefa' button on a playbook card. Same no-auth convention as save_comment."""
    db = get_db()
    tip = db.execute("SELECT * FROM tips WHERE id = ?", (tip_id,)).fetchone()
    if tip is None:
        return redirect(url_for("playbooks_index"))
    if not db.execute("SELECT 1 FROM tasks WHERE tip_id = ?", (tip_id,)).fetchone():
        db.execute(
            "INSERT INTO tasks (tip_id, title, steps, status, status_changed_at, source, created_at) "
            "VALUES (?, ?, ?, 'open', ?, 'manual', ?)",
            (tip_id, tip["title"], None, now_iso(), now_iso()),
        )
        db.commit()
    return redirect(request.referrer or url_for("playbook", slug=tip["theme"]))


@app.route("/tasks/<int:task_id>/status", methods=["POST"])
def set_task_status(task_id):
    status = request.form.get("status", "")
    if status not in STATUS_LABEL:
        return redirect(request.referrer or url_for("backlog"))
    db = get_db()
    cur = db.execute("SELECT status FROM tasks WHERE id = ?", (task_id,)).fetchone()
    if cur and cur["status"] != status:
        db.execute("UPDATE tasks SET status = ?, status_changed_at = ? WHERE id = ?", (status, now_iso(), task_id))
        db.commit()
    return redirect(request.referrer or url_for("backlog"))


@app.route("/tasks/<int:task_id>/note", methods=["POST"])
def set_task_note(task_id):
    db = get_db()
    db.execute("UPDATE tasks SET note = ? WHERE id = ?", (request.form.get("note", "")[:1000], task_id))
    db.commit()
    return redirect(request.referrer or url_for("backlog"))


# ---- API: playbooks / tasks (escrita exige X-API-Key) ----

@app.route("/api/tips", methods=["GET"])
def api_tips():
    db = get_db()
    return jsonify(tips_with_links(db, request.args.get("theme") or None))


@app.route("/api/themes", methods=["GET"])
def api_themes():
    db = get_db()
    return jsonify([dict(r) for r in db.execute("SELECT * FROM themes ORDER BY position, name").fetchall()])


@app.route("/api/tips", methods=["POST"])
def api_post_tips():
    """Body: theme (slug), name, position, sections (list), tips (list), replace (bool).
    Each tip: section, title, how, agreement, note, videos (list of numeric video row ids),
    task (null or object with title, steps list, apps list). replace=true deletes the theme's
    existing tips AND their tasks first (initial load only); replace=false appends."""
    auth_err = require_api_key()
    if auth_err:
        return auth_err
    p = request.get_json(force=True, silent=True) or {}
    slug = (p.get("theme") or "").strip()
    if not slug or not isinstance(p.get("tips"), list):
        return jsonify({"error": "theme and tips are required"}), 400
    db = get_db()
    now = now_iso()
    existing = db.execute("SELECT * FROM themes WHERE slug = ?", (slug,)).fetchone()
    sections = p.get("sections") or []
    if p.get("replace"):
        old = [r["id"] for r in db.execute("SELECT id FROM tips WHERE theme = ?", (slug,)).fetchall()]
        for tid in old:
            db.execute("DELETE FROM tasks WHERE tip_id = ?", (tid,))
            db.execute("DELETE FROM tip_videos WHERE tip_id = ?", (tid,))
        db.execute("DELETE FROM tips WHERE theme = ?", (slug,))
    if existing:
        cur_secs = [s for s in (existing["sections"] or "").split("\n") if s]
        merged = cur_secs + [s for s in sections if s not in cur_secs] if not p.get("replace") else sections
        db.execute("UPDATE themes SET name = COALESCE(?, name), position = COALESCE(?, position), "
                   "sections = ?, generated_at = ? WHERE slug = ?",
                   (p.get("name"), p.get("position"), "\n".join(merged), now, slug))
    else:
        db.execute("INSERT INTO themes (slug, name, position, sections, generated_at) VALUES (?, ?, ?, ?, ?)",
                   (slug, p.get("name") or slug, p.get("position") or 0, "\n".join(sections), now))
    pos = db.execute("SELECT COALESCE(MAX(position), 0) m FROM tips WHERE theme = ?", (slug,)).fetchone()["m"]
    n_tips = n_tasks = 0
    for tip in p["tips"]:
        if not tip.get("title"):
            continue
        pos += 1
        cur = db.execute(
            "INSERT INTO tips (theme, section, title, how, agreement, note, position, created_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            (slug, tip.get("section"), tip["title"], tip.get("how"), tip.get("agreement"), tip.get("note"), pos, now),
        )
        tid = cur.lastrowid
        n_tips += 1
        for vid in dict.fromkeys(tip.get("videos") or []):
            if db.execute("SELECT 1 FROM videos WHERE id = ?", (int(vid),)).fetchone():
                db.execute("INSERT OR IGNORE INTO tip_videos (tip_id, video_row_id) VALUES (?, ?)", (tid, int(vid)))
        task = tip.get("task")
        if task and task.get("title"):
            db.execute(
                "INSERT INTO tasks (tip_id, title, steps, apps, status, status_changed_at, source, created_at) "
                "VALUES (?, ?, ?, ?, 'open', ?, 'playbook', ?)",
                (tid, task["title"], "\n".join(task.get("steps") or []), ",".join(task.get("apps") or []), now, now),
            )
            n_tasks += 1
    db.commit()
    return jsonify({"status": "ok", "tips": n_tips, "tasks": n_tasks})


@app.route("/api/tips/<int:tip_id>/videos", methods=["POST"])
def api_tip_add_videos(tip_id):
    """Link more videos to an existing tip (a new video repeats an old tip)."""
    auth_err = require_api_key()
    if auth_err:
        return auth_err
    p = request.get_json(force=True, silent=True) or {}
    db = get_db()
    if not db.execute("SELECT 1 FROM tips WHERE id = ?", (tip_id,)).fetchone():
        return jsonify({"error": "not found"}), 404
    for vid in p.get("videos") or []:
        db.execute("INSERT OR IGNORE INTO tip_videos (tip_id, video_row_id) VALUES (?, ?)", (tip_id, int(vid)))
    if p.get("agreement"):
        db.execute("UPDATE tips SET agreement = ? WHERE id = ?", (p["agreement"], tip_id))
    db.commit()
    return jsonify({"status": "ok"})


@app.route("/api/tasks", methods=["GET"])
def api_tasks():
    db = get_db()
    status = request.args.get("status")
    sql = "SELECT * FROM tasks"
    params = []
    if status:
        sql += " WHERE status = ?"
        params.append(status)
    sql += " ORDER BY id"
    return jsonify([task_row_to_dict(r) for r in db.execute(sql, params).fetchall()])


@app.route("/api/tasks", methods=["POST"])
def api_create_task():
    auth_err = require_api_key()
    if auth_err:
        return auth_err
    p = request.get_json(force=True, silent=True) or {}
    tip_id = p.get("tip_id")
    db = get_db()
    tip = db.execute("SELECT * FROM tips WHERE id = ?", (tip_id,)).fetchone() if tip_id else None
    title = p.get("title") or (tip["title"] if tip else None)
    if not title:
        return jsonify({"error": "title or tip_id is required"}), 400
    if tip and db.execute("SELECT 1 FROM tasks WHERE tip_id = ?", (tip_id,)).fetchone():
        return jsonify({"error": "tip already has a task"}), 409
    steps = p.get("steps") or []
    apps = p.get("apps") or []
    cur = db.execute(
        "INSERT INTO tasks (tip_id, title, steps, apps, status, status_changed_at, source, created_at) "
        "VALUES (?, ?, ?, ?, 'open', ?, ?, ?)",
        (tip_id, title, "\n".join(steps) if isinstance(steps, list) else steps,
         ",".join(apps) if isinstance(apps, list) else apps, now_iso(), p.get("source") or "digest", now_iso()),
    )
    db.commit()
    return jsonify({"status": "ok", "id": cur.lastrowid})


@app.route("/api/tasks/<int:task_id>", methods=["PATCH"])
def api_patch_task(task_id):
    auth_err = require_api_key()
    if auth_err:
        return auth_err
    p = request.get_json(force=True, silent=True) or {}
    db = get_db()
    row = db.execute("SELECT * FROM tasks WHERE id = ?", (task_id,)).fetchone()
    if row is None:
        return jsonify({"error": "not found"}), 404
    if "status" in p:
        if p["status"] not in STATUS_LABEL:
            return jsonify({"error": "invalid status"}), 400
        if p["status"] != row["status"]:
            db.execute("UPDATE tasks SET status = ?, status_changed_at = ? WHERE id = ?",
                       (p["status"], now_iso(), task_id))
    if "note" in p:
        db.execute("UPDATE tasks SET note = ? WHERE id = ?", ((p["note"] or "")[:1000], task_id))
    db.commit()
    return jsonify({"status": "ok"})



if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5050))
    app.run(host="127.0.0.1", port=port, debug=True)

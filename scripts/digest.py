#!/usr/bin/env python3
"""Digest semanal dos videos (WhatsApp) + resposta por numeros.

Comandos (correr com o python do Hermes, a partir de qualquer pasta):
  digest.py pending        lista videos ainda sem dicas (JSON), para analisar e gerar dicas novas
  digest.py add-tips FILE  envia dicas novas (JSON no formato de POST /api/tips, replace=false)
  digest.py send           imprime a mensagem do digest (ou [SILENT]) e grava o estado
  digest.py apply "TEXTO"  aplica a resposta do utilizador ("1 e 3", "testei 4 ok", "descartar 5")

A resposta e sempre resolvida com o mapeamento guardado pelo ultimo `send`
(.state/digest_state.json), por isso os numeros referem-se a ultima mensagem enviada.
"""
import json
import os
import re
import sys
import urllib.error
import urllib.request
from datetime import datetime, timedelta, timezone

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
STATE_DIR = os.path.join(REPO, ".state")
STATE_F = os.path.join(STATE_DIR, "digest_state.json")
BASE = "https://paulodiasfaria.eu.pythonanywhere.com/youtube-liked-videos-ai-related"
STALE_DAYS = 14
HERMES_HOME = os.environ.get("HERMES_HOME") or os.path.expanduser("~/AppData/Local/hermes")


def api_key():
    k = os.environ.get("YOUTUBE_LIKED_VIDEOS_API_KEY")
    if k:
        return k
    with open(os.path.join(HERMES_HOME, ".env"), encoding="utf-8", newline="") as f:
        for line in f:
            if line.startswith("YOUTUBE_LIKED_VIDEOS_API_KEY="):
                v = line.split("=", 1)[1].rstrip("\r\n")
                if len(v) >= 2 and v[0] == "'" and v[-1] == "'":
                    v = v[1:-1]
                return v
    sys.exit("YOUTUBE_LIKED_VIDEOS_API_KEY nao encontrada")


def call(method, path, body=None):
    rq = urllib.request.Request(
        BASE + path, method=method, headers={"X-API-Key": api_key(), "Content-Type": "application/json"},
        data=json.dumps(body, ensure_ascii=False).encode("utf-8") if body is not None else None,
    )
    try:
        return json.load(urllib.request.urlopen(rq, timeout=60))
    except urllib.error.HTTPError as e:
        return {"error": e.code, "body": e.read()[:200].decode("utf-8", "ignore")}


def load_state():
    if os.path.exists(STATE_F):
        return json.load(open(STATE_F, encoding="utf-8"))
    return {"items": {}, "shown": [], "last_sent_at": None}


def save_state(s):
    os.makedirs(STATE_DIR, exist_ok=True)
    json.dump(s, open(STATE_F, "w", encoding="utf-8"), ensure_ascii=False)


def parse_iso(s):
    if not s:
        return None
    s = s.replace("T", " ").rstrip("Z")
    try:
        return datetime.strptime(s[:19], "%Y-%m-%d %H:%M:%S").replace(tzinfo=timezone.utc)
    except ValueError:
        return None


def cmd_pending():
    vids = call("GET", "/api/videos")
    tips = call("GET", "/api/tips")
    covered = {v["id"] for t in tips for v in t["videos"]}
    out = [
        {"id": v["id"], "video_id": v["video_id"], "title": v["title"], "channel": v["channel"],
         "tags": v["tags"], "summary": v.get("summary"), "ts": v.get("transcript_summary")}
        for v in vids if v["id"] not in covered and not v.get("pending_enrichment")
    ]
    themes = [{"slug": t["slug"], "name": t["name"], "sections": (t["sections"] or "").split("\n")}
              for t in call("GET", "/api/themes")]
    print(json.dumps({"themes": themes, "videos": out}, ensure_ascii=False, indent=1))


def cmd_add_tips(path):
    body = json.load(open(path, encoding="utf-8"))
    body["replace"] = False
    print(json.dumps(call("POST", "/api/tips", body), ensure_ascii=False))


def cmd_load(path, slug, name, position):
    """Carga inicial de um tema (replace=true: apaga as dicas e tarefas desse tema antes)."""
    d = json.load(open(path, encoding="utf-8"))
    body = {"theme": slug, "name": name, "position": int(position), "sections": d["sections"],
            "tips": d["tips"], "replace": True}
    print(json.dumps(call("POST", "/api/tips", body), ensure_ascii=False))


def score(t):
    s = 0
    if t.get("task"):
        s += 2
    if t.get("agreement") == "concordam":
        s += 1
    s += min(len(t["videos"]), 4) * 0.5
    return s


def cmd_send():
    st = load_state()
    tips = call("GET", "/api/tips")
    tasks = call("GET", "/api/tasks?status=open")
    last = parse_iso(st.get("last_sent_at"))
    shown = set(st.get("shown", []))
    new = [t for t in tips if t["id"] not in shown and (last is None or (parse_iso(t["created_at"]) or last) >= last)]
    new.sort(key=score, reverse=True)
    new = new[:3]
    now = datetime.now(timezone.utc)
    tip_by_id = {t["id"]: t for t in tips}
    stale = []
    for k in tasks:
        since = parse_iso(k.get("status_changed_at")) or parse_iso(k.get("created_at"))
        if since and now - since >= timedelta(days=STALE_DAYS):
            stale.append((since, k))
    stale.sort(key=lambda x: x[0])
    stale = stale[:3]
    if not new and not stale:
        print("[SILENT]")
        return
    items, lines, n = {}, [], 1
    n_videos = len({v["id"] for t in tips for v in t["videos"]})
    lines.append("📚 *Os teus vídeos esta semana*")
    if new:
        lines.append("")
        lines.append(f"Os {len(new)} melhores insights novos ({n_videos} vídeos no arquivo):")
        for t in new:
            tag = " (já no backlog)" if t.get("task") else ""
            lines.append(f"{n}️⃣ *{t['title']}*{tag}\n{(t.get('how') or '').strip()}")
            items[str(n)] = {"kind": "tip", "id": t["id"]}
            n += 1
        lines.append("")
        lines.append("Responde com os números para criar tarefa (ex.: `1 e 3`).")
    if stale:
        lines.append("")
        lines.append("🔁 *Para testar* (abertas há mais de %d dias):" % STALE_DAYS)
        for since, k in stale:
            days = (now - since).days
            lines.append(f"{n}. {k['title']} ({days} dias)")
            items[str(n)] = {"kind": "task", "id": k["id"]}
            n += 1
        lines.append("")
        lines.append("Responde `testei N ok`, `testei N nok` ou `descartar N`.")
    st["items"] = items
    st["shown"] = sorted(shown | {t["id"] for t in new})
    st["last_sent_at"] = now.strftime("%Y-%m-%dT%H:%M:%SZ")
    save_state(st)
    print("\n".join(lines))


def cmd_apply(text):
    st = load_state()
    items = st.get("items", {})
    if not items:
        print("Não há digest ativo para responder.")
        return
    t = text.lower()
    out, done = [], set()

    def get(n):
        it = items.get(str(n))
        if not it:
            out.append(f"{n}: número não existe no último digest")
        return it

    for n, res in re.findall(r"test(?:ei|ado)\s+(\d+)\s+(ok|nok)", t):
        it = get(n)
        if it and it["kind"] == "task":
            r = call("PATCH", f"/api/tasks/{it['id']}", {"status": res})
            out.append(f"{n}: marcado como {'Testado ok' if res == 'ok' else 'Testado nok'}" if "error" not in r else f"{n}: erro {r}")
            done.add(n)
    for n in re.findall(r"descart\w*\s+(\d+)", t):
        it = get(n)
        if it and it["kind"] == "task":
            r = call("PATCH", f"/api/tasks/{it['id']}", {"status": "discarded"})
            out.append(f"{n}: descartado" if "error" not in r else f"{n}: erro {r}")
            done.add(n)
    rest = re.sub(r"test(?:ei|ado)\s+\d+\s+(?:ok|nok)|descart\w*\s+\d+", " ", t)
    for n in re.findall(r"\d+", rest):
        if n in done:
            continue
        it = get(n)
        if it and it["kind"] == "tip":
            r = call("POST", "/api/tasks", {"tip_id": it["id"], "source": "digest"})
            if r.get("error") == 409:
                out.append(f"{n}: já estava no backlog")
            elif "error" in r:
                out.append(f"{n}: erro {r}")
            else:
                out.append(f"{n}: tarefa criada no backlog")
        elif it:
            out.append(f"{n}: é uma tarefa; usa `testei {n} ok`, `testei {n} nok` ou `descartar {n}`")
    print("\n".join(out) or "Não percebi. Exemplos: `1 e 3`, `testei 4 ok`, `descartar 5`.")


if __name__ == "__main__":
    a = sys.argv[1:] or ["send"]
    if a[0] == "pending":
        cmd_pending()
    elif a[0] == "add-tips":
        cmd_add_tips(a[1])
    elif a[0] == "load":
        cmd_load(*a[1:5])
    elif a[0] == "send":
        cmd_send()
    elif a[0] == "apply":
        cmd_apply(" ".join(a[1:]))
    else:
        sys.exit(__doc__)

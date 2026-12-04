import json

VIDEOS = [
    {
        "thumb": "https://i.ytimg.com/vi/HhZdNYI4pJs/hqdefault.jpg",
        "title": "I Tried 100+ Github Repos for Claude. These 6 Are the Best",
        "channel": "Nate Herk | AI Automation",
        "liked": "2026-12-04",
        "tags": ["ai-tools", "claude-code", "open-source", "automation"],
        "summary": "Testou mais de 100 repositorios open-source feitos para o Claude e reduziu a 6 que realmente valem o tempo de instalar.",
        "comment": "",
    },
    {
        "thumb": "https://i.ytimg.com/vi/bkPkPmwCaU0/hqdefault.jpg",
        "title": "How Smart People Use AI in 2027 (9 Insane Use Cases)",
        "channel": "Riley Brown",
        "liked": "2026-12-03",
        "tags": ["ai-agents", "claude-ai", "ai-tools", "hardware"],
        "summary": "Nove formas pouco óbvias de usar IA no dia a dia, do hardware a agentes autonomos.",
        "comment": "Ver o caso 4 outra vez, parecia aplicavel ao backlog da Vodafone.",
    },
    {
        "thumb": "https://i.ytimg.com/vi/MG25xCTMUyE/hqdefault.jpg",
        "title": "Brutally Honest Advice for AI Agencies in 16 Mins",
        "channel": "Michele Torti",
        "liked": "2026-12-04",
        "tags": ["ai-agents", "marketing", "lead-generation"],
        "summary": "Conselhos diretos sobre o que funciona (e o que não) ao vender serviços de automação com IA.",
        "comment": "",
    },
]

CSS_VARIANTS = {
"A": dict(
    name="Terminal Dark",
    bg="#0a0a0b", surface="#15161a", surface2="#1b1d22", border="#26282e",
    text="#e8e9ec", text_dim="#8c8f98", accent="#3dd68c", accent_text="#06120b",
    font="ui-sans-serif, -apple-system, 'Segoe UI', sans-serif",
    mono="ui-monospace, 'SF Mono', 'Cascadia Mono', monospace",
    radius="10px", card_radius="14px",
),
"B": dict(
    name="Clean Light Minimal",
    bg="#f7f8fa", surface="#ffffff", surface2="#f0f1f4", border="#e3e5ea",
    text="#15171c", text_dim="#60636c", accent="#3151e0", accent_text="#ffffff",
    font="ui-sans-serif, -apple-system, 'Segoe UI', sans-serif",
    mono="ui-monospace, 'SF Mono', 'Cascadia Mono', monospace",
    radius="8px", card_radius="12px",
),
"C": dict(
    name="Cold Luxury Monochrome",
    bg="#000000", surface="#121212", surface2="#1a1a1a", border="#2e2e2e",
    text="#f2f2f2", text_dim="#9a9a9a", accent="#4fb3ff", accent_text="#001528",
    font="ui-sans-serif, -apple-system, 'Segoe UI', sans-serif",
    mono="ui-monospace, 'SF Mono', 'Cascadia Mono', monospace",
    radius="2px", card_radius="2px",
),
}

TEMPLATE = """<!doctype html>
<html lang="pt">
<head>
<meta charset="utf-8">
<title>Opção {key} — {name}</title>
<style>
  :root {{
    --bg: {bg}; --surface: {surface}; --surface2: {surface2}; --border: {border};
    --text: {text}; --text-dim: {text_dim}; --accent: {accent}; --accent-text: {accent_text};
    --radius: {radius}; --card-radius: {card_radius};
  }}
  * {{ box-sizing: border-box; }}
  body {{
    background: var(--bg); color: var(--text); font-family: {font};
    margin: 0; padding: 2.5rem 2rem 4rem;
  }}
  .wrap {{ max-width: 1100px; margin: 0 auto; }}
  .top {{ display: flex; align-items: baseline; justify-content: space-between; margin-bottom: 1.75rem; flex-wrap: wrap; gap: 0.75rem; }}
  h1 {{ font-size: 1.3rem; font-weight: 600; margin: 0; letter-spacing: -0.01em; }}
  .count {{ font-family: {mono}; font-size: 0.8rem; color: var(--text-dim); }}
  .filters {{ display: flex; gap: 0.6rem; margin-bottom: 1.75rem; flex-wrap: wrap; }}
  .filters input, .filters select {{
    background: var(--surface); border: 1px solid var(--border); color: var(--text);
    padding: 0.55rem 0.8rem; border-radius: var(--radius); font-size: 0.85rem; font-family: inherit;
  }}
  .filters input {{ flex: 1; min-width: 200px; }}
  .grid {{ display: grid; grid-template-columns: repeat(auto-fill, minmax(300px, 1fr)); gap: 1.1rem; }}
  .card {{
    background: var(--surface); border: 1px solid var(--border); border-radius: var(--card-radius);
    overflow: hidden; display: flex; flex-direction: column;
  }}
  .card img {{ width: 100%; aspect-ratio: 16/9; object-fit: cover; display: block; background: var(--surface2); }}
  .card-body {{ padding: 1.1rem 1.2rem 1.3rem; display: flex; flex-direction: column; gap: 0.55rem; }}
  .card h3 {{ font-size: 0.98rem; line-height: 1.35; margin: 0; font-weight: 600; }}
  .meta {{ font-family: {mono}; font-size: 0.72rem; color: var(--text-dim); }}
  .summary {{ font-size: 0.85rem; color: var(--text-dim); line-height: 1.5; margin: 0; }}
  .tags {{ display: flex; gap: 0.4rem; flex-wrap: wrap; }}
  .tags span {{
    font-family: {mono}; font-size: 0.68rem; padding: 0.18rem 0.55rem; border-radius: 999px;
    background: var(--surface2); color: var(--accent); border: 1px solid var(--border);
  }}
  textarea {{
    width: 100%; min-height: 2.6rem; background: var(--surface2); border: 1px solid var(--border);
    border-radius: var(--radius); color: var(--text); font-family: inherit; font-size: 0.82rem;
    padding: 0.5rem 0.65rem; resize: vertical; margin-top: 0.2rem;
  }}
  .save-row {{ display: flex; justify-content: flex-end; }}
  button {{
    background: var(--accent); color: var(--accent-text); border: none; border-radius: var(--radius);
    padding: 0.4rem 0.9rem; font-size: 0.78rem; font-weight: 600; cursor: pointer; font-family: inherit;
  }}
  .badge {{ display:inline-block; font-family:{mono}; font-size:0.68rem; color:var(--text-dim); margin-top:2.5rem; }}
</style>
</head>
<body>
  <div class="wrap">
    <div class="top">
      <h1>YouTube Liked Videos — AI related</h1>
      <span class="count">A mostrar 3 de 70 vídeos</span>
    </div>
    <div class="filters">
      <input type="text" placeholder="Pesquisar título, autor, resumo, tags ou comentário...">
      <select><option>Todas as tags</option></select>
      <select><option>Like mais recente</option></select>
    </div>
    <div class="grid">
      {cards}
    </div>
    <div class="badge">Opção {key} · {name}</div>
  </div>
</body>
</html>"""

CARD = """<div class="card">
  <img src="{thumb}">
  <div class="card-body">
    <h3>{title}</h3>
    <div class="meta">{channel} · gostaste a {liked}</div>
    <p class="summary">{summary}</p>
    <div class="tags">{tagspans}</div>
    <textarea placeholder="O teu comentário sobre este vídeo...">{comment}</textarea>
    <div class="save-row"><button>Guardar comentário</button></div>
  </div>
</div>"""

for key, tokens in CSS_VARIANTS.items():
    cards_html = "\n".join(
        CARD.format(
            thumb=v["thumb"], title=v["title"], channel=v["channel"], liked=v["liked"],
            summary=v["summary"], comment=v["comment"],
            tagspans="".join(f"<span>{t}</span>" for t in v["tags"]),
        ) for v in VIDEOS
    )
    html = TEMPLATE.format(key=key, cards=cards_html, **tokens)
    with open(f"option-{key}.html", "w", encoding="utf-8") as f:
        f.write(html)
print("done")

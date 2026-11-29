# Deploy

Esta app vive ao lado do eventos-app, lista-compras, job-search2048 e roadmap-fy28
no MESMO dominio PythonAnywhere (free tier = 1 WSGI por conta), via
`DispatcherMiddleware` partilhado. Ver o padrao exato (load_app_module,
module names unicos para nao colidir `app.py` no sys.modules) no WSGI atual
da conta — pedir ao utilizador para colar o ficheiro se precisares de o ver
outra vez; não está neste repo por conter API keys de outros apps.

## No lado do PythonAnywhere

1. `git clone` este repo para `/home/paulodiasfaria/youtube-liked-videos`.
2. `pip install -r requirements.txt` (ambiente da conta PythonAnywhere).
3. No WSGI file partilhado, acrescentar:

```python
youtube_home = '/home/paulodiasfaria/youtube-liked-videos'
os.environ['YT_DB_PATH'] = '/home/paulodiasfaria/youtube-liked-videos/youtube_videos.db'
os.environ['YT_API_KEY'] = '<gerar uma chave forte>'

youtube_module = load_app_module("youtube_app_module", youtube_home)

application = DispatcherMiddleware(eventos_module.app, {
    '/compras': compras_module.app,
    '/jobs2048': jobs_module.app,
    '/roadmap-fy28': roadmap_module.app,
    '/youtube-liked-videos-ai-related': youtube_module.app,
})
```

4. Reload na aba Web da PythonAnywhere.

## Cron (Hermes, não no PythonAnywhere)

Dois jobs Hermes (fora deste repo, geridos via `cronjob_manage`):

- **Import inicial** (correr uma vez manualmente): percorre TODO o histórico
  da playlist "Liked Videos" via YouTube Data API v3 (OAuth já autorizado),
  classifica cada vídeo por AI-related via LLM, e para os que passam:
  extrai transcrição (youtube-transcript-api ou equivalente), gera `summary`,
  `transcript_summary`, `tags` (reutilizando vocabulário de `GET /api/tags`)
  e `relevant_urls`, depois `POST /api/videos` (header `X-API-Key`).
  No fim, `POST /api/sync/state` com o timestamp mais recente processado.
- **Sincronização incremental** (diário): lê `GET /api/sync/state`, busca só
  os liked videos com `liked_at` posterior a esse cursor, aplica o mesmo
  pipeline, e no fim também trata `GET /api/videos/pending_links` (vídeos
  adicionados manualmente por link que ainda não foram enriquecidos).

Nenhum destes jobs corre no PythonAnywhere — a app lá só serve/edita dados.

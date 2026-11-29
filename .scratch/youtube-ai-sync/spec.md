# youtube-ai-sync — pipeline de sincronização e enriquecimento

Cron jobs do Hermes (fora deste repo, geridos via `cronjob_manage`) que
alimentam o arquivo de YouTube Liked Videos AI-related: buscam vídeos novos
da playlist "Liked Videos", classificam por LLM, resumem, extraem tags/URLs,
e fazem upsert na app Flask (ver `docs/deploy.md` e `scripts/fetch_liked_videos.py`).

## Jobs ativos

- **Sincronização YouTube Liked Videos AI** (`job_id b13c1a6a78c7`, diário às 10h) —
  faz o import inicial na primeira corrida (cursor vazio) e depois só os likes
  novos. Já correu uma vez (2026-11-29): 76 vistos, 30 gravados como AI-related.
- **Backfill transcrições YouTube Liked Videos AI** (`job_id 77d176a7c9ac`,
  única vez, 2026-11-30 09:00) — ver issue 01.

## Decisões-so-far

- O script `fetch_liked_videos.py` só pede transcrição em modo `--video-id`
  (um vídeo de cada vez) por defeito — pedir transcrição a muitos vídeos de
  seguida provoca bloqueio de IP da YouTube (`IpBlocked`), confirmado no
  import inicial.

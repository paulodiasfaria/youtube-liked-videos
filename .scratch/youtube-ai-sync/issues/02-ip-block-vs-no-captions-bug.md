Status: resolved

# Bug: transcript_summary confundia "bloqueio de IP" com "sem legendas"

O utilizador reportou que o vídeo `3PRJjNaqcdY` tem transcrição real no YouTube
mas aparecia sem `transcript_summary` no arquivo. Investigação confirmou que
`fetch_transcript_text()` apanhava qualquer exceção (incluindo `IpBlocked`)
com um `except Exception` genérico e devolvia sempre `""`, tornando
impossível distinguir "vídeo sem legendas" de "não conseguimos verificar
agora". O 2º backfill de transcrições (issue `youtube-ai-sync/01`) relatou
"55 confirmados sem legendas" — essa conclusão estava errada para pelo menos
este caso, e possivelmente outros.

## Correção aplicada

- `scripts/fetch_liked_videos.py`: `fetch_transcript_text` agora devolve
  `{"text": ..., "blocked": bool}`, distinguindo `TranscriptsDisabled`/
  `NoTranscriptFound`/`VideoUnavailable` (confirmado sem legendas) de
  `IpBlocked`/`RequestBlocked`/qualquer erro desconhecido (bloqueio/indeterminado).
- Novo marcador de sentinela `[SEM_LEGENDAS_YOUTUBE]` em `transcript_summary`
  para "confirmado sem legendas" — nunca escrito quando `transcript_blocked=true`.
  Ver ADR-0004 e GLOSSARY.md.
- Template esconde a secção de transcrição tanto para vazio como para o marcador.
- Job cron `68146bf180d5` ("Backfill transcrições... 3 - deteção correta de
  bloqueio") passou a ser **recorrente diário**, auto-limitado: testa um vídeo
  de controlo primeiro, para com `[SILENT]` se ainda bloqueado, senão
  reprocessa só os vídeos ainda por determinar (nem vazio nem marcador nem
  texto real), aplicando o marcador aos confirmados e preenchendo os que
  afinal tinham transcrição real. Corre até zerar a lista por determinar.
- Job diário principal (`b13c1a6a78c7`) também atualizado para nunca mais
  cometer o mesmo erro em vídeos novos.

## Comments

**2026-12-05**: corrigido e deployado. O catch-up dos ~55 vídeos antigos
fica a cargo do job recorrente `68146bf180d5` nos próximos dias (sujeito ao
IP não estar bloqueado quando corre).

Status: ready-for-agent

# Backfill de transcript_summary nos 30 vídeos do import inicial

O import inicial (2026-11-29, job `b13c1a6a78c7`) gravou 30 vídeos AI-related
mas todos com `transcript_summary` vazio, porque pediu transcrição a 76
vídeos de seguida e a YouTube bloqueou temporariamente o IP (`IpBlocked`,
confirmado manualmente).

## O que fazer

Já agendado: cron job único "Backfill transcrições YouTube Liked Videos AI"
(`job_id 77d176a7c9ac`) corre 2026-11-30 às 09:00 — lista os vídeos com
`transcript_summary` vazio, pede a transcrição um a um com ≥8s de pausa
entre cada, escreve o resumo e faz `PATCH`. Para imediatamente se voltar a
ver `IpBlocked` em vez de insistir nos restantes.

Esta issue existe para rastrear se essa corrida resolveu tudo ou se ainda
sobraram vídeos sem transcrição (por bloqueio persistente ou por não terem
legendas reais) — confirmar o resultado do job e, se sobrar algo, decidir
se se tenta outra vez mais tarde ou se se aceita ficar vazio permanentemente
(GLOSSARY.md já permite `transcript_summary` vazio como estado válido).

## Comments

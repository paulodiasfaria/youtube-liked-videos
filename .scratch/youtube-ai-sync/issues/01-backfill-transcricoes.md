Status: resolved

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

**2026-11-30**: 1ª tentativa (`77d176a7c9ac`) falhou — IP ainda bloqueado.

**2026-12-04**: descoberto que a correção nunca foi aplicada ao job diário
(`b13c1a6a78c7`), que continuou a gravar vídeos novos sem transcrição desde
30/11 — o total subiu de 30 para 70 vídeos sem `transcript_summary`. Corrigi
o prompt do job diário (busca transcrição por vídeo, com pausa, depois da
classificação) e corri um 2º backfill (`3c58620d0ba4`) sobre os 70: **15
corrigidos** (tinham transcrição real), **55 ficam vazios permanentemente**
(sem legendas reais no YouTube — estado válido conforme GLOSSARY.md). Sem
bloqueio de IP desta vez. Fechado.

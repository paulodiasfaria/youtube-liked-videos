Status: resolved

# Incluir campo de comentário pessoal

Falta um campo de notas/comentário do próprio utilizador em cada vídeo —
diferente de `summary`/`transcript_summary` (gerados por LLM) e de `tags`
(sugeridas por LLM, editáveis): este seria **sempre** escrito pelo
utilizador, nunca pelo cron/LLM.

## Precisa de decisão do utilizador antes de implementar

- Nome do campo: `comment`? `notas`? (só para consistência com o resto do
  GLOSSARY.md, que está em português — sugiro `comentario`)
- Edição: um `<textarea>` sempre visível no card com botão "Guardar", ou
  um modo de edição tipo clicar para abrir? (Eventos da Vida não tem
  precedente direto para isto — os campos editáveis de lá são via rota
  PATCH disparada por formulário, não inline)
- Aparece na pesquisa de texto livre (`q`) tal como summary/tags, ou fica
  fora da pesquisa?

## Esboço de implementação (uma vez decidido)

- Nova coluna `comment TEXT` em `schema.sql` (migração simples: SQLite
  aceita `ALTER TABLE videos ADD COLUMN comment TEXT` sem perder dados).
- Novo campo em `VIDEO_WRITABLE_FIELDS` (`app.py`) e no `PATCH /api/videos/<id>`
  existente (já suporta qualquer campo da lista, não precisa de rota nova).
- `<textarea>` + pequeno form POST/PATCH no template.

## Comments

**2026-12-04**: resolvido — nome `comments`, max 1000 chars, opção A (textarea
sempre visível + botão Guardar), entra na pesquisa `q`. Implementado,
testado localmente (persistência + pesquisa com acentuação) e commitado
(`bab1865`). Falta só deploy no PythonAnywhere (`git pull` + reload).

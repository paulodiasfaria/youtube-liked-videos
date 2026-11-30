Status: ready-for-agent

# 1º filtro (pesquisa de texto) incluir também o nome do autor/canal

Em `app.py:dashboard`, a cláusula de pesquisa (`q`) atualmente cobre
`title`, `summary`, `transcript_summary`, `tags` — falta `channel`.

## O que fazer

Estender o `WHERE` em `dashboard()`:
```
sql += " AND (title LIKE ? OR summary LIKE ? OR transcript_summary LIKE ? OR tags LIKE ? OR channel LIKE ?)"
```
e acrescentar mais um `like` aos `params`. Não precisa de UI nova — a caixa
de pesquisa já existe, só passa a encontrar também por nome de canal (ex.
pesquisar "Skill Leap AI" devolve os vídeos desse canal mesmo que o termo
não apareça no título).

## Comments

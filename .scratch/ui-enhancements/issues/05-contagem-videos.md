Status: ready-for-agent

# Incluir contagem de vídeos na listagem

A lista atual não mostra quantos vídeos correspondem ao filtro atual nem o
total do arquivo.

## O que fazer

Em `templates/index.html`, acrescentar uma linha tipo "A mostrar N vídeos"
(N = `videos|length`, já disponível no template) perto do formulário de
filtros ou no topo da lista. Se fizer sentido mostrar também o total sem
filtro, `app.py:dashboard` precisa de uma segunda query `SELECT COUNT(*)
FROM videos WHERE pending_enrichment = 0` sem os filtros de `q`/`tag`, e
passar esse total ao template (ex. "A mostrar 12 de 30 vídeos").

## Comments

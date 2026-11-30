# ui-enhancements — melhorias de interface pedidas pelo utilizador (2026-11-29)

Cinco pedidos de UI/UX para a lista de vídeos (`templates/index.html` +
`app.py` dashboard route). Cada um é uma issue separada porque são
independentes entre si — nenhum bloqueia os outros.

## Issues

- `01-design-grafico.md` — needs-info (falta direção visual do utilizador)
- `02-imagem-no-card.md` — ready-for-agent
- `03-campo-comentario.md` — needs-info (falta confirmar forma de edição)
- `04-filtro-por-autor.md` — ready-for-agent
- `05-contagem-videos.md` — ready-for-agent

## Decisões-so-far

- `thumbnail_url` já existe no schema e é devolvido pela API (`row_to_dict`),
  mas nunca foi renderizado no template — issue 02 é "só" UI, sem alterar
  schema/API.
- A pesquisa atual (`q`) já cobre title/summary/transcript_summary/tags em
  `app.py:dashboard` — issue 04 estende essa mesma cláusula SQL para
  `channel`, não precisa de UI nova (a caixa de pesquisa já existe).

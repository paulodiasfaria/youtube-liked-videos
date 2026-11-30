Status: ready-for-agent

# Incluir imagem do vídeo no card

`thumbnail_url` já existe no schema (`schema.sql`) e já é devolvido pela API
(`row_to_dict` em `app.py`), mas o template `templates/index.html` nunca
renderiza um `<img>` — o card é só texto.

## O que fazer

Em `templates/index.html`, dentro do bloco `.video` de cada card, adicionar
`<img src="{{ v.thumbnail_url }}">` (com fallback/placeholder quando vier
vazio — alguns dos 30 vídeos do import inicial podem não ter thumbnail se o
vídeo foi apagado/privado desde o like) antes ou ao lado do título. Ajustar
o CSS `.video` para layout em linha (imagem à esquerda, texto à direita) em
vez do bloco atual totalmente vertical.

Não precisa de alterações a `app.py` nem ao schema — o dado já existe.

## Comments

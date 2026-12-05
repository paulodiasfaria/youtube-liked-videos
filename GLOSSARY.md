# YouTube Liked Videos (AI-related)

Arquivo pessoal e consultável dos vídeos do YouTube que o utilizador marcou como "like" e que são sobre temas de AI, enriquecidos com resumos, transcrição e tags geradas por LLM.

## Language

**Liked Video**:
Um vídeo do YouTube que o utilizador marcou como "gosto" (like). Fonte de verdade é a playlist especial "Liked Videos" da conta do utilizador, obtida via YouTube Data API v3.

**AI-related Video**:
Um **Liked Video** classificado pelo LLM, no Import Inicial ou na Sincronização Incremental, como sendo sobre temas de inteligência artificial. Só os vídeos classificados como tal entram no arquivo — os restantes Liked Videos nunca são guardados.
_Avoid_: Vídeo relevante, vídeo filtrado.

**Import Inicial**:
A operação única que percorre TODO o histórico da playlist "Liked Videos" da conta, classifica cada **Liked Video** quanto a ser **AI-related Video**, e só para os que passam o filtro gera Resumo, Resumo de Transcrição, Tags e URLs Relevantes.

**Sincronização Incremental**:
A operação recorrente (cron diário) que verifica apenas os **Liked Videos** adicionados desde a última execução (não repete o histórico todo) e aplica o mesmo processo de classificação/enriquecimento do **Import Inicial** aos vídeos novos.

**Resumo**:
Um resumo geral e curto de um **AI-related Video**, gerado por LLM a partir do título e da descrição do vídeo (não da transcrição), sempre em português de Portugal (PT-PT), como texto corrido (sem bullets). Editável manualmente.

**Resumo de Transcrição**:
Um resumo gerado por LLM a partir da transcrição/legendas de um **AI-related Video**, mais detalhado que o **Resumo** porque cobre o que é efetivamente dito no vídeo. Sempre em português de Portugal (PT-PT) e formatado como lista de bullets (uma ideia por linha, nunca parágrafo corrido). Tem 3 estados possíveis: vazio/nulo (ainda não verificado, ou a última tentativa foi bloqueada pelo YouTube — ver **Bloqueio de IP**), o marcador exato `[SEM_LEGENDAS_YOUTUBE]` (confirmado: este vídeo não tem legendas reais), ou texto real em bullets. A UI esconde a secção de transcrição tanto para vazio como para o marcador. Editável manualmente.
_Avoid_: Resumo do vídeo (ambíguo com **Resumo**).

**Bloqueio de IP**:
Estado transitório em que o YouTube bloqueia pedidos de transcrição (via `youtube_transcript_api`) vindos do IP do utilizador, por excesso de pedidos recentes. Não é um facto sobre o vídeo — um vídeo com transcrição real pode aparecer "sem transcrição" só porque o pedido coincidiu com um bloqueio. `scripts/fetch_liked_videos.py` devolve um campo `transcript_blocked` para distinguir isto de **ausência confirmada de legendas**; nenhum processo deve escrever o marcador `[SEM_LEGENDAS_YOUTUBE]` quando `transcript_blocked` for verdadeiro.

**Tags**:
Um campo de texto livre associado a um **AI-related Video**, sugerido pelo LLM no momento da classificação/enriquecimento e editável pelo utilizador. Execuções futuras do LLM tentam reutilizar o vocabulário de Tags já existente no arquivo antes de inventar tags novas, para manter consistência.
_Avoid_: Categorias, labels (o campo é texto livre, não uma taxonomia fixa).

**URLs Relevantes**:
Links (ex. repositório GitHub, paper, artigo, site de produto) extraídos por LLM da descrição ou da transcrição de um **AI-related Video**. Não inclui o link do próprio vídeo ou do canal, que são sempre derivados do ID do vídeo.

**Adição Manual por Link**:
A via alternativa ao **Import Inicial**/**Sincronização Incremental** para entrar um vídeo no arquivo: o utilizador cola o URL de um **Liked Video** que o LLM não classificou como **AI-related Video** (falso negativo), e o mesmo processo de enriquecimento é aplicado a esse vídeo específico.

**Comentário**:
Campo de texto livre (máx. 1000 caracteres) associado a um **AI-related Video**, escrito sempre pelo utilizador — nunca pelo LLM ou pelo cron de sincronização. Editável diretamente na interface (textarea sempre visível no card). Entra na pesquisa de texto livre junto com título, resumo e tags.
_Avoid_: Notas (usar sempre "Comentário" para consistência com o campo `comments`).

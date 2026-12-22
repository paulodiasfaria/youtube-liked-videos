TAREFA: gerar um "playbook" de dicas a partir de resumos de vídeos de YouTube sobre IA.

ENTRADA: ficheiro JSON em C:/Users/diasfariap/AppData/Local/hermes/cache/scratch/yt_videos22.json, uma lista de vídeos. Cada vídeo tem: id (número da app), video_id, title, channel, tags, theme, summary, ts (resumo da transcrição, bullets) e liked_at. Usa APENAS os vídeos cujo campo theme é igual ao tema que te foi atribuído. Lê o ficheiro com Python (python do Hermes: C:/Users/diasfariap/AppData/Local/hermes/tools/python-3.14.7+20260901-win32-x64/python.exe) e vê todos os vídeos desse tema, um a um, sem saltar nenhum.

SAÍDA: escreve um ficheiro JSON UTF-8 em C:/Users/diasfariap/AppData/Local/hermes/cache/scratch/yt_tips_<tema>_22.json, onde <tema> é o slug do tema. Estrutura (objeto com duas chaves):
- "sections": lista de nomes de secções, pela ordem em que devem aparecer (4 a 8 secções temáticas, nomes curtos em PT-PT, por exemplo "Poupar tokens", "Plugins", "MCPs", "Skills").
- "tips": lista de dicas. Cada dica é um objeto com os campos:
  - "section": uma das secções acima.
  - "title": a dica em frase imperativa, PT-PT, até 90 caracteres, específica (nomes de ferramentas/comandos reais), por exemplo "Medir o consumo com /usage e /context".
  - "how": 1 a 3 frases PT-PT com o como fazer, concreto e verificável; incluir números/comandos que os vídeos dão. Não inventes nada que não esteja nos resumos.
  - "videos": lista dos ids numéricos (campo id) dos vídeos que sustentam esta dica. Se vários vídeos dizem a mesma coisa, é UMA só dica com todos os ids. É assim que se eliminam repetições.
  - "agreement": "concordam" se 2 ou mais vídeos dizem o mesmo, "divergem" se dizem coisas diferentes ou com números contraditórios, ou null se só 1 vídeo.
  - "note": null ou uma frase curta quando há divergência ou um aviso (custo, só para apps próprias, beta, etc.).
  - "task": null se a dica é só conhecimento; caso seja algo testável na prática, um objeto com "title" (ação concreta em PT-PT, começando por verbo, até 80 caracteres, por exemplo "Testar Context7 MCP na app Metas"), "steps" (lista de 2 a 4 passos curtos) e "apps" (lista com zero ou mais de: Metas, Job Search, Eventos, Lista de Compras, Hermes, YouTube App, Padel, Roadmap, que apps do Paulo poderiam beneficiar).

CONTEXTO DO PAULO (para as tarefas): usa o Claude Code e o Hermes Agent; tem apps Flask pessoais (Metas, Job Search, Eventos da Vida, Lista de Compras, YouTube Liked Videos, Roadmap), no Windows, com WhatsApp. Prefere tarefas pequenas e experimentáveis numa tarde.

REGRAS DE QUALIDADE:
- Cada vídeo do tema deve aparecer em pelo menos uma dica, exceto se for puro entretenimento/sem conteúdo aproveitável (nesse caso lista-o no campo "unused" da raiz, com id e uma razão curta).
- Funde dicas repetidas entre vídeos. Prefere 40 a 80 dicas boas a muitas fracas. Não cries dicas genéricas ("usa IA para produtividade").
- Escreve tudo em PT-PT. Mantém nomes de ferramentas em inglês.
- Não cries tarefas para tudo: só as que são realmente experimentáveis. Espera-se que cerca de metade das dicas tenha tarefa.
- No fim, valida: o JSON abre com json.load, todos os ids em "videos" existem no tema, todas as secções usadas existem em "sections". Imprime a contagem de dicas, tarefas e vídeos usados/não usados.

RESPOSTA FINAL: só o caminho do ficheiro e as contagens.

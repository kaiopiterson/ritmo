# Ritmo — conteúdo da apresentação

Referência: 22/11/2026. Fonte editável: `slides.json`.

## 01 — Um próximo passo. No seu ritmo.

Organização para começar, pausar e retomar.

Notas de revisão: Apresentação de produto e comunicação do Ritmo. Base: código e documentação do repositório kaiopiterson/ritmo, estado de 22/11/2026. Material editável; adaptar as últimas páginas de uso interno antes de divulgação pública.

## 02 — O propósito do Ritmo

Transformar intenções em ações que cabem no dia.

Ajudar quem encontra dificuldade para começar ou retomar, com foco especial na organização para pessoas com TDAH.

Poucas escolhas por vez, uma próxima ação visível e um caminho simples de volta.

Descanso e continuidade fazem parte da experiência.

Notas de revisão: Posicionamento informado pelo responsável do produto. Não há alegação de eficácia clínica ou substituição de acompanhamento profissional.

## 03 — Uma possibilidade pode ganhar um caminho

A pessoa decide o nível de compromisso.

Ideia: uma possibilidade guardada, sem prazo ou obrigação.

Projeto: um resultado assumido, com início, prazo e marcos.

Próxima ação: o que dá para fazer agora para avançar.

Foco e pausa: dedicar tempo, recuperar e retomar por escolha.

Notas de revisão: Fontes internas: docs/ideias-marcos-avancos.md, docs/projetos-e-continuidade.md e docs/foco-em-blocos.md.

## 04 — Meu dia

Escolher um próximo passo possível.

Reúne atividades, agenda, foco e pausa.

A IA considera o momento e a recuperação antes de sugerir uma ação.

Mensagem da área: Seu dia, com intenção.

Notas de revisão: Tela real de demonstração com dados sintéticos. Catálogo: backend/app/assistant_surfaces.py, perfil overview.

## 05 — Minhas ideias

Espaço para possibilidades.

Guardar e explorar sem transformar tudo em compromisso.

A IA conversa sobre o que a pessoa escrever; ideias guardadas e anotações ficam fora do contexto enviado.

Assumir um projeto continua sendo uma escolha explícita.

Notas de revisão: Catálogo: perfil ideas. O servidor impede propostas de registro nesta área, mesmo se o modelo tentar retorná-las. Fontes: docs/ideias-marcos-avancos.md.

## 06 — Meus projetos

Um próximo passo possível.

Resultado esperado, datas, marcos e histórico de avanços.

A IA acompanha o projeto aberto e ajuda a definir a próxima ação.

Novas atividades só são vinculadas depois de revisar e confirmar.

Notas de revisão: Catálogo: perfil projects. Conversa e rascunho separados por projeto selecionado. Tempo dedicado não determina percentual de entrega.

## 07 — Minhas rotinas

Agrupar o que faz sentido fazer junto.

Rotinas dão contexto às atividades e ajudam a retomá-las.

A pessoa pode escolher uma rotina como contexto da conversa com a IA.

Hoje, rotina significa agrupamento: não há repetição automática diária ou semanal.

Notas de revisão: Catálogo: perfil routines. Limite atual explícito para evitar divulgar recorrência que ainda não existe.

## 08 — Categorias

Cada coisa em seu lugar.

Organizam áreas da vida com nomes claros e poucas divisões úteis.

A IA sugere agrupamentos e explica as diferenças entre categoria, rotina e projeto.

Nesta área, a conversa não cria atividades nem compromissos.

Notas de revisão: Catálogo: perfil categories. Cadastro e edição de categorias são controles manuais da aplicação.

## 09 — Meu progresso

Observar para retomar, sem cobranças.

Prazo transcorrido: quanto do calendário já passou.

Tempo dedicado: o que foi registrado em sessões de foco.

Entregas: o que foi verificado nos marcos definidos.

A IA ajuda a interpretar esses registros sem julgar a pessoa.

Notas de revisão: Catálogo: perfil history. Progresso de entregas deriva de marcos, nunca de minutos de foco. Sem marcos, o percentual não é estimado.

## 10 — Conversa a dois

Um espaço para escutar.

Turnos configuráveis, com início e retomada explícitos.

Gravação e transcrição dependem de autorização dos dois participantes.

Áudio e texto são processados localmente; o módulo fica separado da IA de organização.

Notas de revisão: Limites atuais: captura por até dez minutos, áudio sete dias e texto trinta dias, falantes identificados manualmente. Não há resumo por IA, diagnóstico ou compartilhamento automático. Fontes: docs/gravacao-transcricao-local.md.

## 11 — A IA acompanha o lugar da conversa

O mesmo aplicativo, com objetivos diferentes por área.

Área | Papel da IA | Registrar?

Meu dia | Escolher uma ação possível | Após confirmar

Ideias | Explorar sem compromisso | Não

Projetos | Próximo passo do projeto aberto | Após confirmar

Rotinas | Simplificar e agrupar atividades | Após confirmar

Categorias | Esclarecer nomes e agrupamentos | Não

Progresso | Interpretar os registros | Não

Conversa a dois | Controles próprios; fora da IA externa | Não se aplica

Notas de revisão: Históricos separados por área e, quando selecionados, por projeto/rotina. Conteúdo de outras contas nunca entra no contexto. Política central: backend/app/assistant_surfaces.py.

## 12 — Duas horas, um bloco de cada vez

4 blocos de 30 minutos, com pausas de pelo menos 5.

A atividade mantém 120 minutos de dedicação planejada.

A agenda reserva 140 minutos, incluindo a recuperação final.

Depois de pausar: respire, descanse e beba água.

O próximo foco começa quando a pessoa clicar.

Notas de revisão: 30 + 5 + 30 + 5 + 30 + 5 + 30 + 5 = 140 minutos. O último trabalho termina em 135 minutos; há cinco de recuperação final. Tempo dedicado não conclui a atividade automaticamente.

## 13 — Da conversa ao registro

A IA prepara. A pessoa revisa e confirma.

Descrever uma atividade ou rotina concreta no chat.

Revisar nome, duração total, pausas, prioridade e horário opcional.

Confirmar para salvar ou descartar para deixar como está.

O rascunho fica disponível por dez minutos; a confirmação não pode duplicar o mesmo registro.

Notas de revisão: Até oito atividades por proposta. Escrever sim no chat não confirma. Registro e revisão não iniciam o timer. Fonte: docs/registro-pela-ia.md.

## 14 — A pessoa mantém o controle

A interface acompanha; não arrasta a leitura.

Sincronizações e respostas não rolam a página automaticamente.

O chat tem um comando explícito para ver as últimas mensagens.

Começar foco e abrir microfone dependem de ações claras.

Cada área explica o contexto usado e seus limites de privacidade.

Notas de revisão: Ações explícitas de voltar a uma tela podem navegar ao seu início. Material para comunicação de produto: não afirmar que o sistema impede o fechamento do aplicativo.

## 15 — Mensagens para divulgação

Convites simples, ligados ao que o produto entrega.

Apresentação: Ritmo ajuda a transformar intenções em próximos passos, com foco, pausas e espaço para retomar.

Post curto: Não precisa resolver tudo hoje. Escolha uma ação possível, faça uma pausa e volte no seu ritmo.

Demonstração: Conte o que quer fazer. Revise a proposta da IA. Confirme o registro e comece por um bloco.

Notas de revisão: Textos sugeridos para futuras campanhas; não foram publicados. Evitar promessas de tratamento, cura, produtividade garantida, IA ilimitada ou notificações infalíveis com app fechado.

## 16 — Tom de voz e critérios de revisão

Clareza, serenidade e autonomia.

Usar verbos concretos: guardar, escolher, começar, pausar, retomar e confirmar.

Falar de um próximo passo, respeitando tempo disponível e descanso.

Apresentar possibilidades sem transformar dúvida em obrigação.

Conferir se cada texto explica o lugar, a ação e o que acontecerá depois.

Notas de revisão: Guia editorial para menus, mensagens da IA e peças futuras. Incluir revisão humana antes de divulgação. Fonte de copy da interface: catálogo de áreas do assistente e docs/contextos-e-comunicacao.md.

## 17 — Estado atual e limites

Base funcional para uso e evolução incremental.

Web responsiva e PWA; Android nativo ainda não entregue.

Next.js, FastAPI, PostgreSQL e Docker Compose, com acesso HTTPS.

Groq no assistente de organização; Whisper.cpp local na conversa a dois.

Sem push garantido com app fechado, diarização automática ou resumo externo de conversas.

Notas de revisão: Página de uso interno; remover ou adaptar em divulgação ao público final. Serviços gratuitos têm limites; não prometer uso ilimitado. Fonte: docs/estado-atual.md.

## 18 — Próximas decisões de produto

Evoluir pelo que facilita começar e voltar.

Validar a linguagem dos menus e a utilidade das sugestões por área.

Observar se as pessoas entendem ideia, projeto, rotina e categoria.

Priorizar recorrência, lembretes em segundo plano e Android conforme uso real.

Revisar este material a cada entrega, preservando as diferenças entre presente e futuro.

Notas de revisão: Prioridades propostas, sem prazo de entrega assumido. Material editável para discussão. Acesso atual: https://ritmo.cortexlab.software. Repositório privado: kaiopiterson/ritmo.

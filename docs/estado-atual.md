# Estado atual do Ritmo

Confirmação MCP no chat: preparada nesta entrega para cadastros de rotinas e atividades e para edições de atividades e nomes de rotinas. Propostas exigem revisão e confirmação explícita; teste real e publicação devem ser verificados separadamente. O formulário do Ritmo passa a avisar quando todas as atividades de uma proposta foram retiradas.

Conector MCP: correção preparada para a página de consentimento OAuth. A política `same-origin` permite ao navegador enviar a origem no formulário, sem divulgar a URL de autorização a outros sites. A validação da origem, da sessão e do nonce permanece obrigatória. A publicação e o teste de conexão real dependem da conclusão desta entrega.

Referência: 08/12/2026. Acesso: https://ritmo.cortexlab.software. Repositório: https://github.com/kaiopiterson/ritmo.

Planejamento do dia integrado ao web no PR #25 e ao Android no PR #10, publicado no ambiente pela revisão `8b21a8ab55920933ba3d7a4f9dd205af82d8e778`. A migração aditiva 15 foi aplicada; API e web estão saudáveis. Ensaio em cópia isolada confirmou migração repetida sem alteração dos registros existentes. Validação em emulador, aparelho físico e TalkBack permanece pendente. [Regras, compatibilidade, testes e roteiro de usabilidade](planejamento-do-dia.md).

Organizador pessoal publicado em 08/12/2026: “Estou travado”, “Fui interrompido” com ponto de retomada, “Retomar daqui” e revisão semanal opcional em Meu progresso, sem IA, timer ou lembretes obrigatórios. PR #22, revisão de origem do recurso `b4ae8b9804d2acfcc3451f5e76e109b2989f4473`. Consulte `/api/version` e `/version` para as revisões executadas atualmente. Migração aditiva 14 aplicada. [Escopo, definições, verificação e privacidade](organizador-pessoal.md).

Autenticação Google integrada no PR #9, commit `9602b74`, e publicada em API/web. Cadastro, login por identidade Google verificada e vínculo explícito para contas existentes estão disponíveis quando o cliente OAuth privado está configurado. A migração aditiva 13 está aplicada. CI aprovou 305 testes de backend e 40 de navegador, Ruff, TypeScript e build. A primeira autenticação real deve ser validada no navegador com uma conta Google permitida na tela de consentimento. [Configuração, fluxo de contas e privacidade](acesso-google.md) · [Atualização manual pelo GitHub](atualizacao-manual.md).

O APK Android 1.6.0 (código 9) foi compilado da `main` Android `7420415f3c95b170b22f7cc5eda093a42eee0f92` e publicado no menu **Baixar app Android**. O download HTTPS foi conferido com SHA-256 `2fd91f29388fa7fe014914f6c81608afa96c223f2beac322f1d0e8cea08e442f`; pacote e certificado permanente foram validados. A validação em aparelho físico permanece pendente. Login Google nativo segue dependendo de `GOOGLE_ANDROID_CLIENT_ID`; acesso por senha funciona. [Instalação, checksum, Google Android e limites](android-apk.md) · [Preparar OAuth Android](acesso-google.md).

Conferência que motivou a entrega de alinhamento: PR #6 integrado na main em `cf39777`, com árvore idêntica à fonte `e5807fc` já publicada. API/web saudáveis, migração 12 e arquivos Python da API conferidos. Conector já aplicado em `2026.11.1`; o ajuste local de Compose foi preservado. A identificação de build e a auditoria permitem verificar o estado efetivo das imagens nas próximas publicações, sem depender deste retrato histórico. [Consulta atual, estado confirmado e limites](alinhamento-de-versoes.md).

Revisão de UX: próxima atividade visível antes de iniciar, escolha local sem mudar agenda, métricas em segundo plano, retomada contextual de projeto/conversa, estados vazios específicos e recuperação de sincronização preservando formulários. Reduzida a repetição do assistente e incluída a próxima ação nos cards de projeto. [Decisões, critérios e limites da revisão](revisao-ux.md).

Criação de atividade dentro do projeto publicada e integrada: vínculo atômico e opção explícita de próxima ação, reutilizando o formulário e o plano de foco/pausa. Proteção contra repetição após perda de resposta, conflito entre dispositivos e acesso entre contas. Migração aditiva 12 aplicada; validação remota com 269 testes de backend e 38 de navegador. [Escopo, testes e implantação](atividades-no-projeto.md).

Lembretes/timer já integrados: escolha por conta no aparelho, push opcional, título com contagem, mini-timer onde suportado, encerramento com seis segundos para Desfazer e falso início inferior a dois minutos sem impor pausa. Migração 11 e configuração VAPID privada preservada. CI da entrega aprovado com 260 testes de backend e 32 de navegador; recebimento de push em dispositivo físico depende de validação específica. [Operação e limites](lembretes-e-timer.md).

Uso no celular: menu com nomes e propósitos das sete áreas, conteúdo em toda a largura e instalação nos controles da conta/tela de acesso, sem botão flutuante. Áreas de toque de 44 × 44, dicas de teclado/preenchimento automático e confirmações com foco seguro e cancelamento. Os fluxos permanecem no CI com base temporária e IA simulada. Validação física com TalkBack e notificações continua separada da emulação. [Detalhes e limites](uso-no-celular.md).

Revisão complementar: limitação de login por e-mail normalizado e assistente por conta, tetos globais deliberados para proteção, um worker explícito e CI de correção/build. 235 testes Windows/Linux aprovados. Sem nova migração; proposta de isolamento de rede separada e não aplicada. [Escopo, divergências da análise e backlog](analise/resposta-codex.md).

## Funcionalidades entregues

- Contas autenticadas, separação de dados, categorias, rotinas, atividades, planejamento e lembretes na experiência web/PWA.
- Ideias sem compromisso; projetos com resultado, início/prazo, próxima ação, marcos e histórico manual de avanços. Prazo transcorrido, tempo dedicado e percentual de entregas são independentes. Marcos concluídos sobre marcos definidos determinam o percentual; tempo de foco não altera esse cálculo.
- Foco em blocos de até 30 minutos, pausas mínimas de cinco, retomada explícita e recuperação persistida. Atividade de duas horas mantém 120 minutos de dedicação e reserva 140 minutos de calendário com a recuperação final. Cadastro não inicia atividade.
- Assistente de organização pela Groq, contexto/histórico/propostas por menu e por projeto/rotina selecionados. Registro revisável com confirmação, expiração, proteção contra duplicação e vínculos ao projeto confirmado.
- Rolagem sob controle da pessoa: atualização de dados e resposta da IA não deslocam a página; botão explícito mostra o fim do chat.
- Conversa a dois separada: convites, vínculo, autorização bilateral, turnos, início/pausa/retomada de timer e captura juntos por ação explícita. Whisper.cpp/base local produz transcrição provisória e final; há correção e identificação manual dos falantes, revisão e exclusão para as duas contas.
- Áudio criptografado com retenção de sete dias; texto por trinta dias. Limite de dez minutos por captura. Os conteúdos da conversa a dois não são enviados à IA externa de organização.

## Base técnica e preservação

Next.js/TypeScript, FastAPI/Python, PostgreSQL 17 e Docker Compose isolado. PostgreSQL sem porta pública. Acesso HTTPS pelo túnel existente, sem mudança nesta entrega. Variáveis e chaves permanecem fora do repositório.

Schema 10 acrescenta `AssistantMessage.surface` e índice; mensagens antigas permanecem em Meu dia. Propostas anteriores continuam compatíveis. A migração não reescreve tarefas, horários, dedicação, marcos ou conteúdo antigo. Backup privado pré-atualização e migração repetida de uma cópia PostgreSQL preservaram contagens e hashes das colunas anteriores. O dump de operação exclui os conteúdos sensíveis de áudio/transcrição conforme a política existente; não é backup integral dessas conversas.

## Verificação desta entrega

228 testes aprovados no Windows e no Linux. Build/TypeScript aprovados. QA em navegador com dados sintéticos verificou estabilidade de rolagem durante sincronização, comando explícito do chat, troca de menu com resposta pendente, contexto da rotina e criação confirmada vinculada ao projeto. Duas chamadas reais à Groq usaram somente dados sintéticos. PostgreSQL temporário verificou migração e concorrência de acesso, armazenamento e confirmação de registro. Apresentação de 18 slides exportada, validada e inspecionada visualmente.

Atualização publicada em 22/11/2026 somente nos serviços API/web do Ritmo. Conferência pública HTTPS aprovou os sete perfis de área, privacidade do contexto de Ideias, proteção de propriedade, bloqueio da IA na conversa a dois, títulos dos menus e ausência de rolagem automática. Não chamou a IA nem o microfone. API, web e banco saudáveis; schema 10 confirmado; banco, volumes e túnel preservados.

Em 24/11/2026 o PR #13 publicou a API (`f7f2cda`), o PR #14 publicou o APK 1.1.0, o PR #16 publicou 1.2.0, o PR #18 publicou 1.3.0 e o PR #19 publicou 1.4.0 (código 6). Em 25/11/2026, o PR #20 (commit `21669a1a7e4b52b810821fa0f9ff788dd26f7b88`) publicou o download 1.4.1 (código 7), SHA-256 `a7304598f299751456b84327ede28ab1ae085b4f905cb1f1288da3331ac767ca`, mantendo o certificado. `/version` confirmou a revisão publicada; o APK baixado por HTTPS coincidiu em hash, versão e assinatura. Somente o contêiner web foi recriado; API, banco, volume e túnel permaneceram com os mesmos IDs, sem migração.

## Limites e evolução

- O APK Android nativo 1.4.1 está publicado. Login por senha, agenda de foco e widget estão disponíveis; o escopo restante continua no site. A API/Bearer já está publicada. O cliente OAuth Android ainda não está configurado; não foi feito teste em aparelho físico.
- Rotina é agrupamento; repetição diária/semanal automática ainda não implementada.
- Lembretes com a página fechada dependem de evolução com push/agendamento. Tela acordada é tentativa quando a plataforma permite; não impede fechamento pelo sistema ou usuário.
- Timer é recuperável por horários persistidos. Microfone pode parar ao fechar, bloquear ou suspender o navegador e não reinicia sozinho ao reabrir. Lacunas de captura precisam permanecer visíveis.
- Transcrição é por processamento local em blocos, com atraso e possíveis erros; não há diarização automática, resumo externo ou exportação conjunta de conversa entregues.
- Groq depende de disponibilidade, limites e condições do fornecedor. Não há promessa de gratuidade ou capacidade ilimitadas.
- Históricos do assistente e contexto são limitados; conversa com a IA não é memória completa do aplicativo.

Próximas prioridades propostas: cadastrar `GOOGLE_ANDROID_CLIENT_ID` no `.env.google` e recriar somente a API; testar login Google, atualização sobre a TWA, timer e widget em aparelho Android; migrar outras áreas aos poucos e avaliar captura de conversa nativa. Em paralelo: validar linguagem e sugestões por área com uso real, decidir recorrência e lembretes, e evoluir revisão, resumo e exportação da conversa com controles dos dois participantes. Não são compromissos de prazo.

[Detalhes de validação](../VALIDACAO.md) · [Menus e comunicação](contextos-e-comunicacao.md) · [Apresentação editável](divulgacao/ritmo-apresentacao.pptx).

## Ritmo Lite V4 em Meu dia

O motor de priorização foi preparado sobre 914e34d e testado em d466ab3 na web antes da integração pela main. O acesso passou para o topo de Meu dia, inclusive na visão simplificada. Sem pendências ou durante um ciclo, o painel explica a situação. Energia, tempo livre e ajustes são temporários. A sugestão usa as atividades da sessão no navegador e só inicia o foco após confirmação nativa.

O teste em e2e/tests/day-planning.spec.ts cobre o acesso, a revisão e o cancelamento em conta descartável. Para verificar o cálculo, execute `node --experimental-strip-types scripts/test-lite.mjs` com Node 22. O histórico operacional fica no registro privado de testes.

Para ativar o chat V4, configure AI_PROVIDER=lite no ambiente do servidor. A API usa o Ollama do host Docker com ritmo-lite-v2:3b, requer autorização de contexto e nunca alterna para outro provedor em caso de falha. O motor de prioridade funciona no navegador, inclusive com o modelo desligado. O microfone continua a usar o serviço de voz do navegador. O chat prepara propostas de registro em áreas permitidas. O usuário revisa o cartão antes de confirmar.

## Consultas da V4 em Meu dia

A revisão 717ee7d ativou o chat local em produção. Na validação seguinte, a contagem de pendências e a escolha por tempo passaram a usar dados da agenda. A resposta de tempo na web acompanha o painel, inclusive esforço e dependências temporárias. A API usa as informações persistidas e mantém a pausa mínima. As consultas não iniciam o foco nem registram atividades. O chat livre continua sujeito à autorização de contexto.

A revisão 7e7ef40 corrigiu as consultas de contagem e tempo em produção. Na validação de conversa livre, uma referência à agenda foi interpretada como pedido de rascunho. A correção exige intenção positiva de registro e preserva a proposta anterior em consultas somente de orientação.

## Uma ação por resposta

A revisão 6c8ecda corrigiu os rascunhos indevidos em produção. A evolução seguinte orienta a V4 a oferecer um passo curto ou uma pergunta de esclarecimento. Quando a mensagem de Meu dia identifica uma pendência específica, o modelo recebe o título e o contexto de tempo sem misturar a conversa anterior. Perguntas de continuidade mantêm o histórico. O resumo de tempo preserva foco e pausa. A proposta continua exigindo confirmação.

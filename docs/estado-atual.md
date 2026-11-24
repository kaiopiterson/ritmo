# Estado atual do Ritmo

Referência: 24/11/2026. Acesso: https://ritmo.cortexlab.software. Repositório: https://github.com/kaiopiterson/ritmo.

Autenticação Google integrada no PR #9, commit `9602b74`, e publicada em API/web. Cadastro, login por identidade Google verificada e vínculo explícito para contas existentes estão disponíveis quando o cliente OAuth privado está configurado. A migração aditiva 13 está aplicada. CI aprovou 305 testes de backend e 40 de navegador, Ruff, TypeScript e build. A primeira autenticação real deve ser validada no navegador com uma conta Google permitida na tela de consentimento. [Configuração, fluxo de contas e privacidade](acesso-google.md) · [Atualização manual pelo GitHub](atualizacao-manual.md).

O APK nativo Kotlin/Jetpack Compose 1.2.0 (código 4), construído da main atual de `kaiopiterson/ritmo-app` (`8fbb21a2c77ddde1402238f8dfdeaab2344bb774`), foi preparado para publicação mantendo pacote, certificado, URL e botão existentes. SHA-256 do APK: ``458c5268546f45cb596f83508aca5db9fb2142b6a8f3e352a003cb5d62ca94f5`. A build release local e a assinatura foram verificadas; a instalação em aparelho físico ainda não foi validada. A API Bearer do PR #13 está publicada. O próximo ajuste pendente é cadastrar `GOOGLE_ANDROID_CLIENT_ID`; o acesso por senha funciona até lá. [Instalação, checksum, Google Android e limites](android-apk.md) · [Preparar OAuth Android](acesso-google.md).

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

Em 24/11/2026 o PR #13 publicou a API (`f7f2cda`), o PR #14 publicou o APK 1.1.0 e o PR #16 atualizou o download para o APK nativo 1.2.0 (código 4). A imagem web em execução foi construída da revisão `a63ea3c2f2c214ad7b013025eea6c4e027e1d582`; `https://ritmo.cortexlab.software/version` confirma essa revisão e o download HTTPS confere com SHA-256 `458c5268546f45cb596f83508aca5db9fb2142b6a8f3e352a003cb5d62ca94f5`. O certificado de assinatura foi conferido e é o mesmo da versão anterior. Somente o contêiner web foi recriado; API `b9b7e8bc`, banco `7b066980` e túnel `7d993c55` mantiveram seus IDs, sem migração.

## Limites e evolução

- O APK Android nativo 1.2.0 está publicado. Login por senha, agenda de foco e widget estão disponíveis; o escopo restante continua no site. A API/Bearer já está publicada. O cliente OAuth Android ainda não está configurado; não foi feito teste em aparelho físico.
- Rotina é agrupamento; repetição diária/semanal automática ainda não implementada.
- Lembretes com a página fechada dependem de evolução com push/agendamento. Tela acordada é tentativa quando a plataforma permite; não impede fechamento pelo sistema ou usuário.
- Timer é recuperável por horários persistidos. Microfone pode parar ao fechar, bloquear ou suspender o navegador e não reinicia sozinho ao reabrir. Lacunas de captura precisam permanecer visíveis.
- Transcrição é por processamento local em blocos, com atraso e possíveis erros; não há diarização automática, resumo externo ou exportação conjunta de conversa entregues.
- Groq depende de disponibilidade, limites e condições do fornecedor. Não há promessa de gratuidade ou capacidade ilimitadas.
- Históricos do assistente e contexto são limitados; conversa com a IA não é memória completa do aplicativo.

Próximas prioridades propostas: cadastrar `GOOGLE_ANDROID_CLIENT_ID` no `.env.google` e recriar somente a API; testar login Google, atualização sobre a TWA, timer e widget em aparelho Android; migrar outras áreas aos poucos e avaliar captura de conversa nativa. Em paralelo: validar linguagem e sugestões por área com uso real, decidir recorrência e lembretes, e evoluir revisão, resumo e exportação da conversa com controles dos dois participantes. Não são compromissos de prazo.

[Detalhes de validação](../VALIDACAO.md) · [Menus e comunicação](contextos-e-comunicacao.md) · [Apresentação editável](divulgacao/ritmo-apresentacao.pptx).

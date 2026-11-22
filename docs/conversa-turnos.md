# Conversa a dois — turnos presenciais, sem áudio

> Atualização: o acesso opcional por duas contas foi acrescentado após a etapa inicial descrita abaixo. Consulte [convites, consentimento de acesso, retirada e exclusão](conversa-acesso.md). As restrições abaixo de conta única descrevem apenas o modo privado original.

Esta entrega organiza fala e escuta entre duas pessoas no mesmo aparelho. Não grava áudio, não transcreve, não identifica vozes e não gera resumo. Não solicita permissão de microfone. Participantes são rótulos para organizar a vez, não identidades verificadas nem prova de quem efetivamente falou.

## Usar

1. Abra **Conversa a dois → Preparar conversa**.
2. Digite nomes/apelidos distintos e um assunto. O padrão é 15 minutos por pessoa; cada duração pode variar entre 1 e 60 minutos. Escolha quem começa.
3. **Salvar preparação** apenas salva o rascunho. Revisem juntos os dados: eles ficarão nesta conta.
4. Clique em **Iniciar conversa**. A primeira pessoa ganha o turno; a outra escuta.
5. Pause/continue quando precisarem. **Encerrar este turno** permite terminar antes do tempo.
6. Ao vencer ou encerrar o turno, a sessão aguarda. **Passar a vez para [pessoa]** inicia explicitamente o próximo; nunca há troca automática.
7. Repitam os turnos ou usem **Encerrar conversa**, com uma confirmação de encerramento.

Os tempos não entram no Pomodoro, no histórico de foco nem no progresso de projetos. Para evitar interrupções e dois contadores concorrentes, é necessário encerrar foco/pausa antes de iniciar conversa e encerrar conversa antes de iniciar foco. A aplicação não encerra nenhum deles automaticamente. Só pode haver uma conversa ativa/pausada/aguardando troca por conta.

## Continuidade e avisos

O painel compacto acompanha a conversa ao trocar de área. Reabrir recupera o horário salvo. Se um turno tiver vencido durante o fechamento, ele é contabilizado até sua duração prevista e aguarda clique para trocar; dias fechado não viram tempo extra.

Pausas não contam como tempo de turno. O histórico mostra os últimos 20 turnos; os totais por pessoa incluem todos os turnos encerrados. Eles medem tempo concedido, não tempo efetivo de fala. Limite de 200 turnos por sessão; depois é preciso encerrar e preparar outra, sem apagar a anterior.

A tela apresenta visualmente o fim do turno. Com lembretes autorizados e aplicativo aberto, há também uma notificação específica de conversa, sem nomes ou assunto na mensagem. Receber/tocar num aviso não inicia o próximo turno. Esta entrega não oferece push nem aviso pontual com o app fechado. Navegador, bateria e rede podem atrasar a atualização; os horários persistidos preservam a contagem.

**Tentar manter a tela acordada** usa o mesmo recurso opcional do foco, apenas quando suportado e com a página visível. Não impede fechamento, bloqueio pelo usuário ou interrupção pelo sistema. Não há gravação para recuperar.

## Privacidade e acesso

Somente a conta que preparou a sessão acessa seus nomes, assunto e turnos. Não há convite, vínculo com a conta da outra pessoa ou aprovação bilateral autenticada nesta etapa. Revisem juntos o que será guardado; podem usar apelidos. Não há envio automático de dados de conversa ao contexto da IA de organização. O painel de IA/microfone fica ausente nesta área; entrar nela encerra eventual ditado/leitura de voz da área anterior.

Uma preparação pode ser ajustada antes de iniciar. Depois do início, nomes, assunto, tempos e ordem inicial ficam preservados naquela sessão. Para mudar esses dados, preparem outra conversa. Controles usam versão para recusar ações antigas de outro dispositivo; cada turno tem número único no banco.

Preparações e conversas encerradas podem ser apagadas, com confirmação explícita. A exclusão remove do banco ativo somente aquela conversa e seus turnos, preservando tarefas, projetos e foco. Um backup privado anterior pode conter os dados até ser descartado pela política operacional; a interface não apaga dumps já produzidos.

## Instalação e migração

Migração aditiva 3: tabelas `conversation` e `conversationturn`, sem alteração de colunas/tabelas anteriores. O dump PostgreSQL inclui os novos registros. Faça backup com `scripts/backup.ps1`; valide a cópia com `scripts/testar-migracao.ps1 -Backup CAMINHO` antes da publicação. Só API e frontend precisam ser atualizados; portas, túnel e volumes existentes são preservados.

Validação: `backend/tests/test_conversations.py` e `scripts/testar-conversa-turnos.mjs`. O navegador usa conta isolada de QA, simula a API de tela acordada, verifica que microfone/MediaRecorder/ditado não são acionados e não faz chamadas de IA.

## Próxima etapa de áudio

Gravação/transcrição exigirão consentimento específico dos dois, acesso/revisão próprios, escolha de retenção, exclusão e armazenamento privado. O teste técnico local do whisper.cpp já existe, mas ainda não está integrado a esta tela. Captura Android em segundo plano exigirá implementação nativa; nenhuma destas capacidades é prometida por este protótipo de turnos.

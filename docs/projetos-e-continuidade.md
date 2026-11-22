# Primeira entrega — projetos, continuidade e IA de leitura

Atualização: a segunda entrega adicionou ideias, marcos e registros manuais. Consulte [Ideias, marcos e avanços](ideias-marcos-avancos.md). As referências abaixo à ausência de marcos descrevem o escopo original da primeira entrega.

Em **Meus projetos**, crie um projeto com nome, resultado esperado, início, prazo e fuso. Abra **Retomar projeto**, vincule uma atividade existente e escolha a próxima ação. Se precisar de uma atividade nova, crie em **Meu dia** e depois vincule. Definir a próxima ação não inicia o timer nem muda o horário.

**Iniciar próxima ação** usa uma única proposta/confirmacão já existente. A IA somente lê, responde e sugere: não cria propostas, não inicia, conclui, adia ou reorganiza atividades. A restrição está no backend, além do prompt e do schema de resposta. As ações manuais continuam disponíveis pelos botões.

## Calendário e dedicação

Datas inclusivas no fuso do projeto. De 1º de janeiro a 31 de março de 2026 são 90 dias: em 24 de janeiro, dia 24/90, prazo percorrido 27%, 66 dias após hoje até o prazo. Antes do início: 0% e dias até começar. Após o prazo: 100% de calendário e dias decorridos além do prazo.

Tempo de foco encerrado aparece separado da sessão atual ainda não finalizada. **Não equivale a entrega concluída.** Esta primeira entrega ainda não tem marcos; mostra “Entregas ainda não definidas”, sem inventar percentual. Ideias, marcos e registros manuais de decisões ficam para a próxima entrega de organização.

O projeto é fotografado no início de cada ciclo de foco. Mover ou desvincular uma atividade não move horas anteriores. Horas antigas sem projeto permanecem sem projeto. Não se pode mudar o vínculo durante foco/pausa em andamento. Concluir ou excluir uma atividade não apaga o tempo registrado no projeto. Uma próxima ação concluída deixa de ser exibida como próxima.

## Continuidade

Um painel compacto acompanha a sessão em qualquer área, com retorno ao foco, pausa/continuação e encerramento. Reabrir ou atualizar recupera os horários do servidor. Um bloco vencido conta apenas sua duração prevista, uma vez, e não inicia outro bloco. O término do foco continua levando à pausa; depois, o próximo ciclo aguarda clique explícito.

A opção **Tentar manter a tela acordada** usa Wake Lock somente com sessão rodando e documento visível. É uma tentativa: sistema/bateria/permissões podem liberar ou negar. A interface informa o resultado, e o timer continua persistido. O aplicativo não impede fechamento e não aciona o microfone ao iniciar foco.

Sem rede, esta entrega não oferece operação completa offline nem sincronização de alterações locais. Gravação contínua e captura Android em segundo plano não estão incluídas.

## Migração e recuperação

`app/migrations.py` aplica a migração aditiva numerada 1, com registro em `schemamigration` e trava transacional no PostgreSQL. Adiciona `project`, `taskproject` e `focusproject`; não altera colunas, remove tabelas ou converte rotinas existentes. Banco novo também é inicializado. Não existe downgrade destrutivo automático. Uma versão anterior pode ignorar as tabelas novas, preservadas para retomada.

Antes de publicar, faça `scripts/backup.ps1`. O script `scripts/testar-migracao.ps1 -Backup CAMINHO_DO_DUMP` restaura uma cópia em PostgreSQL temporário, isolado, sem portas publicadas; aplica a migração duas vezes e compara contagens/hashes de todas as tabelas anteriores. O container temporário e seu volume anônimo são removidos ao final; o banco de produção não é acessado pelo teste.

Os novos dados entram no mesmo dump PostgreSQL. A chave central Groq segue no arquivo privado `.env.groq`, fora do dump e do Git. Nenhuma porta, túnel ou volume existente precisa ser modificado para esta entrega.

## Transcrição local: prova técnica, ainda sem integração ao app

Script: `scripts/testar-transcricao-local.ps1 -Preparar`. Obtém o binário CPU oficial whisper.cpp v1.9.0 e o modelo base multilíngue, verifica SHA256 publicado e guarda somente em `.local-tools/`, ignorado no Git. Não instala serviços, não altera PATH, não abre portas, não habilita CUDA e não usa microfone. Os downloads precisam de internet; a inferência da amostra é local, sem envio do áudio a fornecedores. Depois da preparação, execute sem `-Preparar` para repetir sem downloads.

Máquina inspecionada: i5-11400H, 12 processadores lógicos, 63,8 GB RAM, GTX 1650 4 GB. Teste com voz sintética pt-BR, 2 threads e GPU desativada: **26,73 segundos de áudio em 4,09 segundos**, fator de tempo real 0,153. A transcrição da amostra coincidiu com o texto esperado, desconsiderando quebras de linha. Esse resultado não mede vozes reais, ruído, falas sobrepostas, carga simultânea, diarização ou garantia de capacidade para todos os usuários.

A próxima etapa técnica é testar amostras reais explicitamente consentidas e desenhar uma fila de transcrição isolada, com armazenamento privado e limites. Não foi criado serviço público de transcrição nem encaminhamento automático de áudio para a Groq. Mudanças de infraestrutura devem ser apresentadas para aprovação antes de serem aplicadas.

## Android e conversa a dois

Continuam planejados, não entregues aqui. Backend e datas de sessão estão preparados para reuso pelo cliente Android. Conversas terão sessão, participantes, consentimentos, áudio e compartilhamento próprios, separados da IA de organização. O protótipo de turnos deve anteceder a gravação. A captura contínua Android exigirá implementação nativa e permissões, sem prometer que o sistema nunca interromperá a aplicação.

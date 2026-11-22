# Conversa a dois com duas contas

> Atualização: há uma seção separada de [preparação dos consentimentos de áudio](consentimentos-audio.md). Ela não habilita captura e não muda o escopo do aceite do convite descrito abaixo.

Esta etapa acrescenta acesso compartilhado a nomes, assunto e histórico de turnos. Não grava, transcreve ou envia conversas à IA. O aceite de acesso não autoriza áudio, transcrição nem processamento por IA.

## Convidar e aceitar

1. Prepare uma conversa ou abra uma encerrada. Em **Acesso e participação**, escolha **Convidar outra conta**.
2. Indique qual participante é você e leia o consentimento. O acesso inclui turnos anteriores, controles compartilhados e a possibilidade de qualquer participante apagar uma conversa encerrada.
3. Gere e copie o link. Envie pessoalmente à outra pessoa; o Ritmo não envia mensagens.
4. A outra pessoa abre o link, entra ou cria sua própria conta, revisa assunto, participantes e conta de origem e aceita expressamente. A conversa continua sem iniciar.
5. Confiram nome e código curto da outra conta. São referências de conta, não comprovação de identidade civil ou identificação de quem falou.

O convite vence em 24 horas e só pode ser usado uma vez. Gerar outro invalida o anterior. O token aparece uma vez; o servidor guarda somente seu hash. O link usa fragmento, removido ao abrir, e o token é enviado no corpo das requisições autenticadas. Quem receber o link pode tentar aceitá-lo: compartilhe apenas com a pessoa pretendida e verifique a conta vinculada. Se a página for fechada antes de aceitar, será necessário reabrir o link.

Enquanto houver convite válido pendente, o início fica bloqueado. É possível cancelar o convite para continuar no modo privado. Não é obrigatório vincular contas para usar os turnos no mesmo aparelho.

## Controles e privacidade

Ambos podem iniciar, pausar, continuar, trocar turnos e encerrar. Cada ação continua explícita e sujeita à revisão atual. Uma conversa compartilhada ativa impede que qualquer um inicie foco ou outra conversa simultânea. Dados de tarefas, projetos, perfil e outras conversas continuam privados. O contexto da IA de organização não inclui este módulo.

Somente a conta original pode editar uma preparação privada ou emitir convite. Não se pode alterar participantes/assunto com vínculo ou convite pendente. O acesso mostra registro das últimas alterações de vínculo e aceite.

Qualquer pessoa vinculada pode retirar o acesso compartilhado. Se houver turno em andamento, ele é pausado. A conta convidada perde acesso imediatamente; registros anteriores permanecem na conta original. A retirada usa a versão do vínculo, independentemente das mudanças de turno. Se desejarem apagar os registros, encerrem e apaguem a conversa antes de desfazer o vínculo.

Qualquer participante vinculado pode apagar um rascunho ou uma conversa encerrada, após confirmação, para ambos. Essa regra aparece nos dois aceites. A exclusão remove conversa, turnos, vínculo e eventos de acesso do banco ativo, preservando tarefas, projetos e foco. Backups privados anteriores seguem a política operacional de retenção; a interface não os apaga. Não há exportação ou resumo compartilhado nesta etapa.

## Operação e próxima etapa

A migração 4 acrescenta `conversationaccess` e `conversationaccessevent`. Sessões anteriores continuam privadas e os dados anteriores são preservados. Antes de atualizar: backup privado, ensaio de restauração/migração e publicação apenas de API/web do Ritmo.

Antes de áudio serão necessários consentimentos separados dos dois, política de retenção, controles de apagar/guardar/exportar, armazenamento e teste de interrupção. Na web, tela acordada não garante microfone ativo em segundo plano. A futura versão Android precisará de implementação e testes próprios; esta entrega continua PWA.

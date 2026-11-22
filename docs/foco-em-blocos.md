# Foco em blocos e retomada tranquila

A duração da atividade representa **dedicação total prevista**. Cada início de foco executa um bloco de no máximo trinta minutos, seguido de pausa de no mínimo cinco. As novas atividades e as propostas da IA seguem a mesma regra; os dados antigos mantêm seus valores originais e os novos blocos usam a política atual.

Uma atividade de duas horas continua sendo uma atividade de 120 minutos, organizada em quatro blocos de trinta. Há cinco minutos de pausa após cada bloco. A agenda reserva 140 minutos, incluindo a recuperação final: o último bloco de trabalho termina após 135 minutos de relógio e ainda há a pausa final. O último bloco pode ser menor: 75 minutos, por exemplo, são 30 + 30 + 15.

O cadastro manual e o cartão da IA mostram a divisão e o tempo reservado antes de salvar. Organizar dia também protege os blocos restantes da atividade em execução e não agenda um novo foco antes da recuperação pendente. A IA recebe esse padrão no contexto e nas instruções, usa `minutes` como duração total e não cria rotinas/tarefas duplicadas só para dividir tempo. As pausas podem ser maiores que cinco minutos. Uma rotina continua sendo um agrupamento de atividades; os blocos pertencem à dedicação de uma atividade.

Ao encerrar um bloco, o timer entra na pausa. A tela orienta: **Respire. Descanse. Beba água.** Não existe retorno automático ao foco. Após descansar, a pessoa usa **Continuar próximo bloco**. Fechar/recarregar não perde o tempo confirmado ou a pausa. O anel usa a duração do bloco em execução, não a duração total da atividade.

A recuperação também fica registrada no servidor. Encerrar o timer ou tentar iniciar outra atividade não elimina uma pausa em andamento. Uma pausa manual dentro do mesmo bloco congela seu tempo restante; retomar continua esse bloco. Encerrar um foco com tempo dedicado inicia a recuperação antes de outro início. A duração já dedicada é mantida: após interromper dez minutos de um bloco, um novo início depois da pausa pode executar os vinte minutos restantes desse bloco.

Depois dos quatro blocos, a atividade **não é marcada como concluída automaticamente**. Tempo dedicado não comprova uma entrega. A pessoa confere o avanço e decide concluir, ajustar o plano ou fazer um **Bloco extra (30 min)** explicitamente. Marcos e percentual de entregas continuam independentes da dedicação.

Atividades antigas com duração maior que trinta não são renomeadas, excluídas ou multiplicadas: seus próximos blocos seguem o limite. Sessões que já estavam em andamento não são reescritas. Pausas antigas menores que cinco permanecem nos dados históricos, mas novos intervalos de recuperação respeitam o mínimo. Horários previamente salvos não são movidos automaticamente; Organizar dia gera uma nova proposta para revisão, reservando todos os blocos e pausas.

Migração aditiva 9: tabela `focusrecovery`, por conta, com o fim da recuperação. Não altera atividades, logs, projetos, credenciais ou mídias. O estado e o contexto da IA incluem a divisão planejada e o tempo dedicado; a recuperação persiste entre aparelhos. As limitações do navegador para notificações/abas suspensas permanecem: o relógio é reconciliado ao retornar, mas não se promete aviso pontual com aplicativo fechado.

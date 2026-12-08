# Planejamento do dia: nove melhorias em Meu dia

Entrega integrada nas branches `main`: PR #25 em `kaiopiterson/ritmo` (API e web) e PR #10 em `kaiopiterson/ritmo-app` (Android). A revisão `8b21a8ab55920933ba3d7a4f9dd205af82d8e778` está publicada; a migração aditiva 15 foi aplicada. O APK 1.6.0/código 9 está disponível pelo menu de download após login. Validação em emulador, aparelho físico e TalkBack permanece pendente.

Continua o organizador pessoal (PR #22) com a mesma base: técnicas de organização usadas em terapia cognitivo-comportamental e metacognitiva com adultos com TDAH (Solanto et al., 2010, PMID 20231319; Cherkasova et al., 2016, PMID 28413900). É apoio à organização pessoal, não tratamento. Cada melhoria é uma hipótese de usabilidade a validar com pessoas; textos, botões e números são escolhas de implementação.

## Regras mantidas

- Uma ação principal em destaque. As alternativas ficam em “Escolher outra atividade” e em “Mais opções do dia”, não em botões novos na tela inicial.
- Tudo funciona com IA, timer e notificações desligados.
- Blocos de até 30 minutos, pausa mínima de 5, recuperação obrigatória, falso início abaixo de 2 minutos e 6 segundos para desfazer o encerramento continuam iguais.
- Escolher, preparar ou visualizar uma atividade não inicia o timer. Concluir um primeiro passo não conclui a atividade.
- Pontos de retomada e histórico das atividades interrompidas são preservados.
- Sem inferência de humor, diagnóstico, medicação, pontuação, sequências ou cobranças.
- Títulos, notas e passos ficam fora de logs, telemetria, notificações de tela bloqueada e chamadas automáticas à IA. Nada usa dados da Conversa a dois.

## Três conceitos separados

- **Janela disponível**: tempo livre até o próximo compromisso, ou até o início do preparo dele.
- **Duração prevista**: a estimativa escrita pela pessoa para a atividade inteira.
- **Tempo de foco**: tempo medido pelo timer.

As contas que precisam bater entre web e Android ficam na API (`backend/app/planning.py`) e chegam prontas pelo `/state` e pelo `/plan`.

## As nove melhorias

| # | Melhoria | Web | Android | Regra principal |
|---|---|---|---|---|
| 1 | Tempo até o próximo compromisso | Linha discreta acima de Meu dia | Linha abaixo do título | Próximo compromisso de horário fixo; sem ele, “Próxima atividade agendada”. Fuso da conta, minutos arredondados para baixo, sem segundos, animação ou vermelho. Não é região ao vivo. Some quando não há evento elegível. Pode ser ocultada. |
| 2 | Tenho só alguns minutos | Dentro de “Escolher outra atividade” | Dentro de “Escolher outra atividade” | Campo preenchido com a janela. Uma atividade por vez, “Ver outra”, “Deixar esse tempo livre”. Usa a duração prevista total. Sem estimativa nunca entra; passo salvo aparece como “Duração desconhecida”. Durante o preparo nada é sugerido. |
| 3 | Deixar amanhã encaminhado | “Mais opções do dia” | Menu de Meu dia | Por conta e data local. No primeiro acesso do dia, “Você escolheu começar por aqui” com Manter e Trocar. Não muda horário, prazo nem rotina. Atividade removida mostra mensagem neutra; escolhas antigas não aparecem. |
| 4 | Quero só experimentar | “Estou travado” → “Está grande demais” | Mesmo fluxo | Reaproveita o registro de passo (`origin = try`). Depois do passo feito: “Parar por aqui” ou “Continuar com outro passo”. A revisão semanal conta um passo, mesmo com reenvio. |
| 5 | Hoje quero simplificar | “Mais opções do dia” | Menu de Meu dia | Preferência local até o fim do dia da conta. Mostra a ação atual, o próximo compromisso, o ponto de retomada e “Ver agenda completa”; “Voltar à visão completa” desfaz. Nenhuma pergunta sobre energia. |
| 6 | Preparo | Formulário da atividade com horário | Formulário da atividade | “Quanto tempo antes você precisa começar a se preparar ou sair?”. A linha mostra “Começar a se preparar às 14h25 · consulta às 15h”. O preparo pode começar na véspera. Remarcar move o preparo; remover mantém o horário original. Aviso opcional pelo push existente, com texto genérico e sem duplicar após edições. |
| 7 | Deixar a próxima escolhida | Cartão depois de encerrar ou concluir | Mesmo cartão | Aparece só depois que o encerramento de fato aconteceu (após os 6 s). Escolher não inicia o timer e não encurta a recuperação. Precedência: escolha do dia > próxima escolhida > retomada > padrão. |
| 8 | Capacidade no Organizar dia | Prévia “Vamos confirmar?” | Prévia “Organizar o dia” | Desconta compromissos fixos, preparo e pausas, sem contar sobreposição duas vezes. Encaixe contínuo: dois intervalos de 10 min não recebem 20 min. “Tirar de hoje”, “Reduzir a parte de hoje” (a duração total não muda) ou “Aceitar assim”. Descartar não altera a agenda. |
| 9 | Duração das rotinas | Pergunta ao concluir; histórico no formulário; opção na rotina | Mesmo | Opcional e desligável por rotina. Guarda estimativa da época, total informado e tempo de foco separados, uma observação por ocorrência. Poucos registros aparecem como estão. |

## API

Migração aditiva **15**:

- `task`: `prep_minutes` (nulo), `prep_reminder`, `fixed_time`, `duration_unknown` (falso por padrão).
- `routine`: `track_duration` (falso por padrão).
- Tabelas novas: `dayintention`, `nextchoice`, `routineobservation`.

Rotas novas: `PUT /day-intention`, `POST /day-intention/acknowledge`, `DELETE /day-intention/{dia}`, `PUT /next-choice`, `DELETE /next-choice`, `PUT /tasks/{id}/duration`. O `/state` ganha `account_timezone`, `account_today`, `day_window`, `day_intentions`, `next_choice` e `routine_observations`. O `/plan` aceita `end_at`, `exclude_task_ids` e `today_minutes`, e devolve `capacity`.

Compatibilidade:

- Campos opcionais ausentes preservam o comportamento anterior. Uma edição feita pela versão 1.5.0 do app (que não envia os campos novos) mantém preparo, horário fixo e duração desconhecida salvos. Uma rotina editada sem `track_duration` mantém a escolha.
- `/plan` sem os campos novos organiza o resto do dia como antes, agora sem mover compromissos de horário fixo.
- Clientes antigos ignoram as chaves novas do `/state`.
- Idempotência: `request_id` na intenção do dia (o mesmo id cria o passo uma vez só), chave primária por ocorrência na duração da rotina, chave por conta na próxima escolhida.
- Isolamento por conta em todas as rotas novas.

Ordem de atualização: API primeiro (aplica a migração 15), depois web, depois o APK. O app 1.6.0 com uma API anterior simplesmente não mostra a linha nem os cartões novos.

## Privacidade

- O aviso de preparo diz apenas “Hora de se preparar · Um compromisso se aproxima. Abra o Ritmo para ver.”. Antes de enviar, o servidor confere se a atividade ainda tem o mesmo horário e preparo; avisos de versões anteriores da atividade são descartados.
- Títulos, passos e notas não entram em logs, notificações, widget nem no contexto automático da IA.

## Verificação

- Backend: `backend/tests/test_planning.py` com relógio controlado e fuso da conta: virada de dia, preparo na véspera, eventos sobrepostos, dados antigos, conta vazia, troca de dispositivo, reenvio, isolamento entre contas e aviso de preparo sem duplicar.
- Navegador: `e2e/tests/day-planning.spec.ts` no perfil de celular e de desktop: janela e escolha por tempo, preparo, falha de rede ao deixar amanhã encaminhado, escolha do dia, quero só experimentar, simplificar, desfazer o encerramento e falso início, capacidade e duração da rotina.
- Android: compilação, lint e APK pelo workflow “Android app”. Emulador, aparelho físico e TalkBack continuam pendentes.

## Roteiro curto de usabilidade

Para 4 a 6 pessoas, cerca de 20 minutos cada, com uma conta de teste já preenchida. Observar onde a pessoa procura, sem explicar antes.

1. **Dez minutos antes de uma reunião.** “Sua reunião começa em pouco tempo. Escolha algo que caiba até lá, sem começar o foco.” Observar se encontra “Tenho só alguns minutos” dentro de “Escolher outra atividade” e se entende por que a atividade sem estimativa não aparece.
2. **Deixar o dia seguinte encaminhado.** “Antes de encerrar o dia, deixe escolhido por onde começar amanhã.” Depois, simular o dia seguinte e observar se “Manter” e “Trocar” ficam claros e se a pessoa percebe que nada começou sozinho.
3. **Trocar de atividade sem perder o fio.** “Encerre o bloco atual e deixe a próxima atividade escolhida.” Observar o uso do “Desfazer” e se a pausa de recuperação parece cobrança.
4. **Dia cheio demais.** “Use Organizar dia e decida o que fica para hoje.” Observar se a frase de capacidade é entendida sem cálculo e se “Reduzir a parte de hoje” é confundido com mudar a duração total.

Registrar: onde a pessoa procurou primeiro, palavras que usou, hesitações acima de 10 segundos e se alguma frase soou como cobrança. Sem gravar dados pessoais da conta de teste.

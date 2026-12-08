# Organizador pessoal: começar, retomar e revisar

Entrega integrada no PR #22 e publicada em 08/12/2026. A revisão de origem funcional é `b4ae8b9804d2acfcc3451f5e76e109b2989f4473`; `/api/version` e `/version` mostram as revisões executadas atualmente.

O Ritmo passa a oferecer apoio de organização pessoal inspirado em técnicas de terapia cognitivo-comportamental e metacognitiva usadas com adultos com TDAH (Solanto et al., 2010; Cherkasova et al., 2016). É apoio à organização, não tratamento: o app não faz recomendações de medicação, não infere humor e não promete eficácia clínica. Textos, botões e métricas abaixo são escolhas de implementação a validar com pessoas usuárias.

## O que mudou

**Meu dia**

- A atividade atual continua em destaque. Abaixo dela há duas ações discretas: “Estou travado” e “Fui interrompido”.
- “Estou travado” abre três opções curtas, sem formulário obrigatório:
  - “Está grande demais.”: salva um primeiro passo observável na própria atividade (ex.: “Separar a mochila” para “Preparar a manhã”).
  - “Não sei por onde começar.”: mostra o resultado esperado do projeto vinculado, quando existe, e pergunta “Qual é a menor ação que faria isso andar?”.
  - “Estou preocupado com outra coisa.”: guarda a pendência em uma linha em Minhas ideias, sem prazo, lembrete ou nova tarefa.
  - Exemplos editáveis de trabalho e de casa ficam no próprio app (funcionam offline). “Ir direto à tarefa”, “Voltar” e “Sair” estão sempre disponíveis.
- O passo pode ser marcado como feito sem bloco de foco. Marcar o passo nunca conclui a atividade; concluir continua exigindo a confirmação existente.
- “Fui interrompido” tem um único campo opcional: “O que você precisa ver quando voltar?”. Salvar registra o ponto de retomada e pausa o bloco ativo com a mesma regra de “Pausar”. “Pausar sem escrever” registra sem texto.
- Ao reabrir Meu dia (recarga, app fechado ou outro dispositivo), o cartão “Onde você parou” mostra a atividade e a nota com “Retomar daqui”. Retomar não reinicia o timer: o bloco pausado só continua com o botão “Continuar” já existente. Se outra atividade virou a atual, a nota continua ligada à atividade interrompida.
- Pausa (timer), descanso (recuperação obrigatória), interrupção (ponto de retomada) e conclusão (confirmação explícita) são registros diferentes.

**Meu progresso**

- Revisão da semana opcional: escolha de uma habilidade para praticar (começar, retomar ou concluir), com exemplo cotidiano; é possível pular.
- Fatos observados pelo Ritmo, cada um com a unidade explícita: interrupções (episódios), atividades interrompidas, primeiros passos salvos e feitos, atividades concluídas e minutos de foco. Numerador e denominador usam a mesma unidade. Sem registros, há um estado vazio neutro.
- Pergunta opcional “O que vale repetir na próxima semana?”; a resposta reaparece na revisão seguinte.
- Sem pontuação, sequência de dias, alertas de atraso acumulados ou comparação entre pessoas.

## Definições usadas na revisão

- Semana de segunda a domingo no fuso da conta (`AssistantProfile.timezone`, padrão `America/Sao_Paulo`).
- Interrupção: um episódio salvo por “Fui interrompido”. Um pedido repetido (mesmo `request_id`) é o mesmo episódio.
- Retomada no mesmo dia: o episódio recebeu “Retomar daqui” na mesma data local em que foi criado. “Retomar daqui” fecha todos os episódios abertos da atividade.
- Atividade interrompida: atividade distinta com ao menos um episódio na semana.
- Tempo de foco: soma dos blocos encerrados na semana. Atividades feitas sem timer não entram nessa medida.

## API e migração

Migração aditiva **14**: tabelas `taskstep`, `taskinterruption` e `weeklypractice`. Nenhuma tabela ou coluna existente é alterada; atividades antigas usam o fluxo completo sem conversão.

| Método | Caminho | Uso |
| --- | --- | --- |
| POST | `/tasks/{id}/steps` | Salvar primeiro passo (`request_id`, `text`, `origin`). Idempotente. |
| PUT | `/steps/{id}` | Marcar/reabrir/arquivar com `expected_version`. |
| POST | `/tasks/{id}/interruptions` | Registrar interrupção (`request_id`, `note`, `pause`). Pausa o bloco ativo da atividade. Idempotente. |
| POST | `/interruptions/{id}/resume` | “Retomar daqui”. Não reinicia o timer. |
| GET | `/review?week_offset=0` | Fatos da semana (0 atual, até -52). |
| PUT | `/review/practice` | Habilidade e resposta da semana, com `expected_version`. |

`/state` ganhou `task_steps` e `resume_points` (campos novos; clientes antigos os ignoram).

## Privacidade

- Notas de retomada, passos, pendências e a resposta da revisão não são registradas em logs, não entram em notificações (push/tela bloqueada) e não entram no contexto da IA. Pendências vão para Ideias, que já ficam fora do contexto da IA.
- O fluxo não usa IA, lembretes nem dados de Conversa a dois. A IA não sugere passos nesta versão.

## Verificação

Backend: `backend/tests/test_organizer.py` cobre os cenários A–F, isolamento entre contas, contexto da IA e limites. Navegador: cinco fluxos novos em `e2e/tests/flows.spec.ts` (Pixel 7 e desktop). CI de backend e frontend aprovado.

Verificação da publicação: API e web ficaram saudáveis e `/api/version` e `/version` coincidiram. A migração 14 criou `taskstep`, `taskinterruption` e `weeklypractice`; as tabelas estavam vazias na implantação inicial. Antes do deploy, não havia gravação, transcrição ou conversa ativa. Um dump completo do banco, incluindo dados de áudio, foi validado e restaurado em PostgreSQL temporário; a migração foi aplicada duas vezes e os hashes/contagens dos dados anteriores permaneceram iguais. Só API e web foram recriadas; contêiner, volume e dados do PostgreSQL e o túnel foram preservados. A imagem anterior de cada serviço foi mantida para rollback.

Validação em aparelho físico, leitor de tela real e uso por pessoas com TDAH ainda não foi feita.

# Registrar atividades e rotinas pelo assistente

No chat do assistente, descreva o que quer organizar. Exemplos:

- “Quero registrar a rotina Manhã: ler por 20 minutos e alongar por 10 minutos, sem horário.”
- “Adicione uma atividade para enviar o orçamento amanhã às 10h, com 15 minutos de foco.”
- “Na proposta, tire o alongamento e deixe a leitura com 15 minutos.”

A IA prepara um cartão **Registrar esta proposta?**. Nenhuma atividade ou rotina é criada apenas pela resposta do chat. Revise o nome, duração, pausa, prioridade, horário opcional e rotina; pode retirar itens. Clique em **Confirmar registro** para salvar ou **Descartar proposta** para cancelar. Escrever “sim” no chat não confirma sozinho. Não há início de timer ao confirmar um cadastro.

O rascunho fica na conta por até dez minutos e aparece ao recarregar ou entrar em outro aparelho. Uma nova proposta substitui a anterior no mesmo contexto. Se a agenda mudar, a confirmação é recusada e a pessoa pede uma proposta atualizada. Apagar a conversa com o assistente também remove o rascunho ainda não confirmado. A confirmação registra uma mensagem de resultado no histórico.

A dedicação total de cada atividade é executada em blocos de até trinta minutos, com pausa mínima de cinco. Duas horas são quatro blocos de trinta, com 140 minutos reservados incluindo a recuperação final. O cartão mostra essa divisão. [Política de foco e pausas](foco-em-blocos.md).

Nesta entrega, uma proposta contém até oito atividades e, opcionalmente, uma rotina nova ou existente. Rotina é um grupo de atividades; não cria repetição automática diária/semanal. Sem duração definida, a IA pode usar 30 minutos de foco e cinco de pausa; sem data/hora clara, deixa o agendamento vazio ou faz uma pergunta. Horários sugeridos precisam conter fuso; a edição no formulário usa o fuso do aparelho e é convertida para um instante no servidor.

Rotinas de mesmo nome, ignorando maiúsculas/minúsculas, são reaproveitadas. Atividades pendentes de mesmo título, rotina e horário não são duplicadas: o registro existente e sua duração são mantidos, e o resultado informa quantos itens foram reaproveitados. Atividades concluídas não impedem uma nova atividade com o mesmo nome. Conflitos de horário recusam a operação inteira; não sobra uma rotina criada pela metade.

A IA pode preparar somente cadastros neste fluxo. As operações sobre atividades existentes continuam nos controles próprios. As referências de rotina são verificadas na conta autenticada e os campos permitidos são validados no servidor. Rascunhos, mensagens e atividades ficam no banco e nos backups gerais da conta; chaves não entram no contexto da IA. O material da conversa a dois permanece fora desse assistente.

O registro reaproveita propostas, revisões da conta, atividades e rotinas existentes. A separação posterior por área acrescenta a coluna de contexto das mensagens no schema 10. O provedor atual continua Groq, com a mesma autorização de envio de contexto e os limites compartilhados. Confirmar/descartar não chama a IA nem consome uma nova requisição ao provedor.

## Contextos por área — atualização de 22/11/2026

Propostas e históricos agora são separados por menu e pelo projeto/rotina selecionados. Uma nova proposta substitui apenas a pendente no mesmo contexto. Meu dia, Projetos e Rotinas permitem preparar registros; Ideias, Categorias e Progresso são consultivos. Em um projeto aberto, o cartão mostra o vínculo antes da confirmação, e novas atividades confirmadas são associadas a ele. [Detalhes dos contextos e privacidade](contextos-e-comunicacao.md).

# Menus, contextos e comunicação do Ritmo

Revisão de 22/11/2026. Ritmo ajuda a transformar intenções em ações e a retomar depois de uma pausa, com foco na organização para pessoas com TDAH. A interface deve explicar onde a pessoa está, mostrar uma próxima escolha e respeitar seu ritmo.

## O que mudou

O assistente usava um contexto geral de organização. Agora o servidor define o papel da IA por área; título, mensagem inicial, campo de texto e sugestões rápidas acompanham o menu. Históricos e propostas ficam separados por área e, quando selecionados, por projeto ou rotina. Uma resposta que chegar depois de navegar continua no contexto original. O histórico visível usa as últimas 200 mensagens da conta, com até 40 por contexto; não é armazenamento ilimitado.

| Menu | Mensagem e motivo | Papel e dados disponíveis para a IA | Registro pelo chat |
| --- | --- | --- | --- |
| Meu dia | Seu dia, com intenção. Escolher algo que caiba no momento. | Atividades, agenda, foco, recuperação e resumo de dedicação ajudam a escolher uma ação possível. | Proposta editável e confirmação explícita. |
| Minhas ideias | Espaço para possibilidades. Guardar sem assumir obrigação. | Explora o texto que a pessoa escrever; ideias guardadas, anotações, projetos e tarefas não são incluídos automaticamente. | Não cria compromissos nesta área. Assumir projeto tem controle próprio. |
| Meus projetos | Um próximo passo possível. Aproximar o resultado de uma ação concreta. | Projeto aberto, seus marcos, próxima ação e atividades vinculadas. Sem seleção, não mistura tarefas de outros projetos. | Confirmação pode vincular novas atividades ao projeto mostrado no cartão. |
| Minhas rotinas | Encontre uma rotina possível. Agrupar atividades e facilitar retomadas. | Rotinas e suas atividades; a seleção limita o contexto à rotina escolhida. | Proposta revisável de rotina/atividades, sem iniciar o timer. |
| Categorias | Cada coisa em seu lugar. Poucos agrupamentos com nomes úteis. | Categorias cadastradas; explica diferenças entre categoria, rotina e projeto, sem enviar agenda ou histórico de foco. | Conversa consultiva; edição pelos controles próprios. |
| Meu progresso | Cada passo conta. Observar para retomar, sem cobranças. | Atividades concluídas e registros de produtividade; exclui tarefas pendentes, rotinas e categorias. | Conversa consultiva; não converte análise em novos compromissos. |
| Conversa a dois | Um espaço para escutar. Organizar fala e escuta com controles próprios. | Fora do assistente externo de organização. Áudio e transcrição locais, mediante autorização dos dois e início explícito. | Não se aplica. |

Perfil, fuso e horário ajudam a contextualizar as respostas nas áreas autorizadas. O servidor valida propriedade de projeto/rotina antes de chamar o fornecedor. O contexto real pode ser consultado em **Ver contexto desta área** nas configurações. As instruções orientam o modelo; respostas geradas continuam sujeitas a erros e devem ser revistas. O bloqueio de cadastros nos menus consultivos é aplicado no backend, independentemente do modelo.

## Regras comuns da experiência

- Conversar não salva por si só. O cartão permite revisar e confirmar até oito atividades; escrever “sim” no chat não substitui o botão.
- Atividades longas mantêm o total de dedicação, dividido em focos de até 30 minutos e pausas mínimas de cinco. O retorno depende de clique.
- Tempo dedicado não equivale a entrega concluída. Marcos verificáveis determinam o percentual do projeto, separadamente do prazo transcorrido.
- Atualizações periódicas e novas mensagens não rolam a página. **Ver últimas mensagens** move apenas o chat por solicitação da pessoa.
- As mensagens antigas ficam em Meu dia. A migração acrescenta a identificação da área sem apagar o conteúdo anterior.
- Rascunhos de registro persistem por dez minutos no servidor. O texto ainda não enviado é mantido por contexto na memória da página, sem promessa de sincronização entre aparelhos.

## Textos para divulgação e revisão

**Apresentação:** Ritmo ajuda a transformar intenções em próximos passos, com foco, pausas e espaço para retomar.

**Post curto:** Não precisa resolver tudo hoje. Escolha uma ação possível, faça uma pausa e volte no seu ritmo.

**Demonstração:** Conte o que quer fazer. Revise a proposta da IA. Confirme o registro e comece por um bloco.

**Ideias:** Uma possibilidade pode ficar guardada até fazer sentido assumir um projeto.

**Projetos:** Um resultado claro, entregas menores e uma próxima ação para continuar.

**Pausa:** Respire, descanse e beba água. Quando estiver pronto, volte para um próximo bloco.

Tom de voz: sereno, concreto e respeitoso. Usar guardar, escolher, começar, pausar, retomar e confirmar. Evitar culpa, urgência artificial, diagnósticos e promessas de tratamento ou produtividade garantida. Não divulgar recorrência automática, Android nativo, IA ilimitada, identificação automática de falantes ou notificações infalíveis com o app fechado: esses recursos não estão entregues.

Os textos são sugestões para futuras peças e não foram publicados como anúncios. A apresentação contém páginas internas de limites e prioridades, que devem ser adaptadas antes de divulgação pública.

[Apresentação editável](divulgacao/ritmo-apresentacao.pptx) · [Fontes e edição](divulgacao/README.md) · [Estado atual](estado-atual.md).

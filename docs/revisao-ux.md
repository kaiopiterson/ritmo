# Revisão da experiência do Ritmo

Referência: 22/11/2026. Objetivo: facilitar começar, escolher e retomar, mantendo a organização para pessoas com TDAH como propósito do produto. As decisões abaixo partem do código, da inspeção visual e dos fluxos testados; ainda não são resultados de pesquisa com usuários nem evidência de eficácia clínica.

## Diagnóstico e decisões implementadas

| Situação anterior | Decisão de UX | Comportamento esperado |
| --- | --- | --- |
| Três indicadores vinham antes da primeira ação, inclusive em Categorias/Rotinas. | Começar Meu dia pela próxima atividade; indicadores do dia em uma seção expansível. Manter números no contexto de Meu progresso. | A pessoa encontra uma ação antes de avaliar seu desempenho. |
| “Começar a focar” não mostrava qual atividade seria iniciada; escolhia o primeiro item da lista interna. | Mostrar nome, duração do próximo bloco e pausa; permitir escolher outra atividade. | É possível saber o que vai começar antes de revisar e confirmar. |
| Relógio em 30:00 aparecia mesmo sem atividade. | Exibir timer como estado de sessão/recuperação; antes disso, mostrar uma ação possível. | Evitar impressão de sessão ativa ou obrigação de completar 30 minutos. |
| Conta vazia oferecia vários botões de criação equivalentes. | Uma ação principal de Nova atividade, com alternativa de guardar ideia sem compromisso. | Começar sem precisar organizar todas as áreas do app. |
| Retomada de projeto e conversa disputava atenção com o início de foco. | Se não há atividades e já existe projeto, oferecer retomada. Se há conversa em andamento, voltar à conversa. | Continuar algo existente sem abrir uma sessão concorrente. |
| Busca vazia podia sugerir criar a primeira atividade apesar de haver atividades cadastradas. | Distinguir filtros, nenhuma conclusão, dia sem atividades e conta vazia. Oferecer limpar filtros/ver todas quando adequado. | Recuperar a lista sem criar duplicatas por engano. |
| Cabeçalho mostrava detalhe técnico de sincronização e a falha permanecia como erro genérico. | Horário da última atualização, aviso específico e Tentar novamente. Limpar aviso após sucesso. | Entender o estado do app e como recuperar, preservando o formulário. |
| O assistente repetia o propósito em vários blocos e havia painéis extras de percentuais/motivação. | Um propósito por área, orientação curta e controles existentes; retirar os blocos repetidos da lateral. | Dar espaço à conversa sem competir com a atividade principal. |
| Cards de projeto não mostravam a próxima ação já definida. | Incluir o próximo passo no card, ou informar que ele pode ser escolhido. | Decidir qual projeto retomar com mais contexto. |

A agenda continua acessível: não há bloqueio que exija escolher um passo para consultar outras atividades. Cabeçalho, busca, filtros e menus permanecem disponíveis. No celular, “Nova atividade” tem texto visível, em vez de depender apenas do ícone +. A navegação informa a área atual e os ícones têm nomes acessíveis/tooltips.

## Escolha transparente da próxima atividade

A seleção inicial usa atividades pendentes cujo horário já chegou ou que não têm horário. Prioriza as programadas pelo horário e, depois, a prioridade cadastrada. Não é uma recomendação produzida pela IA. Uma atividade futura não é escolhida silenciosamente para começar antes da hora; a pessoa pode escolhê-la explicitamente, mantendo o horário original.

A escolha pertence à página atual: não muda agenda, próxima ação do projeto ou dados de outro aparelho. O início passa pela revisão já existente, sem outra confirmação. Sessões reais continuam sincronizadas/persistidas pelo backend. Dedicação já cumprida é apresentada como bloco extra opcional; nunca como entrega automaticamente concluída. Pausas continuam com mínimo de cinco minutos e novo foco por ação explícita.

Conversa a dois mantém controles e consentimentos próprios. Voltar à conversa não liga o microfone nem reinicia turno. Nenhum conteúdo privado da conversa foi incluído no assistente externo.

## Validação e critérios de aceite

Build/TypeScript e inspeção visual de Meu dia, próxima atividade e confirmações em desktop/celular emulado. A suíte de navegador cobre os fluxos anteriores e acrescenta: atividade futura somente após escolha explícita; nome visível antes de confirmar início; cancelamento sem iniciar/mudar horário; busca vazia e recuperação da lista; métricas recolhidas por padrão; falha de sincronização sem perda do texto do formulário; retorno da conversa em andamento. Microfone e requisições externas permanecem bloqueados nos testes sintéticos.

Critérios: tarefa identificável antes de iniciar; um caminho principal na conta vazia; nenhuma escrita ao escolher; acesso livre à agenda; erro de sincronização recuperável; atividade, sessão e dados preservados. Os 235 testes de backend seguem no CI separado. Não houve mudança de schema, permissão, túnel ou serviço de IA.

## Navegação móvel e instalação

O celular passa a ter um botão **Menu** no cabeçalho, com as sete áreas nomeadas, uma explicação curta de cada espaço e indicação da área atual. A barra lateral de ícones deixa de ocupar a largura da atividade. Instalação, lembretes e saída da conta ficam nesse menu; no desktop permanecem na lateral. Trocar de área por clique leva ao título correspondente; sincronização continua sem deslocar a página.

**Usar Ritmo como aplicativo** também está disponível na tela de acesso. Sai o botão flutuante que podia cobrir o conteúdo. O diálogo de instalação mantém as instruções e só oferece o prompt quando o navegador realmente disponibiliza `beforeinstallprompt`. Abrir a ajuda não solicita instalação. Os diálogos mantêm foco, Tab/Shift+Tab, Escape e retorno ao controle de origem; o menu fecha ao mudar para a largura de desktop.

Build local e imagem Docker aprovados. São agora 26 casos de navegador (13 cenários em Android emulado e desktop), incluindo acesso a todas as áreas, saída, foco, redimensionamento e instalação simulada sem acionar o instalador real. Imagens inspecionadas; validação física com TalkBack ainda necessária. Sem alteração de banco, timer, captura, permissões ou fornecedor de IA.

## Próxima rodada de UX

1. Validar com pessoas usando o app: localizar a primeira ação, começar/cancelar, voltar após interrupção e distinguir ideia, atividade, rotina e projeto. Observar dúvidas antes de propor novos recursos.
2. Observar o uso do menu nomeado e da ajuda de instalação em celular físico, especialmente a descoberta das áreas e o retorno à atividade.
3. Validar a entrega preparada de [criação de atividade dentro do projeto](atividades-no-projeto.md): mesma revisão de foco/pausa, criação e vínculo numa transação e tentativa repetida sem duplicação. A publicação depende da migração aditiva 12; não foi aplicada silenciosamente à produção.
4. Revisar contraste e tamanho dos textos secundários em dispositivo físico, com TalkBack e teclado. Os testes de emulação não equivalem a certificação de acessibilidade.

O roteiro sugerido é pedir “quero começar algo que venho adiando”, “mudei de ideia” e “voltei depois de alguns dias”, observando se a pessoa entende o que acontecerá no próximo clique. Não houve contato com participantes nem publicação de campanhas nesta entrega.

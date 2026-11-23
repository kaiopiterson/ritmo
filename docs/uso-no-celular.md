# Uso no celular e testes de fluxo

Entrega de 22/11/2026, a partir dos itens 2 e 1 da revisão complementar.

## Interação

No celular, **Menu** abre as sete áreas com nomes e propósitos, controles da conta, lembretes e **Usar Ritmo como aplicativo**. A área atual fica indicada; escolher outra área fecha o menu e leva ao seu título. O cabeçalho permanece acessível durante a rolagem. A instalação também fica na tela de acesso e na lateral do desktop; não há botão flutuante sobre a atividade. Abrir a ajuda não dispara o instalador. Escape fecha e devolve o foco ao controle de origem.

Botões mantêm alvos de pelo menos 44 × 44 pixels CSS, inclusive ícones, início/pausa/retomada/conclusão, barra de continuidade e ações da conversa. O ícone pode continuar menor: a área acionável é que aumenta. Campos de duração recebem `inputMode="numeric"`, preservando os limites reais do formulário/servidor. E-mail indica teclado de e-mail, sem capitalização/correção, e o preenchimento automático distingue criar conta e entrar. O chat indica a tecla Enviar. O teclado concreto continua sendo escolha do navegador/sistema.

Oito usos de `window.confirm` foram substituídos por um diálogo do app. Ele informa a ação e os dados afetados, começa em **Cancelar**, mantém Tab/Shift+Tab entre suas ações e aceita Escape para cancelar. Ao fechar, devolve o foco ao botão de origem quando ele ainda existe, sem rolar a página. Confirmações dentro das configurações funcionam sobre o diálogo já aberto. Perda/troca de conta ou saída da página cancela a confirmação pendente. Pedidos simultâneos não enfileiram ações antigas.

Os controles de início, revisão de propostas e consentimento continuam nos fluxos existentes: não foi acrescentada outra confirmação. Cancelar uma exclusão não dispara requisição de escrita. Títulos dos diálogos de formulário agora têm nome acessível. Os scripts antigos de QA foram ajustados para clicar nas novas confirmações explicitamente, em vez de aceitar caixas nativas automaticamente.

## Testes contínuos

O workflow executa os cenários em Chromium completo, nas configurações de Android emulado (Pixel 7) e desktop. O total cresce a cada entrega e fica registrado em [Validação](../VALIDACAO.md); os fluxos incluem:

- Cadastro, dicas de teclado e preenchimento automático.
- Atividade sem início automático; revisão antes de iniciar foco.
- Continuidade entre telas e recarga, com horário final preservado e pausa explícita.
- Proposta simulada da IA persistida, editável e salva somente por confirmação, sem iniciar foco.
- Confirmação sobre configurações: foco seguro, Tab/Shift+Tab, Escape, cancelamento e exclusão efetiva.
- Sincronização real de oito segundos sem deslocar a página e contexto de Ideias separado.
- Encerrar/apagar conversa apenas ao confirmar, sem ligar o microfone.
- Controles medidos com mínimo de 44 × 44 e ausência de rolagem horizontal, inclusive a 320 px.
- Confirmação cancelada ao perder autenticação, preservando o histórico.

Também verificam a próxima atividade antes de iniciar, filtros/estados vazios, recuperação de sincronização sem perder formulário, navegação pelas sete áreas e instalação em contexto autenticado/anônimo. O prompt do navegador é simulado somente no teste; instalar de fato e usar TalkBack exigem validação física. Não há promessa de cobertura de todas as telas. Erros JavaScript e tentativas de abrir o microfone falham nos testes. O contador de microfone permanece no processo de teste, inclusive após recargas.

O servidor de teste usa a API real com SQLite temporário, apenas em `127.0.0.1:8173`. O Next roda em `127.0.0.1:4173`. A resposta da IA é simulada exclusivamente no servidor `e2e/server.py`; nenhum código de simulação foi ligado à aplicação de produção. O processo exige `RITMO_E2E=1`, não lê `.env`, descarta chaves herdadas, desliga captura/manutenção de áudio e cria sua própria base temporária. Os testes de navegador bloqueiam requisições externas. Não usam contas, PostgreSQL, volumes, chaves, áudio ou quotas reais.

## Executar

Na raiz, instale `backend/requirements.txt` em um ambiente Python 3.12 ou compatível. No frontend, instale pelo lockfile e construa com `API_URL=http://127.0.0.1:8173`. Na pasta `e2e`, execute:

```text
npm ci
npx playwright install --with-deps chromium
npm test
```

As portas 4173 e 8173 precisam estar disponíveis. Não há reutilização silenciosa de servidor existente. Se o Python do ambiente não for encontrado como `python`, defina `E2E_API_COMMAND` com o comando desse ambiente seguido de `server.py`. Para usar um Chrome local no Windows, `PLAYWRIGHT_CHROMIUM_EXECUTABLE` pode indicar o caminho do executável; o CI utiliza o Chromium instalado pelo Playwright. No Windows, instale o navegador sem `--with-deps`, que prepara dependências Linux.

O CI faz instalação, build e testes sem segredos/deploy; conserva diagnóstico de falhas por três dias no repositório. Ações fixadas por SHA, dependências de teste em lockfile separado. `e2e/test-results` e relatórios são privados/ignorados no Git. A execução usa os minutos e armazenamento de Actions da conta, sem contratar serviços novos.

## Limites

Emulação não substitui teste físico com Android/Samsung Internet e TalkBack. Nesta entrega não há certificação completa de acessibilidade, APK, novas permissões ou promessa de gravação em segundo plano. As regras de dados, pausas, confirmação, compartilhamento e processamento continuam as anteriores. Os 235 testes de backend seguem como check separado; não houve mudança de schema ou migração.

O CI detectou que o filtro de rotina excedia a largura no desktop Linux a 320 px. A barra de filtros agora permite que o seletor passe para outra linha ao lado das abas, sem reduzir os alvos de toque. O teste compacto reserva também espaço de barra de rolagem e registra os elementos que excederem a largura, sem esconder conteúdo com `overflow-x: hidden`.

Referências: [padrão de alertdialog](https://www.w3.org/WAI/ARIA/apg/patterns/alertdialog/), [inputmode](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Global_attributes/inputmode), [Playwright no CI](https://playwright.dev/docs/ci-intro).

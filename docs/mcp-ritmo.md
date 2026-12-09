# Conectar assistentes ao Ritmo

O gateway MCP usa `https://mcp.cortexlab.software/mcp`. Após a publicação, a descoberta OAuth e a lista de ferramentas autenticada indicam que a integração está disponível; consulte o estado do deploy no GitHub Actions e a revisão em `/api/version` para confirmar qual versão está em execução.

Cada pessoa autoriza sua própria conta do Ritmo por OAuth com PKCE S256. O cliente não recebe a senha ou o cookie do Ritmo. A tela de autorização identifica a conta conectada, o endereço de retorno e as permissões pedidas. Entre no Ritmo com senha ou Google antes de autorizar; se a tela pedir login, abra o Ritmo, entre e retorne à tela de autorização. Para revogar, abra **Conta e acesso → Conexões com assistentes** e escolha **Desconectar**.

## Operações

O assistente pode consultar atividades pendentes, rotinas, ideias e projetos. Pode guardar ideias e criar projetos quando solicitado. Para criar rotinas e atividades, ele prepara uma proposta e apresenta seus detalhes; a pessoa pode confirmá-la explicitamente no chat ou na tela inicial do Ritmo. A confirmação aplica exatamente a proposta salva e não inicia o timer. É possível propor alterações do nome de uma rotina ou do título, duração, pausa, prioridade e horário de uma atividade pendente, com revisão e confirmação no chat. Propostas expiram em dez minutos e precisam ser refeitas se a agenda mudar. Uma proposta de cadastro pendente não é sobrescrita. Ideias e projetos usam identificadores de solicitação para evitar duplicatas ao reenviar. A conexão não dá acesso a conversas a dois, áudio ou transcrições.

As permissões são `ritmo:read` (consulta), `ritmo:propose` (preparação de propostas) e `ritmo:write` (confirmação de propostas e criação direta de ideias e projetos). A ferramenta de confirmação é uma operação de escrita: o cliente deve obter a confirmação explícita da pessoa para a proposta apresentada. A pessoa pode recusar a conexão. Tokens de acesso duram uma hora; tokens de renovação expiram após 30 dias, são rotacionados e podem ser revogados. A solicitação de autorização usa códigos de uso único com duração de dois minutos. Somente endereços de retorno explícitos do ChatGPT e Claude são aceitos; futuras mudanças nesses clientes podem exigir atualização da lista.

## Operação

O Compose `compose.mcp.yaml` executa o gateway em `127.0.0.1:38761` e o túnel Cloudflare dedicado `ritmo-mcp`; ambos usam `restart: unless-stopped`. O gateway comunica-se com a API pela rede Docker `assistente-rotinas_edge`; o PostgreSQL não é exposto. O recurso é habilitado no processo da API por `MCP_ENABLED=true` no arquivo privado de configuração. A migração 16 cria tabelas aditivas para clientes, consentimentos, códigos e tokens.

O arquivo `.mcp-private/tunnel.json` contém a credencial do túnel; está ignorado no Git e protegido por ACL. Preserve-o em backup privado. Para iniciar os serviços: `docker compose -p ritmo-mcp -f compose.mcp.yaml up -d`. O deploy automático ensaia as migrações sobre uma cópia isolada do backup antes de atualizar API e web, reconstrói o gateway e verifica a saúde. O túnel existente do MCP não é recriado.

## Validação antes de publicar

Validar descoberta OAuth, registro de cliente, tela de consentimento com sessão Ritmo, PKCE, acesso limitado à conta, atualização e revogação de tokens, rejeição de replay, criação idempotente, revisão de propostas e isolamento de dados. Executar o fluxo com dados fictícios em rede e banco isolados e testar a conexão real com ChatGPT e Claude quando disponíveis. A publicação não confirma por si só a configuração de um cliente externo.

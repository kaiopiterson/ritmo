# Integração MCP do Ritmo

Estado: preparação em `feat/mcp-ritmo`. O Compose isolado `compose.mcp.yaml` fornece um servidor local em `127.0.0.1:38761/mcp` e um túnel dedicado para `https://mcp.cortexlab.software/mcp`, com reinício automático enquanto o Docker Desktop estiver ativo. Responde ao handshake MCP e retorna uma lista vazia de ferramentas. Nenhum acesso a contas ou autorização está disponível; não conecte clientes a esta versão. As primitivas de verificação PKCE S256 e de endereços de retorno estão em `backend/app/mcp_security.py`, com testes isolados; elas não emitem nem validam tokens.

O arquivo `.mcp-private/tunnel.json` contém a credencial do túnel, está ignorado no Git e protegido por ACL; preserve-o em backup privado. O DNS aponta para o túnel dedicado `ritmo-mcp`, independente do túnel do site. Para iniciar os serviços existentes: `docker compose -p ritmo-mcp -f compose.mcp.yaml up -d`. A publicação atual expõe somente um handshake e saúde, sem dados ou ferramentas de conta.

Foram preparados componentes internos ainda não ligados a rotas: `mcp_adapter.py` limita consultas à conta recebida e prepara propostas revisáveis de rotina/atividade; `mcp_tokens.py` contém armazenamento de hash, verificação de escopo e público, expiração e revogação de tokens. Esses componentes exigem uma camada de autorização e migração antes do uso real; ainda não oferecem login OAuth nem ferramentas disponíveis no servidor.

`mcp_authorization.py` prepara códigos temporários de uso único vinculados a conta, cliente, redirecionamento, público, escopos e PKCE S256. `mcp_consent.py` vincula uma solicitação à sessão e à conta já autenticadas e permite aprová-la uma única vez. A migração aditiva 16 foi preparada e testada em SQLite temporário; ela ainda não foi aplicada no ambiente. Os chamadores ainda precisam autenticar a sessão, validar o cliente e o público, implementar CSRF, obter consentimento na interface e confirmar a transação antes de devolver o token. Os endpoints e a tela de consentimento ainda não foram implementados.

O objetivo é permitir que cada pessoa conecte sua conta Ritmo a clientes MCP remotos, como ChatGPT e Claude, para consultar e propor a criação de atividades, rotinas, ideias e projetos. A conexão é individual e revogável.

## Limites da versão inicial

- Expor apenas dados da conta autorizada necessários à operação solicitada. Áudio, transcrições e conversas a dois ficam fora do escopo inicial.
- Criar propostas de alteração revisáveis no Ritmo. A confirmação deve identificar a proposta, seus dados e a conta; a IA não confirma em nome da pessoa.
- Não iniciar foco ou alterar horários pela chegada de um lembrete. Ao sugerir atividades longas, preservar a regra de blocos de até 30 minutos com pausas de pelo menos 5 minutos.
- O usuário pode revogar a integração sem encerrar suas outras sessões. Nunca fornecer senha, cookie ou token Android ao modelo.

## Peças necessárias

1. Servidor MCP remoto via Streamable HTTP no domínio HTTPS existente; integrar ao proxy atual sem expor porta ou banco adicionais.
2. Autorização OAuth para clientes externos com descoberta de recurso protegido, PKCE, validação de client e redirect, consentimento explícito por conta, proteção contra replay e tokens de acesso específicos do MCP. A sessão Android atual não atende a esses requisitos. Avaliar um servidor de autorização consolidado antes de implementar; não implementar o protocolo apenas com base nesta nota.
3. Escopos separados de leitura e proposta; credenciais armazenadas com hash, expiração e revogação por conexão. Garantir segregação entre usuários e acesso negado a recursos de conversa.
4. Ferramentas iniciais: consultar rotinas e agenda resumida, consultar ideias e projetos, propor rotina, propor ideia, propor projeto e propor atividade. Argumentos validados; resultados paginados e sem dados de terceiros.
5. Persistir propostas e exibi-las no Ritmo para confirmação explícita. Reaproveitar `backend/app/assistant_registration.py` e suas validações quando adequado, estendendo o formato de forma compatível. Evitar que repetição de chamada crie duplicatas.
6. Adicionar tela para autorizar, consultar e revogar conexões. Google e senha continuam usando o login já existente.
7. Testar isolamento de contas, escopos, expiração e revogação, PKCE, redirects, ataques de replay, idempotência, confirmação e integração MCP real com os clientes suportados antes da publicação.

## Fontes técnicas

- [Autorização de servidores MCP no SDK Python](https://github.com/modelcontextprotocol/python-sdk/blob/main/docs/run/authorization.md).
- [Conectores MCP remotos no Claude](https://support.claude.com/en/articles/11175166-get-started-with-custom-connectors-using-remote-mcp).

# Conectar a conta ChatGPT ao Ritmo

## Estado atual

O login integrado **não está habilitado**. A conexão por chave de API já existe, mas é um produto de acesso diferente do que o usuário solicitou. O guia de copiar contexto e abrir ChatGPT é manual e não deve ser apresentado como vínculo de contas ou sincronização automática.

A documentação oficial distingue autenticação de identidade e permissão para usar o plano ChatGPT. Somente receber nome/e-mail por OAuth não permite atender às conversas do Ritmo usando a assinatura da pessoa.

Para apps hospedados, o caminho documentado depende de registro/habilitação com a OpenAI. O fluxo de aplicações locais/open-source usa callback em loopback e não substitui um login HTTPS público no navegador do celular.

## Dados preparados para solicitar a integração

- **Aplicativo:** Ritmo — Assistente Inteligente de Rotinas.
- **Endereço:** https://ritmo.cortexlab.software.
- **Modalidade:** aplicação web/PWA hospedada em servidor próprio, com contas locais e acesso por computador e celular.
- **Objetivo:** cada pessoa autorizar sua própria conta ChatGPT para conversar dentro do Ritmo, com o contexto de suas rotinas e objetivos.
- **Permissões desejadas:** identidade autenticada e autorização para inferência elegível usando o plano/limites de cada pessoa. Identidade isolada não atende ao objetivo.
- **Callback HTTPS proposto:** https://ritmo.cortexlab.software/api/auth/openai/callback.
- **Estado do callback:** proposto para registro; ainda não implementado, registrado ou validado com a OpenAI.
- **Responsável, organização e contato:** preencher com os dados que o proprietário escolher fornecer. Nenhum contato foi inventado ou enviado.

### Texto do pedido, pronto para revisão

> Gostaria de habilitar Sign in with ChatGPT no Ritmo, uma aplicação web/PWA de gestão de rotinas, tarefas, foco e pausas hospedada em https://ritmo.cortexlab.software. Cada usuário possui uma conta independente no aplicativo.
>
> Queremos que a pessoa entre com sua própria conta ChatGPT e autorize as interações do assistente dentro do Ritmo usando seu plano e limites elegíveis. Precisamos dessa permissão de inferência, além da identidade de login.
>
> O assistente recebe apenas o contexto autorizado da conta atual: objetivo, preferências, rotinas, categorias, tarefas, timer, resumo de produtividade e mensagens recentes. Notas privadas de tarefas, senhas e chaves não fazem parte desse contexto. Alterações na agenda exigem confirmação explícita.
>
> Solicitamos orientação sobre elegibilidade, registro do cliente, permissões de uso do plano e callback HTTPS para essa modalidade hospedada.

O pedido não foi enviado. A inscrição ou aprovação do proprietário é uma etapa externa ao código do aplicativo.

## O que falta após a habilitação

1. Receber e configurar o client ID próprio do Ritmo, o método de autenticação registrado e, se aplicável, o segredo do cliente no servidor.
2. Registrar o callback exato aprovado pela OpenAI.
3. Implementar autorização OAuth/OIDC com PKCE, state, nonce, transações de uso único com expiração e validação de assinatura/issuer/audience do ID token.
4. Vincular a identidade verificada à conta correta do Ritmo, sem associar contas somente pela igualdade de e-mail.
5. Conferir a autorização de uso do plano antes de liberar inferência. Um login bem-sucedido de identidade não deve aparecer como IA conectada se essa autorização estiver ausente.
6. Proteger tokens por usuário, tratar renovação/revogação e adaptar as requisições de inferência ao contrato fornecido para o cliente registrado.
7. Testar com uma autorização real do usuário, incluindo celular, cancelamento, expiração, troca de conta e isolamento de dados, antes de publicar o botão de login funcional.

## Referências oficiais

- [Visão geral de Sign in with ChatGPT](https://developers.openai.com/siwc/quickstart)
- [Login em um site e requisitos de registro](https://developers.openai.com/siwc/website)
- [Uso do plano e distinção de aplicações hospedadas](https://developers.openai.com/siwc/token-sharing-open-source)
- [Solicitar um cliente](https://developers.openai.com/siwc/request-client-id)
- [Formulário de interesse da OpenAI](https://openai.com/form/sign-in-with-chatgpt-interest/)

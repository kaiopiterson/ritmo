# Acesso com Google no Ritmo

## Situação

O código de cadastro, entrada e vínculo explícito está preparado. A autenticação Google permanece oculta até o administrador configurar um cliente OAuth no Google Cloud e preencher `.env.google`. Nenhuma credencial é necessária para continuar usando e-mail e senha.

## Criar o cliente OAuth

1. No [Google Cloud Console](https://console.cloud.google.com/), crie ou escolha um projeto dedicado ao Ritmo.
2. Configure a tela de consentimento/Google Auth Platform com o nome e os dados de contato escolhidos pelo responsável. Para teste, mantenha o app em modo de teste e adicione os usuários de teste. Antes de oferecer cadastro público, conclua a publicação e os requisitos que o Console mostrar.
3. Crie um cliente OAuth do tipo **Aplicativo da Web**.
4. Em origens JavaScript autorizadas, adicione `https://ritmo.cortexlab.software`.
5. Em URIs de redirecionamento autorizados, adicione exatamente `https://ritmo.cortexlab.software/api/auth/google/callback`.
6. Solicite somente os escopos básicos `openid`, `email` e `profile`. O Ritmo não precisa de acesso ao Gmail, Drive, Agenda ou Contatos.
7. Copie o ID e o segredo do cliente para o arquivo privado `.env.google` na raiz do projeto, sem os enviar pelo chat, e-mail ou Git. Use `.env.google.example` como modelo. O arquivo real está ignorado pelo Git.
8. Recrie somente a API do Ritmo com as instruções de operação do projeto. A configuração não altera portas, banco de dados nem túnel. Verifique `/api/auth/google/config`; `enabled: true` confirma apenas que a configuração tem formato presente, não que um login real já foi testado.

Guarde uma cópia protegida de `.env.google` junto às demais credenciais de recuperação. Não imprima os valores em logs ou relatórios. Se o segredo for trocado no Console, atualize o arquivo privado e recrie a API.

## Habilitar login Google no APK nativo

O APK nativo 1.4.1 já está publicado; login por senha funciona até configurar o cliente Android. Login por senha funciona; o Credential Manager só fica habilitado quando `GOOGLE_ANDROID_CLIENT_ID` estiver configurado no servidor.

1. No Google Cloud Console, crie um cliente OAuth do tipo **Android** para o pacote `software.cortexlab.ritmo`.
2. Use o SHA-1 do certificado de release: `F4:B7:15:36:2C:82:A9:E9:0D:8B:D6:5D:4B:36:6B:7D:5D:09:4A:EB`.
3. Preserve `GOOGLE_CLIENT_ID` e `GOOGLE_CLIENT_SECRET` do cliente Web existente. Acrescente o ID do cliente Android ao `.env.google` privado como `GOOGLE_ANDROID_CLIENT_ID=<ID do cliente Android>`. `.env.google.example` mostra a variável vazia; nunca grave IDs reais ou segredos no Git.
4. Recrie somente a API do Ritmo (`docker compose up -d --no-deps api` no diretório do projeto). Não é necessária migração, mudança de banco ou túnel.
5. Confirme que `GET /api/auth/android/google/challenge` retorna HTTP 200 e um desafio de uso único; depois teste a entrada no APK. Esse teste verifica a configuração, mas não substitui a validação de login num aparelho real.

O ID Android é um identificador OAuth público, mas deve permanecer na configuração do servidor. O APK usa o client ID Web como audiência do token e o servidor confere também o cliente Android autorizado (`azp`).

## Como entram as contas existentes

Uma pessoa com conta Ritmo entra primeiro com a senha atual, abre **Conta e acesso**, confirma a senha e escolhe o Google. O vínculo só termina se a sessão original continuar ativa e for a mesma que começou o fluxo. Uma conta Google já associada a outro Ritmo não pode ser transferida.

Ter o mesmo e-mail nos dois serviços não combina contas automaticamente. Se o e-mail já estiver cadastrado no Ritmo, a pessoa entra com a senha existente e vincula o Google dentro da conta. Assim atividades, projetos, conversas e consentimentos permanecem na conta original.

Uma conta criada somente com Google não pode remover seu único método de entrada. Uma conta que também tem senha pode desvincular o Google após confirmar a senha; sessões abertas por Google são encerradas. Os dados do Ritmo permanecem.

Novos cadastros com Google exigem aceitação dos termos atuais na tela de cadastro. A entrada por Google numa conta já existente não altera essa aceitação.

## Segurança e privacidade

O Ritmo usa o identificador estável `sub` fornecido pelo Google para reconhecer a conta e verifica assinatura, emissor, público, validade, nonce e e-mail verificado. O fluxo usa `state`, PKCE e cookie temporário ligado ao navegador, com validade de dez minutos. Códigos e tokens não são guardados no banco; parâmetros do callback são retirados do log de acesso.

Nome e e-mail são usados para criar a conta; o e-mail apresentado pode ser atualizado no vínculo Google, enquanto o e-mail local do Ritmo permanece intacto. Nenhum token de acesso ou atualização é persistido. Conteúdo de tarefas, projetos e conversas a dois não é enviado ao Google para autenticar. As regras de retenção existentes do Ritmo e os controles separados de consentimento da conversa continuam valendo.

A página `/privacidade` explica o uso dos dados ao usuário. Antes do lançamento público, o responsável deve preencher e revisar os contatos e os documentos legais da tela de consentimento do Google e do próprio Ritmo.

## Dados e migração

A migração 13 é aditiva: acrescenta o provedor de sessão e a opção de entrada por senha, além das tabelas de identidade e fluxo temporário. Usuários, senhas, sessões anteriores, atividades e demais registros existentes não são apagados nem convertidos. Faça o backup operacional padrão antes de atualizar a API e confirme a migração no registro de schema.

O Ritmo ainda é uma PWA. Um futuro aplicativo Android deverá iniciar o acesso Google pelo navegador/sistema e usar o fluxo recomendado de credenciais Android; não deve incorporar um segredo OAuth de servidor no APK nem presumir que o callback web é um callback nativo.

## Referências

- [OpenID Connect do Google](https://developers.google.com/identity/openid-connect/openid-connect)
- [OAuth 2.0 para aplicações Web no servidor](https://developers.google.com/identity/protocols/oauth2/web-server)
- [Verificação de tokens ID pela biblioteca Google Auth](https://google-auth.readthedocs.io/en/latest/reference/google.oauth2.id_token.html)

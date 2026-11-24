# App Android do Ritmo

O APK publicado na produção ainda é a Trusted Web Activity 1.0.0 e abre o Ritmo pelo Chrome. O download fica somente nos menus lateral e móvel após entrar na conta. Não aparece na tela de acesso nem em Meu dia. Um candidato nativo Kotlin/Jetpack Compose 1.1.0, com widget, foi preparado no repositório separado `ritmo-app` e está staged no branch `feat/native-android-release-1-1`; ele ainda não substituiu o arquivo servido em produção. O caminho público e o botão permanecem os mesmos: `/downloads/ritmo-android.apk` e **Baixar app Android**.

Os endpoints Bearer revogáveis e login Google nativo já estão na API publicada (PR #13). O login por senha está disponível; o login Google via Credential Manager ainda precisa do cliente OAuth Android e de `GOOGLE_ANDROID_CLIENT_ID` no ambiente privado da API, variável que hoje está ausente. O ID web existente continua como audiência do token. Cadastro e vínculo inicial de conta ainda acontecem pelo site.

## Instalação

1. Entre no Ritmo, abra o menu lateral (ou o menu móvel) e escolha **Baixar app Android**. O endereço direto é `https://ritmo.cortexlab.software/downloads/ritmo-android.apk`. Até a aprovação e publicação do candidato, esse endereço continua entregando a TWA 1.0.0.
2. Se o Android pedir, permita temporariamente a instalação de aplicativos pelo navegador que fez o download.
3. Abra o Ritmo e entre com a mesma conta usada no site.

O Android pode mostrar um aviso porque a instalação é feita diretamente pelo site, fora da Play Store. Confirme que o endereço de download é `ritmo.cortexlab.software`.

## Identidade e verificação

- Pacote: `software.cortexlab.ritmo`
- Versão: `1.0.0` (código 2)
- Certificado SHA-256: `1A:75:94:A7:A0:38:16:B2:73:AD:89:5A:3F:8A:33:51:07:A4:91:FC:AC:D2:35:08:17:D3:21:CB:1C:4C:D2:B8`
- SHA-256 do APK inicial: `680CC67D36A5A3E82AD2E0323D23863DF7E8D8AB501414862A028BC35BCBC65A`
- Associação Android: `https://ritmo.cortexlab.software/.well-known/assetlinks.json`

## Candidato nativo 1.1.0

- PR Android: `https://github.com/kaiopiterson/ritmo-app/pull/1` (aberto; CI de debug/release aprovado).
- Pacote: `software.cortexlab.ritmo`; código de versão: `3`.
- SHA-256 do APK candidato: `11d4eb6bf69a14e1834ecbbc9d30bd6fa78a21cd9a3d20a6827dad35d95a8a16`.
- A assinatura v2 foi verificada; o SHA-256 do certificado coincide com a TWA publicada. O mesmo URL e o mesmo QR (se usado) continuarão válidos após trocar o arquivo.
- O app compila localmente e pela CI. Ainda não foi instalado em aparelho físico; Google nativo depende de configurar o client ID Android no servidor.

O artefato foi gerado pelo Bubblewrap e a assinatura APK v1, v2 e v3 foi validada. O relatório PageSpeed do Bubblewrap não ficou disponível na geração por resposta HTTP 429; isso não impede a compilação, mas é uma checagem pendente. Login e fluxos de uso ainda precisam de confirmação num aparelho Android real.

## Próximas versões

Preserve `private/ritmo-release.p12` e as senhas em `private/signing.env` num backup privado e protegido. A chave é permanente: sem ela, versões novas não poderão atualizar esta instalação. Nunca inclua os arquivos de `private/` em Git, APK, QR ou mensagens.

O APK publicado continua sendo uma TWA até a troca aprovada. O candidato nativo adiciona o widget de foco e uma tela de foco Android; o restante (projetos, rotinas, ideias, conversas e gravação) permanece no site nesta primeira entrega. A gravação de conversa nativa está fora deste primeiro corte.

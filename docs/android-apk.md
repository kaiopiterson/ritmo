# App Android do Ritmo

O APK atualmente publicado usa Trusted Web Activity e abre o Ritmo em tela cheia pelo Chrome. Ele reaproveita as contas, a agenda e os dados sincronizados do site. O arquivo público é `frontend/public/downloads/ritmo-android.apk`; o download fica somente nos menus lateral e móvel após entrar na conta. Não aparece na tela de acesso nem em Meu dia. A versão Kotlin nativa com widget está em desenvolvimento no repositório separado `ritmo-app`; ela ainda não substituiu o APK publicado.

O backend preparado para o app nativo adiciona sessões Bearer revogáveis e login Google via Credential Manager com nonce de uso único; essa API ainda não está publicada. Para habilitar Google no Android, crie no Google Cloud um cliente OAuth do tipo Android para `software.cortexlab.ritmo` com SHA-1 `F4:B7:15:36:2C:82:A9:E9:0D:8B:D6:5D:4B:36:6B:7D:5D:09:4A:EB`, depois configure `GOOGLE_ANDROID_CLIENT_ID` no ambiente privado da API. O ID web existente continua como audiência do token. Cadastro e vínculo inicial de conta ainda acontecem pelo site.

## Instalação

1. Entre no Ritmo, abra o menu lateral (ou o menu móvel) e escolha **Baixar app Android**. O endereço direto é `https://ritmo.cortexlab.software/downloads/ritmo-android.apk`.
2. Se o Android pedir, permita temporariamente a instalação de aplicativos pelo navegador que fez o download.
3. Abra o Ritmo e entre com a mesma conta usada no site.

O Android pode mostrar um aviso porque a instalação é feita diretamente pelo site, fora da Play Store. Confirme que o endereço de download é `ritmo.cortexlab.software`.

## Identidade e verificação

- Pacote: `software.cortexlab.ritmo`
- Versão: `1.0.0` (código 2)
- Certificado SHA-256: `1A:75:94:A7:A0:38:16:B2:73:AD:89:5A:3F:8A:33:51:07:A4:91:FC:AC:D2:35:08:17:D3:21:CB:1C:4C:D2:B8`
- SHA-256 do APK inicial: `680CC67D36A5A3E82AD2E0323D23863DF7E8D8AB501414862A028BC35BCBC65A`
- Associação Android: `https://ritmo.cortexlab.software/.well-known/assetlinks.json`

O artefato foi gerado pelo Bubblewrap e a assinatura APK v1, v2 e v3 foi validada. O relatório PageSpeed do Bubblewrap não ficou disponível na geração por resposta HTTP 429; isso não impede a compilação, mas é uma checagem pendente. Login e fluxos de uso ainda precisam de confirmação num aparelho Android real.

## Próximas versões

Preserve `private/ritmo-release.p12` e as senhas em `private/signing.env` num backup privado e protegido. A chave é permanente: sem ela, versões novas não poderão atualizar esta instalação. Nunca inclua os arquivos de `private/` em Git, APK, QR ou mensagens.

O APK publicado é uma TWA e depende de conexão com o Ritmo. O timer pode ser reconstruído pelo app web, mas gravação de conversa em segundo plano continua sujeita às limitações do navegador. A versão nativa em desenvolvimento substitui a TWA como aplicativo Android e adiciona um widget de foco; gravação de conversa nativa continua fora do primeiro corte.

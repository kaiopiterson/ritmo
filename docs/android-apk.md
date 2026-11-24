# App Android do Ritmo

O primeiro APK usa Trusted Web Activity e abre o Ritmo em tela cheia pelo Chrome. Ele reaproveita as contas, a agenda e os dados sincronizados do site. O arquivo público é `frontend/public/downloads/ritmo-android.apk`; a tela de acesso exibe um botão de download e um QR, e a experiência autenticada oferece o download em Meu dia e nos menus lateral e móvel.

## Instalação

1. Baixe o APK em `https://ritmo.cortexlab.software/downloads/ritmo-android.apk` ou escaneie o QR exibido na página de entrada do Ritmo.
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

O APK é uma TWA e depende de conexão com o Ritmo. O timer pode ser reconstruído pelo app web, mas gravação de conversa em segundo plano continua sujeita às limitações do navegador. Uma versão com gravação nativa exige serviço Android de primeiro plano, permissão explícita e notificação persistente.

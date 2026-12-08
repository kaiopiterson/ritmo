# App Android do Ritmo

O APK nativo Kotlin/Jetpack Compose 1.6.0 (código 9) foi gerado a partir da `main` `7420415f3c95b170b22f7cc5eda093a42eee0f92` de `kaiopiterson/ritmo-app`. Mantém pacote e certificado, permitindo atualizar a instalação existente. O download continua somente nos menus lateral e móvel após login; não aparece na tela de acesso nem em Meu dia. O caminho e o botão permanecem `/downloads/ritmo-android.apk` e **Baixar app Android**.

Os endpoints Bearer revogáveis e login Google nativo estão na API publicada (PR #13). O login por senha está disponível; o login Google via Credential Manager ainda precisa do cliente OAuth Android e de `GOOGLE_ANDROID_CLIENT_ID` no ambiente privado da API, variável que hoje está ausente. O ID web existente continua como audiência do token. O procedimento para habilitar o ID está em [Acesso com Google](acesso-google.md). Cadastro e vínculo inicial de conta ainda acontecem pelo site.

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

## APK nativo publicado 1.4.1

- Fonte: `kaiopiterson/ritmo-app` na `main` `728dfcfc005129a7af4b22762ec32063e3e88dfa` (PR #8). A revisão funcional anterior, `9a1421bdecb4bca1d26237595c16a61f74199917`, inclui o ajuste do cabeçalho da agenda.
- Pacote `software.cortexlab.ritmo`, versão `1.4.1`, código `7`; APK assinado de aproximadamente 2,4 MB.
- SHA-256: `a7304598f299751456b84327ede28ab1ae085b4f905cb1f1288da3331ac767ca`.
- Inclui o conteúdo da 1.4.0 e o ajuste mais recente no cabeçalho da agenda.
- Certificado SHA-256: `1a7594a7a03816b273ad895a3f8a335107a491fcacd2350817d321cb1c4cd2b8`; mantém a assinatura da instalação anterior.
- CI Android e build release local passaram; pacote, versão e assinatura foram conferidos. A gravação, reconstrução do áudio e transcrição ainda precisam de validação física no aparelho.

## APK nativo 1.6.0

- Fonte: `kaiopiterson/ritmo-app` na `main` `7420415f3c95b170b22f7cc5eda093a42eee0f92` (PR #10).
- Pacote `software.cortexlab.ritmo`, versão `1.6.0`, código `9`; APK assinado de 2.531.373 bytes.
- SHA-256: `2fd91f29388fa7fe014914f6c81608afa96c223f2beac322f1d0e8cea08e442f`.
- Certificado SHA-256: `1a7594a7a03816b273ad895a3f8a335107a491fcacd2350817d321cb1c4cd2b8`, igual ao APK publicado anteriormente.
- O build release local foi concluído; pacote, versão, assinatura e hash foram conferidos. A instalação em aparelho físico não foi testada nesta entrega.
- PR #26 integrado no commit `8b21a8ab55920933ba3d7a4f9dd205af82d8e778`; o arquivo está publicado em `https://ritmo.cortexlab.software/downloads/ritmo-android.apk`. Hash, pacote `software.cortexlab.ritmo`, versão 1.6.0 e certificado foram conferidos a partir do download público.

## Histórico do APK nativo 1.4.0

- Fonte: `kaiopiterson/ritmo-app` na `main` `1a3b62fec5ddce6ddc2df9beb2f8b7058bba5e61`.
- Pacote `software.cortexlab.ritmo`, versão `1.4.0`, código `6`; APK assinado de aproximadamente 2,4 MB.
- SHA-256: `d85f57a7032386e5935a110f5f1a4472bfefd8a889e594ab7dd6143fdab94fa2`.
- Inclui gravação Ogg/Opus durante conversa consentida, transcrição/revisão, convites e controles de privacidade; edição de ideias, projetos, tarefas, rotinas e conta; widgets 2×2 e 4×2 separados.
- A gravação só funciona após autorização de áudio e transcrição pelas duas contas e início explícito da conversa. Android mantém notificação de microfone ativo; captura requer Android 10 ou posterior. O APK não grava atividades de foco.
- Build e assinatura locais foram validados. A gravação, reconstrução do áudio e transcrição ainda precisam de validação física no aparelho.

## Histórico do APK nativo 1.3.0

- Fonte: `kaiopiterson/ritmo-app` na revisão `1fa4758c75cf8c8aedd57bcc3f760ea0d68cf650` (main da época).
- Pacote `software.cortexlab.ritmo`, versão `1.3.0`, código `5`; APK assinado de aproximadamente 2,3 MB.
- SHA-256: `86efb212cd5f00da8a24a6ee2660a36a31a19a73984a342ec281a020cef73ff3`.
- Inclui assistente por área com autorização antes de enviar contexto à Groq, propostas revisáveis, controles de turno da conversa a dois, widget revisado e progresso em minutos/horas. Áudio e transcrição permanecem no site.
- CI Android e build local release passaram. Pacote, código e certificado foram conferidos; a instalação e os fluxos ainda precisam de validação física.
- Mantém certificado, endereço e QR, permitindo atualizar a instalação anterior.

## Histórico do APK nativo 1.2.0

- Fonte: `kaiopiterson/ritmo-app` na revisão `8fbb21a2c77ddde1402238f8dfdeaab2344bb774` (main atual).
- Pacote `software.cortexlab.ritmo`, versão `1.2.0`, código `4`; APK assinado de aproximadamente 2,2 MB.
- SHA-256: `458c5268546f45cb596f83508aca5db9fb2142b6a8f3e352a003cb5d62ca94f5`.
- A assinatura corresponde à versão anterior, permitindo atualizar a instalação existente. O mesmo endereço de download e QR continuam válidos.
- Build release local concluído e assinatura/pacote/versão conferidos. A instalação física e o login Google Android ainda precisam de validação/configuração.

## Histórico do APK nativo 1.1.0

- PR Android: `https://github.com/kaiopiterson/ritmo-app/pull/1` (integrado; CI de debug/release aprovado).
- Pacote: `software.cortexlab.ritmo`; código de versão: `3`.
- SHA-256 do APK candidato: `11d4eb6bf69a14e1834ecbbc9d30bd6fa78a21cd9a3d20a6827dad35d95a8a16`.
- A assinatura v2 foi verificada; o SHA-256 do certificado coincide com a TWA publicada. O mesmo URL e o mesmo QR (se usado) continuarão válidos após trocar o arquivo.
- O APK foi publicado em 24/11/2026; a assinatura local e o arquivo HTTPS público têm o mesmo hash acima. Ainda não foi instalado em aparelho físico; Google nativo depende de configurar o client ID Android no servidor.

O artefato foi gerado pelo Bubblewrap e a assinatura APK v1, v2 e v3 foi validada. O relatório PageSpeed do Bubblewrap não ficou disponível na geração por resposta HTTP 429; isso não impede a compilação, mas é uma checagem pendente. Login e fluxos de uso ainda precisam de confirmação num aparelho Android real.

## Próximas versões

Preserve `private/ritmo-release.p12` e as senhas em `private/signing.env` num backup privado e protegido. A chave é permanente: sem ela, versões novas não poderão atualizar esta instalação. Nunca inclua os arquivos de `private/` em Git, APK, QR ou mensagens.

O APK nativo inclui login por senha, timer e widget de foco. Projetos, rotinas, ideias, conversas e gravação permanecem no site nesta primeira entrega. A gravação de conversa nativa está fora deste primeiro corte.

# Repositório e ambiente alinhados

## Conferência de 23/11/2026

O ambiente executava `e5807fc` (criação de atividade no projeto, migração 12), enquanto a main estava em `4c08ad0`. O PR #6 estava aberto. Após aprovação explícita, foi integrado em `cf39777`, com árvore idêntica à versão publicada. Os 24 arquivos Python da API foram comparados com a fonte, sem divergências, normalizando CRLF/LF. API/web e banco estavam saudáveis.

O Compose tinha uma mudança local sem commit, Cloudflare `2026.11.0` → `2026.11.1`, já aplicada no contêiner. Foi preservada na entrega de alinhamento, sem reiniciar o conector nem alterar suas rotas.

## Publicação do APK — 24/11/2026

O PR #10 foi integrado no commit `03aa5d7`. O frontend executa essa revisão; a API permanece em `9602b74`, sem mudanças de backend nesta publicação. Não houve migração, build/recriação de API, banco ou túnel. O container web ficou saudável após o rebuild. As rotas públicas do APK (`/downloads/ritmo-android.apk`), QR e `/.well-known/assetlinks.json` retornaram HTTP 200, o certificado aponta para `software.cortexlab.ritmo` e o hash do artefato servido confere. O APK ainda depende de validação em aparelho Android.

## Publicação do APK 1.2.0 — 24/11/2026

O PR #16 (`a63ea3c`) publicou o APK da revisão atual do repositório `kaiopiterson/ritmo-app` (`8fbb21a2c77ddde1402238f8dfdeaab2344bb774`), versão 1.2.0/código 4, no mesmo caminho HTTPS `/downloads/ritmo-android.apk`. O hash baixado do endereço público é `458c5268546f45cb596f83508aca5db9fb2142b6a8f3e352a003cb5d62ca94f5`; pacote e certificado foram conferidos. O contêiner web está saudável na revisão `a63ea3c2f2c214ad7b013025eea6c4e027e1d582`. API (`f7f2cda`), banco e túnel não foram recriados; não houve migração.

## Publicação do APK 1.3.0 — 24/11/2026

O PR #18 publica a revisão `1fa4758c75cf8c8aedd57bcc3f760ea0d68cf650` da `main` de `kaiopiterson/ritmo-app`, versão 1.3.0/código 5, no mesmo caminho HTTPS `/downloads/ritmo-android.apk`. O SHA-256 do APK servido é `86efb212cd5f00da8a24a6ee2660a36a31a19a73984a342ec281a020cef73ff3`. O build Android passou no CI e localmente; pacote e certificado foram conferidos. Só o serviço web foi atualizado; API (`f7f2cda`), banco e túnel foram preservados, sem migração.

## Publicação do APK 1.4.0 — 24/11/2026

O PR #19 atualiza o download para a revisão `1a3b62fec5ddce6ddc2df9beb2f8b7058bba5e61` da `main` de `kaiopiterson/ritmo-app`, versão 1.4.0/código 6, no mesmo endereço HTTPS `/downloads/ritmo-android.apk`. SHA-256: `d85f57a7032386e5935a110f5f1a4472bfefd8a889e594ab7dd6143fdab94fa2`. O build Android e o release local passaram; pacote e certificado foram conferidos. A gravação e a transcrição Android ainda precisam de validação física. Somente o web é atualizado; API (`f7f2cda`), banco e túnel permanecem intactos, sem migração.

## Publicação do APK 1.4.1 — 25/11/2026

O APK foi compilado a partir da revisão funcional `9a1421bdecb4bca1d26237595c16a61f74199917`; o versionName 1.4.1 e o versionCode 7 foram integrados no PR Android #8, commit `728dfcfc005129a7af4b22762ec32063e3e88dfa`. SHA-256 do APK: `a7304598f299751456b84327ede28ab1ae085b4f905cb1f1288da3331ac767ca`. O PR #20 foi integrado no commit `21669a1a7e4b52b810821fa0f9ff788dd26f7b88`. `/version` e o APK público HTTPS foram conferidos: revisão, versão, hash, pacote e certificado correspondem ao esperado. Somente o contêiner web foi recriado; API, PostgreSQL, volume e túnel mantiveram os IDs anteriores, sem migração. A imagem web anterior foi preservada para rollback.

## Identificação de build

API e web recebem `RITMO_REVISION` no build, registram o SHA na etiqueta OCI `org.opencontainers.image.revision` e o retornam em `/api/version` e `/version`. As respostas trazem apenas serviço/revisão, sem autenticação ou dados pessoais, com `Cache-Control: no-store`.

O identificador é o commit fonte da imagem, preservado nos reinícios. Sem argumento ou com formato inválido, a resposta é `unknown`. Não é atestado criptográfico do conteúdo: depende de construir a fonte limpa, preservar o artefato e conferir o CI.

```powershell
# Checkout limpo, testes aprovados e publicação autorizada:
& ./scripts/identificar-versao.ps1
docker compose build api web
# Backup e conferência de captura antes de atualizar:
docker compose --profile external up -d --no-deps --wait api web
```

O script define o identificador somente no processo atual. Nenhuma chave ou variável global do Windows é modificada. `start.ps1` também o utiliza. A recuperação apenas inicia contêineres existentes: não faz rebuild e preserva a identidade publicada. Downloads sem Git continuam disponíveis como `unknown`.

## Publicação APK Android 1.6.0 e planejamento do dia — 08/12/2026

PR #26 integrado na revisão `8b21a8ab55920933ba3d7a4f9dd205af82d8e778`. API e web foram construídas da árvore limpa e identificada; ambas responderam essa revisão nos endpoints públicos `/api/version` e `/version`. A migração 15 foi aplicada. O ensaio com backup integral restaurou a cópia isolada e executou migração duas vezes, preservando contagem e hashes de conteúdo das tabelas de negócio.

APK 1.6.0 (código 9), fonte Android `7420415f3c95b170b22f7cc5eda093a42eee0f92`, SHA-256 `2fd91f29388fa7fe014914f6c81608afa96c223f2beac322f1d0e8cea08e442f`. O APK obtido por HTTPS público tem o mesmo hash e certificado permanente `1a7594a7a03816b273ad895a3f8a335107a491fcacd2350817d321cb1c4cd2b8`.

Banco e túnel mantiveram os IDs `7b066980f461d20c70ee90078b66cd8e90cb96bbc35fd90458445bd3be5010c4` e `7d993c5594ea41e7f5417b73527c97f274a23f80609683688704df68f252d843`. Somente API e web foram recriadas; ficaram saudáveis. Não havia captura de conversa ativa. Backup integral protegido: `.private-backups/predeploy-ritmo-1.6.0-20261208-1202/predeploy_ritmo_16_20261208_1202.dump`, SHA-256 `96d1a6ae17339b6344517ef8bb3183d6e39e66082d5829699f04517178e9e974`. Arquivos privados do ambiente foram preservados ao lado do backup, com ACL restrita. A gravação e transcrição Android ainda precisam de teste em aparelho físico.

## Auditoria somente leitura

```powershell
python scripts/verificar-alinhamento.py --main SHA_COMPLETO_CONFIRMADO_NO_GITHUB
```

O esperado é o HEAD local; `--expected SHA` permite conferir uma versão publicada enquanto se trabalha em outra branch. A URL padrão é `https://ritmo.cortexlab.software`. São consultados os dois endpoints e somente os campos de identidade/saúde de API/web, sem credenciais, alterações de arquivos ou reinícios.

Sem `--main`, usa `origin/main` do clone e informa que é cache. O script não consulta o GitHub; confirme a referência pelo conector/cliente Git para uma leitura atual.

| Estado | Significado |
| --- | --- |
| `aligned` | Esperado, main, API/web e imagens correspondem; checkout limpo e serviços saudáveis. |
| `pending_merge` | Publicação corresponde à fonte esperada, mas a main tem outra árvore. |
| `unidentified` | Falta identificação de versão em alguma resposta/imagem. |
| `divergent` | Fonte diferente, checkout sujo ou serviço indisponível/não saudável. |

Somente `aligned` retorna código 0. Um merge com árvore idêntica é aceito sem rebuild desnecessário. O clone precisa conter os commits comparados para comprovar essa equivalência. Versões antigas sem os endpoints não são consideradas alinhadas por suposição.

Esta entrega não migra banco, troca chaves, altera portas/redes ou recria túneis. A identificação dos serviços existentes exige uma publicação de API/web. O roteiro em `AGENTS.md` mantém a conferência antes dos próximos incrementos.

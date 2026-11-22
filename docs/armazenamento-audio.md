# Base de armazenamento de áudio — desativada para usuários

> Registro da etapa anterior. A implementação atual, política versão 2 e operação estão descritas em [gravação e transcrição local](gravacao-transcricao-local.md).

Esta entrega implementa e testa a persistência interna de blocos. Não acrescenta botão de gravar, rotas de upload/reprodução, integração com transcritor ou arquivos de usuários. O aplicativo continua retornando `capture_mode=none`, `capture_available=false` e `audio_authorized=false`. Não há variável de ambiente que habilite captura.

## O que foi implementado

- Captura vinculada à conversa, à conta gravadora, ao vínculo entre participantes e à versão da política. Uma conversa comporta somente um gravador ativo; outro aparelho precisa de uma captura nova e explícita após parar/interromper a anterior.
- Identificador de captura reutilizável apenas para repetir a mesma abertura; segredo do gravador guardado como hash. Ler metadados não revela esse segredo. Uma segunda conta pode consultar/apagar dados permitidos, mas não se passar pelo gravador.
- Blocos com chave única `(captura, sequência)`, intervalo declarado e hash. Repetir o mesmo bloco não duplica bytes ou quota. Reutilizar a sequência com conteúdo/intervalo diferente é recusado. A sequência deve ser contínua, sem sobrepor o intervalo já confirmado.
- Payload criptografado com Fernet e contexto autenticado: captura, conversa, vínculo, política, formato, sequência e intervalo. Trocar o conteúdo criptografado entre linhas não produz áudio legível. A chave `AUDIO_STORAGE_KEY` é separada da chave de credenciais de IA; não foi criada ou configurada em produção. Sem chave válida, nem a criação de captura interna prossegue.
- Heartbeat de até 60 segundos e limite absoluto de 10 minutos por captura. Recuperar após perda do gravador registra interrupção; heartbeats não fabricam blocos ou tempo de áudio. É necessário abrir outra captura explicitamente.
- Manifesto de sequências confirmadas, ausentes e intervalos possivelmente não capturados. Um heartbeat pode indicar tempo observado maior que o último bloco confirmado; esses valores permanecem distintos. Parada normal sem pendências não inventa uma lacuna.
- Retirada de consentimento, desvinculação e encerramento da conversa interrompem capturas existentes. Aceitar novamente não reinicia a anterior. Um novo vínculo não recebe acesso aos blocos antigos.
- Qualquer participante atual pode apagar os dados permitidos da captura; a conta original também pode apagar dados de um vínculo anterior sem torná-los visíveis ao novo participante. Exclusão é idempotente, dispensa chave de descriptografia e não ressuscita dados num reenvio. Excluir a conversa remove os registros correspondentes e libera quota.

O armazenamento é interno ao PostgreSQL existente. Não houve novo volume, porta, serviço, fornecedor ou chamada de IA. Isso não é criptografia de ponta a ponta: o servidor poderá descriptografar quando autorizado e configurado. Metadados de captura não são cifrados por esta camada.

## Limites preparados

| Limite | Valor |
| --- | ---: |
| Payload de um bloco | 256 KiB |
| Blocos por captura | 600 |
| Duração máxima declarada/tempo de captura | 10 minutos |
| Payload cifrado por captura | 4 MiB |
| Payload cifrado por conversa | 8 MiB |
| Payload cifrado por conta gravadora | 16 MiB |
| Payload cifrado total | 64 MiB |
| Capturas por conversa, incluindo tombstones | 50 |

Os limites de bytes são de payload cifrado; não limitam o tamanho físico do PostgreSQL, WAL, índices ou backups. Um áudio pode atingir o limite de bytes antes do limite de duração. Quotas são atualizadas na mesma transação que o bloco. O contador global usa trava de linha, inclusive entre pares de participantes sem relação entre si. Cotas de conta são atribuídas à conta que grava.

## Expiração e recuperação

A expiração é fixada em sete dias a partir da abertura e não é estendida por reenvio ou heartbeat. Leitura de conteúdo expirado é recusada imediatamente. A função interna `expire_recordings` remove payload cifrado em lotes e libera reservas, uma transação por captura. O agendamento periódico dessa manutenção **não foi ativado**; precisa existir e ser validado antes de receber áudio real.

Excluir payload mantém um registro da captura/blocos para impedir reenvios antigos. Excluir a conversa remove também esses metadados. Uma restauração sem algum bloco é identificada por sequências ausentes, sem fingir que o áudio foi recuperado; a exclusão libera a quota reservada inclusive nesse caso. Ausência ou troca da chave impede descriptografar, mas preserva metadados e a capacidade de apagar. Guardar/recuperar a chave separadamente ainda precisa de procedimento operacional.

O backup atual do Ritmo não foi alterado. Se uma futura ativação armazenar payloads, os dumps completos também poderão contê-los. Não há promessa de que apagar do banco ativo apague backups anteriores. Antes de habilitar áudio, definir retenção dos dumps ou exclusão explícita dos payloads dos backups, restaurar um ensaio e refletir a escolha na nova política. Nenhum backup antigo foi apagado ou filtrado nesta etapa.

## O que falta antes de captar microfone

1. Revisar a política, fechar retenção de backups/gestão de chave e obter novos aceites das duas contas. A política de preparação versão 1 não pode abrir capturas; os ensaios usam somente uma versão 2 sintética no processo de teste.
2. Aprovar/configurar chave separada fora do repositório e a operação de expiração, com restauração e monitoramento de espaço.
3. Implementar transporte autenticado, limitado e com leitura de corpo em streaming. O limite HTTP atual de 32 KiB não foi ampliado. Nenhum bloco pode atravessar uma nova rota sem validação atual de vínculo/consentimentos.
4. Implementar captura no navegador em primeiro plano, estado real do microfone, confirmação de upload, backpressure, pausas/interrupções e recuperação explícita. Dados ainda não confirmados precisam de tratamento visível.
5. Testar formatos reais de MediaRecorder e montagem/decodificação dos blocos. A base aceita bytes opacos com formato declarado WebM/Opus ou Ogg/Opus; não comprova que sejam áudio válido e não promete que um bloco isolado seja decodificável. Só depois conectar Whisper.cpp.
6. Testar autorização atual também na fila de transcrição. A base de leitura de blocos não constitui autorização de transcrever, gerar resumo ou exportar.

Nenhum falante é inferido a partir de quem grava ou de quem tem o turno. Os tempos declarados do áudio também não entram em foco ou percentual de projeto.

## Validação

Os testes usam bytes sintéticos sem fala, chaves efêmeras e política operacional simulada, sem microfone. Há testes de reenvio, alteração de conteúdo, cifragem/troca de contexto, cotas, perda de chave, restauração incompleta, expiração, exclusão, isolamento e interrupções.

`scripts/testar-migracao.ps1 -Backup <dump> -TestarAcesso -TestarArmazenamento` restaura uma cópia PostgreSQL isolada, compara hashes/contagens anteriores e testa disputas reais por gravador, duplicação, quota global entre contas independentes e retirada versus upload. As permissões operacionais simuladas não são aplicadas na instância de produção.

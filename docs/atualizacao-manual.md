# Atualizar o Ritmo manualmente pelo GitHub

Este procedimento atualiza a instalação Docker do Ritmo no Windows a partir da branch `main` do repositório. Execute os comandos em PowerShell na pasta local `E:\gestao-de-tempo\assistente-rotinas`. Ele atualiza somente API e frontend. Não reinicia PostgreSQL nem o túnel.

## Antes de atualizar

Confira que a cópia local corresponde ao projeto certo e veja se há alterações próprias:

```powershell
Set-Location E:\gestao-de-tempo\assistente-rotinas
git status --short
git branch --show-current
docker compose ps
```

Se `git status` listar alterações que você fez, pare e guarde-as antes de continuar. Atualize a branch principal:

```powershell
git switch main
git pull --ff-only origin main
```

Crie um backup operacional antes de qualquer migração:

```powershell
./scripts/backup.ps1
```

O dump do banco é guardado em `backups/`. Pela política atual, ele não inclui áudio, transcrições, revisões ou metadados de captura; esses conteúdos não poderão ser recuperados desse arquivo. Guarde a pasta de backup com acesso restrito.

Antes de construir, preserve as imagens atuais para retorno rápido:

```powershell
$stamp = Get-Date -Format 'yyyyMMdd-HHmmss'
docker image tag assistente-rotinas-api "ritmo-rollback-api:$stamp"
docker image tag assistente-rotinas-web "ritmo-rollback-web:$stamp"
```

Confirme que não há gravação de conversa ativa e que o banco e os serviços estão saudáveis. Não atualize durante uma gravação. A consulta operacional de gravações usa a tabela `conversationrecording`:

```powershell
docker compose exec -T db psql -U rotinas -d rotinas -Atc "SELECT COUNT(*) FROM conversationrecording WHERE status='recording' AND ended_at IS NULL AND expires_at > EXTRACT(EPOCH FROM now())"
```

O resultado esperado é `0`.

## Construir e aplicar

Identifique as imagens com o commit baixado da `main` e construa somente API e frontend:

```powershell
./scripts/identificar-versao.ps1
docker compose build api web
docker compose up -d --no-deps api web
```

Na inicialização, a API aplica automaticamente as migrações pendentes. As migrações do Ritmo são aditivas. Não use `docker compose down`, não remova volumes e não execute comandos de limpeza global. A atualização não precisa recriar `db` nem `tunnel`.

## Conferir a atualização

```powershell
docker compose ps
Invoke-RestMethod http://127.0.0.1:3210/version
Invoke-RestMethod http://127.0.0.1:3210/api/version
Invoke-RestMethod http://127.0.0.1:3210/api/auth/google/config
docker compose exec -T db psql -U rotinas -d rotinas -Atc "SELECT MAX(version) FROM schemamigration"
```

API e frontend devem responder com o mesmo commit, estar saudáveis e a migração deve indicar a versão esperada. O endpoint de configuração Google informa somente se a configuração está presente; nunca publica ID ou segredo. Para a versão atual, teste também `https://ritmo.cortexlab.software` em uma janela privada: os botões Google aparecem no cadastro e na entrada quando `enabled` é `true`.

As credenciais locais ficam nos arquivos ignorados pelo Git (`.env`, `.env.google`, `.env.groq`, `.env.audio` e `.env.push`). O `git pull` não os substitui. Não os coloque no repositório, em cópias ZIP públicas ou em mensagens. Se a configuração Google estiver ausente, confira `.env.google` localmente sem copiar o conteúdo para logs e recrie apenas a API.

## Retornar às imagens anteriores

Se API ou frontend não ficarem saudáveis, restaure as tags salvas antes da construção, substituindo `<data-hora>` pelo valor de `$stamp`:

```powershell
docker image tag "ritmo-rollback-api:<data-hora>" assistente-rotinas-api:latest
docker image tag "ritmo-rollback-web:<data-hora>" assistente-rotinas-web:latest
docker compose up -d --no-deps api web
```

Uma migração aditiva pode permanecer no banco ao retornar às imagens antigas. Não apague a migração, tabelas, colunas ou volumes. Se precisar restaurar dados, pare e use o procedimento de recuperação específico após avaliar o impacto do dump e dos conteúdos de conversa excluídos.

## Baixar sem Git

O ZIP de `main` está disponível em [Download ZIP](https://github.com/kaiopiterson/ritmo/archive/refs/heads/main.zip). Extraia-o primeiro para uma pasta temporária, confira o conteúdo e então aplique os arquivos do projeto à instalação. Preserve os `.env*`, `backups/` e os volumes Docker. Não extraia diretamente sobre a instalação sem revisar arquivos removidos ou renomeados. A cópia ZIP não contém histórico Git; por isso `scripts/identificar-versao.ps1` marcará as imagens como `unknown`. Para atualizações repetidas e rastreáveis, use o procedimento Git acima.

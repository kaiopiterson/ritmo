# Operação do Ritmo

Antes de evoluir, confira o Git local (branch, HEAD e alterações), as referências atuais no GitHub, os PRs/CI e a versão efetivamente executada em API/web. Compare os arquivos ou a identificação das imagens; a main não prova qual versão está publicada. Preserve alterações já existentes e registre sua origem antes de incluí-las num commit.

Use `scripts/verificar-alinhamento.py` quando os serviços tiverem identificação de build. `origin/main` local é apenas cache: confirme a main pelo GitHub e passe `--main SHA` para uma auditoria atual. Uma branch publicada para teste precisa continuar identificada como tal até o merge autorizado. Commits com a mesma árvore representam a mesma fonte.

Construa imagens identificadas a partir de checkout limpo, com `scripts/identificar-versao.ps1` antes de `docker compose build api web`. Não atribua uma imagem a um commit quando existem alterações sem commit. A ausência de identificação é `unknown`, nunca alinhamento presumido.

Atualize `docs/estado-atual.md` e o registro privado em `test-results/` com o que foi confirmado, distinguindo preparado, publicado e integrado. Preserve os resultados históricos, indicando a entrega a que pertencem. Confira CI remoto e estado público quando houver publicação.

Mantenha as regras do usuário: não tocar outros projetos, contêineres, volumes ou túneis; não fazer limpeza global; não publicar PostgreSQL; verificar portas; manter segredos fora do Git. Publicação de teste e merge são distintos: execute cada um no escopo autorizado, sem repetir aprovações já concedidas. Não contorne rejeições de revisão automática.

Para publicação autorizada, preserve backup integral e chaves, confira captura ativa e atualize somente os serviços necessários com `--no-deps`. Não reinicie banco ou túnel para atualizar código. Mantenha imagens de retorno e não remova tabelas/volumes ao reverter uma migração aditiva.

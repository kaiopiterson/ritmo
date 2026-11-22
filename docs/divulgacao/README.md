# Apresentação e materiais do Ritmo

`ritmo-apresentacao.pptx` contém 18 slides editáveis para apresentação, revisão de produto e futuras divulgações. Textos e tabela são objetos nativos do PowerPoint; as quatro imagens são recortes reais do app com dados de demonstração. Notas incluem fontes, diferenças entre recursos presentes e futuros e orientações para adaptar páginas internas antes de publicar.

- `slides.json`: conteúdo estruturado para edição e geração.
- `conteudo.md`: versão textual para revisar e reaproveitar as mensagens.
- `assets/`: telas com dados sintéticos, sem chaves ou contas reais.
- `gerar-apresentacao.mjs`: fonte da apresentação, baseada no runtime `@oai/artifact-tool`.

Também é possível editar o PPTX diretamente no PowerPoint ou ferramenta compatível. Antes de gerar uma nova versão por código, preserve a anterior e ajuste o nome de saída no gerador; a finalização não sobrescreve silenciosamente o arquivo aprovado.

Para reproduzir no ambiente de autoria, execute na raiz do repositório com Node.js, definindo `RUNTIME_NODE_MODULES` para os módulos do runtime de apresentações e `PRESENTATIONS_SKILL_DIR` para a pasta da skill Presentations (que fornece `container_tools/artifact_tool_utils.mjs`). Depois execute `node docs/divulgacao/gerar-apresentacao.mjs`. Não exige credenciais do aplicativo. O runtime de autoria não faz parte das dependências de produção do Ritmo. Previews e relatório de validação ficam em `test-results/presentation-build/`, fora do Git. Revise visualmente todos os slides após alterações.

O editor online de apresentações não disponibilizou uma sessão compatível nesta execução; a entrega é o PPTX local validado. Nenhuma peça publicitária foi publicada. Guia editorial: [contextos e comunicação](../contextos-e-comunicacao.md). Registro técnico: [estado atual](../estado-atual.md).

# VoiceStudio como candidato a transcrição

Inspeção em 19/11/2026, somente leitura. Foi localizada a instalação `E:\ElevenVoiceStudio\VoiceStudio\project`, pacote 0.5.7, correspondente ao projeto [debpalash/VoiceStudio](https://github.com/debpalash/VoiceStudio). Ainda falta confirmar com o usuário se esta é a ferramenta mencionada.

O código instalado oferece API de transcrição em lote e streaming, descoberta de capacidades, marcações de palavras e implementações de Whisper.cpp, faster-whisper, WhisperX e diarização. A presença dessas implementações não comprova que modelos estejam instalados, carregados ou adequados ao servidor. O produto também admite provedores remotos; não devemos presumir execução totalmente local sem conferir a seleção efetiva.

Não foram iniciados serviços, carregados modelos, acessados áudios ou alteradas portas/configurações/chaves. Nenhuma integração foi ativada no Ritmo.

## Quando pode compensar

Reutilizar uma API local já instalada pode evitar manter uma segunda instalação de transcrição. A IA de leitura/resposta do Ritmo pode continuar separada na Groq, com os limites atuais. Síntese/clonagem de voz não é necessária para o módulo de escuta e não é prioridade.

Comparar VoiceStudio com o Whisper.cpp já ensaiado exige medir o mesmo áudio consentido ou sintético: português, qualidade, tempo de processamento, memória, concorrência com os serviços existentes e funcionamento sem internet. A GTX 1650 tem 4 GB; não assumir que modelos de transcrição e identificação automática caberão simultaneamente. O benchmark anterior de Whisper.cpp não valida o desempenho do VoiceStudio.

## Ensaio proposto, sem ativação automática

1. Confirmar instalação, modo de execução e modelo local realmente disponível. Consultar descoberta/saúde sem enviar dados pessoais.
2. Testar áudio sintético em português, sem refinamento remoto, e comparar transcrição/tempos com o ensaio local existente.
3. Conferir autenticação, limites de upload, limpeza temporária, retenção, retorno de segmentos e comportamento em interrupções. A configuração de loopback não deve ser exposta sem autenticação.
4. Desenhar um adaptador interno de transcrição substituível. Só depois aprovar eventuais mudanças de rede, serviços, volumes ou recursos do servidor.
5. Começar com falantes não identificados e correção manual. O turno indica quem deveria falar, não quem efetivamente falou. Avaliar diarização separadamente; rótulos automáticos precisam de revisão e não comprovam identidade.

O código do projeto declara AGPL-3.0-only; modelos têm condições próprias. Conferir as condições da versão/modelos escolhidos antes de distribuir ou integrar; não copiar implementação para o Ritmo nesta avaliação. Uso local evita cobrança por minuto do provedor, mas consome hardware/energia e não garante capacidade para todos os usuários. Não há promessa de serviço gratuito ilimitado.

## Resultado da inspeção e ferramenta preparada

Na consulta seguinte de 19/11/2026, nenhuma porta 3900 estava em escuta. Esse é o backend configurado em `project/config/app.json`. A consulta HTTP confirmou indisponibilidade. Foram encontradas pastas de cache de faster-whisper-large-v3, sherpa Whisper tiny e Parakeet, entre outros modelos. Nomes de pastas não comprovam integridade nem prontidão. Não foi executada transcrição pelo VoiceStudio e não há comparação de qualidade/desempenho ainda.

O Ritmo agora contém um adaptador de **avaliação**, não conectado a rotas, timer, microfone, banco ou interface. Ele aceita apenas endereço HTTP de loopback, ignora proxies do ambiente, recusa redirecionamentos, limita a resposta e não faz tentativas automáticas ou fallback. Erros externos viram códigos sem copiar detalhes privados para logs.

Execute no Windows, na raiz do repositório:

```powershell
.venv/Scripts/python.exe scripts/avaliar-voicestudio.py
```

O comando padrão faz apenas GET de descoberta e catálogo ASR. Evita endpoints de saúde de motores, pois alguns podem iniciar subprocessos. Não inicia o servidor, não altera preferências e não solicita downloads. Salva o resultado em `test-results/voicestudio/assessment.json` (ignorado no Git); indisponibilidade retorna código diferente de zero.

Depois da autorização para iniciar o serviço existente e de verificar que o motor selecionado é local, tem modelo completo e funciona sem downloads/provedor remoto:

```powershell
.venv/Scripts/python.exe scripts/avaliar-voicestudio.py --transcrever-amostra-sintetica --motor-local-verificado
```

Esse modo usa somente a amostra fixa de `scripts/testar-transcricao-local.ps1`, sem argumento para escolher gravações pessoais. Exige o relatório do ensaio sintético anterior. Solicita `/transcribe` com `mode=reference`, `language=pt` e `refine=false`. O servidor pode carregar o modelo na memória; o sinalizador de revisão não inspeciona nem garante sua configuração. Configurar execução offline do servidor faz parte da preparação antes de testar. Se o serviço exigir autenticação, fornecer `RITMO_VOICESTUDIO_API_KEY` no ambiente, nunca no argumento de linha de comando ou repositório.

O relatório registra hash da amostra, duração real WAV, tempo total da requisição, fator de tempo real e resposta normalizada. Timestamps ausentes, negativos, invertidos ou além da duração ficam desconhecidos. Todos os falantes ficam não identificados; o adaptador não usa o turno para atribuir fala e ignora texto refinado. Não conclui que trechos estejam completos nem gera resumo.

Na etapa de preparação, nenhum serviço foi iniciado. A autorização foi concedida depois e o teste temporário abaixo foi concluído; não há autorização implícita para expor o serviço ou integrá-lo à infraestrutura de produção.

## Ensaio autorizado concluído — 19/11/2026

O backend instalado foi iniciado temporariamente em `127.0.0.1:3900`, após verificar disponibilidade da porta. Foi usado banco/pasta de dados isolado em `test-results/voicestudio/runtime`, sem copiar projetos, preferências, vozes pessoais ou credenciais da instalação. A seleção temporária foi `faster-whisper`, modelo `Systran/faster-whisper-large-v3` já presente no cache, CPU/int8. Downloads Hugging Face/Transformers foram desabilitados por ambiente; refinamento, LLM, telemetria e preloads de captura/watermark ficaram desabilitados. Não houve instalação de modelos nem uso de microfone. A configuração normal do VoiceStudio não foi alterada.

A primeira descoberta durante inicialização adiada retornou 503; depois da conclusão do startup, descoberta e catálogo ASR responderam 200 e confirmaram o motor/modelo selecionados. Duas requisições de transcrição completaram com sucesso. O WAV sintético fixo tem 26,73 segundos e SHA256 `59164b0da098d689172055e552566a0598488c9847632ff9dae9e51185223ab5`.

| Configuração | Tempo total | Fator tempo/áudio |
| --- | ---: | ---: |
| VoiceStudio + faster-whisper large-v3, CPU/int8, requisição 1 | 40,219 s | 1,505 |
| VoiceStudio + faster-whisper large-v3, CPU/int8, requisição 2 | 47,603 s | 1,781 |
| Whisper.cpp v1.9.0 + base multilíngue, CPU, 2 threads | 4,421 s | 0,165 |

Os tempos do VoiceStudio incluem a chamada HTTP e o carregamento de pesos. Seus logs mostraram carregamento em ambas as requisições: a segunda não é benchmark de modelo mantido carregado. O primeiro carregamento observado levou cerca de 7,1 segundos antes de começar a transcrever. Uma leitura durante processamento mostrou aproximadamente 2,7 GB de memória residente, sem medição contínua de pico. `OMP_NUM_THREADS=2`/`MKL_NUM_THREADS=2` foram definidos no processo temporário; não foi provado que cada biblioteca respeitou o mesmo limite de threads.

Os dois resultados do VoiceStudio conservaram o conteúdo esperado, usando “10 minutos” onde a referência contém “dez minutos”. O resultado Whisper.cpp coincidiu com as palavras da referência após ignorar caixa/pontuação. Isso não é avaliação clínica, nem evidência de qualidade em conversa real, ruído, vozes alternadas ou falas sobrepostas. Os modelos e tamanhos são diferentes; a tabela compara estas configurações no servidor, sem isolar a influência da plataforma VoiceStudio.

**Decisão proposta:** usar Whisper.cpp/base como primeiro candidato ao processamento local em blocos/fila do Ritmo e manter VoiceStudio como adaptador opcional. A configuração large-v3 avaliada levou mais tempo que a duração do áudio e não foi validada para captura contínua de vários usuários. Antes de produção, testar português com duas vozes consentidas, interrupções, montagem dos blocos, retenção, concorrência e cotas. Não integrar gravação ou adicionar infraestrutura automaticamente a partir deste ensaio.

Evidências locais ignoradas no Git: `first-request.json`, `assessment.json`, `comparison.json` e logs na pasta `test-results/voicestudio`. `scripts/comparar-transcricao.py` reproduz a comparação com uma nova execução local do Whisper.cpp, verifica o hash do modelo e exige que os relatórios VoiceStudio correspondam ao mesmo WAV. Nenhum serviço é iniciado por esse script.

O processo temporário e seus filhos foram encerrados ao finalizar, verificando PID, instante de início e executável. O primeiro bloqueio de limpeza foi uma diferença de formatação de data do PowerShell; nenhuma árvore foi encerrada até comparar os instantes em ticks. API/web/banco do Ritmo permaneceram saudáveis e o túnel permaneceu ativo; nenhum container foi recriado. O VoiceStudio não ficou ligado nem acessível externamente.

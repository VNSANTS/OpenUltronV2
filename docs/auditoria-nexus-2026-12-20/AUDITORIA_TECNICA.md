# Auditoria técnica aprofundada — OpenUltron V2

**Inspeção:** 20/12/2026 | **Alvo:** `VNSANTS/OpenUltronV2` | **Base:** `main` em `86bf7b6afbaef9d72c3f4f386b1641b72f919f28`.  
**Tipo:** leitura estática de árvore e arquivos selecionados. **Sem instalação, execução de testes, análise dinâmica, varredura de dependências no ambiente ou medição de performance.** O repositório é amplo; os achados não significam revisão linha a linha dos 2.298 arquivos.

## 1. Resumo técnico

O projeto combina **assistente pessoal por voz** com **controle efetivo de aplicativos Windows** (Pilot), endpoints locais, múltiplos provedores de modelos, memória, conectores e interfaces gráficas. Não é apenas um script de comandos. A base é razoavelmente modular e contém testes, mas a funcionalidade de desktop por voz tem pressupostos em inglês codificados em vários pontos independentes.

**Veredito:** **aproveitar a base**, mantendo módulos e APIs existentes. Criar uma camada de localização PT-BR e de validação de ações de alto risco. Não começar por traduzir textos soltos ou substituir o mecanismo de IA.

### Inventário observado da árvore Git

| Indicador | Quantidade |
|---|---:|
| Entradas totais na árvore | 2.562 |
| Arquivos (blobs) | 2.298 |
| Arquivos Python `.py` | 1.492 |
| Arquivos sob `src/` | 984 |
| Arquivos sob `tests/` | 777 |
| Arquivos sob `frontend/` | 153 |
| Arquivos sob `rust/` | 146 |

As contagens representam o snapshot e **não** equivalem a linhas de código executáveis nem à cobertura de teste.

### Tecnologias e módulos

| Camada | Implementação observada | Fontes principais |
|---|---|---|
| Runtime de agentes | Python, integração de múltiplos engines | `src/ultron/agents/`, `src/ultron/engine/` |
| API e funções de assistente | Python/FastAPI, rotas e controles | `src/ultron/server/` |
| Desktop por voz | Python com `sounddevice`, `faster-whisper`, menu de bandeja | `src/ultron/ultron_desktop.py` |
| Reconhecimento de voz | Faster-Whisper local; alternativas OpenAI e Deepgram | `src/ultron/speech/` |
| Síntese de fala | Edge TTS em desktop; Kokoro, OpenAI, Cartesia, ElevenLabs em API | `src/ultron/ultron_voice.py` e `src/ultron/speech/` |
| Identificação do locutor | embeddings ONNX/WeSpeaker | `src/ultron/voice_id.py` |
| Controle gráfico | Windows UI Automation, mouse/teclado, modo Pilot | `src/ultron/server/desktop_control.py` e `pilot_mode.py` |
| HUD e janela de desktop | React/TypeScript/Vite, Tauri/Rust | `frontend/`, `desktop/` |
| Módulos nativos | Workspace e crates Rust | `rust/` |
| Instalação Windows | PowerShell e `Start Ultron.cmd` | `deploy/windows/`, raiz |
| Qualidade | Pytest, Vitest, Ruff, workflows | `tests/`, `frontend/src/**/*.test.*`, `.github/workflows/` |

**Nota importante:** `configs/ultron/config.toml` é um exemplo específico de avaliação com **8 GPUs A100**, `vllm` e modelo GLM de grande porte, não um perfil de execução adequado a um PC doméstico sem GPU dedicada. Evitar tomar esse arquivo como configuração pronta para o usuário.

## 2. Fluxo de ponta a ponta: o que existe e onde adaptar

`Microfone -> detecção de fala/palavra-chave -> transcrição -> identificação do locutor -> classificação e planejamento -> ferramenta/ação -> confirmação quando exigida -> resposta textual -> síntese da fala -> áudio`.

No desktop há um fluxo especializado em `src/ultron/ultron_desktop.py`; na API e CLI existem abstrações em `speech/_discovery.py`, `speech/faster_whisper.py` e `cli/_voice_chat.py`. **São fluxos diferentes.** Ajustar apenas `SpeechConfig` ou somente o HUD não garante que o orb do Windows seguirá as mesmas configurações.

### 2.1 Captura e reconhecimento

- `ultron_desktop.py:Ears._models` carrega **`tiny.en`** para reconhecer o acionamento e **`base.en`** como transcritor padrão.
- `ultron_desktop.py:_stt_language()` define `ULTRON_STT_LANGUAGE`, mas **na ausência da variável escolhe `en`**.
- `Ears._hear` repassa essa língua para `stt.transcribe(..., language=...)`.
- O backend genérico `speech/faster_whisper.py` já aceita `language`; a classe `SpeechConfig` define `language=""` para autodetecção. Ou seja: a capacidade multilíngue **existe em parte**.
- Modelos Whisper com sufixo `.en` são exclusivos para inglês. Configurar `language="pt"` sem migrar o modelo é inadequado.
- Há `ULTRON_STT_HOTWORDS`; porém os defaults de nomes/hints e padrões de erros são voltados a vocabulário inglês.

**Consequência:** só colocar `ULTRON_STT_LANGUAGE=pt` não é mudança suficiente. Para PT-BR, testar `ULTRON_DESKTOP_STT=base` (multilíngue), `ULTRON_STT_LANGUAGE=pt` e detector de wake multilíngue. Preferir `device=cpu` e `compute_type=int8` em máquina fraca. Medir impacto antes de recomendar modelo maior.

### 2.2 Wake word, interrupção e fluxo conversacional

- As expressões `_WAKE_PREFIX` e `_WAKE_ANY` aceitam diversas grafias de Ultron, mas o prefixo é `hey|hi|he|okay|ok` e não cobre automaticamente `ei`, `olá` e `ô`.
- `Ears.burst_text` fixa `language="en"` e usa o detector `tiny.en`; isso pode reduzir a confiabilidade de frases brasileiras que incluam o nome.
- `_STOP` usa `stop|wait|enough|quiet|shut up|cancel|ruko|bas|chup`; **faltam** `pare`, `parar`, `cancela`, `cancele`, `silêncio` etc.
- `_LEARN` reconhece apenas expressões inglesas para treinar a voz.
- Há controle de duração/silêncio e lógica de barge-in; testar sob ruído, TV tocando e pronúncias regionais.

**Consequência:** tornar comandos determinísticos de interrupção multilíngues, especialmente os que cancelam o controle do PC, é prioridade de segurança e usabilidade.

### 2.3 Resposta e voz

- `ultron_desktop.py:Brain.SYSTEM` está em inglês, inclusive exemplos e forma de tratamento. `ULTRON_REPLY_LANGUAGE` permite acrescentar uma instrução de resposta em português (o teste `tests/test_desktop_language.py` comprova que esse parâmetro é montado), mas isso **não traduz as ferramentas nem os comandos determinísticos**.
- `ultron_voice.py` seleciona `en-US-ChristopherNeural` por padrão; `ULTRON_VOICE` permite substituir a voz. O backend `edge-tts` usado nesse caminho **precisa de internet**, conforme docstring de `synth`.
- `speech/kokoro_tts.py` já mapeia prefixo `p` como português do Brasil, porém a seleção de uma voz utilizável e suas dependências precisam ser testadas.
- `speech/_tts_discovery.py` prefere Kokoro, com fallback a provedores externos. O fallback padrão de Kokoro é `bm_george` (britânico).
- No frontend existem `hooks/useTts.ts` e `lib/tts.ts`, com botão de leitura e controle de reprodução.

**Consequência:** PT-BR requer voz PT-BR explícita, verificação do fallback e tratamento da diferença entre áudio local/offline e serviço de síntese remoto. Não prometer voz offline quando o backend escolhido for Edge.

### 2.4 Interface e configuração

- `frontend/src/pages/SettingsPage.tsx` possui strings inglesas diretamente no JSX: `Speech`, `Speech-to-Text`, `Text-to-Speech`, `Voice` e mensagens de status.
- `frontend/src/hooks/useSpeech.ts`, `components/Chat/MicButton.tsx` e `lib/handsFree.ts` também contêm textos literais em inglês.
- Não foi verificado um sistema i18n completo no fluxo analisado. Recomenda-se uma camada de catálogo de mensagens (pt-BR/en) em vez de substituições manuais dispersas.
- Idioma de interface, reconhecimento, resposta e TTS são quatro preferências distintas, com opção de um perfil coerente chamado `Português (Brasil)`.

## 3. Achados priorizados e evidências

**Legenda:** A = achado demonstrado pelo código; R = risco inferido que exige teste para confirmação de impacto; N = ainda não testado. Severidade diz respeito ao objetivo de operar em PT-BR; não representa CVE ou exploração comprovada.

| ID | Prioridade | Tipo | Achado | Evidência |
|---|---|---|---|---|
| PT-01 | Crítica funcional | A | Desktop inicia com `tiny.en`/`base.en` e língua `en` | `ultron_desktop.py`:178, 576-591, 730-736 |
| PT-02 | Alta | A/R | Aprovações e recusas em `_YES`/`_NO` não incluem `sim`/`não` | `server/ultron_brain.py`:102-115 |
| PT-03 | Alta | A/R | Detecção de botões/ações perigosas em inglês; botões `Excluir`/`Enviar` etc. precisam de teste de gate | `server/desktop_control.py`:118-146 |
| PT-04 | Alta | A | Interrupção e comandos rápidos têm regex em inglês | `ultron_desktop.py`:65-80; `server/ultron_brain.py`:1010-1040 |
| PT-05 | Alta | A | Resposta pode usar instrução PT-BR, mas padrão e exemplos continuam em inglês | `ultron_desktop.py`:465-493 |
| PT-06 | Média | A | Voz Edge padrão é inglesa e precisa de rede | `ultron_voice.py`:17-21, 102-119 |
| PT-07 | Média | A | Frontend tem mensagens fixas em inglês; não basta localizar o backend | `frontend/src/pages/SettingsPage.tsx`:839-928 |
| PT-08 | Média | A/R | Identificação de locutor falha em modo permissivo quando não configurada, curta ou com erro | `voice_id.py`:1-10, 25-32, 163-172 |
| PT-09 | Média | R | Carga de STT, voiceprint, API, HUD e modelos pode prejudicar i5 antigo e 8 GB; benchmark ausente | `ultron_desktop.py`; `pyproject.toml` |
| PT-10 | Média | A | `configs/ultron/config.toml` é um perfil de laboratório A100 e pode induzir configuração errada | `configs/ultron/config.toml` |
| PT-11 | Média | A/R | Instalador público e instruções apontam para o upstream, não o fork | `README.md`, `deploy/windows/README.md` |
| PT-12 | Média | N | Segurança e dependências não foram revalidadas nesta auditoria | `SECURITY-ASSESSMENT.md` (revisão própria upstream) |

### Por que PT-02 e PT-03 são centrais

Em `ultron_brain.py`, `_approved` libera ações preparadas mediante expressão `_YES` e cancela com `_NO`. O sistema não compreender `sim` e `não` é primeiro um **bug funcional**. A mesma internacionalização precisa preservar a intenção e a validade de **confirmação explícita**: jamais interpretar um texto qualquer como autorização.

Em `desktop_control.py`, `_RISKY` verifica nomes de controles e verbos em inglês. Se a interface Windows está em PT-BR, o botão pode ser `Excluir` em vez de `Delete`. O impacto real depende do caminho de execução e controles adicionais, portanto **não afirmamos que existe bypass explorável** sem teste de integração. Tratar como risco prioritário, construir testes para `Excluir`, `Apagar`, `Enviar`, `Publicar`, `Comprar`, `Desligar`, `Formatar` e variantes sem acento.

### Por que Voice ID não é mecanismo de autorização

`voice_id.is_owner` retorna `True` quando não há amostra/modelo ou quando a avaliação lança uma exceção; clipes curtos podem resultar em `None` e também ser aceitos. Isso melhora a disponibilidade do assistente, **não é autenticação à prova de imitação ou de erro**. O default `private_voice=False` reforça que o sistema pode iniciar sem identidade treinada.

**Regra de projeto:** operação de risco exige consentimento explícito no fluxo de ação, independentemente de Voice ID. Em operações especialmente sensíveis, exigir confirmação na tela, botão, PIN de aplicativo ou outra modalidade não baseada só na voz. Tratar replay/TV/áudio sintético como cenários de teste.

## 4. Segurança e privacidade

### Controles positivos observados

- API configurada para loopback em `127.0.0.1` por padrão; `auth_middleware.check_bind_safety` recusa exposição fora de loopback sem chave.
- `AuthMiddleware` protege rotas `/v1/`, `/api/`, métricas e documentação quando há chave configurada.
- `pilot_mode.py` possui limite de **8 rodadas**, estado de pausa e parada por movimentação de mouse; um comando de controle por vez.
- `ultron_brain.py` mantém rascunhos de ação pendente e exige concordância para algumas consequências.
- `voice_id.py` valida hash do modelo ONNX baixado, conforme caminho inspecionado.
- Existem testes para autenticação, sandbox, voz, Pilot, rotas e arquivo; estes testes **não foram executados nesta auditoria**.

### Limites, pendências e decisões recomendadas

1. **LLM + ferramentas = risco de agência:** qualquer texto de site, mensagem, documento ou tela deve ser tratado como dado não confiável. A existência de uma instrução dizendo isso ao modelo não substitui verificação de autorização no executor.
2. **Aprovação multilíngue centralizada:** usar IDs de ação e política separada do texto do botão. O detector semântico/lexical pode ser defesa adicional; não o único gate.
3. **Sem chave na interface:** nunca enviar credenciais, tokens, arquivos pessoais ou logs integrais para modelo externo sem necessidade e ciência do usuário. Redaction não elimina todos os vazamentos possíveis.
4. **Modelo remoto por opção:** o README apresenta opções gratuitas via NVIDIA/OpenRouter. Gratuidade, cotas e termos podem mudar; não tratar como capacidade offline. O Pilot tem modelo remoto padrão definido em `server/pilot_mode.py`.
5. **TTS Edge remoto:** transparência sobre o texto enviado para sintetizar; quando a prioridade for privacidade ou ausência de rede, escolher TTS local.
6. **Downloads e cadeia de suprimentos:** não executar automaticamente `irm ... | iex`; preferir inspeção, clone do fork, lockfiles, fontes oficiais e hash/assinatura quando disponível.
7. **Revisão upstream não é prova independente:** `SECURITY-ASSESSMENT.md` descreve varreduras históricas e declara zero falhas críticas/altas/médias. Não reproduzimos essas varreduras; o próprio documento também menciona advertências de dependências. Não declarar o fork “seguro” baseado apenas nele.
8. **Licença:** metadados do projeto indicam Apache-2.0 e há `LICENSE`/`NOTICE`. Preservar avisos, verificar dependências e licenças de modelos de voz separadamente. Licença de software não garante livre uso comercial de cada modelo/voz.

## 5. Compatibilidade e otimização — PC alvo

**Perfil considerado:** Windows 11 leve, Intel Core i5 de 1ª geração, 8 GB DDR3 e vídeo integrado, sem GPU dedicada. O modelo exato da CPU ainda não foi medido. Os números a seguir são diretrizes, **não benchmarks**.

| Componente | Perfil inicial de teste | Evitar inicialmente |
|---|---|---|
| STT desktop | `tiny` ou `base` **multilíngue**, CPU int8 | `small`/`medium` sem evidência de latência aceitável |
| Wake | abordagem CPU leve, reduzir inicializações e modelos duplicados | dois STT pesados simultâneos |
| TTS | Edge PT-BR como opção conectada; avaliar Piper PT-BR local/CPU | ativar Kokoro/Torch pesado sem medição |
| Raciocínio | provedor remoto gratuito opt-in ou modelo local mínimo se viável | modelo grande em RAM com outros serviços |
| HUD | modo compacto e carregamento sob demanda | múltiplas superfícies/animações persistentes |
| Inicialização | modo texto e voz configuráveis; perfil básico por padrão | instalar todos os extras sem necessidade |
| Processos | manter modelos carregados apenas quando usados; limite de memória | serviços duplicados e auto-start incondicional |

**Perfil recomendado:** `Lite (CPU)`, `Balanced` e `Advanced`. Nunca prometer 100 ms de resposta nem funcionamento integral offline nessa máquina sem medições.

### Riscos de integração/empacotamento

- `pyproject.toml` restringe Python a **3.11–3.13**; extras de `desktop`/`voice`/`ultron-desktop` e `browser` diferem.
- `frontend/package.json` requer **Node 22.22+** e npm 11.19+; o build de frontend é uma etapa adicional.
- `Start Ultron.cmd` pressupõe `.venv\Scripts\pythonw.exe` instalada na raiz.
- `deploy/windows/install.ps1` e documentação referenciam a origem; revisar antes de usar como instalador do fork.
- Módulos Rust/Tauri e bindings nativos podem requerer MSVC/Rust em fluxos de build específicos. Não compilar extensão nativa sem ser exigida pela variante escolhida.

## 6. Qualidade, testes e CI

A árvore contém testes relevantes como:

- `tests/test_desktop_language.py` — `ULTRON_STT_LANGUAGE` e `ULTRON_REPLY_LANGUAGE`.
- `tests/speech/test_faster_whisper.py` — STT, falhas, arquivos temporários, fallback de int8, hotwords.
- `tests/speech/test_tts_backends.py` — backends de TTS.
- `tests/test_pilot_mode.py` — parser, cliques arriscados preparados, interrupção por mouse.
- `tests/test_voice_id.py` e `tests/server/test_speech_routes.py` — identidade e rotas.
- `frontend/src/lib/handsFree.test.ts` e `frontend/src/lib/tts.test.ts` — HUD e fala.
- `.github/workflows/ci.yml` — lint e testes; `.github/workflows/security-sast.yml` — pipeline de segurança.

**Lacuna específica:** os testes de idioma encontrados validam montagem de idioma, não uma jornada completa `fala brasileira -> STT -> intenção -> aprovação -> ação -> resposta -> TTS`. A suíte em [CHECKLIST_QA.md](CHECKLIST_QA.md) foi desenhada para essa lacuna.

**Sem teste executado:** esta etapa não confirmou que a base instala, inicia, publica ou funciona na máquina-alvo. O número de testes versionados não é substituto para executá-los.

## 7. Dependências de decisão

1. Definir que idioma de segurança não depende do LLM, preservando confirmação.
2. Separar configuração de `desktop`, `API` e `frontend`, apontando para um perfil comum `pt-BR`.
3. Medir STT e TTS em CPU real antes de escolher o modelo definitivo.
4. Implementar e testar localização em pequenas etapas; manter opção inglesa.
5. Fechar diagnósticos e smoke tests antes de empacotar EXE/APK ou liberar auto-start.

## 8. Referências internas e externas

### Arquivos auditados

- [Desktop / Ears / Brain](../../src/ultron/ultron_desktop.py)
- [Reconhecimento Faster-Whisper](../../src/ultron/speech/faster_whisper.py)
- [Descoberta STT](../../src/ultron/speech/_discovery.py)
- [TTS Edge](../../src/ultron/ultron_voice.py)
- [TTS Kokoro](../../src/ultron/speech/kokoro_tts.py)
- [Confirmações e ferramentas](../../src/ultron/server/ultron_brain.py)
- [Controle de desktop](../../src/ultron/server/desktop_control.py)
- [Planejamento Pilot](../../src/ultron/server/pilot_mode.py)
- [Identificação do locutor](../../src/ultron/voice_id.py)
- [Configuração central](../../src/ultron/core/config.py)
- [Autenticação](../../src/ultron/server/auth_middleware.py)
- [Configurações HUD](../../frontend/src/pages/SettingsPage.tsx)
- [Teste de idioma](../../tests/test_desktop_language.py)
- [README original](../../README.md)
- [Revisão de segurança anterior](../../SECURITY-ASSESSMENT.md)

### Fontes técnicas de viabilidade consultadas em 20/12/2026

- [SYSTRAN/faster-whisper](https://github.com/SYSTRAN/faster-whisper) — opção de execução em CPU int8.
- [OpenAI/whisper](https://github.com/openai/whisper) — diferença entre modelos multilíngues e `.en`.
- [Catálogo Piper de vozes em português](https://github.com/rhasspy/piper/blob/master/VOICES.md) — inclui `pt_BR`; o repositório `rhasspy/piper` **está arquivado**, logo verificar o projeto mantido e suas licenças antes de integrar.
- [OHF-Voice/piper1-gpl](https://github.com/OHF-Voice/piper1-gpl) — candidato a avaliar (não instalado, não validado).
- [AI Skills — Find Skills](https://github.com/VNSANTS/Ai-skills/blob/main/skills/find-skills/SKILL.md)
- [AI Skills — Auditoria segura](https://github.com/VNSANTS/Ai-skills/blob/main/skills/secure-software-audit/SKILL.md)

---

**Estado final da análise:** leitura estática concluída para as superfícies indicadas. Problemas funcionais concretos identificados; riscos assinalados como **a validar**. Nenhum código de produção, workflow, secret, modelo, driver ou permissão foi alterado.

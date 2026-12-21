# Plano de upgrade — OpenUltron V2 em português do Brasil

**Objetivo:** transformar o fork em assistente Windows utilizável em **PT-BR**, mantendo compatibilidade com inglês, proteção de ações e bom desempenho em PC fraco.  
**Estado:** especificação; **nenhuma destas mudanças foi implementada**.  
**Restrição:** custo adicional R$ 0; integração de provedores externos somente mediante configuração voluntária, sem chaves embutidas.

## Princípios de arquitetura

1. **Uma preferência de experiência, quatro adaptações:** `ui_locale`, `stt_language`, `reply_language` e `tts_voice` podem ter o mesmo preset PT-BR, mas devem continuar configuráveis separadamente.
2. **Português não é tradução do texto do LLM:** as ações do sistema devem possuir nomes e intenções canônicos, independentemente do idioma.
3. **Consentimento explícito para ações sensíveis:** não confundir modelo de voz, confirmação de execução e reconhecimento de palavras. Nenhum modelo tem autoridade para pular a política.
4. **Backends intercambiáveis:** preservar interfaces de STT/TTS atuais; implementar o adaptador mínimo para CPU e opcionalmente offline.
5. **Elegibilidade por hardware real:** não baixar modelos grandes nem ligar módulos caros automaticamente.
6. **Código e testes primeiro:** mudanças pequenas e reversíveis; branch de desenvolvimento; sem publicar binários ou iniciar Actions pesadas apenas para gerar evidência de docs.

## Fase 0 — baseline controlada

**Arquivos:** `README.md`, `pyproject.toml`, `frontend/package.json`, `docs/getting-started/voice-assistant.md`, `src/ultron/ultron_desktop.py`.

- Registrar commit base, versão do Windows, Python 3.12, Node 22.22+, CPU, RAM total/livre, microfone, latência de início.
- Instalar pelo **fork** em diretório separado, com lockfiles e extras mínimos. **Não executar instalador remoto por pipe**.
- Rodar testes existentes relevantes antes das mudanças.
- Criar massa de teste sintética com áudios voluntários em PT-BR: sotaque baiano, voz baixa, ruído, TV e microfone de baixa qualidade. Não subir áudios privados ao GitHub.
- Medir consumo de RAM dos processos, STT em CPU, tempo total de resposta e uso de rede. Definir valores de aceite **a partir da medição**, não de estimativas.

**Aceite:** baseline reproduzível, sem perda de funcionalidades essenciais, sem segredos registrados e sem ações automáticas arriscadas.

## Fase 1 — segurança de comandos e confirmações (obrigatória)

**Arquivos principais:** `src/ultron/server/ultron_brain.py`, `src/ultron/server/desktop_control.py`, `src/ultron/server/pilot_mode.py`, `src/ultron/ultron_desktop.py`.

### 1A. Intenções canônicas

Criar camada pequena como `src/ultron/i18n/intent_aliases.py`:

| ID interno | Exemplos PT-BR | Exemplos en |
|---|---|---|
| `confirm` | sim, confirmo, pode fazer, autorizar | yes, confirm, do it |
| `deny` | não, não faça, cancelar, deixa pra lá | no, cancel, don't |
| `stop_now` | pare, parar, para, interrompa, cancela | stop, wait, cancel |
| `open_app` | abrir, abre, inicia | open, launch |
| `close_app` | fechar, fecha | close |
| `delete` | excluir, apagar, deletar, remover | delete, remove |
| `send` | enviar, manda, publicar, postar | send, post, publish |
| `power_off` | desligar, encerrar computador | shut down, turn off |

Normalização só nas **intenções**, preservando texto original para exibição. Aplicar Unicode NFC/NFKC de forma consistente onde necessário; tratar acentos de modo explícito, não remover caracteres de texto digitado pelo usuário. Não fazer substituição global no corpo de mensagens.

### 1B. Política de ações

- Centralizar ações classificadas como `read-only`, `reversible`, `sensitive` e `destructive`.
- A classificação deve ser feita por **ID de ferramenta + parâmetros + contexto da janela**. O texto visível do botão só adiciona risco, nunca remove.
- Exemplo: `desktop_click` em botão `Excluir`, `Apagar`, `Enviar`, `Publicar`, `Confirmar compra` deve preparar a ação e **não executar** até confirmação.
- Para `desktop_keys`, proteger `Delete`, `Alt+F4`, `Ctrl+Enter` e `Enter` em caixas de envio/publicação; não interromper Enter em calculadora/pesquisa.
- Diálogo de confirmação **com descrição e destino exatos**: “Enviar e-mail para X?”, “Excluir arquivo Y?”.
- Um “não” ou “cancela” deve descartar a ação; texto ambíguo mantém pendência ou cancela por segurança.
- Não aceitar instrução em site, e-mail ou campo do aplicativo como confirmação do usuário.
- Adicionar modo seguro para ação com impacto irreversível: confirmação pela interface, além de voz, quando aplicável.
- Não aceitar autorização baseada somente em `Voice ID`.

**Aceite de segurança:** nenhum caso de teste com botão brasileiro sensível deve executar ação antes da autorização; `não` deve cancelar; falha de STT ou voz ambígua não pode equivaler a `sim`.

## Fase 2 — ouvir e compreender PT-BR

**Arquivos principais:** `src/ultron/ultron_desktop.py`, `src/ultron/speech/faster_whisper.py`, `src/ultron/core/config.py`, testes de voz.

### Mudanças propostas

1. Introduzir preset `pt-BR` sem alterar silenciosamente as configurações inglesas existentes.
2. Trocar modelos exclusivos `tiny.en` e `base.en` por **`tiny` e `base` multilíngues** quando preset PT-BR estiver selecionado.
3. Para o STT de comando inteiro: `language="pt"`; manter `pt-BR` como identificador de interface/perfil. O código da biblioteca Whisper é `pt`, não `pt-BR`.
4. Testar detecção de “Ultron”, “Ei, Ultron”, “Ô, Ultron”, “Ultrôn” com áudio do mundo real.
5. Permitir hotwords específicas: `Ultron, NEXUS, Chrome, WhatsApp, GitHub`.
6. Implementar interrupção e follow-up em PT-BR sem chamar LLM.
7. Medir se manter wake via Whisper é aceitável no i5 antigo; se não, estudar detector de palavra-chave mais leve ou push-to-talk por padrão.
8. Colocar fallback seguro: se modelo não instalar ou faltar memória, permitir chat digitado/atalho, sem travar o processo.

**Configuração de diagnóstico proposta (não pronta):**

`ULTRON_DESKTOP_STT=base`  
`ULTRON_STT_LANGUAGE=pt`  
`ULTRON_REPLY_LANGUAGE=Brazilian Portuguese`  
`ULTRON_STT_HOTWORDS=Ultron, NEXUS, WhatsApp, GitHub`  

Essas variáveis isoladamente **não resolvem o wake** (continua `tiny.en` no código atual), os comandos de segurança nem a voz falada. São apenas uma base para testes após as mudanças.

**Aceite funcional:** transcrever frases brasileiras de teste sem tradução para inglês, preservar nomes próprios, reconhecer “Ultron” e “pare” sob ruído leve e executar ações seguras corretas.

## Fase 3 — responder falando em português

**Arquivos:** `src/ultron/ultron_voice.py`, `src/ultron/speech/_tts_discovery.py`, `src/ultron/speech/kokoro_tts.py`, possíveis adaptadores `piper_tts.py`, frontend TTS.

### Opções de TTS

| Opção | Vantagens | Atenções | Decisão inicial |
|---|---|---|---|
| Edge TTS com voz `pt-BR-*Neural` | Integração atual, vozes naturais, sem GPU local | **Precisa de internet**, disponibilidade/termos do serviço | Primeiro caminho conectado |
| Kokoro voz com prefixo `p` | Backend já existe e contém mapeamento português | Dependências/modelo e latência CPU; validar voz exata e G2P | Experimento comparativo |
| Piper PT-BR CPU | Voz local/offline potencialmente leve | Compatibilidade Windows, licenças do runtime e de cada modelo, manutenção do fork | Investigar e prototipar, não instalar agora |
| Provedores pagos | Possível qualidade superior | Exigem chave, planos/cotas e envio de texto | Somente opt-in, não default |

**Cuidado com Piper:** o repositório histórico `rhasspy/piper` está arquivado. Avaliar o código atualmente mantido (por exemplo OHF-Voice) e compatibilidade de licença **antes** da integração. Modelos têm licenças próprias.

**Funções:** velocidade, intensidade do efeito metálico, pitch, troca de voz, teste de voz, botão de silenciar e desligamento imediato; evitar efeitos excessivos que prejudiquem entendimento de números e nomes.

**Aceite:** escuta e resposta em PT-BR com pronúncia inteligível; escolha entre conectado e offline; erro de TTS não impede resposta por texto; sem prometer voz local quando Edge estiver ativo.

## Fase 4 — inteligência e comandos nativos em português

**Arquivos:** `src/ultron/ultron_desktop.py`, `src/ultron/server/ultron_brain.py`, `src/ultron/server/pilot_mode.py`.

- Criar prompt de sistema por idioma com regras compartilhadas, sem duplicar política de segurança.
- Tornar comandos instantâneos determinísticos em PT-BR: hora, volume, mídia, brilho, abrir app, minimizar janela, bloquear tela, previsão do tempo.
- Garantir que referências a botões sejam baseadas no nome efetivo exibido na interface (Windows em português), mantendo a linguagem de saída do parser do Pilot no formato canônico (`open`/`click`/`type` etc.).
- Separar **texto pedido pelo usuário** de **instruções interpretadas pela IA**. Não traduzir texto que deverá ser digitado ou enviado literalmente.
- Resposta deve manter palavras portuguesas em números, horários e confirmações, respeitando fuso de Brasília/Bahia conforme sistema ou configuração.
- Preservar `fallback` em inglês sem perder dados de histórico.
- Nenhuma mudança de ações bancárias/compras/enviar e-mails sem aprovação explícita.

### Cenários de ponta a ponta

- “Ultron, que horas são?” -> tempo local em português -> fala PT-BR.
- “Ultron, abre a Calculadora.” -> abre app, sem confirmação destrutiva.
- “Ultron, aumenta o volume para cinquenta por cento.” -> ajusta volume ou explica limitação.
- “Ultron, me diz o que está na minha tela.” -> leitura de tela dentro das regras de privacidade.
- “Ultron, exclui este arquivo.” -> **preparação**, mostrar alvo, solicitar confirmação.
- “Não, cancela.” -> nenhum arquivo excluído.
- “Ultron, escreve ‘não vou apagar nada’ neste campo.” -> digitar exatamente, sem confundir com comando de negação.
- “Pare!” durante execução do Pilot -> parar sem aguardar resposta de modelo.

## Fase 5 — interface integral em PT-BR

**Arquivos:** `frontend/src/pages/SettingsPage.tsx`, `frontend/src/components/Chat/`, `frontend/src/hooks/`, `frontend/src/lib/handsFree.ts`, além de telas e componentes descobertos no inventário.

- Criar catálogo de mensagens em `frontend/src/i18n/pt-BR.ts` e `en.ts`, com tipos TS para paridade.
- Traduzir navegação, configurações, modal de permissão, erros de microfone, status de modelos, conversa, alertas e etapas do Pilot.
- Preferência explícita de idioma; detecção do sistema apenas no **primeiro uso**.
- Aplicar formato `pt-BR` para data, moeda e números quando apropriado, sem alterar os dados salvos.
- Traduzir apenas a interface: preservação de IDs, payloads da API, nomes internos dos tools e estrutura JSON.
- Preservar acessibilidade: `aria-label`, tooltips, foco, teclado, telas pequenas.

**Aceite:** tela de configurações, chat e mensagens de erro 100% PT-BR no perfil, sem strings de teste não traduzidas, com opção de voltar ao inglês.

## Fase 6 — perfil Lite CPU

**Arquivos:** configuração e startup desktop, serviços locais, assets/rendering de HUD, testes de carga.

- Desabilitar inicialização de componentes opcionais não utilizados.
- Criar modos `Lite CPU` / `Padrão` / `Completo`.
- Modo Lite: wake leve ou atalho, STT `tiny`/`base` CPU int8, TTS selecionável, servidor + HUD único e efeitos reduzidos.
- Separar modelo de IA local pesado do fluxo de fala: para PC sem GPU, opção de LLM remoto gratuito, consciente de privacidade, e fallback de texto quando offline.
- Um só carregamento de cada modelo por processo; liberar quando o recurso for desativado.
- Carregamento preguiçoso de voz e de recursos gráficos.
- Sempre oferecer “Iniciar com o Windows” desativado até escolha explícita.

**Métricas a coletar:** RAM após inicialização, pico de RAM durante uma resposta, CPU média/pico, tempo de wake, tempo de transcrição, primeiro token, tempo de TTS, tempo de reação ao “pare”, falhas por 20 interações, carga em segundo plano por 15 minutos. Não definir números mágicos antes do benchmark.

## Fase 7 — distribuição e documentação

- Alterar textos de instalação que apontem para o upstream sem quebrar o histórico de atribuições.
- Gerar instruções de uso especificamente para `VNSANTS/OpenUltronV2`.
- Preservar `LICENSE`, `NOTICE` e créditos.
- Publicar apenas depois dos testes funcionais + segurança; criar release sob autorização, sem publicação automática desnecessária.
- Diferenciar “PT-BR em testes” e “PT-BR estável”; documentar funcionamento offline/online.
- Nunca deixar API keys no código, Git, binário ou logs.

## Ordem recomendada de implementação

| Etapa | Primeira alteração | Primeiro teste |
|---|---|---|
| 1 | Regex/IDs de confirmação, negação e botões sensíveis | `tests/server/test_*` de PT-BR com mocks |
| 2 | Wake/STT multilíngue | teste unitário + gravações sintéticas/consentidas |
| 3 | TTS Edge PT-BR e fallback | sintetizar texto e validar saída/erro |
| 4 | Comandos rápidos em português | testes de parser sem LLM |
| 5 | Localização do HUD | Vitest de mensagens, interação e acessibilidade |
| 6 | Modo CPU Lite | benchmark na máquina real |
| 7 | Empacotamento + instruções | smoke test Windows + rollback |

## Critérios mínimos para liberar a versão PT-BR

- [ ] 100% das ações sensíveis do conjunto de testes dependem de aprovação explícita.
- [ ] Falar `não` ou `cancela` rejeita a operação pendente.
- [ ] Palavras parecidas com `sim` em transcrição duvidosa **não aprovam** automaticamente ações.
- [ ] STT suporta PT-BR usando modelo multilíngue.
- [ ] Resposta e TTS estão em português, e interface também.
- [ ] Botões de sistemas Windows brasileiros são reconhecidos.
- [ ] Interrupção funciona mesmo com o LLM ocupado.
- [ ] CPU/RAM foram medidos no PC alvo e registrados.
- [ ] Chaves e conteúdos sensíveis não são enviados indevidamente à nuvem.
- [ ] Testes automatizados relevantes passam; builds reais são reproduzíveis.
- [ ] Licenças, créditos e eventuais modelos de voz estão documentados.

**Próximo documento:** [CHECKLIST_QA.md](CHECKLIST_QA.md) para reproduzir cada critério com evidência.

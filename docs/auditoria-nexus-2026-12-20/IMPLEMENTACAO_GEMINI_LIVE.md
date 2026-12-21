# Gemini Live PT-BR — implementação experimental

**Branch:** `feature/gemini-live-ptbr`  
**Data:** 20/12/2026  
**Status:** código implementado para revisão e testes; ainda **não validado** com uma chave real, microfone nem Windows físico.  
**Modelo padrão:** `gemini-4-live` no endpoint `BidiGenerateContent`, API `v1beta`, pela biblioteca oficial `google-genai`.

## O que está incluído

- Módulo opcional `src/ultron/gemini_live_voice.py` que transmite **PCM16 mono 16 kHz** do microfone via WebSocket da API Gemini Live e reproduz áudio PCM16 mono **24 kHz**.
- Mensagens e instruções do modo de voz em **português brasileiro**, com transcrição opcional somente no console.
- Sem gravação local dos bytes de áudio nesse módulo. **O áudio é transmitido ao Google** durante o uso: não é processamento offline.
- Variáveis de ambiente e leitura opcional da chave em `~/.openjarvis/cloud-keys.env` (fora do Git).
- Item no menu de bandeja do desktop: **“Gemini Live — voz PT-BR (online)”**.
- Ao iniciar, a escuta local é temporariamente pausada e o módulo roda em **console próprio**. Ao fechar, a preferência de escuta anterior é restaurada.
- Testes estáticos/unitários em `tests/test_gemini_live_voice.py`.

**Não incluído nesta fase:** controle do mouse/teclado pelo Gemini Live, wake word “Ultron” remoto, identificação do locutor remoto, vídeo, visão de tela, tool calling integrado ao Pilot, modo sempre ativo, fallback offline automático, HUD Gemini nativo, empacotamento de instalador. A voz local do Ultron continua disponível como anteriormente. Não inferir esses recursos da existência de um módulo de voz.

## Por que esse modelo

Em **dezembro de 2026**, a documentação oficial diferencia:

- `gemini-4-live`: modelo disponível também para projetos **Free tier**, via `BidiGenerateContent`. Esse é o padrão da integração.
- `gemini-live-1`: modelo atual de referência da API Live, disponível para **Paid tier**; nunca é escolhido automaticamente pelo código.
- `gemini-live-duplex-1`: Paid tier e API diferente; não utilizado.

Verificar no seu projeto a disponibilidade e as cotas em [Google AI Studio](https://aistudio.google.com/). Não existe garantia de disponibilidade, quantidade fixa de minutos ou ausência de mudança futura. Evitar habilitar faturamento para executar esta implementação.

**Privacidade:** a modalidade gratuita pode permitir uso de conteúdo para melhorias dos produtos Google, conforme os termos da API. Não usar para conversas com informações confidenciais sem considerar esses termos.

## Instalação Windows — no fork

Use **Windows PowerShell**, na raiz de `VNSANTS/OpenUltronV2`.

### 1. Preparar dependências existentes

Siga o setup oficial do projeto para instalar `uv`, Python 3.11–3.13, microfone e dependências do Ultron. Uma sequência típica da base:

```powershell
uv sync --locked --extra desktop --extra voice --extra ultron-desktop --extra browser
```

### 2. Instalar SDK oficial separadamente

Enquanto o lockfile do fork não é regenerado e validado, instalar a dependência de Live **após** o sync e iniciar com o Python do mesmo `.venv`:

```powershell
uv pip install "google-genai>=3.7.0,<4"
```

**Importante:** um `uv sync` posterior poderá remover dependências instaladas à parte. Para empacotamento final, mover a dependência para um extra do `pyproject.toml` e gerar `uv.lock` num ambiente autorizado, validando o diff. Não alegar que o lockfile atual já contém o SDK correto.

### 3. Guardar a chave fora do Git

Na pasta local do usuário `%USERPROFILE%\.openjarvis`, arquivo `cloud-keys.env`, incluir:

```ini
GEMINI_API_KEY=SUA_CHAVE_AQUI
```

Pode também configurar `GEMINI_API_KEY` como variável de ambiente em vez do arquivo. **Nunca** cole a chave em commits, issues, prints ou mensagens públicas. O módulo aceita `GOOGLE_API_KEY` como fallback.

Se a chave já está no Mark-LVII, reutilize-a **localmente** se o projeto do AI Studio permitir; não copie arquivos privados do Mark-LVII para o repositório.

### 4. Iniciar

Pelo Ultron aberto, clique no ícone de bandeja e escolha **“Gemini Live — voz PT-BR (online)”**. Será aberta uma janela separada de console. Fale em português. Use fones de ouvido para evitar que a própria resposta do Gemini entre de volta no microfone. Para encerrar, pressione **Ctrl+C** ou feche o console.

Alternativa para diagnóstico na raiz do fork:

```powershell
.\.venv\Scripts\python.exe -m ultron.gemini_live_voice
```

A execução direta não pausa automaticamente outra instância do Ultron: antes de executar assim, **desative “Listening” no menu do Ultron**, para não deixar dois consumidores de microfone ativos.

### 5. Opções

| Configuração | Padrão | Observação |
|---|---|---|
| `ULTRON_GEMINI_LIVE_MODEL` | `gemini-4-live` | Alterar só conscientemente; outros modelos podem ser pagos |
| `ULTRON_GEMINI_LIVE_VOICE` | vazio | Voz padrão do modelo; opcionalmente configurar voz predefinida suportada |
| `ULTRON_GEMINI_LIVE_TRANSCRIPT` | `0` | `1` imprime transcrições no console; evitar em sessões confidenciais |
| `GEMINI_API_KEY` | nenhum | Chave no ambiente ou arquivo local |

Ajustes não são enviados pelo repositório e não implicam alterações no painel do Google. Nenhuma quota/cobrança foi configurada por este patch.

## Limites conhecidos

- **Sem tools:** o Live conversa, mas **não controla o PC** nesta etapa. Para ações de sistema, use o fluxo Pilot já existente, com confirmação.
- **Áudio enviado continuamente enquanto ativo:** não há wake word. Iniciar só quando desejar. Fechar a sessão ao terminar.
- **Microfone/alto-falantes:** usando caixas externas pode haver eco, pois não há AEC no módulo. Recomenda-se fone de ouvido.
- **Interrupção:** a API pode interromper áudio, e a fila de reprodução é esvaziada no evento de interrupção; há possibilidade de pequenos trechos em buffer do driver terminarem de tocar. Não foi testado fisicamente.
- **Resiliência:** erros de rede, limite de quota e desconexões encerram o console. Reconexão e retomada de contexto são trabalho futuro, sem reenvio automático de áudio.
- **Performance:** há buffers limitados e nenhuma inferência LLM local adicional, mas RAM, latência, estabilidade e uso de CPU **não foram medidos**.
- **Versões:** o SDK Google pode mudar; foi documentada a versão mínima consultada. A necessidade de atualizar lockfile será resolvida na integração final.

## Fluxo implementado

```text
Menu Ultron (opcional) 
  -> Pausar escuta Faster-Whisper (somente em memória)
  -> Abrir console Python no mesmo venv
     -> ler chave local (sem imprimir)
     -> API Gemini BidiGenerateContent v1beta
     -> microfone PCM16/16k -> Google
     <- áudio PCM16/24k <- Google
     <- transcrição opcional
  -> Ctrl+C ou fechamento
  -> Restaurar preferência de escuta local
```

## Testes e aceitação

### Testes propostos

```powershell
uv run --no-sync pytest -q tests/test_gemini_live_voice.py tests/test_desktop_language.py
uv run --no-sync ruff check src/ultron/gemini_live_voice.py src/ultron/ultron_desktop.py tests/test_gemini_live_voice.py
```

O `pytest` e `ruff` precisam estar instalados no ambiente. **Nenhum teste real com Gemini foi executado na criação deste patch.**

### Smoke test manual Windows

- [ ] Iniciar com `gemini-4-live` na chave gratuita do projeto e confirmar que a sessão é aceita.
- [ ] Conversar em PT-BR com pelo menos 10 perguntas; idioma e voz naturais.
- [ ] Comentar nomes de apps (Chrome, WhatsApp, GitHub) e validar que a transcrição é correta.
- [ ] Confirmar que o módulo não executa nenhum comando de desktop em resposta a uma fala.
- [ ] Verificar que o Ultron local pausou ao iniciar o modo Live e retomou após fechar.
- [ ] Interromper a resposta falando por cima e medir latência de cancelamento.
- [ ] Testar sem chave, sem internet, sem microfone e com sessão encerrada por limite.
- [ ] Medir RAM, CPU, latência, tempo de resposta, áudio e estabilidade no i5/8 GB.
- [ ] Revisar permissões dos dispositivos, privacidade e limites da conta antes de considerar estável.

## Próxima etapa recomendada

Depois do smoke test, ligar a interpretação da fala do Gemini Live às **ferramentas existentes** do OpenUltron através de um adaptador com allowlist e uma política de confirmação **independente do idioma**. Não expor `desktop_click`, `shell_exec` ou `open_app` diretamente ao modelo sem manter autorização por intenção e contexto. Construir testes com mocks para operações como `Excluir`, `Enviar` e `Desligar`.

## Referências oficiais verificadas

- [Google — Live API SDK](https://aistudio.google.com/docs/live-api/get-started-sdk)
- [Google — Skill de desenvolvimento Live API](https://github.com/google-gemini/gemini-skills/tree/main/skills/gemini-live-api-dev)
- [Google — exemplos Python Gemini Live](https://github.com/google-gemini/gemini-live-api-examples/tree/main/command-line/python)
- [Google — preços e nível gratuito](https://aistudio.google.com/docs/pricing)

**Estado final:** código e documentação no fork, sem modificar `main`; teste de execução e aprovação funcional pendentes.

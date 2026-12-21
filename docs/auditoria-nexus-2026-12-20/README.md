# Auditoria NEXUS — OpenUltron V2

**Data:** 20/12/2026  
**Fork analisado:** https://github.com/VNSANTS/OpenUltronV2  
**Origem:** https://github.com/codeWithNitish01/OpenUltron  
**Branch documental:** `docs/auditoria-nexus-2026-12-20`  
**Referência de base:** `main`, commit identificado `86bf7b6afbaef9d72c3f4f386b1641b72f919f28`.  
**Escopo:** inspeção estática da árvore e de arquivos relevantes, sem instalar, executar, fazer build nem modificar a aplicação.

## Documentos

1. [AUDITORIA_TECNICA.md](AUDITORIA_TECNICA.md) — inventário, arquitetura, achados com evidências, riscos, desempenho e limites.
2. [PLANO_PT_BR.md](PLANO_PT_BR.md) — projeto detalhado de evolução para português do Brasil, voz, interface e controle do PC.
3. [CHECKLIST_QA.md](CHECKLIST_QA.md) — testes automatizados e testes reais antes de considerar o upgrade pronto.
4. [IMPLEMENTACAO_GEMINI_LIVE.md](IMPLEMENTACAO_GEMINI_LIVE.md) — primeiro modo opcional de voz PT-BR via Gemini 4 Live (Free tier): instalação, privacidade, limitações e smoke test.

## Conclusão executiva

A base **já possui mecanismos multilíngues parciais**, mas o fluxo principal do assistente Windows está ajustado para inglês: `tiny.en`, `base.en`, `ULTRON_STT_LANGUAGE` com padrão `en`, voz Edge padrão `en-US` e regras por expressões regulares predominantemente inglesas. Trocar somente a voz ou a tradução visual **não** completa a internacionalização.

**Prioridade absoluta:** segurança e correção das ações faladas em português (confirmação, negação, operações destrutivas), depois transcrição PT-BR, síntese PT-BR e interface. A solução deve funcionar no Windows sem GPU dedicada; resultados de desempenho só podem ser validados na máquina-alvo.

## Situação da entrega

- [x] Fork correto identificado com acesso de escrita.
- [x] Inspeção de estrutura, módulos de voz, configuração, TTS, UI, segurança e testes existentes.
- [x] Documentação de auditoria criada nesta branch separada.
- [ ] Execução de testes reais/benchmark local: **não realizada**.
- [ ] Implementação do suporte PT-BR completo: **não realizada**. O modo experimental Gemini Live de conversa (sem ferramentas do PC) está disponível na branch `feature/gemini-live-ptbr`, ainda sem teste funcional.
- [ ] Merge em `main`: **não realizado**.

**Por que branch separada?** O workflow `.github/workflows/ci.yml` dispara em `push` na `main`, inclusive alterações apenas documentais. Mantemos a documentação isolada para evitar CI/builds de custo desnecessário, conforme a política de GitHub Actions da biblioteca `VNSANTS/Ai-skills`. Nenhum workflow foi desabilitado ou contornado no código de produção.

## Método NEXUS

Triagem pela `find-skills`; desenho e verificação pelas orientações de `nexus-superpowers`; análise de riscos por `secure-software-audit`, todas lidas no repositório `VNSANTS/Ai-skills`. Resultados são **observações estáticas**, não certificação de segurança nem promessa de comportamento em execução.

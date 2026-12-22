---
phase: 02-aquisicao-de-dados
plan: 03
subsystem: data
tags: [espelho, sha256, urllib, tqdm, cache, manifesto]

requires:
  - phase: 02-aquisicao-de-dados
    provides: fetch_raw com cache em data/raw e MANIFEST.jsonl (02-01)
provides:
  - cliente do espelho do grupo (espelho.py) com verificação SHA-256
  - fetch_raw, pleiades_region e plot_pleiades_photo usando o espelho antes de Gaia/VizieR
  - comandos `espelho interim` e `espelho status`
affects: [03-limpeza-e-features, novos membros montando data/]

tech-stack:
  added: [tqdm (declarado; já vinha como dependência do shap)]
  patterns: ["espelho primeiro, fonte original como reserva", "senha só por variável de ambiente"]

key-files:
  created: [src/cecilia/data_assembly/espelho.py, tests/test_espelho.py]
  modified: [src/cecilia/data_assembly/fetch_raw.py, src/cecilia/visualization/pleiades_region.py, src/cecilia/visualization/plot_pleiades_photo.py, data/README.md, docs/ACCEPTANCE.md, pyproject.toml, uv.lock]

key-decisions:
  - "Download em Python (urllib + tqdm) em vez de curl: mostra velocidade e a senha não sai do processo"
  - "Um 401 ou espelho inacessível desliga o espelho até o fim da execução"
  - "URL pública do espelho como padrão no código; senha nunca no repositório"

patterns-established:
  - "Arquivo copiado do espelho repete a linha original do manifesto e acrescenta via, sha256, copiado_em"

duration: ~25min
started: 2026-12-20T21:24:00-03:00
completed: 2026-12-20T21:47:00-03:00
description: "Scripts de aquisição copiam data/raw e data/interim do espelho do Pi com verificação SHA-256 e barra de progresso, caindo para Gaia/VizieR quando o espelho não pode ser usado"
type: Summary
about: "CECILIA"
---

# Fase 02 Plano 03: Scripts usam o espelho do Pi — Summary

**Um clone novo monta `data/raw/` e `data/interim/` a partir do espelho do grupo, com cada arquivo conferido por SHA-256, sem refazer as ~776 consultas ao Gaia; sem o espelho, tudo funciona como antes.**

## Performance

| Metric | Value |
|--------|-------|
| Duration | ~25 min (mais o checkpoint humano) |
| Started | 2026-12-20T21:24-03:00 |
| Completed | 2026-12-20T21:47-03:00 |
| Tasks | 3 de 3 (2 auto PASS, 1 checkpoint aprovado) |
| Files modified | 9 de código/docs + 4 do PAUL |

## Acceptance Criteria Results

| Criterion | Status | Notes |
|-----------|--------|-------|
| AC-02.4: Espelho primeiro, com verificação | Pass | Testes `test_download_verificado_e_manifesto`, `test_fetch_gaia_vem_do_espelho`, `test_fetch_apokasc_vem_do_espelho` (fonte original proibida por stub); real: APOKASC pela rede local e pela internet (checkpoint) |
| AC-02.5: Reserva na fonte original | Pass | Sem senha, `CECILIA_SEM_ESPELHO=1`, 404, espelho fora do ar e hash errado → False com motivo; hash errado não deixa arquivo nem `.part` |
| AC-02.6: Manifesto registra a origem real | Pass | Linha original (fonte, consulta, data, linhas) + `via`, `sha256`, `copiado_em`; conferido no download real |
| AC-02.7: Tabelas interim prontas | Pass | `espelho interim` real: pula iguais, retoma `.part` após Ctrl+C (75 MB de 1,14 GB), grava em `data/interim/MANIFEST.jsonl` |
| AC-02.8: Senha nunca exposta | Pass | `test_senha_nunca_exposta` (saída e manifesto); senha não vai para nenhum subprocesso; 401 desliga sem nova tentativa (`test_senha_errada_desliga_sem_repetir`, `test_401_no_download_desliga`) |

## Accomplishments

- `espelho.py`: SHA256SUMS e MANIFEST do espelho lidos uma vez por execução; download retomável com barra tqdm (tamanho, velocidade, tempo restante); `status` e `interim`.
- `fetch_raw` (lamost, apokasc, gaia A/B), `pleiades_region.fetch_gflux` e `plot_pleiades_photo.fetch_cone` tentam o espelho antes da fonte original; `--fonte-original` ignora o espelho.
- Corrigido: `fetch_gaia` refazia todas as consultas quando os dois Parquet finais existiam sem a pasta de lotes (situação de qualquer clone que recebeu os arquivos prontos).

## Verification Results

```
uv run pytest -q                    → 51 passed
uv run ruff check . / format --check src tests → limpos
espelho status (contra o Pi)        → 17 de 17 "igual"
download real 1,2 GB interrompido e retomado → SHA-256 conferido, ~17 MB/s
checkpoint humano (senha real, pela internet, cópia limpa) → aprovado
```

## Files Created/Modified

| File | Change | Purpose |
|------|--------|---------|
| `src/cecilia/data_assembly/espelho.py` | Created (329 linhas) | Cliente do espelho + CLI |
| `tests/test_espelho.py` | Created (228 linhas, 18 testes) | Servidor HTTP local com Basic auth; integração com fetch_raw |
| `src/cecilia/data_assembly/fetch_raw.py` | Modified | `do_espelho`, espelho nas etapas, `--fonte-original`, correção do `fetch_gaia` |
| `src/cecilia/visualization/pleiades_region.py` | Modified | gflux do espelho antes do Gaia |
| `src/cecilia/visualization/plot_pleiades_photo.py` | Modified | cone do espelho antes do VizieR |
| `data/README.md` | Modified | Seção "Espelho do grupo" |
| `docs/ACCEPTANCE.md` | Modified | AC-02.4 a AC-02.8 |
| `pyproject.toml`, `uv.lock` | Modified | `tqdm` declarado (sem mudança de versão de nenhum pacote) |

## Decisions Made

| Decision | Rationale | Impact |
|----------|-----------|--------|
| Download com urllib + tqdm em vez de curl | Pedido do usuário: mostrar a velocidade; de quebra a senha não vai para outro processo | Sem dependência de `curl` no caminho do espelho |
| Espelho inacessível ou 401 desligam o espelho na execução | Não repetir senha errada (fail2ban bloqueia após 20) nem esperar timeouts arquivo por arquivo | Uma falha → resto da execução usa a fonte original |
| URL pública como padrão (`CECILIA_ESPELHO_URL` sobrepõe) | O endereço vai estar no guia de qualquer forma; protegido por senha e fail2ban | Repositório público contém o nome do host, não a senha |

## Deviations from Plan

### Summary

| Type | Count | Impact |
|------|-------|--------|
| Auto-fixed | 2 | Pequenos, cobertos por teste |
| Scope additions | 2 | Pedidos/aprovados pelo usuário |
| Deferred | 1 | Registrado abaixo |

**Total impact:** sem perda de escopo; uma dependência declarada a mais, contra o limite "sem novas dependências", a pedido do usuário.

### Auto-fixed Issues

**1. Espelho fora do ar tentava de novo a cada arquivo** — Task 1. Falha de conexão agora desliga o espelho até o fim da execução. Teste `test_espelho_fora_do_ar`.

**2. Teste lia `data/raw` real via constante de módulo** — Task 2. `test_fetch_apokasc_vem_do_espelho` lia `APOKASC_PARQUET` ligado ao repositório (só leitura, nada escrito). Constante passou a ser substituída no teste.

### Scope additions

**1. Barra de progresso com velocidade (tqdm)** — pedido do usuário depois do checkpoint. O plano especificava curl; o download passou a ser em Python com tqdm. `tqdm` declarado no `pyproject.toml` (já estava no lock via `shap`, versão 4.70.1 inalterada). Desvio consciente do limite "sem novas dependências". Ctrl+C no `espelho` termina com mensagem limpa.

**2. Correção do `fetch_gaia`** — prevista no plano como bug a corrigir; registrada aqui por mudar comportamento além do espelho: com os dois finais presentes e sem lotes, a etapa pula (antes refaria tudo).

### Deferred Items

- `docs/PI-COMPARTILHADO.md` (fora do git por decisão do usuário) precisa de `ruff format` nos exemplos de código antes do commit; `ruff format --check .` o acusa enquanto estiver na pasta.

## Issues Encountered

| Issue | Resolution |
|-------|------------|
| `uv lock` reescreveu marcadores de plataforma (56 linhas) | Conferido: nenhuma versão de pacote mudou; só a entrada do tqdm e normalização de marcadores |

## Next Phase Readiness

**Ready:**
- Novos membros obtêm `data/raw` e `data/interim` com `fetch_raw all` + `espelho interim`, com a senha do espelho.
- 03-02/03-03 podem partir das tabelas interim do espelho.

**Concerns:**
- Do lado de fora, o espelho só responde por IPv6; quem não tiver IPv6 cai na fonte original (lento, mas funciona).
- O espelho precisa ser reselado (`cecilia-mirror seal`) sempre que `data/` mudar, senão os hashes param de bater e os scripts descartam as cópias.

**Blockers:** None

---
*Phase: 02-aquisicao-de-dados, Plan: 03*
*Completed: 2026-12-20*

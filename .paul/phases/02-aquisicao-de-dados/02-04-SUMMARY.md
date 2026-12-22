---
phase: 02-aquisicao-de-dados
plan: 04
subsystem: data
tags: [documentacao, vizier, gaia, apokasc, mrt, espelho]

requires:
  - phase: 02-aquisicao-de-dados
    provides: "espelho.obter / fetch_raw.do_espelho (02-03)"
provides:
  - "Etapa fetch_raw docs: documentação oficial das colunas em data/raw/docs, com manifesto e espelho primeiro"
  - "MRT do APOKASC-3 (fonte primária, notas 1–8) disponível localmente"
affects: [03-limpeza-e-features, 05-asterossismologia]

tech-stack:
  added: []
  patterns:
    - "Documentação de catálogo é dado bruto: guardada como o serviço devolve, em data/raw/docs, e vai para o espelho"
    - "Falha de uma fonte não derruba as outras; a etapa termina com código ≠ 0"

key-files:
  created: [tests/test_fetch_docs.py]
  modified: [src/cecilia/data_assembly/fetch_raw.py, data/README.md, docs/ACCEPTANCE.md]

key-decisions:
  - "Colunas do arquivo Gaia documentadas pelo modelo de dados da ESA, não pelo ReadMe do VizieR I/355 (nomes diferentes) nem pelo TAP_SCHEMA (descrições de uma palavra)"
  - "APOKASC-3: VOTable do VizieR + MRT da revista (acrescentado no checkpoint), porque o ReadMe dá 404"

duration: ~1 dia corrido (com interrupção pela queda do pendrive do espelho)
started: 2026-12-21T22:12:00Z
completed: 2026-12-22T16:33:29Z
description: "fetch_raw docs baixa 8 documentos oficiais de colunas (VizieR, ESA, MRT da revista) para data/raw/docs, espelho primeiro"
type: Summary
about: "CECILIA"
---

# Phase 2 Plan 04: Documentação das colunas Summary

**`fetch_raw docs` baixa 8 documentos oficiais de colunas (ReadMe do VizieR I/355, VOTable e MRT do APOKASC-3, 5 páginas do modelo de dados Gaia da ESA) para `data/raw/docs/`, com linha no manifesto e espelho primeiro, para o grupo ter o significado das colunas mesmo com CDS/VizieR ou o arquivo Gaia fora do ar.**

## Performance

| Metric | Value |
|--------|-------|
| Started | 2026-12-21 19:12 (plano) |
| Completed | 2026-12-22 13:33 |
| Tasks | 3 de 3 (2 auto + 1 checkpoint aprovado) |
| Files modified | 4 de código/documentação + 1 de teste novo |

## Acceptance Criteria Results

| Criterion | Status | Notes |
|-----------|--------|-------|
| AC-02.9: documentação das colunas em data/raw/docs | Pass | Download real dos 8 arquivos (7 em 2026-12-21, MRT em 2026-12-22), uma linha de manifesto cada; segunda execução pulou tudo sem rede (teste `test_segunda_execucao_nao_usa_a_rede` e execução real); espelho primeiro coberto por `test_documento_vem_do_espelho_primeiro` |
| AC-02.10: falha de uma fonte não derruba as outras | Pass | `test_uma_fonte_fora_nao_derruba_as_outras` (404 → os outros baixam, sem `.part`) e `test_cli_termina_com_erro_se_faltar_documento` (código ≠ 0) |

## Accomplishments

- 8 documentos (8,4 MB) em `data/raw/docs/`, cada um com sua fonte e URL no `MANIFEST.jsonl`; o MRT bate com o sha256 registrado pelo Arthur (`c16149c8…e8e24b`).
- Mistério da "nota (9)" do APOKASC-3 resolvido: o VizieR acrescentou uma nota (6) própria em `fDNu`, então as notas (7)–(9) do VizieR são as (6)–(8) do MRT. A única nota não lida é a (6) do VizieR.
- `data/README.md` ganhou a tabela "qual arquivo documenta qual tabela" e as notas sobre nomes do VizieR vs arquivo Gaia.

## Files Created/Modified

| File | Change | Purpose |
|------|--------|---------|
| `src/cecilia/data_assembly/fetch_raw.py` | Modified | `DOCS` (8 itens), `baixar_pequeno`, `fetch_docs`, etapa `docs` na CLI (e em `all`) |
| `tests/test_fetch_docs.py` | Created | 5 testes com servidores HTTP locais (origem sem senha + espelho do test_espelho.py) |
| `data/README.md` | Modified | Seção "Documentação das colunas" |
| `docs/ACCEPTANCE.md` | Modified | AC-02.9 e AC-02.10 |

## Decisions Made

| Decision | Rationale | Impact |
|----------|-----------|--------|
| Gaia via modelo de dados da ESA (HTML) | Os parquets do arquivo Gaia usam `parallax`, `ruwe`; o VizieR I/355 usa `Plx`, `RUWE`; o TAP_SCHEMA descreve `parallax` só como "Parallax" | Documentação com os nomes exatos das colunas que usamos |
| `gaiadr1.tmass_original_valid` documentada pelo modelo de dados do DR2 | É onde a ESA documenta essa tabela | Arquivo `gaiadr1_tmass_original_valid.html` |
| MRT guardado inteiro (7,7 MB, com dados) | Regra de data/raw: guardar o que o serviço devolveu, sem recortar | Também é uma segunda cópia independente da tabela do APOKASC-3; `rows` = 0 no manifesto, como os outros documentos |
| `baixar_pequeno` próprio em vez de `download()` | `download()` tenta 20 vezes com 30 s e chama `sys.exit`, o que derrubaria as outras fontes | Falha rápida e isolada por arquivo |

## Deviations from Plan

### Summary

| Type | Count | Impact |
|------|-------|--------|
| Spec (checkpoint) | 1 | MRT acrescentado como 8º documento; plano e AC atualizados antes do código |
| Auto-fixed | 2 | Menores |
| Deferred | 1 | Cosmético |

### Spec change at checkpoint

**MRT do APOKASC-3** — no checkpoint, o Arthur trouxe a fonte primária (cabeçalho MRT da revista, com notas (1)–(8)). Classificado como problema de especificação: o plano foi atualizado (8 documentos, contexto, AC-02.9) e só depois o código, os testes e o README. Download real conferido contra o sha256 dele.

### Auto-fixed Issues

1. **Diretório de docs calculado na chamada** — o plano pedia uma constante `DOCS_DIR`; virou `RAW / "docs"` dentro de `fetch_docs` para os testes poderem trocar `RAW`. Sem efeito no comportamento.
2. **Fixture do espelho reaproveitada** — `servidor` importada de `test_espelho.py` com o nome `espelho_local` e `# noqa: F811` no teste que a usa (ruff confunde o parâmetro com o import). Alternativa (mover para conftest.py) mexeria no test_espelho.py.

### Deferred Items

- Com `--fonte-original`, o aviso "espelho desligado" sai uma vez por arquivo (vem do `espelho.obter`, fora do escopo do plano).

## Issues Encountered

| Issue | Resolution |
|-------|------------|
| Pendrive do espelho caiu durante o plano (2026-12-21 19:06, "Maybe the USB cable is bad?") e voltou em USB 1.1 | Fora do código: fsck limpo, pendrive e cabo de rede recolocados, `cecilia-mirror verify` ok; SHA256SUMS e manifestos passaram a ficar também na cópia do SD |
| TAP do CDS (tapvizier) sem resposta e ReadMe do APOKASC-3 com 404 | VOTable do CfA + MRT da revista |

## Next Phase Readiness

**Ready:**
- Documentação das colunas para o 03-02/03-03 e para cumprir a regra 6 do CLAUDE.md mesmo com as fontes fora do ar.
- Notas (1)–(8) do APOKASC-3 permitem resolver a maioria dos `verificar=True` do catálogo de colunas (EvolSt, EvolSrc, CatTab, SeisSrc, SpecSrc, AgeCat, InvRGaia → nota (6) do MRT, alphaCat → nota (8)).

**Concerns:**
- Ainda abertos: nota (6) do VizieR sobre `fDNu`; se `loggSpec` é o `LOGG` calibrado do APOGEE DR17; valores negativos de `vsini`.
- Os 8 documentos ainda precisam ir para o espelho do Pi e ser selados (`cecilia-mirror seal`).
- 02-03 continua só com commit local (3f6cc61); este plano está empilhado sobre ele.

**Blockers:** None

---
*Built with PAUL Framework v1.4 · https://chrisai.cv/skool · https://youtube.com/@chris-ai-systems*
*Phase: 02-aquisicao-de-dados, Plan: 04*
*Completed: 2026-12-22*

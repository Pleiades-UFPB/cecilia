---
description: "CECILIA — current position and accumulated context"
type: ProjectState
about: "CECILIA"
---

# Project State

## Project Reference

See: .paul/PROJECT.md (updated 2026-10-04)

**Core value:** O grupo aprende o pipeline completo — da consulta ao catálogo até a interpretação do modelo — de forma cientificamente correta e reprodutível.
**Current focus:** v0.1 Pipeline completo — Phase 2 (Aquisição, regularização) e Phase 3 (Limpeza e features)

## Current Position

Milestone: v0.1 Pipeline completo (v0.1.0)
Phase: 2 of 7 (Aquisição de dados) — In Progress
Plan: 02-04 complete (3 of 4)
Status: Ready for next PLAN (02-02, catálogo APOKASC ou 03-02)
Last activity: 2026-12-22 13:34 — UNIFY 02-04, loop closed

Progress:
- Milestone: [█░░░░░░░░░] 15%
- Phase 2: [████████░░] 75%

## Loop Position

Current loop state:
```
PLAN ──▶ APPLY ──▶ UNIFY
  ✓        ✓        ✓     [Loop complete - ready for next PLAN]
```

## Accumulated Context

### Decisions
- PROJECT.md populado a partir de `docs/PROJECT-BRIEF.md`
- Sem integrações opcionais (SonarQube, enterprise audit, special flows)
- Repositório conectado a github.com/Pleiades-UFPB/cecilia (main)
- Fase 1 dividida em 3 planos: 01-01 ambiente+CI, 01-02 aquecimento HR, 01-03 revisão do vocabulário
- CI no GitHub Actions incluído no 01-01 (escopo extra aprovado)
- Python 3.11 fixado; ruff E/F/I/UP/B; .claude e .paul fora do ruff (01-01)
- 03-01 planejado antes de fechar Fase 1 (01-02, 01-03) e sem plano PAUL da Fase 2 — decisão do usuário; checkpoint bloqueante exige data/interim pronto
- Fase 3 dividida: 03-01 perfil e triagem de colunas (A+B); 03-02 cortes/features/partição Trilho A; 03-03 idem Trilho B
- 2026-11-05: triagem de colunas do 03-01 aprovada sem ajustes (Fase 3) — catalogo_colunas.py vira fonte de verdade das colunas proibidas/irrelevantes
- 2026-11-16: 02-01 empilhado sobre fase-03/plano-01-perfil-colunas (PR #5 aberto); colunas renomeadas lamost_Gmag_gaia, apokasc_e_AgeRGB_inf, apokasc_e_AgeRC_inf; módulos rodam com python -m (sem scripts/)
- 2026-12-20: 02-03 (espelho do Pi) planejado antes do 02-02; espelho primeiro com SHA-256, reserva na fonte original; raw + interim
- 2026-12-20: 02-03 concluído — download do espelho em urllib + tqdm (pedido do usuário); tqdm declarado no pyproject
- 2026-12-21: 02-03 commitado só localmente (3f6cc61, PR depois); 02-04 (documentação das colunas) em branch empilhada sobre ele
- 2026-12-22: 02-04 concluído — documentação oficial das colunas em data/raw/docs (8 arquivos); MRT do APOKASC-3 acrescentado no checkpoint; nota (9) do VizieR = nota (8) do MRT
- Milestone v0.1 com as 7 fases de `docs/ROADMAP-PROPOSTO.md`; Fase 8 adiada para v0.2

### Deferred Issues
| Issue | Origin | Effort | Revisit |
|-------|--------|--------|---------|
| PendingDeprecationWarning do shap ao importar | 01-01 | S | Ao atualizar shap/matplotlib |
| Tornar check "CI" obrigatório na proteção da main | 01-01 | S | Após primeiro run verde |
| Regerar outputs/perfil do 03-01 (nomes e valores das colunas corrigidas no 02-01) | 02-01 | S | Antes do 03-02 |
| CI não roda para PRs contra feat/dataset_cleanup | 02-01 | S | Ao integrar a linha na main |
| AC-02.3: taxa de associação e fontes por classe espectral | 02-01 | S | Plano 02-02 |
| Atualizar verificar do APOKASC-3 no catálogo com as notas (1)–(8) do MRT (data/raw/docs); falta só a nota (6) do VizieR (fDNu) | 03-01 / 02-04 | S | Antes do 03-03 |
| Decidir Pan-STARRS/WISE/extinção como features | 03-01 | M | /paul:discover antes do 03-02 |
| ruff format nos exemplos de docs/PI-COMPARTILHADO.md | 02-03 | S | Antes de commitar o guia |
| Aviso "espelho desligado" repetido por arquivo com --fonte-original | 02-04 | S | Ao mexer no espelho.py |

### Blockers/Concerns
- Fase 1 ainda com 01-02 e 01-03 abertos
- APOKASC-3: notas (1)–(8) disponíveis no MRT; ainda abertos a nota (6) do VizieR (fDNu), loggSpec calibrado ou não, vsini negativo

## Session Continuity

Last session: 2026-12-22 13:34
Stopped at: Plan 02-04 loop closed
Next action: commitar 02-04 (docs já no espelho, selado em 2026-12-22); abrir PRs de 02-03 e 02-04 (empilhados)
Resume file: .paul/phases/02-aquisicao-de-dados/02-04-SUMMARY.md

---
*STATE.md — Updated after every significant action*

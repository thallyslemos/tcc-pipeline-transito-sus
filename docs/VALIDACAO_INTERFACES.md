# Pipeline de Validação de Interfaces (IHM — Ciclo em Estrela e Heurísticas de Nielsen)

Este documento estabelece o ciclo iterativo de avaliação e validação de interfaces da plataforma **Viametria** (*Inteligência em Saúde Viária*), fundamentado na disciplina de **Interação Humano-Máquina (IHM / IHC)**:

- **Ciclo de Vida em Estrela (*Star Life Cycle*)** de **Hix e Hartson (1993)**: a avaliação ocupa o centro do processo iterativo, de modo que cada pacote de trabalho (requisitos, design system, implementação ou ajuste de dados) passa por verificação funcional, ergonômica e visual antes de ser integrado.
- **Heurísticas de Usabilidade de Nielsen (1994)**: critérios de *visibilidade do status do sistema*, *consistência e padrões*, *prevenção de erros*, *estética e design minimalista* e *ajuda e documentação* traduzidos em verificações automatizadas e inspeção visual.
- **Diretrizes WCAG 2.2 Nível AA (W3C, 2023)**: requisitos verificáveis de contraste mínimo, navegação por teclado, foco visível e semântica ARIA.

## 1. Matriz de Validação por Camada (IHM)

| Camada | Referência IHM / Normativa | Estado anterior (`main` `85cd6ff`) | Melhoria implementada neste ciclo |
| --- | --- | --- | --- |
| **Escopo e aceite** | Ciclo em Estrela — Análise de tarefas e requisitos (Hix & Hartson, 1993) | `docs/SPEC.md` + `docs/OPENSPEC.md` | Contrato `/api/sim/export/*` documentado em `docs/SPEC.md` |
| **Design System e consistência** | Heurística #4 (*Consistência e padrões*) e #1 (*Visibilidade do status*) — Nielsen (1994) | `design/DESIGN_SYSTEM.md`, `GraficoMoldura`, `BarraDeRecorte` | `BotaoExportarAcademico` e `GraficoMoldura` unificados com feedback ARIA e assinatura visual **Viametria** |
| **Verificações estáticas e build** | Heurística #5 (*Prevenção de erros*) — Nielsen (1994) | Presente em `.github/workflows/ci.yml` | Mantido em PR + orquestrador local `scripts/validar_interface.sh` |
| **Jornadas E2E de usuário** | Avaliação centrada em tarefas (Hix & Hartson, 1993) | `frontend/e2e/sim.spec.ts` (11 cenários desktop) | Mantido + bateria `frontend/e2e/matriz-interface.spec.ts` cobrindo exportação acadêmica Matplotlib 360 DPI |
| **Responsividade e temas** | Heurística #8 (*Estética e design minimalista*) e adaptabilidade de viewport | Apenas Desktop Chrome em tema claro | **Implementado** (`VIEWPORTS_MATRIZ` 1440 / 768 / 320 px em `light` e `dark` + assertiva `scrollWidth <= innerWidth + 2`) |
| **Acessibilidade automatizada** | WCAG 2.2 Nível AA (W3C, 2023) — contraste, teclado, foco e ARIA | Verificações pontuais de foco/ARIA | **Implementado** (`@axe-core/playwright` nas 8 rotas SIM, claro e escuro, zero violações `serious`/`critical`) |
| **Inspeção visual determinística** | Avaliação heurística humana complementar aos testes automáticos (Nielsen, 1994) | Apenas `screenshot: "only-on-failure"` | **Implementado** (`frontend/e2e/evidencias-interface.ts` com `TCC_EVIDENCIAS_INTERFACE=1`, `document.fonts.ready` e CSS estático) |
| **Separação de CI** | Feedback rápido em PR vs. regressão integrada pós-merge | CI rodava apenas lint, unitários, build e Docker | Workflow atualizado com feedback rápido em PR e smoke E2E com artefatos de falha em `push` |

## 2. Como executar o ciclo local a cada incremento (Ciclo em Estrela)

Na raiz do repositório (WSL / Linux):

```bash
# Validação completa (backend + frontend + E2E + matriz IHM)
./scripts/validar_interface.sh

# Validação completa gerando capturas determinísticas para inspeção heurística humana
./scripts/validar_interface.sh --evidencias
```

Comandos individuais em `frontend/`:

```bash
npx tsc --noEmit
npm test
npm run build
npm run test:e2e                # sim.spec.ts + matriz-interface.spec.ts
npm run test:e2e:matriz         # apenas matriz 1440/768/320 + claro/escuro + Axe WCAG 2.2 AA
npm run test:e2e:evidencias     # matriz + capturas em frontend/test-results/evidencias/
```

## 3. Checklist de fechamento de iteração (Avaliação Central)

- [ ] Contrato alterado? Atualizar `docs/SPEC.md` (seguindo `docs/OPENSPEC.md`).
- [ ] Backend limpo: `uv run ruff check` e `uv run pytest tests/ -m "not requires_data and not integration"`.
- [ ] Frontend limpo: `npx tsc --noEmit`, `npm test` e `npm run build`.
- [ ] Matriz Playwright verde em **1440 / 768 / 320 px** nos temas **claro** e **escuro**, sem overflow horizontal nem erros de API/JS.
- [ ] Auditoria **Axe WCAG 2.2 AA** sem violações `critical` ou `serious`.
- [ ] Inspeção heurística visual das capturas em `frontend/test-results/evidencias/` e das figuras Matplotlib exportadas (360 DPI / PDF / SVG).
- [ ] Registro de evidências, limitações conhecidas e commit semântico em branch a partir da `main`.

## 4. Referências bibliográficas e técnicas

- **HIX, D.; HARTSON, H. R.** *Developing User Interfaces: Ensuring Usability Through Product & Process*. New York: John Wiley & Sons, 1993. (Modelo de Ciclo de Vida em Estrela — *Star Life Cycle*).
- **NIELSEN, J.** *Usability Engineering*. San Francisco: Morgan Kaufmann, 1994; e *10 Usability Heuristics for User Interface Design*. Nielsen Norman Group, 1994 (atualizado 2024).
- **W3C.** *Web Content Accessibility Guidelines (WCAG) 2.2*. W3C Recommendation, 2023.

### Artefatos no repositório

- `frontend/playwright.config.ts`
- `frontend/e2e/sim.spec.ts`
- `frontend/e2e/evidencias-interface.ts`
- `frontend/e2e/matriz-interface.spec.ts`
- `scripts/validar_interface.sh`
- `.github/workflows/ci.yml`

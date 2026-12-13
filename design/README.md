# design/ — Design System Viametria v2.2

Pacote de design e identidade visual da **Viametria — Inteligência em Saúde Viária**
(análise multidimensional nacional dos efeitos do trânsito na saúde pública · recorte CID-10 V01–V89).
Origem: quatro *artboards* gerados no Claude Design, revisados e enxugados na v2.1 e expandidos com a marca Viametria na v2.2.

## O que ler, e em que ordem

| Arquivo | Para quê |
|---|---|
| `design-system.html` | **Comece aqui.** Referência visual navegável — marca Viametria, paleta, tipografia, componentes e diretrizes. Abre no navegador, funciona offline, tem alternador de tema claro/escuro. |
| `DESIGN_SYSTEM.md` | A especificação implementável (incluindo §14 — Identidade Visual Viametria). É o documento que o agente de código deve seguir. |
| `tokens.css` | Fonte única de verdade de cor, tipografia e geometria. Sincronizado com `frontend/src/app/tokens.css`. |
| `marca/` | Ativos vetoriais SVG oficiais da **Viametria** (símbolo claro/escuro/P&B, lockup horizontal e lockup empilhado) prontos para slides, README e monografia. |
| `DECISOES.md` | O que foi mantido, corrigido, cortado e evoluído (incluindo a decisão de marca da v2.2). |
| `validar_paleta.py` | Reproduz os números da paleta: converte OKLCH em sRGB, mede contraste WCAG e a distância entre tokens. `python3 validar_paleta.py`. |

## Sobre a proposta original

Os quatro *artboards* gerados no Claude Design (`Design System`,
`Sistema Atual`, `Painel Redesenhado`, `Painel Redesenhado v2`) continuam no
Claude Design e não foram copiados para cá: dependem de um runtime próprio e de
conexão para carregar. `design-system.html` é autossuficiente, abre offline e
mostra a versão que vale.

## Para o agente de código

O prompt de implementação está em `../PROMPT_DESIGN_SYSTEM.md`, com as fases,
os critérios de aceite e as travas de segurança. Não comece pelo código: leia
`DESIGN_SYSTEM.md` inteiro primeiro.

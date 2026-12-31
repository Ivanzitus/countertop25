# Countertop25 — Automated Kitchen & Coffee Affiliate Engine (Zero-Cost Stack)

Vitrine editorial em inglês para o mercado dos EUA (*"Smart Kitchen & Coffee Finds Under $25"*) com **motor de IA automatizado**, **compliance Amazon Associates + FTC**, **Growth Studio interno** e **deploy 100% gratuito no GitHub Pages + GitHub Actions**.

- **URL de produção:** https://ivanzitus.github.io/countertop25/
- **Painel de operação & kits prontos:** https://ivanzitus.github.io/countertop25/studio/
- **Catálogo inicial:** 12 best-sellers reais da categoria *Kitchen & Dining* (comissão padrão de **4,5%** na Amazon US + efeito halo de 24h no carrinho inteiro).

## Arquitetura (Custo Zero)

| Camada | Tecnologia | Custo |
| :--- | :--- | :---: |
| Gerador estático + IA | Python 3 stdlib (zero dependências externas) | Grátis |
| Inteligência Artificial | Gemini Interactions API REST (`gemini-3.8-flash`) com fallback determinístico | Grátis (AI Studio free tier) |
| Hospedagem HTTPS | GitHub Pages (`Ivanzitus/countertop25`) | Grátis |
| Automação semanal | GitHub Actions (`ai-content-pipeline.yml` e `deploy-pages.yml`) | Grátis (repo público) |
| Monetização | Amazon Associates US (CPF + W-8BEN do Brasil) + suporte multi-rede (Impact / Temu) | — |

## Como ativar comissões em 5 minutos

1. Crie sua conta no **Amazon Associates US** (`affiliate-program.amazon.com`) usando seu **CPF** e preenchendo a entrevista fiscal online (**W-8BEN**).
2. No repositório GitHub `Ivanzitus/countertop25`, acesse:
   **Settings → Secrets and variables → Actions → Variables → New repository variable**
   - Nome: `AMAZON_US_TAG`
   - Valor: seu Store ID (ex.: `seunome-20`)
3. *(Opcional — IA dinâmica semanal)* Crie uma chave gratuita no **Google AI Studio** e adicione em:
   **Settings → Secrets and variables → Actions → Secrets → New repository secret**
   - Nome: `GEMINI_API_KEY`
4. Rode o workflow **Deploy GitHub Pages** em *Actions* para atualizar todos os 12 redirecionadores `/go/<slug>/` com sua tag real.
5. Abra `/studio/` para copiar links UTM, baixar os **12 Pins SVG (1000×1500)** e os **roteiros de 20s** (Shorts / Reels / TikTok) — ou importe `content/pinterest_bulk.csv` no agendador do Pinterest.

## Comandos locais

```bash
# Gerar conteúdo e exports (Pinterest CSV + digest semanal)
python3 scripts/ai_pipeline.py

# Adicionar um novo produto candidato
python3 scripts/ai_pipeline.py --add-candidate "Nome do Produto" --category coffee --problem "Problema resolvido" --asin "B0XXXXXXXX"

# Gerar o site estático localmente
python3 scripts/build_site.py --base-path ""

# Rodar suite de testes de compliance Amazon/FTC e integridade de links
python3 -m unittest discover -s tests -v
```

## Compliance Amazon Associates & FTC

- **Sem preços fixos hardcoded:** todas as páginas exibem apenas a faixa editorial (*Under $25 Tier* / *Under $15 Tier*) e botão *Check Live Price on Amazon*.
- **Disclosure obrigatório** presente na home, nas 12 reviews e em todos os redirecionadores `/go/<slug>/`.
- **Links externos marcados** com `rel="sponsored noopener noreferrer"`.
- **Multi-rede pronta:** basta definir `TEMU_AFFILIATE_BASE` ou `IMPACT_PARTNER_BASE` nas Variables do GitHub para ativar ofertas secundárias.

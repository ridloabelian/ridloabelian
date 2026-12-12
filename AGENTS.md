# ridloabelian

GitHub Profile README.

## Purpose

GitHub profile README untuk Ridlo Abelian — CEO of Amal Produktif, Founder of SAIF (One-Person Company).

## Tech Stack

- **Format:** GitHub Markdown & custom responsive SVG assets (`assets/`)
- **Style:** Modern tech & visual portfolio (custom dark/light divider & footer SVGs, dynamic typing banner, 2×2 & 6×2 Bento Grids, GitHub stats & streak, skill icons, collapsible showcase tables, and contribution snake)

## Key Features

- Custom dark/light SVG geometric section dividers and mission footer (`assets/divider-*.svg`, `assets/footer-*.svg`)
- Professional bio and 2×2 Bento Grid leadership pillars (SAIF, Amal Produktif, ANI; contributor to FWP)
- 6×2 Flagship Systems Spotlight Bento Grid (`saif-agent` + `saif-bot`, `edge-anything`, `agent-spend-kit` + `agent-undo`, `ghadhul-bashar`, `dalil-guard` + `shamela-engine`, `mcp-ssh-server` + `rem` + `edge-pulse`, `nusastack`, `coretax-mcp` + `mcp-whatsapp-rs`, `waqf-dao`, `waqf-odoo-modules` + `odoo-ai-copilot`, `waflare`, `trading-sop-rag` + `lambung-kapal-risk-os`)
- Self-generated dark/light GitHub activity & metrics SVGs (`profile-details`, `stats`, `streak`, `langs`) auto-synced every 4 hours on the `stats` branch via `.github/workflows/update-stats.yml`, paired with the animated Contribution Snake on `output`
- Visual 2-row tech stack strip (SkillIcons) and categorized technology tables
- Collapsible categorized featured projects (`<details open>`: Waqf & NPO ERP Odoo 18–20 suite — 8 repos incl. `nazhir-reach`, Islamic Knowledge, Jurisprudence & Citation AI — 5 systems (`dalil-guard`, `shamela-engine`, `fiqh-muashir`, `turath-graph`, `quran.uno v1.2.0` Complete Tahfizh Suite), Indonesian Sovereign AI Suite (NusaStack Quartet) — 5 repos (`nusastack`, `nusadoc`, `tamengnusa`, `nusarag`, `nusaverif`), Pure-Rust, Go & Edge Agentic AI / MCP — 29 systems incl. `saif-bot`, `mcp-ssh-server`, `coretax-mcp`, `mcp-whatsapp-rs`, `rem`, `edge-pulse`, `gemini-swarm-skill`, `colab-agent-kit`, `agent-spend-kit`, `ghadhul-bashar`, `agent-undo`, `day2-audit`, `tabligh-os`, `edge-funnel`, Web Platforms & Halal Web3/DAO Ledgers — 8 platforms incl. `warm-crm`, `throwaway-event`, Quantitative Market Intelligence & Risk OS — 6 repos incl. `zksr-web3-shariah-brain`, Stack Nol Rupiah & Open-Weight LLM guides — 9 guides incl. `awesome-local-uncensored-llms`, and Hugging Face Open AI Lab `@ridloabelian` — 27 repos + 2 storage buckets: 6 datasets, 11 edge ONNX/LoRA models, 10 `$0` Static Spaces, 2 Storage Buckets across 3 Featured Collections `15 / 23 / 9`)
- Automated Curated Star Lists & Research Directories table with distribution bars (16 lists / 1,636 categorized / 1,636 total starred repos, auto-synced via GitHub Actions)
- 5-column core operating principles matrix and SVG mission quote banner

## Key Conventions

- GitHub-flavored Markdown (always leave blank lines inside HTML `<td>` and `<details>` blocks so Markdown renders reliably)
- Responsive dark/light theme assets using `<picture>` (`prefers-color-scheme`) across custom `assets/*.svg` banners, typing SVG, stats cards, SkillIcons (`%2C`-encoded `srcset`), and contribution snake
- Embedded base64 SVG icons on `shields.io` badges for custom/brand logos not in Simple Icons
- Direct links to live deployments and source repositories

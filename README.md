<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/capa-escuro.png">
    <img src="docs/capa-claro.png" alt="Negativação IA de termos de pesquisa do Google Ads. O termo que só gasta sai da campanha com o seu ok.">
  </picture>
</p>

Sistema automatizado que analisa termos de pesquisa do Google Ads com IA
(Claude Sonnet), detecta gasto desperdiçado e te envia uma mensagem no
Telegram com sugestões de negativação e botões pra aprovar, selecionar
parcialmente ou ignorar.

**Sem precisar abrir o Google Ads.** Revisa e aprova em 30 segundos por conta,
direto do celular.

## Funcionalidades

- Roda 1x por semana por cliente (distribui carga seg-sex)
- Análise com contexto real do cliente (reuniões Zoom + WhatsApp via Drive)
- Histórico de decisões: a IA aprende com suas aprovações e rejeições
- Detecção de padrões n-gram: negativa fragmento recorrente em vez de termo por termo
- Match type inteligente (PHRASE vs EXACT) decidido pela IA
- Conflict detection: não sugere negativo que bloquearia keyword positiva ativa
- Keywords protegidas: termos críticos vão pra DÚVIDA, nunca aprovação automática
- Savings tracking: acumula quanto economizou por cliente
- Docker-compose pronto (analyzer via cron + listener 24/7)

## Setup

Cole o arquivo `SETUP.md` (na raiz do projeto) no Claude Code.
Ele te guia passo a passo.

## Stack

- Python 3.13
- Google Ads API (google-ads>=29.0.0)
- Anthropic SDK (claude-sonnet-5-6)
- Telegram Bot API (requests puro, sem dependência extra)
- Docker + docker-compose
- Google Drive API (opcional, pra contexto)

## Arquitetura

```
┌─────────────────────────────────────────┐
│  Cron (seg-sex 06:00)                   │
│         │                               │
│         ▼                               │
│  main.py ──► Google Ads API             │
│         │    (search terms)             │
│         │                               │
│         ├──► Google Drive API           │
│         │    (zoom + whatsapp)          │
│         │                               │
│         ├──► Claude API                 │
│         │    (analise)                  │
│         │                               │
│         └──► Telegram API               │
│              (msg com botoes)           │
└─────────────────────────────────────────┘

┌─────────────────────────────────────────┐
│  Listener (24/7)                        │
│         │                               │
│         ▼                               │
│  Telegram getUpdates (long polling)     │
│         │                               │
│         ├──► callback_query             │
│         │    (Aprovar/Selecionar/       │
│         │     Ignorar)                  │
│         │                               │
│         └──► Google Ads API             │
│              (aplica negativos)         │
└─────────────────────────────────────────┘
```

## Estrutura

```
negativacao-ia/
├── main.py                    # Entry do analyzer (cron diario)
├── polling/
│   └── listener.py            # Long polling 24/7 do Telegram
├── src/
│   ├── google_ads_client.py   # Query search terms + apply negatives
│   ├── ai_analyzer.py         # Prompt + Claude API + conflict detection
│   ├── context_builder.py     # Le Zoom + WhatsApp do Drive
│   ├── term_tracker.py        # JSON por cliente (aprovados/rejeitados)
│   ├── ngram_analyzer.py      # Detecta padroes recorrentes
│   └── telegram_bot.py        # Envia mensagens com botoes inline
├── termos_processados/        # JSON de estado (criado em runtime)
├── config.example.yaml
├── .env.example
├── google-ads.example.yaml
├── Dockerfile
├── docker-compose.yml
└── requirements.txt
```

## Atualizar uma instalação antiga

O modelo da versão anterior (`claude-sonnet-4-5-20250929`) foi desligado pela
Anthropic. Para voltar a rodar:

1. Baixe a versão nova com `git pull`.
2. Usa Docker? No `docker-compose.yml`, troque `minhaagencia` pelo apelido que
   está no seu `config.yaml`, com uma linha por agência.
3. No seu `config.yaml`, deixe estas três linhas na seção `analise`:

```yaml
  modelo_ia: "claude-sonnet-5-6"
  esforco_ia: "low"
  max_tokens_resposta: 16000
```

4. Rode `pip install -r requirements.txt` ou, no Docker,
   `docker compose --profile cron build` e `docker compose up -d listener`.

O que mudou em cada versão está no [CHANGELOG.md](CHANGELOG.md).

## Licença

[MIT](LICENSE). Compartilhe, adapte, melhore.

Feito por Mauricio Ribeiro, presente para a comunidade Invictus.

<!-- outros-projetos -->
## Outros projetos

Todos de graça, em português e com o código aberto.

<table>
<tr>
<td width="50%"><a href="https://github.com/maauricioozy/caneta-de-tela"><picture><source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/maauricioozy/caneta-de-tela/main/docs/capa-escuro.png"><img src="https://raw.githubusercontent.com/maauricioozy/caneta-de-tela/main/docs/capa-claro.png" alt="Caneta de tela: Risque, explique e copie qualquer coisa da tela."></picture></a></td>
<td width="50%"><a href="https://github.com/maauricioozy/voz-local"><picture><source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/maauricioozy/voz-local/main/docs/capa-escuro.png"><img src="https://raw.githubusercontent.com/maauricioozy/voz-local/main/docs/capa-claro.png" alt="Voz Local: Fale. O texto aparece onde o cursor está."></picture></a></td>
</tr>
<tr>
<td width="50%"><a href="https://github.com/maauricioozy/limites-das-ias"><picture><source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/maauricioozy/limites-das-ias/main/docs/capa-escuro.png"><img src="https://raw.githubusercontent.com/maauricioozy/limites-das-ias/main/docs/capa-claro.png" alt="Limites das IAs: Quanto ainda resta no Claude, no Codex e no Antigravity."></picture></a></td>
<td width="50%"><a href="https://github.com/maauricioozy/dublador-ao-vivo"><picture><source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/maauricioozy/dublador-ao-vivo/main/docs/capa-escuro.png"><img src="https://raw.githubusercontent.com/maauricioozy/dublador-ao-vivo/main/docs/capa-claro.png" alt="Dublador ao Vivo: O vídeo fala inglês. Você ouve em português."></picture></a></td>
</tr>
<tr>
<td width="50%"><a href="https://github.com/maauricioozy/vigia-de-sites"><picture><source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/maauricioozy/vigia-de-sites/main/docs/capa-escuro.png"><img src="https://raw.githubusercontent.com/maauricioozy/vigia-de-sites/main/docs/capa-claro.png" alt="Vigia de Sites: Seu site caiu? Você fica sabendo antes do cliente."></picture></a></td>
<td width="50%"><a href="https://github.com/maauricioozy/kanban-atividades"><picture><source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/maauricioozy/kanban-atividades/main/docs/capa-escuro.png"><img src="https://raw.githubusercontent.com/maauricioozy/kanban-atividades/main/docs/capa-claro.png" alt="Kanban de atividades: Tudo o que você precisa fazer, em um quadro só."></picture></a></td>
</tr>
<tr>
<td width="50%"><a href="https://github.com/maauricioozy/invictus-prospect-template"><picture><source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/maauricioozy/invictus-prospect-template/main/docs/capa-escuro.png"><img src="https://raw.githubusercontent.com/maauricioozy/invictus-prospect-template/main/docs/capa-claro.png" alt="Prospecção B2B (Invictus): Uma lista de empresas da cidade pronta para ligar."></picture></a></td>
<td width="50%"><a href="https://github.com/maauricioozy/agent-skills-ptbr"><picture><source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/maauricioozy/agent-skills-ptbr/main/docs/capa-escuro.png"><img src="https://raw.githubusercontent.com/maauricioozy/agent-skills-ptbr/main/docs/capa-claro.png" alt="Skills em português: Métodos prontos para o seu agente trabalhar melhor."></picture></a></td>
</tr>
</table>
<!-- fim-outros-projetos -->

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/cover-dark.png">
    <img src="docs/cover-light.png" alt="Negativação IA for Google Ads search terms. Wasteful search terms leave your ads with your ok.">
  </picture>
</p>

A program that reads the searches you paid for on Google Ads, uses Claude to pick out the ones that only spend and sends the list to Telegram. **Nothing changes in the account without your tap.** It is for people who run search campaigns and would rather not dig through search terms one by one every week. The name is Portuguese for adding negative keywords with AI.

<p>
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-MIT-0f7b6c?style=flat-square" alt="MIT license"></a>
  <img src="https://img.shields.io/badge/Docker%20%C2%B7%20Python-141416?style=flat-square" alt="Docker or Python">
  <a href="https://github.com/maauricioozy/negativacao-ia/releases/latest"><img src="https://img.shields.io/github/v/release/maauricioozy/negativacao-ia?style=flat-square&label=version&color=0f7b6c" alt="Latest version"></a>
  <a href="https://github.com/maauricioozy/negativacao-ia/actions/workflows/testes.yml"><img src="https://img.shields.io/github/actions/workflow/status/maauricioozy/negativacao-ia/testes.yml?branch=main&style=flat-square&label=tests&color=0f7b6c" alt="Test status"></a>
</p>

**[Download](https://github.com/maauricioozy/negativacao-ia/releases/latest/download/negativacao-ia.zip)** · **[Install](#install)** · **[How to use](#how-to-use)** · **[Português](README.md)**

<p align="center">
  <img src="docs/demo.gif" alt="The message with the search terms reaches the Telegram group, three of them are ticked and, after Confirmar, they show up as negative keywords in the Google Ads campaigns.">
</p>

> [!NOTE]
> The messages are in Brazilian Portuguese only, and so is the request sent to the AI. This page explains every screen in English.

The conversation on this page was drawn with the text the program sends. The clinic and the numbers are made up.

## What it does

### Four steps, and one of them is yours

You choose the weekday of each client. On that day the program runs the analysis, and the message reaches the group. A negative keyword is the one that keeps your ad from showing for that search.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/telas/how-it-works-dark.png">
  <img src="docs/telas/how-it-works-light.png" alt="1, once a week, Google Ads: the program reads the search terms that spent money in the last 7 days. 2, right after, Claude: the AI picks the ones that only spend and says why. 3, whenever you want, Telegram: you approve them all, pick them one by one, or ignore them. 4, right away, Google Ads: what you approved becomes a negative keyword in the campaign. Your decisions feed the next week's analysis.">
</picture>

### Shows what only spends, with the amount and the reason

Each term comes with what it spent, its conversions and why the AI suggests blocking it. When the same word shows up in several searches, such as "caseiro" (homemade), it suggests blocking the word instead of each search.

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/telas/mensagem-escuro.png">
    <img src="docs/telas/mensagem-claro.png" width="460" alt="Telegram message with five terms to block and two in doubt, each with its spend, conversions and reason, and the buttons Aprovar Todos, Selecionar and Ignorar.">
  </picture>
</p>

### You are the one who decides

**Aprovar Todos** (approve all) blocks the list, **Selecionar** (select) lets you tick only what you want, and **Ignorar** (ignore) touches nothing. It only says a term was blocked after Google confirms it. If Google refuses, you see the reason and the buttons stay there.

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/telas/selecionar-escuro.png">
    <img src="docs/telas/selecionar-claro.png" width="400" align="top" vspace="4" alt="List of terms with four of them ticked and the buttons Confirmar and Cancelar.">
  </picture>
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/telas/aprovado-escuro.png">
    <img src="docs/telas/aprovado-claro.png" width="400" align="top" vspace="4" alt="Confirmation with the four blocked terms, who approved them, the weekly spend that was blocked and the sum for the month and overall.">
  </picture>
</p>

### Protects what must not be blocked

The program checks every suggestion from the AI against the numbers in the account. A term that has already converted, that contains a word you protected or that would block a keyword you pay for goes to **DÚVIDA** (in doubt), with the reason, and stays out of **Aprovar Todos**.

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/telas/duvida-escuro.png">
    <img src="docs/telas/duvida-claro.png" width="460" alt="Three terms in doubt: one that has already converted, one that contains the protected word particular and one that would block the keyword clareamento dental.">
  </picture>
</p>

### Knows the client and remembers what you decided

If you want, it reads each client's meeting notes and WhatsApp conversations from Google Drive. That is how the AI learns, for example, that the clinic does not take health insurance.

What you approve and what you turn down also feed the next week's analysis, and a term you turned down does not come back.

There is more: several clients, more than one agency with separate bots and groups, and a message in the group when the analysis of a client fails.

## Install

You need a Google Ads account where you are an administrator, a Claude API key, Telegram and a machine that stays on: a server with Docker, or a Mac or Linux with Python.

### With help from Claude Code

The shortest way is to ask [Claude Code](https://code.claude.com/docs/en/quickstart), the Claude that works inside your machine. Open it on the computer or server where the program will live and paste:

```text
Get https://github.com/maauricioozy/negativacao-ia and follow SETUP.md with me in English, step by step.
```

It explains each step and waits for your ok before the next one. You are the one who pastes the keys, straight into the file, outside the conversation.

### On your own

The [installation guide](SETUP.md) has ten steps, with links and commands ready to copy. It is in Portuguese. In short:

1. Clone the project, or extract the ZIP, and run `docker compose build`, or create a virtual environment and run `pip install -r requirements.txt`.
2. Copy `.env.example` to `.env`, `config.example.yaml` to `config.yaml` and `google-ads.example.yaml` to `google-ads-minhaagencia.yaml`.
3. Put the Claude API key and the Telegram bot token in `.env`. Add the bot to a group, run `python main.py --grupos` and copy the group number to `chat_id`, in `config.yaml`.
4. On Google Cloud, turn on the Google Ads API, apply for the Explorer access level and create a service account. Save its key as `credentials.json` in the program's folder, and invite the service account's e-mail to Google Ads with standard access.
5. List your clients in `config.yaml`, each with the account number and a weekday (`dia_semana`, from `0`, Monday, to `4`, Friday).
6. Run `python polling/listener.py` (with Docker, `docker compose up -d`) and, in another terminal, `python main.py --day 0 --no-delay` to analyze Monday's clients right away.
7. Schedule `python main.py` once a day, Monday to Friday, with `crontab -e`.

### Update an old installation

1. In the program's folder, download the new version. The first command undoes what you had changed in `docker-compose.yml`, which no longer needs editing:

   ```bash
   git checkout docker-compose.yml
   git pull
   ```

   Installed from the ZIP? Get the new one and extract it over the folder. Your keys, settings and history are not in it, so they stay as they are.

2. In `config.yaml`, leave these three lines in the `analise` section. Anthropic shut down the old model, `claude-sonnet-4-5-20250929`:

   ```yaml
     modelo_ia: "claude-sonnet-5-6"
     esforco_ia: "low"
     max_tokens_resposta: 16000
   ```

3. With Docker, run `docker compose build` and `docker compose up -d`. With plain Python, run `pip install -r requirements.txt` and start `python polling/listener.py` again.
4. Check the access to Google Ads. The `developer_token` ceased to exist on September 9, 2026, and the access level now belongs to the Google Cloud project ([step 5, item 2](SETUP.md#etapa-5-acesso-ao-google-ads)). Your `client_id`, `client_secret` and `refresh_token` still work.

The `crontab` line and the history of decisions stay as they are. Messages waiting for an answer on Telegram keep working. What changed in each version is in [CHANGELOG.md](CHANGELOG.md), in Portuguese.

## How to use

| You want to | Do this |
|---|---|
| Block the whole list | **Aprovar Todos**. What is in DÚVIDA stays as it is and is not asked again |
| Choose term by term | **Selecionar**, tap the terms and **Confirmar** (confirm). Whatever is left unticked counts as turned down |
| Touch nothing | **Ignorar**. The suggestions count as turned down |
| Undo a block | In Google Ads, under **Keywords > Negative keywords**, tick the term and click **Remove** |
| Protect a word | Write it in `protected_keywords_global`, in `config.yaml`, or in `protected_keywords`, inside a client |
| Add a client | Copy a block of `clientes`, in `config.yaml`, and change the name, the account number and the day |
| Analyze now, without waiting for the day | `python main.py --day 0 --no-delay` runs Monday's clients. It goes from `0`, Monday, to `4`, Friday |
| Look at more days of searches | Change `dias_lookback`, in `config.yaml`. The default is 7, ending yesterday |

The program reads `config.yaml` at each analysis and each tap, so a change takes effect without a restart. With Docker, put `docker compose run --rm analyzer` before the `python` commands.

### What it costs

The program is free. What you pay for is the use of the Claude API, separate from the subscription, and the server, if you use one.

The API charges per token, which is a piece of a word. In December 2026, the default model (Claude Sonnet 5.6) costs US$ 2 per million tokens read and US$ 10 per million written. An analysis that reads 10,000 and writes 5,000 comes to US$ 0.07. At the end of each run, the program shows how many it used. Check the [current prices](https://platform.claude.com/docs/en/about-claude/pricing).

## Privacy

The keys, the settings and the history of decisions stay on your machine. There is no sign-up and no usage statistics. The program only talks to these services:

| Who | What it receives | When |
|---|---|---|
| Google Ads | The queries to your accounts and the negative keywords you approved | At the analysis and at your tap |
| Claude API, from Anthropic | The client's name, the searches with their numbers, the keywords, the campaign names, the regions, your past decisions and, if you turn Drive on, excerpts from meetings and conversations | At the analysis |
| Telegram | The suggestions, with the client's name and the amounts | When the message is sent and at each tap |
| Google Drive | Read requests only, in the folders you shared | At the analysis, if you turn it on |

Meetings and conversations often carry personal data, and at clinics they may mention someone's health. Before turning Drive on, make sure you are allowed to send that content to an outside service.

## Limits

- **This version has not been tested with real accounts.** In the tests, Google Ads, Claude and Telegram are stand-ins, built from the official documentation. Start with one client and check in Google Ads what went in.
- **The AI makes mistakes.** Read the list before approving it.
- **The request to the AI was written for clinics and professional services in Brazil.** For another line of business, adjust the text at the top of `src/ai_analyzer.py`.
- **Performance Max searches are left out.** The program does not read that type of campaign.
- **Google does not show every search.** The ones made by few people are missing from its report, and from here too.
- **A decided term does not come back.** That includes what the AI chose to keep and the doubts that stayed as they were, even if they start spending more later.
- **Negative keywords go in campaign by campaign.** It does not use shared lists or account-level negative keywords.
- **It does not undo.** To release a term, remove the negative keyword in Google Ads.
- **Anyone in the group can approve.** Keep only the people who decide in it.
- **A tap while the program is off does not count.** When it is back, tap again.
- **Docker was tested on Linux only**, by the automated tests on GitHub. Nobody has tested it on Windows or Mac.
- The messages are in Brazilian Portuguese only.

## Common questions

<details>
<summary><b>Can it block anything on its own?</b></summary>

No. The AI only suggests. The program writes to the account in one case: when someone in the group taps **Aprovar Todos** or **Confirmar**.
</details>

<details>
<summary><b>What do exata, frase and padrão mean?</b></summary>

- **Exata** (exact) blocks only that search, written that way.
- **Frase** (phrase) blocks every search that has those words, in that order.
- **Padrão** (pattern) is a word that showed up in more than one search. It goes into every campaign in the analysis.

Google does not extend the block to plurals or similar words: "curso" (course) does not block "cursos". The rules are in [Google Ads Help](https://support.google.com/google-ads/answer/2453972?hl=en).
</details>

<details>
<summary><b>Why did no message arrive today?</b></summary>

There may be no client scheduled for today, no new search that spent money or nothing worth blocking. If the analysis failed, the group gets a message with the reason. And if not even that arrived, look at what was written in `negativacao.log`.
</details>

<details>
<summary><b>What is "Já bloqueado"?</b></summary>

It means "already blocked": the sum of what the terms were spending per week before you blocked them. It shows the size of what went out, but it is not measured savings: Google may spend that budget on other searches in the campaign.
</details>

<details>
<summary><b>Do I need a Google Ads manager account (MCC)?</b></summary>

No. Without one, you invite the program to each ads account. With one, a single invitation covers all the linked accounts.
</details>

<details>
<summary><b>Can I use it with more than one agency?</b></summary>

Yes. Each agency has its own nickname in `config.yaml`, with a separate Claude key, bot, group and Google Ads access. Each group gets only its own clients.
</details>

<details>
<summary><b>Does it work on Windows?</b></summary>

The tests pass on Windows, but the guide does not cover installing it there, because the program needs to stay on all the time. The suggested way is a server with Docker.
</details>

## For developers

Python, with the official libraries from Google and Anthropic. Telegram is called straight through its API.

```text
main.py                    the day's analysis: fetches, asks the AI, checks and sends the message
polling/listener.py        listens to the Telegram buttons and applies to Google Ads
src/google_ads_client.py   queries to the account and sending of negative keywords
src/ai_analyzer.py         the request to the AI and the check on its suggestions
src/ngram_analyzer.py      repeated words and the spend arithmetic
src/context_builder.py     meetings and conversations from Google Drive
src/telegram_bot.py        messages and buttons
src/term_tracker.py        history of decisions, one file per client
termos_processados/        where that history lives
testes/                    tests with unittest and stand-in services
```

| Command | What it does |
|---|---|
| `cd testes` and `python -X utf8 -m unittest` | Runs the tests. There are 42, and they need no key and no internet |
| `python main.py` | Analyzes today's clients |
| `python main.py --day 0 --no-delay` | Analyzes Monday's clients now, with no pause between them |
| `python main.py --grupos` | Shows the number of each Telegram group |
| `python polling/listener.py` | Listens to the buttons |

`main.py` exits with 0 when everything worked and with 1 when the analysis of any client failed, which is handy for use in another automation.

Want to improve something? Start with [CONTRIBUTING.md](.github/CONTRIBUTING.md). Found a security flaw? See [SECURITY.md](.github/SECURITY.md). Both are in Portuguese, and you are welcome to write in English.

## License and credits

Open source under the [MIT license](LICENSE): use it, change it and share it, keeping the copyright notice. The libraries installed by `requirements.txt` have their own licenses.

Google Ads, Claude and Telegram are trademarks of their owners. This project has no connection with those companies.

Made by Maurício Ribeiro, a gift to the Invictus community.

<!-- outros-projetos -->
## Other projects

All free and open source. The apps speak Portuguese.

<table>
<tr>
<td width="50%"><a href="https://github.com/maauricioozy/caneta-de-tela"><picture><source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/maauricioozy/caneta-de-tela/main/docs/cover-dark.png"><img src="https://raw.githubusercontent.com/maauricioozy/caneta-de-tela/main/docs/cover-light.png" alt="Caneta de tela: Draw, explain and copy anything on your screen."></picture></a></td>
<td width="50%"><a href="https://github.com/maauricioozy/voz-local"><picture><source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/maauricioozy/voz-local/main/docs/cover-dark.png"><img src="https://raw.githubusercontent.com/maauricioozy/voz-local/main/docs/cover-light.png" alt="Voz Local: Speak. The text shows up where your cursor is."></picture></a></td>
</tr>
<tr>
<td width="50%"><a href="https://github.com/maauricioozy/limites-das-ias"><picture><source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/maauricioozy/limites-das-ias/main/docs/cover-dark.png"><img src="https://raw.githubusercontent.com/maauricioozy/limites-das-ias/main/docs/cover-light.png" alt="Limites das IAs: How much is left on Claude, Codex and Antigravity."></picture></a></td>
<td width="50%"><a href="https://github.com/maauricioozy/pagina-inteira"><picture><source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/maauricioozy/pagina-inteira/main/docs/cover-dark.png"><img src="https://raw.githubusercontent.com/maauricioozy/pagina-inteira/main/docs/cover-light.png" alt="Página Inteira: The whole page in one single image."></picture></a></td>
</tr>
<tr>
<td width="50%"><a href="https://github.com/maauricioozy/dublador-ao-vivo"><picture><source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/maauricioozy/dublador-ao-vivo/main/docs/cover-dark.png"><img src="https://raw.githubusercontent.com/maauricioozy/dublador-ao-vivo/main/docs/cover-light.png" alt="Dublador ao Vivo: The video speaks English. You hear Portuguese."></picture></a></td>
<td width="50%"><a href="https://github.com/maauricioozy/vigia-de-sites"><picture><source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/maauricioozy/vigia-de-sites/main/docs/cover-dark.png"><img src="https://raw.githubusercontent.com/maauricioozy/vigia-de-sites/main/docs/cover-light.png" alt="Vigia de Sites: Site down? You find out before your customers."></picture></a></td>
</tr>
<tr>
<td width="50%"><a href="https://github.com/maauricioozy/kanban-atividades"><picture><source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/maauricioozy/kanban-atividades/main/docs/cover-dark.png"><img src="https://raw.githubusercontent.com/maauricioozy/kanban-atividades/main/docs/cover-light.png" alt="Kanban de atividades: Everything you need to do, on one single board."></picture></a></td>
<td width="50%"><a href="https://github.com/maauricioozy/invictus-prospect-template"><picture><source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/maauricioozy/invictus-prospect-template/main/docs/cover-dark.png"><img src="https://raw.githubusercontent.com/maauricioozy/invictus-prospect-template/main/docs/cover-light.png" alt="Prospecção B2B (Invictus): A list of local businesses, ready to call."></picture></a></td>
</tr>
<tr>
<td width="50%"><a href="https://github.com/maauricioozy/agent-skills-ptbr"><picture><source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/maauricioozy/agent-skills-ptbr/main/docs/cover-dark.png"><img src="https://raw.githubusercontent.com/maauricioozy/agent-skills-ptbr/main/docs/cover-light.png" alt="Skills em português: Ready-made methods that help your agent work better."></picture></a></td>
</tr>
</table>
<!-- fim-outros-projetos -->

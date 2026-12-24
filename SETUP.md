# Instalação da Negativação IA

Dá para instalar de dois jeitos, com os mesmos passos:

- **Com o Claude Code.** Na máquina onde o programa vai ficar, abra o Claude Code e peça: "Baixe https://github.com/maauricioozy/negativacao-ia e siga o SETUP.md comigo, uma etapa por vez."
- **Sozinho.** Siga as etapas na ordem e copie os comandos.

## O que você precisa ter

| O quê | Para quê |
|---|---|
| Uma conta do Google Ads com campanhas de pesquisa, onde você seja administrador | De lá vêm as buscas, e para lá vão as palavras negativas |
| Um projeto no [Google Cloud](https://console.cloud.google.com/) | É por ele que o programa entra no Google Ads. A etapa 5 mostra como criar |
| Uma chave da API do Claude | Faz a análise. É cobrada por uso, à parte da assinatura do Claude. Os planos Max, Ultra e Team [incluem créditos mensais](https://support.claude.com/en/articles/17154008) |
| Telegram | É onde você recebe as sugestões e decide |
| Uma máquina que fique ligada | Um servidor com [Docker](https://docs.docker.com/engine/install/) ou um Mac ou Linux com Python 3.10 a 3.14 |
| Uma pasta no Google Drive (opcional) | Resumos de reuniões e conversas, para a IA conhecer cada cliente |

## Regras para o Claude Code

Se você é o Claude Code, siga estas regras do começo ao fim:

1. Faça uma etapa por vez. No fim de cada uma, diga o que ficou pronto e pergunte se pode seguir.
2. **Chave, token e senha não passam pela conversa.** A pessoa abre o arquivo e cola. Nunca mostre o conteúdo do `.env`, do `credentials.json` ou de um `google-ads-*.yaml`. Para conferir, use o último comando da etapa 4, que diz só se cada chave está preenchida.
3. Não invente dados. Se faltar uma informação, mostre onde conseguir e espere.
4. Não apague nem substitua um arquivo que já existe sem perguntar.
5. Não mude o código para uma etapa passar. Leia a mensagem de erro e procure em [Se algo der errado](#se-algo-der-errado).
6. Nada vai para a conta de anúncios sem o toque da pessoa no Telegram. Não negative termos por outro caminho.
7. Escreva no idioma da pessoa, com frases curtas. Explique cada termo técnico na primeira vez que ele aparecer.

## Etapa 1: baixar e preparar

```bash
git clone https://github.com/maauricioozy/negativacao-ia.git
cd negativacao-ia
```

Prefere o ZIP? Baixe o [`negativacao-ia.zip`](https://github.com/maauricioozy/negativacao-ia/releases/latest/download/negativacao-ia.zip), extraia e abra o terminal dentro da pasta.

Escolha um destes dois caminhos e fique nele até o fim.

**Docker**, para um servidor. O programa volta sozinho quando o servidor reinicia:

```bash
docker compose build
```

**Python direto**, para um Mac ou Linux:

```bash
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

Daqui em diante, os comandos estão no formato do Python. No Docker, ponha `docker compose run --rm analyzer` na frente de cada um. Exemplo: `docker compose run --rm analyzer python main.py --grupos`.

## Etapa 2: criar os seus arquivos

```bash
cp .env.example .env
cp config.example.yaml config.yaml
cp google-ads.example.yaml google-ads-minhaagencia.yaml
```

| Arquivo | O que guarda |
|---|---|
| `.env` | As chaves do Claude e do Telegram |
| `google-ads-minhaagencia.yaml` | Como entrar no Google Ads |
| `config.yaml` | O grupo do Telegram, os clientes e os ajustes |

Os três ficam só na sua máquina: o Git já está avisado para não enviar nenhum deles.

`minhaagencia` é um apelido. Se você cuida de uma agência só, deixe como está e siga em frente. Para usar outro, escreva em letras minúsculas, sem espaço e sem acento, e troque nos três lugares: no nome do arquivo do Google Ads, em todos os `minhaagencia` do `config.yaml` e no fim das duas linhas do `.env`, ali em maiúsculas. Com mais de uma agência, repita os blocos e os arquivos com outro apelido.

## Etapa 3: chave do Claude

1. Crie uma chave em [platform.claude.com/settings/keys](https://platform.claude.com/settings/keys).
2. Abra o `.env` em um editor de texto (no servidor, `nano .env`) e cole a chave depois de `ANTHROPIC_API_KEY_MINHAAGENCIA=`, sem espaço e sem aspas.

## Etapa 4: robô e grupo do Telegram

1. No Telegram, abra o [@BotFather](https://t.me/BotFather), mande `/newbot` e escolha o nome e o usuário do robô. O usuário precisa terminar em `bot`.
2. Cole no `.env` o token que ele devolve, depois de `TELEGRAM_BOT_TOKEN_MINHAAGENCIA=`.
3. Crie um grupo e coloque o robô nele. Ele não precisa ser administrador. Qualquer pessoa do grupo pode aprovar, então deixe só quem decide.
4. Veja o número do grupo:

   ```bash
   python main.py --grupos
   ```

   A resposta é parecida com `minhaagencia: "-1001234567890"  Negativações`. Copie o número, com as aspas e o sinal de menos, para `chat_id`, no `config.yaml`.

Para conferir se as chaves estão no lugar, sem mostrar nenhuma:

```bash
python -c "from dotenv import dotenv_values as v; [print(k, 'FALTA' if not x or 'xxxx' in x else 'preenchida') for k, x in v('.env').items()]"
```

## Etapa 5: acesso ao Google Ads

O programa entra na conta com uma **conta de serviço**: um usuário só dele, que você convida e pode remover quando quiser.

1. [Ligue a API do Google Ads](https://console.cloud.google.com/flows/enableapi?apiid=googleads.googleapis.com). Se o Google pedir, crie um projeto com o nome que quiser.
2. Na [página da API](https://console.cloud.google.com/google/ads-apis/overview), abra **Upgrade access level**, confira se o próximo nível é **Explorer** e clique em **Apply for access**. Sem isso, o projeto só enxerga contas de teste. Segundo o Google, a aprovação é automática na maioria dos casos.
3. [Crie a conta de serviço](https://console.cloud.google.com/projectselector/iam-admin/serviceaccounts/create) no mesmo projeto. Dê um nome, como `negativacao-ia`, e clique em **Concluído**. Os papéis do Google Cloud podem ficar em branco: quem dá o acesso é o Google Ads, no passo 5.
4. Abra a conta criada e vá em **Chaves > Adicionar chave > Criar nova chave > JSON > Criar**. O navegador baixa um arquivo. Troque o nome dele para `credentials.json` e ponha na pasta do programa. Ele vale como uma senha.
5. No Google Ads, abra [**Administrador > Acesso e segurança**](https://ads.google.com/aw/accountaccess/users), clique em **+** e cole o e-mail da conta de serviço, que termina em `gserviceaccount.com`. Escolha o acesso **Padrão** e confirme. Se você usa uma conta de administrador (MCC), faça isso nela: o acesso vale para as contas vinculadas.
6. Abra o `google-ads-minhaagencia.yaml` e escreva o número da MCC em `login_customer_id`, só os números. Não usa MCC? Apague essa linha.

**O programa vai ficar em um servidor?** Envie o arquivo do seu computador para lá:

```bash
scp credentials.json root@IP-DO-SERVIDOR:/root/negativacao-ia/
```

**O Google Cloud não deixa criar a chave?** Em empresas que entraram no Google Cloud ou no Workspace a partir de maio de 2024, isso vem bloqueado de fábrica. Quem administra a organização precisa [liberar o projeto](https://docs.cloud.google.com/iam/docs/keys-create-delete?hl=pt-br).

**Já tinha acesso à API com `client_id`, `client_secret` e `refresh_token`?** Eles continuam valendo. No `google-ads-minhaagencia.yaml`, ponha as três linhas no lugar de `json_key_file_path`. O `developer_token` pode sair: o Google [encerrou esse token](https://developers.google.com/google-ads/api/docs/api-policy/developer-token) em 9 de setembro de 2026, e o nível de acesso agora é do projeto, como no passo 2.

## Etapa 6: clientes

No `config.yaml`, em `clientes`, ponha uma entrada para cada conta de anúncios:

| Campo | O que é |
|---|---|
| `nome` | Como o cliente aparece no Telegram |
| `agencia` | O apelido da etapa 2 |
| `google_customer_id` | O número da conta de anúncios |
| `dia_semana` | O dia da análise: 0 é segunda e 4 é sexta. Divida os clientes entre os dias |
| `drive_folder` | O nome da pasta do cliente no Drive. Sem Drive, apague a linha |
| `protected_keywords` | Palavras protegidas só neste cliente (opcional) |

Revise também a lista `protected_keywords_global`. A sugestão que contém uma dessas palavras vai para DÚVIDA e nunca entra em **Aprovar Todos**. As palavras de exemplo são de uma clínica particular: troque pelas do seu negócio.

## Etapa 7: reuniões e conversas (opcional)

O programa funciona sem esta parte. Com ela, a IA fica sabendo, por exemplo, que a clínica não atende convênio.

**Não vai usar?** Apague do `config.yaml` o bloco `drive` e as linhas `drive_folder`.

**Vai usar?**

1. [Ligue a API do Google Drive](https://console.cloud.google.com/flows/enableapi?apiid=drive.googleapis.com) no mesmo projeto da etapa 5.
2. No Drive, compartilhe a pasta que guarda os clientes com o e-mail da conta de serviço, como **Leitor**.
3. No `config.yaml`, escreva o nome dessa pasta em `clientes_root` e o da pasta de cada cliente em `drive_folder`.
4. Dentro da pasta de cada cliente, use exatamente estes nomes:

```text
Clientes (MinhaAgencia)/
└── Cliente Exemplo 1/
    ├── Reunioes Zoom/
    │   └── 2026-12-10 alinhamento.md
    └── WhatsApp/
        └── grupo-cliente-exemplo.txt
```

- **Reunioes Zoom:** arquivos de texto (`.txt` ou `.md`) com a data no começo do nome, como `2026-12-10`. Ele lê as três reuniões mais recentes dos últimos 30 dias, até 2.000 letras de cada uma.
- **WhatsApp:** conversas em `.txt`, como o WhatsApp exporta quando você escolhe "sem mídia". Ele lê as mensagens dos últimos 30 dias, até as 3.000 letras mais recentes de cada tipo de conversa.

## Etapa 8: testar

Abra dois terminais na pasta do programa. No Python direto, rode `source venv/bin/activate` nos dois.

| Terminal | Python direto | Docker |
|---|---|---|
| 1. Escuta os botões | `python polling/listener.py` | `docker compose up -d` |
| 2. Analisa agora os clientes de segunda | `python main.py --day 0 --no-delay` | `docker compose run --rm analyzer python main.py --day 0 --no-delay` |

A mensagem chega no grupo. Toque em **Selecionar**, marque um termo que você negativaria de verdade, confirme e veja se ele apareceu nas palavras-chave negativas da campanha, no Google Ads. Se nenhuma sugestão servir, toque em **Ignorar**: nada muda na conta.

Se não chegou nada, o motivo está escrito no terminal 2.

## Etapa 9: deixar rodando

São duas peças. Uma escuta os botões o tempo todo, e a outra faz a análise uma vez por dia.

**Docker.** A primeira ficou ligada na etapa 8. Para a segunda, abra a agenda do servidor com `crontab -e` e cole no fim:

```cron
0 9 * * 1-5 cd /root/negativacao-ia && docker compose run --rm analyzer >> negativacao.log 2>&1
```

**Python direto.** Deixe `python polling/listener.py` aberto em um terminal. Na agenda, que também abre com `crontab -e`, cole esta linha com o caminho da sua pasta:

```cron
0 6 * * 1-5 cd /caminho/negativacao-ia && venv/bin/python main.py >> negativacao.log 2>&1
```

Os dois primeiros números são o minuto e a hora, no relógio da máquina, e `1-5` quer dizer de segunda a sexta. Servidor costuma usar o horário universal (UTC), em que 9h são 6h em Brasília. Rode `date` para ver o do seu.

## Etapa 10: conferir

- [ ] A mensagem chegou no Telegram e respondeu ao toque.
- [ ] No Docker, `docker compose ps` mostra `negativacao-listener` ligado (**Up**). No Python direto, o terminal 1 mostra `Listener iniciado`.
- [ ] `crontab -l` mostra a linha da análise.
- [ ] `git status --short` não mostra nada: as suas chaves estão fora do Git.
- [ ] Não sobrou uma cópia do `credentials.json` na pasta de downloads.

Como usar no dia a dia, quanto custa e o que ele não faz estão no [README](README.md).

## Se algo der errado

O motivo aparece no terminal. Quando uma análise falha, ele também chega no grupo do Telegram.

| O que aparece | O que fazer |
|---|---|
| `falta ANTHROPIC_API_KEY_...` ou `falta TELEGRAM_BOT_TOKEN_... no .env` | A linha está vazia ou o apelido do `.env` não é o mesmo do `config.yaml` (etapas 2 a 4) |
| `Unauthorized` ou `Not Found`, do Telegram | O token do robô está errado. O @BotFather mostra de novo com `/token` |
| `chat not found` ou `group chat was upgraded` | O número do grupo está errado ou mudou. Desligue o terminal 1 e rode `python main.py --grupos` |
| `terminated by other getUpdates request` | Há duas cópias escutando o mesmo robô. Desligue uma |
| O Google Ads recusou, com `only approved for` ou `test accounts` | Falta o nível Explorer (etapa 5, passo 2) |
| O Google Ads recusou, com `doesn't have permission to access customer` | Falta convidar a conta de serviço (etapa 5, passo 5) ou o número da MCC (passo 6) |
| `credit balance is too low` | Acabaram os créditos da API do Claude |
| `invalid x-api-key` | A chave do Claude está errada (etapa 3) |
| `o modelo ... não está disponível` | Troque `modelo_ia`, no `config.yaml`, por um [modelo atual](https://platform.claude.com/docs/en/models/overview) |
| `a resposta da IA foi cortada` | Aumente `max_tokens_resposta`, no `config.yaml`, até 20000 |
| `0 termos NOVOS` | Não houve busca nova com gasto no período, ou a conta só tem campanhas que não informam as buscas |
| O botão gira e nada acontece | O terminal 1 está desligado. No Docker: `docker compose up -d` |

Não resolveu? [Conte o que aconteceu](https://github.com/maauricioozy/negativacao-ia/issues/new/choose), sem chaves, números de conta ou nomes de clientes.

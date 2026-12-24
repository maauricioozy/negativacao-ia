<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/capa-escuro.png">
    <img src="docs/capa-claro.png" alt="Negativação IA de termos de pesquisa do Google Ads. O termo que só gasta sai da campanha com o seu ok.">
  </picture>
</p>

Um programa que lê as buscas que você pagou no Google Ads, usa o Claude para separar as que só gastam e manda a lista no Telegram. **Nada muda na conta sem o seu toque.** É para quem cuida de campanhas de pesquisa e não quer garimpar termo por termo toda semana.

<p>
  <a href="LICENSE"><img src="https://img.shields.io/badge/licen%C3%A7a-MIT-0f7b6c?style=flat-square" alt="Licença MIT"></a>
  <img src="https://img.shields.io/badge/Docker%20%C2%B7%20Python-141416?style=flat-square" alt="Docker ou Python">
  <a href="https://github.com/maauricioozy/negativacao-ia/releases/latest"><img src="https://img.shields.io/github/v/release/maauricioozy/negativacao-ia?style=flat-square&label=vers%C3%A3o&color=0f7b6c" alt="Versão mais recente"></a>
  <a href="https://github.com/maauricioozy/negativacao-ia/actions/workflows/testes.yml"><img src="https://img.shields.io/github/actions/workflow/status/maauricioozy/negativacao-ia/testes.yml?branch=main&style=flat-square&label=testes&color=0f7b6c" alt="Situação dos testes"></a>
</p>

**[Baixar](https://github.com/maauricioozy/negativacao-ia/releases/latest/download/negativacao-ia.zip)** · **[Instalar](#instalar)** · **[Como usar](#como-usar)** · **[English](README.en.md)**

<p align="center">
  <img src="docs/demo.gif" alt="A mensagem com os termos chega no grupo do Telegram, três deles são marcados e, depois do Confirmar, aparecem como palavras negativas nas campanhas do Google Ads.">
</p>

A conversa que você vê nesta página foi desenhada com o texto que o programa envia. A Clínica Kiwi e os números são inventados.

## O que ele faz

### Quatro passos, e um deles é seu

Você escolhe o dia da semana de cada cliente. Nesse dia o programa faz a análise, e a mensagem chega no grupo. Palavra negativa é a que impede o seu anúncio de aparecer naquela busca.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/telas/como-funciona-escuro.png">
  <img src="docs/telas/como-funciona-claro.png" alt="1, uma vez por semana, Google Ads: o programa lê as buscas que gastaram nos últimos 7 dias. 2, em seguida, Claude: a IA separa o que só gasta e explica o motivo. 3, quando você quiser, Telegram: você aprova tudo, escolhe termo por termo ou ignora. 4, na mesma hora, Google Ads: o que você aprovou vira palavra negativa na campanha. O que você decide entra na análise da semana seguinte.">
</picture>

### Mostra o que só gasta, com o valor e o motivo

Cada termo vem com o gasto, as conversões e por que a IA sugere bloquear. Quando a mesma palavra se repete em várias buscas, como "caseiro", ele sugere bloquear a palavra em vez de cada busca.

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/telas/mensagem-escuro.png">
    <img src="docs/telas/mensagem-claro.png" width="460" alt="Mensagem no Telegram com cinco termos para negativar e dois em dúvida, cada um com o gasto, as conversões e o motivo, e os botões Aprovar Todos, Selecionar e Ignorar.">
  </picture>
</p>

### Quem decide é você

**Aprovar Todos** bloqueia a lista, **Selecionar** deixa você marcar só o que quer, e **Ignorar** não mexe em nada. Ele só diz que negativou depois que o Google confirma. Se o Google recusar, você vê o motivo e os botões continuam ali.

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/telas/selecionar-escuro.png">
    <img src="docs/telas/selecionar-claro.png" width="400" align="top" vspace="4" alt="Lista de termos com quatro marcados e os botões Confirmar e Cancelar.">
  </picture>
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/telas/aprovado-escuro.png">
    <img src="docs/telas/aprovado-claro.png" width="400" align="top" vspace="4" alt="Confirmação com os quatro termos negativados, quem aprovou, o gasto bloqueado por semana e a soma do mês e do total.">
  </picture>
</p>

### Protege o que não pode ser bloqueado

O programa confere cada sugestão da IA com os números da conta. O termo que já converteu, que contém uma palavra protegida por você ou que bloquearia uma palavra-chave paga vai para **DÚVIDA**, com o motivo, e fica fora do **Aprovar Todos**.

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/telas/duvida-escuro.png">
    <img src="docs/telas/duvida-claro.png" width="460" alt="Três termos em dúvida: um que já converteu, um que contém a palavra protegida particular e um que bloquearia a palavra-chave clareamento dental.">
  </picture>
</p>

### Conhece o cliente e lembra do que você decidiu

Se você quiser, ele lê no Google Drive os resumos de reunião e as conversas de WhatsApp de cada cliente. É assim que a IA fica sabendo, por exemplo, que a clínica não atende convênio.

O que você aprova e o que recusa também entram na análise da semana seguinte, e o termo recusado não volta.

E mais: vários clientes, mais de uma agência com robô e grupo separados, e um aviso no grupo quando a análise de um cliente falha.

## Instalar

Você vai precisar de uma conta do Google Ads em que seja administrador, uma chave da API do Claude, o Telegram e uma máquina que fique ligada: um servidor com Docker ou um Mac ou Linux com Python.

### Com a ajuda do Claude Code

O caminho mais curto é pedir ao [Claude Code](https://code.claude.com/docs/pt/quickstart), o Claude que trabalha dentro da sua máquina. Abra no computador ou servidor onde o programa vai ficar e cole:

```text
Baixe https://github.com/maauricioozy/negativacao-ia e siga o SETUP.md comigo, uma etapa por vez.
```

Ele explica cada passo e espera você dizer que pode seguir. As chaves quem cola é você, direto no arquivo, fora da conversa.

### Sozinho

O [guia de instalação](SETUP.md) tem dez etapas, com os links e os comandos prontos para copiar:

1. Baixar o programa e criar os seus arquivos a partir dos exemplos.
2. Criar a chave do Claude, o robô e o grupo do Telegram.
3. Dar ao programa um acesso próprio ao Google Ads, que você pode tirar quando quiser.
4. Cadastrar os clientes e o dia da semana de cada um.
5. Testar com um cliente e deixar rodando.

No fim do guia há uma tabela com as mensagens de erro e o que fazer em cada uma.

### Atualizar uma instalação antiga

1. Na pasta do programa, baixe a versão nova. O primeiro comando desfaz o que você tinha mudado no `docker-compose.yml`, que não precisa mais de edição:

   ```bash
   git checkout docker-compose.yml
   git pull
   ```

   Instalou pelo ZIP? Baixe o novo e extraia por cima da pasta. As suas chaves, a configuração e o histórico não vêm nele, então ficam como estão.

2. No `config.yaml`, deixe estas três linhas na seção `analise`. A Anthropic desligou o modelo antigo, `claude-sonnet-4-5-20250929`:

   ```yaml
     modelo_ia: "claude-sonnet-5-6"
     esforco_ia: "low"
     max_tokens_resposta: 16000
   ```

3. No Docker, rode `docker compose build` e `docker compose up -d`. No Python direto, rode `pip install -r requirements.txt` e abra de novo o `python polling/listener.py`.
4. Confira o acesso ao Google Ads. O `developer_token` deixou de existir em 9 de setembro de 2026, e agora quem recebe o nível de acesso é o projeto no Google Cloud ([etapa 5, passo 2](SETUP.md#etapa-5-acesso-ao-google-ads)). O seu `client_id`, o `client_secret` e o `refresh_token` continuam valendo.

A linha da agenda (`crontab`) e o histórico das decisões ficam como estão. As mensagens que esperam resposta no Telegram continuam funcionando. O que mudou em cada versão está no [CHANGELOG.md](CHANGELOG.md).

## Como usar

| Você quer | Faça assim |
|---|---|
| Bloquear a lista inteira | **Aprovar Todos**. O que está em DÚVIDA fica como está e não volta a ser perguntado |
| Escolher termo por termo | **Selecionar**, toque nos termos e **Confirmar**. O que ficar sem marca conta como recusado |
| Não mexer em nada | **Ignorar**. As sugestões contam como recusadas |
| Desfazer um bloqueio | No Google Ads, em **Palavras-chave > Palavras-chave negativas**, marque o termo e clique em **Remover** |
| Proteger uma palavra | Escreva em `protected_keywords_global`, no `config.yaml`, ou em `protected_keywords`, dentro de um cliente |
| Acrescentar um cliente | Copie um bloco de `clientes`, no `config.yaml`, e troque o nome, o número da conta e o dia |
| Analisar agora, sem esperar o dia | `python main.py --day 0 --no-delay` roda os clientes de segunda. Vai de `0`, segunda, a `4`, sexta |
| Olhar mais dias de busca | Mude `dias_lookback`, no `config.yaml`. De fábrica são 7, terminando ontem |

O programa lê o `config.yaml` a cada análise e a cada toque, então a mudança vale sem reiniciar. No Docker, ponha `docker compose run --rm analyzer` na frente dos comandos `python`.

### Quanto custa

O programa é gratuito. O que você paga é o uso da API do Claude, à parte da assinatura, e o servidor, se usar um.

A API cobra por token, que é um pedaço de palavra. Em dezembro de 2026, o modelo de fábrica (Claude Sonnet 5.6) custa US$ 2 por milhão de tokens lidos e US$ 10 por milhão escritos. Uma análise que lê 10 mil e escreve 5 mil sai por US$ 0,07. No fim de cada rodada, o programa mostra quantos usou. Confira os [preços atuais](https://platform.claude.com/docs/en/about-claude/pricing).

## Privacidade

As chaves, a configuração e o histórico das decisões ficam na sua máquina. Não há cadastro nem estatística de uso. O programa só fala com estes serviços:

| Com quem | O que recebe | Quando |
|---|---|---|
| Google Ads | As consultas às suas contas e as palavras negativas que você aprovou | Na análise e no seu toque |
| API do Claude, da Anthropic | O nome do cliente, as buscas com os números, as palavras-chave, os nomes das campanhas, as regiões, as suas decisões anteriores e, se você ligar o Drive, trechos das reuniões e conversas | Na análise |
| Telegram | As sugestões, com o nome do cliente e os valores | Quando a mensagem sai e a cada toque |
| Google Drive | Só pedidos de leitura, nas pastas que você compartilhou | Na análise, se você ligar |

Reuniões e conversas costumam ter dados pessoais, e em clínicas podem falar da saúde de alguém. Antes de ligar o Drive, veja se você pode enviar esse conteúdo a um serviço de fora.

## Limites

- **Esta versão não foi testada com contas reais.** Nos testes, o Google Ads, o Claude e o Telegram são versões de mentira, montadas a partir da documentação oficial. Comece com um cliente e confira no Google Ads o que entrou.
- **A IA erra.** Leia a lista antes de aprovar.
- **O pedido à IA foi escrito para clínicas e serviços profissionais no Brasil.** Em outro ramo, ajuste o texto no começo de `src/ai_analyzer.py`.
- **As buscas da Performance Max ficam de fora.** O programa não lê esse tipo de campanha.
- **O Google não mostra todas as buscas.** As feitas por pouca gente somem do relatório dele, e daqui também.
- **Termo decidido não volta.** Isso vale para o que a IA mandou manter e para a dúvida que ficou como estava, mesmo que depois passem a gastar mais.
- **As palavras negativas entram campanha por campanha.** Ele não usa listas compartilhadas nem palavras negativas da conta inteira.
- **Ele não desfaz.** Para liberar um termo, remova a palavra negativa no Google Ads.
- **Qualquer pessoa do grupo pode aprovar.** Deixe no grupo só quem decide.
- **Toque com o programa desligado não conta.** Quando ele voltar, toque de novo.
- **O Docker foi testado só no Linux**, pelos testes automáticos no GitHub. No Windows e no Mac, ninguém testou.
- As mensagens estão só em português do Brasil.

## Perguntas comuns

<details>
<summary><b>Ele pode bloquear alguma coisa sozinho?</b></summary>

Não. A IA só sugere. O programa escreve na conta em um caso: quando alguém do grupo toca em **Aprovar Todos** ou em **Confirmar**.
</details>

<details>
<summary><b>O que querem dizer exata, frase e padrão?</b></summary>

- **Exata** bloqueia só aquela busca, escrita daquele jeito.
- **Frase** bloqueia toda busca que tenha aquelas palavras, naquela ordem.
- **Padrão** é uma palavra que apareceu em mais de uma busca. Ela entra em todas as campanhas da análise.

O Google não estende o bloqueio ao plural nem a palavras parecidas: "curso" não bloqueia "cursos". As regras estão na [ajuda do Google Ads](https://support.google.com/google-ads/answer/2453972?hl=pt-BR).
</details>

<details>
<summary><b>Por que não chegou mensagem hoje?</b></summary>

Pode não haver cliente marcado para hoje, busca nova com gasto ou nada que valesse bloquear. Se a análise falhou, o grupo recebe um aviso com o motivo. E se nem o aviso chegou, veja o que ficou escrito no `negativacao.log`.
</details>

<details>
<summary><b>O que é o "Já bloqueado"?</b></summary>

É a soma do que os termos gastavam por semana antes de você bloquear. Mostra o tamanho do que saiu, mas não é economia medida: o Google pode usar essa verba em outras buscas da campanha.
</details>

<details>
<summary><b>Preciso de uma conta de administrador do Google Ads, a MCC?</b></summary>

Não. Sem ela, você convida o programa em cada conta de anúncios. Com ela, um convite só vale para todas as contas vinculadas.
</details>

<details>
<summary><b>Dá para usar com mais de uma agência?</b></summary>

Dá. Cada agência tem o próprio apelido no `config.yaml`, com chave do Claude, robô, grupo e acesso ao Google Ads separados. Cada grupo recebe só os clientes dela.
</details>

<details>
<summary><b>Funciona no Windows?</b></summary>

Os testes passam no Windows, mas o guia não cobre a instalação nele, porque o programa precisa ficar ligado o tempo todo. O caminho indicado é um servidor com Docker.
</details>

## Para quem programa

Python, com as bibliotecas oficiais do Google e da Anthropic. O Telegram é chamado direto pela API.

```text
main.py                    a análise do dia: busca, pergunta à IA, confere e manda a mensagem
polling/listener.py        escuta os botões do Telegram e aplica no Google Ads
src/google_ads_client.py   consultas à conta e envio das palavras negativas
src/ai_analyzer.py         o pedido à IA e a conferência das sugestões
src/ngram_analyzer.py      palavras que se repetem e a conta do gasto
src/context_builder.py     reuniões e conversas do Google Drive
src/telegram_bot.py        mensagens e botões
src/term_tracker.py        histórico das decisões, um arquivo por cliente
termos_processados/        onde esse histórico fica
testes/                    testes com unittest e serviços de mentira
```

| Comando | O que faz |
|---|---|
| `cd testes` e `python -X utf8 -m unittest` | Roda os testes. São 42 e não precisam de chave nem de internet |
| `python main.py` | Analisa os clientes de hoje |
| `python main.py --day 0 --no-delay` | Analisa agora os clientes de segunda, sem espera entre um e outro |
| `python main.py --grupos` | Mostra o número de cada grupo do Telegram |
| `python polling/listener.py` | Escuta os botões |

O `main.py` sai com 0 quando tudo deu certo e com 1 quando a análise de algum cliente falhou, o que serve para usar em outra automação.

Quer melhorar alguma coisa? Comece pelo [CONTRIBUTING.md](.github/CONTRIBUTING.md). Achou uma falha de segurança? Veja o [SECURITY.md](.github/SECURITY.md).

## Licença e créditos

Código aberto sob a [licença MIT](LICENSE): use, mude e distribua, mantendo o aviso de autoria. As bibliotecas instaladas pelo `requirements.txt` têm as licenças delas.

Google Ads, Claude e Telegram são marcas dos seus donos. Este projeto não tem ligação com essas empresas.

Feito por Maurício Ribeiro, presente para a comunidade Invictus.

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
<td width="50%"><a href="https://github.com/maauricioozy/pagina-inteira"><picture><source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/maauricioozy/pagina-inteira/main/docs/capa-escuro.png"><img src="https://raw.githubusercontent.com/maauricioozy/pagina-inteira/main/docs/capa-claro.png" alt="Página Inteira: A página toda em uma imagem só."></picture></a></td>
</tr>
<tr>
<td width="50%"><a href="https://github.com/maauricioozy/dublador-ao-vivo"><picture><source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/maauricioozy/dublador-ao-vivo/main/docs/capa-escuro.png"><img src="https://raw.githubusercontent.com/maauricioozy/dublador-ao-vivo/main/docs/capa-claro.png" alt="Dublador ao Vivo: O vídeo fala inglês. Você ouve em português."></picture></a></td>
<td width="50%"><a href="https://github.com/maauricioozy/vigia-de-sites"><picture><source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/maauricioozy/vigia-de-sites/main/docs/capa-escuro.png"><img src="https://raw.githubusercontent.com/maauricioozy/vigia-de-sites/main/docs/capa-claro.png" alt="Vigia de Sites: Seu site caiu? Você fica sabendo antes do cliente."></picture></a></td>
</tr>
<tr>
<td width="50%"><a href="https://github.com/maauricioozy/kanban-atividades"><picture><source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/maauricioozy/kanban-atividades/main/docs/capa-escuro.png"><img src="https://raw.githubusercontent.com/maauricioozy/kanban-atividades/main/docs/capa-claro.png" alt="Kanban de atividades: Tudo o que você precisa fazer, em um quadro só."></picture></a></td>
<td width="50%"><a href="https://github.com/maauricioozy/invictus-prospect-template"><picture><source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/maauricioozy/invictus-prospect-template/main/docs/capa-escuro.png"><img src="https://raw.githubusercontent.com/maauricioozy/invictus-prospect-template/main/docs/capa-claro.png" alt="Prospecção B2B (Invictus): Uma lista de empresas da cidade pronta para ligar."></picture></a></td>
</tr>
<tr>
<td width="50%"><a href="https://github.com/maauricioozy/agent-skills-ptbr"><picture><source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/maauricioozy/agent-skills-ptbr/main/docs/capa-escuro.png"><img src="https://raw.githubusercontent.com/maauricioozy/agent-skills-ptbr/main/docs/capa-claro.png" alt="Skills em português: Métodos prontos para o seu agente trabalhar melhor."></picture></a></td>
</tr>
</table>
<!-- fim-outros-projetos -->

# Segurança

Encontrou uma falha? Conte em particular: na página do projeto, abra **Security** e clique em [**Report a vulnerability**](https://github.com/maauricioozy/negativacao-ia/security/advisories/new). Só o autor lê. Informe a versão, o que dá para fazer com a falha e como repetir.

Não coloque chaves, números de conta ou dados de clientes no relato, e não abra uma issue pública sobre o assunto antes da correção.

## O que o programa já faz

- As chaves ficam em arquivos na sua máquina, fora do Git e fora da imagem do Docker.
- No Docker, a pasta do programa entra só para leitura. Ele só escreve em `termos_processados`.
- Não abre porta de rede: é ele que busca os cliques no Telegram.
- O token do robô não vai para o registro quando a conexão falha.
- Só envia palavras negativas ao Google Ads, e só depois do toque de alguém do grupo.

## O que depende de você

- Qualquer pessoa do grupo do Telegram pode aprovar. Deixe nele só quem decide.
- O `credentials.json` e o `.env` valem como senha. Se um deles vazar, apague a chave no Google Cloud, no Claude Console ou no @BotFather e crie outra.
- As buscas, os números das campanhas e os trechos de reuniões e conversas vão para a API do Claude. Confira se o contrato com o seu cliente permite.

A versão mais recente é a que recebe correções.

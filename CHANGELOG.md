# Histórico de mudanças

## 1.1.0 (24/12/2026)

O que aparece no Telegram agora é o que aconteceu na conta:

- Um termo só entra como negativado depois que o Google confirma. Antes, se o Google recusasse, a mensagem dizia "termos negativados" do mesmo jeito.
- Um termo fora das regras do Google (mais de 10 palavras, mais de 80 letras ou um símbolo recusado) não derruba mais a lista inteira. O texto é ajustado antes de sair.
- Tocar em uma mensagem antiga não aplica mais a lista nova do mesmo cliente.
- Duas mensagens com seleção aberta ao mesmo tempo não misturam mais as marcações.
- Cliente com nome comprido e acento volta a receber a mensagem.
- Quando a análise de um cliente falha, os outros seguem, e o motivo chega no Telegram.

As sugestões ficaram mais cuidadosas:

- Vai para DÚVIDA o termo que já converteu, que contém uma palavra protegida ou que bloquearia uma palavra-chave paga. A regra agora vale também para a correspondência exata.
- O que você recusa chega à IA com o motivo, e o padrão recusado não volta na semana seguinte.
- O gasto por semana não conta a mesma busca duas vezes, e o período tem exatamente os dias escolhidos.

A instalação ficou mais simples:

- O acesso ao Google Ads é por conta de serviço. O antigo `developer_token` deixou de existir em 9 de setembro de 2026.
- `python main.py --grupos` mostra o número do grupo do Telegram.
- O `docker-compose.yml` não precisa mais de edição, e a imagem do Docker não guarda chaves.
- O guia foi reescrito, com uma tabela para quando algo der errado.

Já usa? Siga [como atualizar](README.md#atualizar-uma-instalação-antiga). As mensagens que estão esperando resposta no Telegram continuam funcionando.

## 1.0.1 (23/12/2026)

- Cada conta pode ter o apelido que você quiser. Antes, trocar o apelido do exemplo no `config.yaml` parava o programa com `KeyError` na partida.
- A seção `drive` do `config.yaml` é opcional.
- A análise usa o Claude Sonnet 5.6, porque a Anthropic desligou o modelo anterior.
- O projeto tem licença MIT.

## 1.0.0 (14/04/2026)

Primeira versão pública.

# Como contribuir

Toda ajuda vale: contar o que não funcionou, sugerir uma ideia, corrigir um texto ou escrever código.

## Contar um problema ou dar uma ideia

Abra uma [issue](https://github.com/maauricioozy/negativacao-ia/issues/new/choose) e escolha o formulário. Escreva com as suas palavras. Um print ajuda, desde que você cubra nomes de clientes, números de conta e chaves. Falha de segurança tem um caminho próprio, em [SECURITY.md](SECURITY.md).

## Mudar o código

1. Faça um fork e crie um ramo.
2. Prepare o ambiente, com Python 3.10 a 3.14: `python -m venv venv`, ative e rode `pip install -r requirements.txt`.
3. Faça a mudança.
4. Rode os testes: `cd testes` e `python -X utf8 -m unittest`. Eles não precisam de chave nem de internet: o Google Ads, o Claude e o Telegram são de mentira.
5. Abra o pull request contando o que muda para quem usa.

Para o programa continuar confiável:

- Nenhum termo vai para a conta sem o toque de uma pessoa, e nenhum aparece como negativado antes de o Google confirmar.
- Um defeito consertado ganha um teste que falha sem o conserto.
- O pedido que a IA recebe está em `src/ai_analyzer.py`. Se mudar o texto, conte com quais buscas você comparou o antes e o depois.
- Biblioteca nova, só quando ela elimina mais código do que traz.
- Dados de exemplo são inventados. Nada de cliente, conta ou conversa real, nem em teste.

Ao participar, você concorda com o [código de conduta](CODE_OF_CONDUCT.md).

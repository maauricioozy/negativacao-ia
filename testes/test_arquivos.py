"""O que a pessoa escreve ou guarda: arquivos de exemplo, grupo do Telegram, reuniões e conversas do Drive."""
import contextlib
import io
import json
import re
import shutil
import unittest
from datetime import datetime, timedelta
from types import SimpleNamespace
from unittest import mock

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from dotenv import dotenv_values

from duble import GRUPO, RAIZ, Ensaio


def _chave_de_mentira():
    """Uma conta de serviço do Google com o formato certo e que não existe"""
    chave = rsa.generate_private_key(public_exponent=65537, key_size=2048).private_bytes(
        serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8, serialization.NoEncryption())
    return json.dumps({"type": "service_account", "client_email": "robo@exemplo.iam.gserviceaccount.com",
                       "token_uri": "https://oauth2.googleapis.com/token", "private_key": chave.decode()})


class Exemplos(unittest.TestCase):
    def setUp(self):
        self.e = Ensaio()
        self.addCleanup(self.e.fechar)

    def test_os_arquivos_de_exemplo_abrem_as_quatro_contas(self):
        """Copiados com o nome final e com chaves no formato certo, abrem Google Ads, Drive, Claude e Telegram"""
        for exemplo, nome in (("config.example.yaml", "config.yaml"), ("google-ads.example.yaml", "google-ads-minhaagencia.yaml")):
            shutil.copy(RAIZ / exemplo, self.e.pasta / nome)
        (self.e.pasta / "credentials.json").write_text(_chave_de_mentira(), encoding="utf-8")
        self.rodar("--grupos")  # entra na pasta do projeto, de onde parte o caminho de credentials.json
        with (mock.patch.dict("os.environ", dotenv_values(RAIZ / ".env.example")),
              mock.patch("google.oauth2.service_account.Credentials.refresh") as entrada_no_google):
            contas = self.e.main.connect(self.e.listener.load_config(), "minhaagencia")
        self.assertEqual(contas.ads.client.login_customer_id, "0000000000")
        self.assertTrue(contas.drive.service and contas.ai.client.api_key and contas.bot.token)
        entrada_no_google.assert_called_once()

    def test_mostra_o_numero_do_grupo(self):
        self.e.telegram.novidades = [{"my_chat_member": {"chat": {"id": GRUPO, "title": "Aprovações"}}},
                                     {"message": {"chat": {"id": 7, "first_name": "Ana"}}}]
        self.assertIn(f'minhaagencia: "{GRUPO}"  Aprovações\n', self.rodar("--grupos"))
        self.assertNotIn("Ana", self.rodar("--grupos"))
        self.e.telegram.novidades = []
        self.assertIn("nenhum grupo encontrado. Mande /start@negativacao_kiwi_bot", self.rodar("--grupos"))

    def rodar(self, *argumentos):
        with contextlib.redirect_stdout(io.StringIO()) as tela:
            self.e.analisar(*argumentos)
        return tela.getvalue()

    def test_listener_sai_com_erro_se_um_robo_para(self):
        """É a saída com erro que faz o Docker ligar o listener de novo"""
        with (mock.patch.dict("os.environ", {"TELEGRAM_BOT_TOKEN_MINHAAGENCIA": "TOKEN-DO-ROBO"}),
              mock.patch.object(self.e.listener, "poll_bot"), mock.patch.object(self.e.listener.time, "sleep"),
              contextlib.redirect_stdout(io.StringIO()), self.assertRaises(SystemExit) as saida):
            self.e.listener.main()
        self.assertEqual(saida.exception.code, 1)


class Drive:
    """Pastas e arquivos de texto, um dicionário dentro do outro"""

    def __init__(self, pastas):
        self.itens = [pastas]

    def files(self):
        return self

    def list(self, q, **_):
        pai = re.search(r"'(\d+)' in parents", q)
        nome = re.search(r"^name = '((?:\\'|[^'])*)' and", q)
        if q.startswith("name") and not nome:
            raise ValueError("Invalid Value")  # o que o Drive responde quando o apóstrofo do nome fecha as aspas
        dentro = self.itens[int(pai[1]) if pai else 0]
        achados = [n for n in dentro if not nome or n == nome[1].replace("\\'", "'")]
        inicio = len(self.itens)
        self.itens += [dentro[n] for n in achados]
        return SimpleNamespace(execute=lambda: {"files": [{"id": str(i), "name": n} for i, n in enumerate(achados, inicio)]})

    def get_media(self, fileId):
        return SimpleNamespace(execute=self.itens[int(fileId)].encode)


class Contexto(unittest.TestCase):
    HOJE, ANTIGA = datetime.now(), datetime.now() - timedelta(days=60)

    def ler(self, cliente="Clínica Kiwi", **pastas):
        e = Ensaio()
        self.addCleanup(e.fechar)
        leitor = e.main.ContextBuilder.__new__(e.main.ContextBuilder)
        leitor.service, leitor._folder_cache = Drive({"Clientes": {cliente: pastas}}), {}
        return leitor.build_context(cliente, "Clientes")

    def test_conversa_do_iphone_e_do_android(self):
        for aparelho, linha in (("iPhone", "[{:%d/%m/%Y}, 08:15:30] Ana: {}"), ("Android", "{:%d/%m/%Y} 08:15 - Ana: {}")):
            with self.subTest(aparelho):
                conversa = "\n".join([linha.format(self.ANTIGA, "mensagem velha"), linha.format(self.HOJE, "não atendemos convênio")])
                lido = self.ler(WhatsApp={"grupo-kiwi.txt": conversa, "foto.jpg": "x"})["whatsapp"]
                self.assertIn("[GRUPO - Kiwi]", lido)
                self.assertIn("não atendemos convênio", lido)
                self.assertNotIn("mensagem velha", lido)

    def test_reunioes_recentes(self):
        lido = self.ler(**{"Reunioes Zoom": {f"{self.HOJE:%Y-%m-%d} alinhamento.md": "Foco em implante",
                                             f"{self.ANTIGA:%Y-%m-%d} antiga.md": "Reunião velha", "sem data.md": "Solta"}})["zoom"]
        self.assertIn("Foco em implante", lido)
        self.assertNotRegex(lido, "Reunião velha|Solta")

    def test_nome_com_apostrofo(self):
        self.assertIn("Foco em implante", self.ler("Clínica d'Ávila", **{"Reunioes Zoom": {f"{self.HOJE:%Y-%m-%d}.md": "Foco em implante"}})["zoom"])

    def test_cliente_sem_pastas_segue_sem_contexto(self):
        self.assertEqual(self.ler(), {"zoom": "Nenhuma reunião recente encontrada.", "whatsapp": "Nenhuma conversa recente encontrada."})


if __name__ == "__main__":
    unittest.main()

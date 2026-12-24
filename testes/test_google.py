"""O pedido montado pela biblioteca oficial do Google Ads. Só o envio é de mentira."""
import sys
import unittest
from types import SimpleNamespace
from unittest import mock

from duble import RAIZ

sys.path.insert(0, str(RAIZ))
from google.ads.googleads.client import GoogleAdsClient
from google.ads.googleads.errors import GoogleAdsException
from google.auth.credentials import AnonymousCredentials

from src.google_ads_client import GoogleAdsNegation, fit_to_google

CAMPANHAS = [{"id": 11, "name": "Implante"}, {"id": 22, "name": "Clareamento"}]


class TextoAceito(unittest.TestCase):
    """As regras do Google: 10 palavras, 80 letras e nenhum destes sinais. Um termo fora delas derruba o lote."""

    def conferir(self, busca, texto, tipo):
        self.assertEqual(fit_to_google(busca, "EXACT"), (texto, tipo))

    def test_busca_comum_fica_como_esta(self):
        self.conferir("botox & cia são paulo r$ 100", "botox & cia são paulo r$ 100", "EXACT")

    def test_sinal_recusado_vira_espaco(self):
        self.conferir("implante (preço)? 50%", "implante preço 50", "EXACT")

    def test_mais_de_dez_palavras_vira_frase_com_o_comeco(self):
        self.conferir("a b c d e f g h i j k", "a b c d e f g h i j", "PHRASE")

    def test_mais_de_oitenta_letras_corta_na_palavra_inteira(self):
        texto, tipo = fit_to_google(" ".join(["odontologia"] * 8), "EXACT")
        self.assertEqual((texto, tipo), (" ".join(["odontologia"] * 6), "PHRASE"))


class Pedido(unittest.TestCase):
    def setUp(self):
        google = GoogleAdsClient(credentials=AnonymousCredentials(), developer_token="x", use_proto_plus=True)
        with mock.patch.object(GoogleAdsClient, "load_from_storage", return_value=google):
            self.ads = GoogleAdsNegation("google-ads.yaml")
        self.google, self.recusa, self.enviados = google, None, []
        servico = type(google.get_service("CampaignCriterionService"))
        envio = mock.patch.object(servico, "mutate_campaign_criteria", lambda _, customer_id, operations: self.enviar(operations))
        envio.start()
        self.addCleanup(envio.stop)

    def enviar(self, operations):
        if self.recusa is not None:
            falha = self.google.get_type("GoogleAdsFailure")
            erro = self.google.get_type("GoogleAdsError")
            erro.message = "The keyword text is invalid."
            passo = self.google.get_type("ErrorLocation").FieldPathElement(field_name="operations", index=self.recusa)
            erro.location.field_path_elements.append(passo)
            falha.errors.append(erro)
            raise GoogleAdsException(None, None, falha, "pedido")
        self.enviados = [(o.create.campaign, o.create.keyword.text, o.create.keyword.match_type.name) for o in operations]
        self.assertTrue(all(o.create.negative for o in operations))
        return SimpleNamespace(results=operations)

    def aplicar(self, *termos):
        return self.ads.apply_negatives("123-456-7890", [{"term": t, "match_type": m, "campaigns": CAMPANHAS} for t, m in termos])

    def test_uma_operacao_por_campanha(self):
        resultado = self.aplicar(("dentista grátis", "EXACT"), ("caseiro", "PHRASE"))
        self.assertEqual(resultado, {"success": 4, "errors": []})
        self.assertIn(("customers/1234567890/campaigns/22", "caseiro", "PHRASE"), self.enviados)
        self.assertIn(("customers/1234567890/campaigns/11", "dentista grátis", "EXACT"), self.enviados)

    def test_dois_termos_que_viram_o_mesmo_texto_vao_uma_vez(self):
        self.aplicar(("quanto custa implante?", "EXACT"), ("quanto custa implante", "EXACT"))
        self.assertEqual(len(self.enviados), len(CAMPANHAS))

    def test_a_recusa_diz_qual_foi_o_termo(self):
        self.recusa = 2  # terceira operação: o segundo termo na primeira campanha
        resultado = self.aplicar(("dentista grátis", "EXACT"), ("termo ruim", "EXACT"))
        self.assertEqual(resultado, {"success": 0, "errors": ['"termo ruim": The keyword text is invalid.']})


if __name__ == "__main__":
    unittest.main()

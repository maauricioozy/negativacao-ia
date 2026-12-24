"""Do pedido ao Google até o clique no Telegram, com o programa de verdade e os três serviços de mentira."""
import contextlib
import io
import json
import unittest
from datetime import date

from duble import CLAREAMENTO, CLIENTE, IMPLANTE, Claude, Ensaio, Google, _resposta, _termo


class Base(unittest.TestCase):
    def ensaio(self, **ajustes):
        e = Ensaio(**ajustes)
        self.addCleanup(e.fechar)
        return e

    def analisado(self, **ajustes):
        e = self.ensaio(**ajustes)
        self.assertEqual(e.analisar(), 0)
        return e

    def dados(self, e, nome=CLIENTE):
        return e.tracker._load(nome)


class Analise(Base):
    def test_mensagem_traz_as_sugestoes_e_os_botoes(self):
        e = self.analisado()
        texto = e.ultima["texto"]
        self.assertIn("<b>Clínica Kiwi</b>: 7 termos para você decidir", texto)
        self.assertIn("buscas dos últimos 7 dias", texto)
        self.assertIn("<code>implante dentário pelo sus</code> [exata] · R$ 58,90 · 0 conversões", texto)
        self.assertIn("<code>caseiro</code> [frase, padrão] · R$ 46,70", texto)
        self.assertEqual([b["text"] for b in e.ultima["botoes"][0]], ["✅ Aprovar Todos", "📝 Selecionar", "❌ Ignorar"])

    def test_periodo_tem_os_dias_pedidos_e_termina_ontem(self):
        inicio, fim = map(date.fromisoformat, self.analisado().google.periodos[0])
        self.assertEqual((fim - inicio).days + 1, 7)
        self.assertEqual((date.today() - fim).days, 1)

    def test_a_mesma_busca_nao_conta_duas_vezes_no_gasto(self):
        """'caseiro' já pega 'clareador dental caseiro': juntos, bloqueiam R$ 46,70"""
        e = self.analisado(claude=Claude(_resposta(("caseiro", "PHRASE"), ("clareador dental caseiro", "EXACT"))))
        self.assertIn("para negativar: R$ 46,70 por semana", e.ultima["texto"])
        e.tocar("Aprovar")
        self.assertEqual(e.tracker.get_savings(CLIENTE)["total"], 46.7)

    def test_periodo_maior_nao_aumenta_o_gasto_por_semana(self):
        e = self.analisado(analise={"dias_lookback": 14, "modelo_ia": "claude-sonnet-5-6"}, claude=Claude(_resposta(("caseiro", "PHRASE"))))
        self.assertIn("últimos 14 dias", e.ultima["texto"])
        self.assertIn("para negativar: R$ 23,35 por semana", e.ultima["texto"])
        e.tocar("Aprovar")
        self.assertIn("bloqueado: R$ 23,35 por semana", e.ultima["texto"])

    def test_mensagem_longa_e_dividida_e_os_botoes_ficam_na_ultima(self):
        termos = [_termo(f"busca {i} que ninguém quer pagar", 3.0, 1) for i in range(60)]
        ia = Claude(_resposta(*[(t["term"], "EXACT", "Motivo comprido para ocupar espaço na mensagem") for t in termos]))
        e = self.analisado(google=Google(termos), claude=ia)
        self.assertGreater(len(e.telegram.mensagens), 1)
        self.assertEqual([bool(m["botoes"]) for m in e.telegram.mensagens.values()][-2:], [False, True])
        e.tocar("Aprovar")
        self.assertFalse(e.telegram.recusas)
        self.assertFalse(e.ultima["botoes"])
        self.assertRegex(e.ultima["texto"], r"… e mais \d+")


class VaiParaDuvida(Base):
    """O que pode custar venda nunca entra em "Aprovar Todos"."""

    def conferir(self, e, motivo):
        self.assertNotIn("NEGATIVAR", e.ultima["texto"])
        self.assertIn(motivo, e.ultima["texto"])

    def test_palavra_protegida(self):
        for tipo in ("PHRASE", "EXACT"):
            with self.subTest(tipo):
                e = self.analisado(claude=Claude(_resposta(("dentista particular barato", tipo))))
                self.conferir(e, "PROTEGIDO: contém 'particular'")

    def test_palavra_que_o_cliente_paga(self):
        e = self.analisado(claude=Claude(_resposta(("clareamento", "PHRASE"))))
        self.conferir(e, "CONFLITO: bloqueia a palavra-chave 'clareamento dental'")

    def test_busca_que_ja_converteu(self):
        self.conferir(self.analisado(claude=Claude(_resposta(("implante dentário preço", "EXACT")))), "JÁ CONVERTEU")

    def test_padrao_que_pega_uma_venda_ja_decidida_antes(self):
        e = self.analisado()
        e.tocar("Aprovar")
        e.google.termos = [*e.google.termos, _termo("lente de contato dental preço", 9.0, 2)]
        e.claude.resposta = _resposta(("preço", "PHRASE"))
        e.analisar()
        self.conferir(e, "JÁ CONVERTEU")


class Aprendizado(Base):
    def pedido(self, e):
        return json.dumps(e.claude.pedidos[-1]["messages"], ensure_ascii=False)

    def test_a_ia_recebe_o_que_foi_negativado(self):
        e = self.analisado()
        e.tocar("Aprovar")
        e.google.termos = [_termo("implante dentário parcelado", 9.0, 2)]
        e.analisar()
        self.assertIn("implante dentário parcelado", self.pedido(e))
        self.assertIn("implante dentário pelo sus", self.pedido(e))

    def test_a_recusa_chega_a_ia_e_nao_volta(self):
        for caminho in (["Ignorar"], ["Selecionar", "pelo sus", "Confirmar"]):
            with self.subTest(caminho[0]):
                e = self.analisado()
                e.tocar(*caminho)
                mensagens = len(e.telegram.mensagens)
                e.google.termos = [_termo("clareamento caseiro com limão", 9.0, 2)]
                e.claude.resposta = _resposta(("caseiro", "PHRASE"))
                e.analisar()
                recusados = self.pedido(e).split("REJEITOU")[1].split("##")[0]
                self.assertIn("caseiro", recusados)
                self.assertIn("Quer fazer em casa", recusados)
                self.assertEqual(len(e.telegram.mensagens), mensagens)

    def test_o_que_a_ia_manteve_nao_esconde_um_padrao_novo(self):
        e = self.analisado(google=Google([_termo("usp", 2.0, 1)]), claude=Claude({"manter": [{"term": "usp"}]}))
        self.assertFalse(e.telegram.mensagens)
        e.google.termos = [_termo("clareamento usp", 9.0, 4), _termo("implante usp", 8.0, 3)]
        e.claude.resposta = _resposta(("usp", "PHRASE"))
        e.analisar()
        self.assertIn("<code>usp</code> [frase, padrão] · R$ 17,00", e.ultima["texto"])

    def test_duvida_que_ficou_de_fora_do_aprovar_nao_e_recusa(self):
        e = self.analisado()
        e.tocar("Aprovar")
        self.assertIn("dentista aberto agora", self.dados(e)["aprovados"])
        self.assertFalse(self.dados(e)["rejeitados"])


class Clique(Base):
    def test_aprovar_aplica_em_todas_as_campanhas_onde_o_termo_apareceu(self):
        e = self.analisado()
        e.tocar("Aprovar")
        self.assertIn((IMPLANTE[0], "implante dentário pelo sus", "EXACT"), e.google.aplicados)
        for campanha in (IMPLANTE[0], CLAREAMENTO[0]):
            self.assertIn((campanha, "vaga de dentista", "PHRASE"), e.google.aplicados)
            self.assertIn((campanha, "caseiro", "PHRASE"), e.google.aplicados)
        self.assertNotIn("dentista aberto agora", [a[1] for a in e.google.aplicados])
        self.assertIn("5 termos negativados por @ana", e.ultima["texto"])
        self.assertFalse(e.ultima["botoes"])

    def test_selecionar_aplica_so_o_que_foi_marcado(self):
        e = self.analisado()
        e.tocar("Selecionar", "pelo sus", "curso de", "curso de", "Confirmar")
        self.assertEqual(e.google.aplicados, [(IMPLANTE[0], "implante dentário pelo sus", "EXACT")])
        self.assertIn("1 termo negativado por @ana", e.ultima["texto"])

    def test_padrao_em_duvida_tambem_e_aplicado(self):
        e = self.analisado(claude=Claude(_resposta(duvida=[("caseiro", "PHRASE")])))
        e.tocar("Selecionar", "caseiro", "Confirmar")
        self.assertEqual(sorted(e.google.aplicados), [(IMPLANTE[0], "caseiro", "PHRASE"), (CLAREAMENTO[0], "caseiro", "PHRASE")])

    def test_ignorar_nao_mexe_na_conta(self):
        e = self.analisado()
        e.tocar("Ignorar")
        self.assertFalse(e.google.aplicados)
        self.assertIn("7 sugestões ignoradas por @ana. Nada mudou na conta.", e.ultima["texto"])
        self.assertNotIn("implante dentário preço", e.ultima["texto"])

    def test_confirmar_sem_marcar_nada_nao_fecha_a_analise(self):
        e = self.analisado()
        e.tocar("Selecionar", "Confirmar")
        self.assertEqual(e.telegram.avisos[-1][0], "Nenhum termo selecionado")
        self.assertTrue(self.dados(e)["pendentes"])

    def test_cancelar_devolve_os_tres_botoes(self):
        e = self.analisado()
        antes = e.ultima["botoes"]
        e.tocar("Selecionar", "Cancelar")
        self.assertEqual(e.ultima["botoes"], antes)

    def test_mensagem_antiga_nao_aplica_a_lista_nova(self):
        e = self.analisado()
        e.google.termos = [_termo("implante em portugal", 9.0, 2)]
        e.claude.resposta = _resposta(("implante em portugal", "EXACT"))
        e.analisar()
        e.tocar("Aprovar", mensagem=1)
        self.assertFalse(e.google.aplicados)
        self.assertIn("deu lugar a uma mais nova", e.telegram.avisos[-1][0])

    def test_uma_mensagem_nao_mexe_na_selecao_da_outra(self):
        e = self.analisado(clientes=["Kiwi Norte", "Kiwi Sul"])
        e.tocar("Selecionar", "pelo sus", mensagem=1)
        e.tocar("Selecionar", "curso de", mensagem=2)
        e.tocar("Confirmar", mensagem=1)
        self.assertEqual([a[1] for a in e.google.aplicados], ["implante dentário pelo sus"])

    def test_nome_comprido_com_sinais_funciona(self):
        nome = 'Clínica Odontológica São José do Coração: corpo/mente "SP"?'
        e = self.analisado(clientes=[nome])
        e.tocar("Aprovar")
        self.assertFalse(e.telegram.recusas)
        self.assertTrue(e.google.aplicados)
        self.assertTrue(self.dados(e, nome)["negativados"])

    def test_botao_de_antes_da_atualizacao_continua_valendo(self):
        e = self.analisado()
        for linha in e.ultima["botoes"]:
            for botao in linha:
                botao["callback_data"] += ":clínica-kiwi:24/12/2026"
        e.tocar("Aprovar")
        self.assertTrue(e.google.aplicados)


class Falha(Base):
    """Quando algo dá errado, a pessoa fica sabendo e nada é registrado como feito."""

    def test_se_o_google_recusa_nada_e_marcado_e_da_para_tentar_de_novo(self):
        for caminho in (["Aprovar"], ["Selecionar", "pelo sus", "Confirmar"]):
            with self.subTest(caminho[-1]):
                e = self.analisado(google=Google(recusa="Conta suspensa"))
                e.tocar(*caminho)
                self.assertEqual(e.telegram.avisos[-1], ("Nada foi negativado: o Google recusou Conta suspensa", True))
                self.assertFalse(self.dados(e)["negativados"])
                self.assertNotIn("savings", self.dados(e))
                e.google.recusa = ""
                e.tocar(caminho[-1])
                self.assertIn("implante dentário pelo sus", self.dados(e)["negativados"])

    def test_sem_conta_ligada_avisa_e_nao_marca(self):
        e = self.analisado()
        e.google = None
        e.tocar("Aprovar")
        self.assertIn("não está conectada", e.telegram.avisos[-1][0])
        self.assertTrue(self.dados(e)["pendentes"])

    def test_um_cliente_com_problema_nao_para_os_outros(self):
        e = self.ensaio(clientes=["Kiwi Norte", "Kiwi Sul"], google=Google(vencidas=["Kiwi Norte"]))
        self.assertEqual(e.analisar(), 1)
        sugestoes, aviso = e.telegram.mensagens.values()
        self.assertIn("Kiwi Sul", sugestoes["texto"])
        self.assertIn("Kiwi Norte: o Google Ads recusou a consulta: acesso vencido", aviso["texto"])

    def test_resposta_cortada_ou_recusada_vira_aviso(self):
        for parada, motivo in (("max_tokens", "aumente max_tokens_resposta"), ("refusal", "a IA recusou")):
            with self.subTest(parada):
                e = self.ensaio(claude=Claude(parada=parada))
                self.assertEqual(e.analisar(), 1)
                self.assertIn(motivo, e.ultima["texto"])
                self.assertFalse(self.dados(e)["pendentes"])

    def test_sem_internet_o_registro_nao_mostra_o_token(self):
        e = self.ensaio(clientes=["Kiwi Norte", "Kiwi Sul"])
        e.telegram.sem_internet = True
        with contextlib.redirect_stdout(io.StringIO()) as registro:
            self.assertEqual(e.analisar(), 2)
        self.assertIn("ConnectionError", registro.getvalue())
        self.assertNotIn("TOKEN-DO-ROBO", registro.getvalue())


if __name__ == "__main__":
    unittest.main()

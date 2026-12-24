"""Google Ads, Claude e Telegram de mentira, com uma clínica inventada. Nada sai do computador."""
import html
import importlib.util
import json
import os
import re
import shutil
import sys
import tempfile
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

import requests
import yaml

RAIZ = Path(__file__).resolve().parents[1]
GRUPO = -1001234567890
CLIENTE = "Clínica Kiwi"
IMPLANTE, CLAREAMENTO = (11, "Implante dentário"), (22, "Clareamento")
PALAVRAS_PAGAS = ["implante dentário", "clareamento dental", "dentista perto de mim"]


def _termo(texto, gasto, cliques, campanha=IMPLANTE, conversoes=0.0):
    return {"term": texto, "status": "NONE", "campaign": campanha[1], "campaign_id": campanha[0],
            "spend": gasto, "clicks": cliques, "conversions": conversoes}


TERMOS = [
    _termo("implante dentário preço", 64.00, 12, conversoes=2.0),
    _termo("implante dentário pelo sus", 58.90, 17),
    _termo("dentista grátis perto de mim", 41.80, 14),
    _termo("curso de implante dentário", 36.20, 9),
    _termo("clareamento dental valor", 31.10, 9, CLAREAMENTO, 1.0),
    _termo("clareamento caseiro com bicarbonato", 27.40, 11, CLAREAMENTO),
    _termo("clareador dental caseiro", 19.30, 7, CLAREAMENTO),
    _termo("vaga de dentista", 14.50, 6),
    _termo("vaga de dentista", 8.00, 3, CLAREAMENTO),
    _termo("dentista aberto agora", 17.60, 5),
    _termo("dentista particular barato", 12.40, 4),
]


def _ideia(texto, tipo, motivo=""):
    return {"term": texto, "match_type": tipo, "motivo": motivo}


def _resposta(*negativar, duvida=()):
    return {"negativar": [_ideia(*i) for i in negativar], "duvida": [_ideia(*i) for i in duvida], "manter": []}


RESPOSTA_DA_IA = {
    "negativar": [
        _ideia("implante dentário pelo sus", "EXACT", "A clínica atende só particular"),
        _ideia("dentista grátis perto de mim", "EXACT", "Procura atendimento gratuito"),
        _ideia("caseiro", "PHRASE", "Quer fazer em casa. Aparece em 2 buscas"),
        _ideia("curso de implante dentário", "EXACT", "Quer estudar, não se tratar"),
        _ideia("vaga de dentista", "PHRASE", "Procura emprego"),
        _ideia("dentista particular barato", "PHRASE", "Busca só preço baixo"),
    ],
    "duvida": [_ideia("dentista aberto agora", "EXACT", "Vocês atendem fora do horário comercial?")],
    "manter": [_ideia("implante dentário preço", "", "Converteu"), _ideia("clareamento dental valor", "", "Converteu")],
}


class Google:
    """A conta de anúncios. Com `recusa`, devolve o erro no lugar de aplicar. As contas em `vencidas` não abrem."""

    def __init__(self, termos=None, recusa="", vencidas=()):
        self.termos, self.recusa, self.vencidas = termos or TERMOS, recusa, vencidas
        self.periodos, self.aplicados = [], []

    def get_search_terms(self, conta, inicio, fim):
        if conta in self.vencidas:
            raise RuntimeError("o Google Ads recusou a consulta: acesso vencido")
        self.periodos.append((inicio, fim))
        return [dict(t) for t in self.termos]

    def get_existing_negatives(self, *_):
        return []

    def get_positive_keywords(self, *_):
        return list(PALAVRAS_PAGAS)

    def get_location_targets(self, *_):
        return []

    def apply_negatives(self, conta, negativos):
        if self.recusa:
            return {"success": 0, "errors": [self.recusa]}
        novos = [(c["id"], n["term"], n["match_type"]) for n in negativos for c in n["campaigns"]]
        self.aplicados += novos
        return {"success": len(novos), "errors": []}


class Claude:
    """Guarda o pedido que recebeu e devolve a resposta combinada."""

    def __init__(self, resposta=None, parada="end_turn"):
        self.pedidos, self.messages = [], self
        self.resposta, self.parada = RESPOSTA_DA_IA if resposta is None else resposta, parada

    def create(self, **pedido):
        self.pedidos.append(pedido)
        return SimpleNamespace(usage=SimpleNamespace(input_tokens=1, output_tokens=1), stop_reason=self.parada,
                               content=[SimpleNamespace(type="text", text=json.dumps(self.resposta, ensure_ascii=False))])


class Telegram:
    """Guarda as mensagens como o aplicativo mostraria e recusa o que o Telegram de verdade recusa."""

    def __init__(self):
        self.mensagens, self.avisos, self.recusas, self.sem_internet = {}, [], [], False
        self.novidades = []

    def post(self, url, json, timeout):
        if self.sem_internet:
            raise requests.ConnectionError(f"Max retries exceeded with url: {url}")
        metodo, erro = url.rsplit("/", 1)[1], ""
        if metodo in ("getUpdates", "getMe"):
            resultado = {"getUpdates": self.novidades, "getMe": {"username": "negativacao_kiwi_bot"}}[metodo]
            return SimpleNamespace(json=lambda: {"ok": True, "result": resultado})
        teclado = json_de(json.get("reply_markup"))
        if len(html.unescape(re.sub(r"<[^>]+>", "", json.get("text", "")))) > 4096:
            erro = "Bad Request: message is too long"
        elif any(not 1 <= len(b["callback_data"].encode()) <= 64 for linha in teclado for b in linha):
            erro = "Bad Request: BUTTON_DATA_INVALID"
        if erro:
            self.recusas.append(erro)
            return SimpleNamespace(json=lambda: {"ok": False, "description": erro})
        numero = json.get("message_id") or len(self.mensagens) + 1
        if metodo == "answerCallbackQuery":
            self.avisos.append((json["text"], bool(json.get("show_alert"))))
        elif metodo == "editMessageReplyMarkup":
            self.mensagens[numero]["botoes"] = teclado
        else:  # Mensagem nova ou texto trocado: sem teclado no pedido, os botões somem
            self.mensagens[numero] = {"texto": json["text"], "botoes": teclado}
        return SimpleNamespace(json=lambda: {"ok": True, "result": {"message_id": numero, "chat": {"id": GRUPO}}})


def json_de(teclado):
    return json.loads(teclado)["inline_keyboard"] if teclado else []


class Ensaio:
    """O programa de verdade, em uma pasta temporária, ligado aos três de mentira."""

    def __init__(self, google=None, claude=None, clientes=None, **ajustes):
        self.google, self.claude, self.telegram = google or Google(), claude or Claude(), Telegram()
        self.pasta = Path(tempfile.mkdtemp(prefix="negativacao-"))
        for nome in ("main.py", "src", "polling"):
            origem = RAIZ / nome
            (shutil.copytree if origem.is_dir() else shutil.copy)(origem, self.pasta / nome)
        self.config = yaml.safe_load((RAIZ / "config.example.yaml").read_text(encoding="utf-8"))
        self.config.pop("drive")
        self.config["clientes"] = [{"nome": nome, "agencia": "minhaagencia", "google_customer_id": nome, "dia_semana": 0}
                                   for nome in clientes or [CLIENTE]]
        self.config.update(ajustes)
        (self.pasta / "config.yaml").write_text(yaml.safe_dump(self.config, allow_unicode=True), encoding="utf-8")

        for nome in [m for m in sys.modules if m == "src" or m.startswith("src.")]:
            del sys.modules[nome]
        sys.path.insert(0, str(self.pasta))
        try:
            self.main, self.listener = self._abrir("main.py"), self._abrir("polling/listener.py")
        finally:
            sys.path.remove(str(self.pasta))
        with mock.patch("requests.Session", lambda: self.telegram):
            self.bot = self.listener.TelegramBot("TOKEN-DO-ROBO")
        self.tracker = self.listener.TermTracker(str(self.pasta / "termos_processados"))

    def _abrir(self, arquivo):
        spec = importlib.util.spec_from_file_location("ensaio_" + Path(arquivo).stem, self.pasta / arquivo)
        modulo = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(modulo)
        return modulo

    def analisar(self, *argumentos):
        """O mesmo que `python main.py --day 0 --no-delay`. Devolve quantas análises falharam."""
        chaves = {"ANTHROPIC_API_KEY_MINHAAGENCIA": "chave", "TELEGRAM_BOT_TOKEN_MINHAAGENCIA": "TOKEN-DO-ROBO"}
        with (mock.patch.dict("os.environ", chaves), mock.patch("requests.Session", lambda: self.telegram),
              mock.patch("anthropic.Anthropic", lambda api_key: self.claude),
              mock.patch.object(sys, "argv", ["main.py", *(argumentos or ("--day", "0", "--no-delay"))]),
              mock.patch.object(self.main, "GoogleAdsNegation", lambda arquivo: self.google)):
            return self.main.main()

    @property
    def ultima(self):
        return self.telegram.mensagens[max(self.telegram.mensagens)]

    def tocar(self, *botoes, mensagem=None):
        """Toques da Ana, um por texto de botão, pelo mesmo caminho do Telegram. Sem `mensagem`, é na mais nova."""
        for texto in botoes:
            numero = mensagem or max(self.telegram.mensagens)
            botao = next(b for linha in self.telegram.mensagens[numero]["botoes"] for b in linha if texto in b["text"])
            toque = {"id": "1", "data": botao["callback_data"], "from": {"id": 7, "username": "ana"},
                     "message": {"chat": {"id": GRUPO}, "message_id": numero}}
            self.listener.handle_callback(self.config, self.tracker, {"minhaagencia": self.google}, self.bot, toque)

    def fechar(self):
        os.chdir(RAIZ)  # o programa entrou na pasta temporária, e o Windows não apaga a pasta onde se está
        shutil.rmtree(self.pasta, ignore_errors=True)

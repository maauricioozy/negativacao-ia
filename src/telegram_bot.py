"""
Módulo para envio de mensagens Telegram com botões inline.
Usa requests puro (sem lib python-telegram-bot).
"""
import json
import time
from datetime import datetime

import requests


TELEGRAM_API = "https://api.telegram.org/bot{token}/{method}"
LIMITE = 4000  # o Telegram aceita 4096 caracteres por mensagem

# O botão não leva o nome do cliente: o listener reconhece a análise pelo número da mensagem
BOTOES = [[
    {"text": "✅ Aprovar Todos", "callback_data": "approve_all"},
    {"text": "📝 Selecionar", "callback_data": "select"},
    {"text": "❌ Ignorar", "callback_data": "ignore"},
]]


class TelegramBot:
    """Envia mensagens com botões inline e processa callbacks"""

    def __init__(self, bot_token: str):
        self.token = bot_token
        # Session reutiliza conexão TCP/TLS (10x mais rápido)
        self.session = requests.Session()

    def _call(self, method: str, data: dict, timeout: int = 10, retries: int = 2) -> dict:
        """Faz chamada à API do Telegram com retry em rate limit"""
        url = TELEGRAM_API.format(token=self.token, method=method)
        for attempt in range(retries + 1):
            try:
                result = self.session.post(url, json=data, timeout=timeout).json()
            except requests.RequestException as e:
                # Só o tipo do erro: o texto completo traz o endereço, que contém o token do robô
                result = {'ok': False, 'description': type(e).__name__}
            if result.get('ok'):
                return result
            # Retry em rate limit (429)
            if result.get('error_code') == 429 and attempt < retries:
                retry_after = result.get('parameters', {}).get('retry_after', 5)
                print(f"[WARN] Telegram rate limit, aguardando {retry_after}s...")
                time.sleep(retry_after)
                continue
            print(f"[ERRO] Telegram {method}: {result.get('description', 'unknown')}")
            break
        return result

    def send_negation_message(self, chat_id: str, client_name: str, analysis: dict,
                              date_str: str, weekly: float, savings: dict) -> dict:
        """
        Envia mensagem formatada com sugestões de negativação + botões.
        Usa HTML, que aceita parênteses e pontos sem escape, ao contrário do MarkdownV2.

        Args:
            chat_id: ID do grupo Telegram
            client_name: Nome do cliente
            analysis: Dict com 'negativar' e 'duvida'
            date_str: Data da análise e período das buscas
            weekly: Gasto semanal que a lista NEGATIVAR bloqueia
            savings: Gasto já bloqueado, do TermTracker

        Returns:
            A mensagem com os botões, como o Telegram a registrou
        """
        neg_list, duvida_list = analysis['negativar'], analysis['duvida']

        lines = [
            f"🔍 <b>{_escape_html(client_name)}</b>: {_conta(len(neg_list) + len(duvida_list), 'termo', 'termos')} para você decidir",
            f"📅 {date_str}",
            "",
        ]

        numero = 0
        for titulo, terms in (("❌ <b>NEGATIVAR", neg_list), ("⚠️ <b>DÚVIDA", duvida_list)):
            if not terms:
                continue
            lines += [f"{titulo} ({len(terms)})</b>", ""]
            for term in terms:
                numero += 1
                padrao = ", padrão" if term['is_pattern'] else ""
                lines.append(
                    f"{numero}. <code>{_escape_html(term['term'])}</code> [{_tipo(term)}{padrao}]"
                    f" · {_reais(term['spend'])}"
                    f" · {_conta(term['conversions'], 'conversão', 'conversões')}"
                )
                if term.get('motivo'):
                    lines.append(f"   → <i>{_escape_html(term['motivo'])}</i>")
                lines.append("")

        if weekly > 0:
            lines += [f"💰 Gasto nos termos para negativar: {_por_semana(weekly)}", ""]

        if bloqueado := _ja_bloqueado(savings):
            lines += [bloqueado, ""]

        # Mensagem longa vai em partes, com os botões só na última
        *parts, last = _split_message(lines)
        for part_text in parts:
            self._call("sendMessage", {"chat_id": chat_id, "text": part_text, "parse_mode": "HTML"})
            time.sleep(0.3)  # Evita rate limit

        result = self._call("sendMessage", {
            "chat_id": chat_id,
            "text": last,
            "parse_mode": "HTML",
            "reply_markup": json.dumps({"inline_keyboard": BOTOES}),
        })
        if not result.get('ok'):
            raise RuntimeError(f"o Telegram não recebeu a mensagem ({result.get('description', 'sem motivo')})")
        return result['result']

    def send_failures(self, chat_id: str, failures: list):
        """Avisa quais análises falharam. Texto simples, para um sinal do motivo não quebrar a mensagem"""
        lines = ["⚠️ Estas análises não saíram hoje:", ""] + [f"• {nome}: {motivo[:300]}" for nome, motivo in failures]
        self._call("sendMessage", {"chat_id": chat_id, "text": "\n".join(lines)[:LIMITE]})

    def update_message_approved(self, chat_id: str, message_id: int, client_name: str,
                                username: str, terms: list, weekly: float, savings: dict):
        """Troca a mensagem pela lista do que foi negativado, com o gasto semanal bloqueado"""
        feito = _conta(len(terms), 'termo negativado', 'termos negativados')
        self._trocar_por_lista(chat_id, message_id, terms, [
            f"✅ <b>{_escape_html(client_name)}</b>",
            f"{feito} por @{_escape_html(username)}",
        ], [
            f"💰 Gasto bloqueado: {_por_semana(weekly)}" if weekly > 0 else "",
            _ja_bloqueado(savings),
        ])

    def update_message_ignored(self, chat_id: str, message_id: int, client_name: str,
                               username: str, terms: list, weekly: float):
        """Troca a mensagem pela lista das sugestões ignoradas"""
        feito = _conta(len(terms), 'sugestão ignorada', 'sugestões ignoradas')
        self._trocar_por_lista(chat_id, message_id, terms, [
            f"📋 <b>{_escape_html(client_name)}</b>",
            f"{feito} por @{_escape_html(username)}. Nada mudou na conta.",
        ], [f"💰 Gasto mantido: {_por_semana(weekly)}" if weekly > 0 else ""])

    def _trocar_por_lista(self, chat_id: str, message_id: int, terms: list, topo: list, fim: list):
        """Troca a mensagem pela lista do que foi decidido, sem botões. O que não cabe vira uma contagem."""
        itens = [
            f"{i}. <code>{_escape_html(t['term'])}</code>\n"
            f"    {_tipo(t)} · {_reais(t['spend'])} · {_conta(t['clicks'], 'clique', 'cliques')}"
            for i, t in enumerate(terms, 1)
        ]
        fim = [linha for linha in fim if linha]
        for cabem in range(len(itens), -1, -1):
            resto = [f"… e mais {len(itens) - cabem}"] if cabem < len(itens) else []
            text = "\n".join(topo + [""] + itens[:cabem] + resto + ([""] + fim if fim else []))
            if len(text) <= LIMITE:
                break
        self._call("editMessageText", {
            "chat_id": chat_id,
            "message_id": message_id,
            "text": text,
            "parse_mode": "HTML",
        })

    def show_selection_keyboard(self, chat_id: str, message_id: int, terms: list, selected: set):
        """
        Troca os botões da mensagem pelos termos clicáveis (toggle ☐/✅).

        Args:
            chat_id: ID do chat
            message_id: ID da mensagem com a análise
            terms: Lista de dicts com termos (negativar + duvida)
            selected: Set de índices selecionados (1-indexed)
        """
        keyboard = []
        for i, term in enumerate(terms, 1):
            label = f"{'✅' if i in selected else '☐'} {i}. {term['term']}"
            # Truncar label se muito longo
            if len(label) > 45:
                label = label[:42] + "..."
            keyboard.append([{"text": label, "callback_data": f"t:{i}"}])

        keyboard.append([
            {"text": f"✅ Confirmar ({len(selected)})" if selected else "✅ Confirmar", "callback_data": "done"},
            {"text": "↩️ Cancelar", "callback_data": "cancel"},
        ])
        self._set_keyboard(chat_id, message_id, keyboard)

    def restore_original_keyboard(self, chat_id: str, message_id: int):
        """Restaura os 3 botões originais (Aprovar/Selecionar/Ignorar)"""
        self._set_keyboard(chat_id, message_id, BOTOES)

    def _set_keyboard(self, chat_id: str, message_id: int, keyboard: list):
        self._call("editMessageReplyMarkup", {
            "chat_id": chat_id,
            "message_id": message_id,
            "reply_markup": json.dumps({"inline_keyboard": keyboard}),
        })

    def answer_callback(self, callback_query_id: str, text: str = "", alert: bool = False):
        """Responde ao callback query (remove loading do botão). Com alert, o aviso fica até a pessoa fechar"""
        self._call("answerCallbackQuery", {
            "callback_query_id": callback_query_id,
            "text": text[:200],
            "show_alert": alert,
        })

    def get_updates(self, offset: int = 0, timeout: int = 60) -> list:
        """Long polling para receber updates"""
        result = self._call("getUpdates", {
            "offset": offset,
            "timeout": timeout,
            "allowed_updates": ["callback_query"],
        }, timeout=timeout + 5)  # HTTP timeout > Telegram timeout
        if not result.get('ok'):
            time.sleep(5)  # Sem a pausa, um token errado vira um pedido atrás do outro, sem fim
        return result.get('result', [])

    def get_groups(self) -> dict:
        """Grupos onde o robô entrou ou recebeu mensagem nas últimas 24 horas: {número: nome}"""
        result = self._call("getUpdates", {"allowed_updates": ["message", "my_chat_member"]})
        chats = [(u.get('message') or u.get('my_chat_member') or {}).get('chat', {}) for u in result.get('result', [])]
        return {c['id']: c['title'] for c in chats if c.get('title')}

    def get_username(self) -> str:
        """Usuário do robô. Em grupo, o robô só recebe com certeza o comando que leva o nome dele"""
        return self._call("getMe", {}).get('result', {}).get('username', 'usuario_do_robo')


def _reais(valor: float) -> str:
    """1234.5 vira R$ 1.234,50"""
    return "R$ " + f"{valor:,.2f}".translate(str.maketrans(",.", ".,"))


def _conta(n: float, um: str, varios: str) -> str:
    return f"{n:g} ".replace(".", ",") + (um if n == 1 else varios)


def _por_semana(valor: float) -> str:
    return f"{_reais(valor)} por semana (cerca de {_reais(valor * 4.3)} por mês)"


def _tipo(term: dict) -> str:
    return 'exata' if term.get('match_type') == 'EXACT' else 'frase'


def _ja_bloqueado(savings: dict) -> str:
    """Soma do gasto semanal dos termos já negativados neste mês e desde o começo"""
    mes = savings['by_month'].get(datetime.now().strftime('%Y-%m'), 0)
    return f"📊 Já bloqueado: {_reais(mes)} neste mês · {_reais(savings['total'])} no total" if mes > 0 else ""


def _split_message(lines: list, max_chars: int = LIMITE) -> list:
    """
    Divide lista de linhas em partes que cabem no limite do Telegram.
    Respeita blocos lógicos (termo + motivo ficam juntos).
    Retorna lista de strings prontas para envio.
    """
    parts = []
    current = []
    current_len = 0

    # Agrupa linhas em blocos lógicos (termo numerado + sua linha de motivo)
    blocks = []
    block = []
    for line in lines:
        # Linha numerada (novo termo) fecha o bloco anterior
        if line and len(line) > 2 and line[0].isdigit() and '. ' in line[:5]:
            if block:
                blocks.append(block)
            block = [line]
        # Linha de motivo (→) ou linha vazia após termo pertence ao bloco
        elif block and (line.strip().startswith('→') or line == ''):
            block.append(line)
        else:
            # Cabeçalho ou outra linha: cada uma é seu próprio bloco
            if block:
                blocks.append(block)
                block = []
            blocks.append([line])
    if block:
        blocks.append(block)

    for block in blocks:
        block_text = "\n".join(block)
        block_len = len(block_text) + 1  # +1 pelo \n entre blocos

        # Se adicionar este bloco estoura, fecha a parte atual
        if current and current_len + block_len > max_chars:
            parts.append("\n".join(current))
            current = []
            current_len = 0

        current.extend(block)
        current_len += block_len

    if current:
        parts.append("\n".join(current))

    return parts if parts else ["\n".join(lines)]


def _escape_html(text: str) -> str:
    """Escapa caracteres especiais do HTML"""
    return text.replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;')

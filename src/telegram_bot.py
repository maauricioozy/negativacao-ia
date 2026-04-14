"""
Módulo para envio de mensagens Telegram com botões inline.
Usa requests puro (sem lib python-telegram-bot).
"""
import json
import time
import requests


TELEGRAM_API = "https://api.telegram.org/bot{token}/{method}"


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
            response = self.session.post(url, json=data, timeout=timeout)
            result = response.json()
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

    def send_negation_message(self, chat_id: str, client_name: str, client_slug: str,
                               analysis: dict, date_str: str, savings: dict = None) -> int:
        """
        Envia mensagem formatada com sugestões de negativação + botões.
        Usa HTML (mais estável que MarkdownV2 — sem problemas com parênteses/pontos).

        Args:
            chat_id: ID do grupo Telegram
            client_name: Nome do cliente
            client_slug: Slug para callback_data
            analysis: Dict com 'negativar' e 'duvida'
            date_str: Data da análise (DD/MM/YYYY)

        Returns:
            message_id da mensagem enviada
        """
        neg_list = analysis.get('negativar', [])
        duvida_list = analysis.get('duvida', [])

        total_termos = len(neg_list) + len(duvida_list)
        total_gasto = sum(t.get('spend', 0) for t in neg_list)

        lines = [
            f"🔍 <b>{_escape_html(client_name)}</b> — {total_termos} termos analisados",
            f"📅 {_escape_html(date_str)}",
            "",
        ]

        if neg_list:
            lines.append(f"❌ <b>NEGATIVAR ({len(neg_list)}):</b>")
            lines.append("")
            for i, term in enumerate(neg_list, 1):
                match_label = f"[{term.get('match_type', 'frase').lower()}]"
                spend = term.get('spend', 0)
                conv = term.get('conversions', 0)
                pattern_tag = " (PADRAO)" if term.get('is_pattern') else ""
                lines.append(
                    f"{i}. <code>{_escape_html(term['term'])}</code> {match_label}"
                    f" — R${spend:.2f} | {conv} conv{pattern_tag}"
                )
                if term.get('motivo'):
                    lines.append(f"   → <i>{_escape_html(term['motivo'])}</i>")
                lines.append("")

        if duvida_list:
            lines.append(f"⚠️ <b>DÚVIDA ({len(duvida_list)}):</b>")
            lines.append("")
            offset = len(neg_list)
            for i, term in enumerate(duvida_list, offset + 1):
                spend = term.get('spend', 0)
                conv = term.get('conversions', 0)
                lines.append(
                    f"{i}. <code>{_escape_html(term['term'])}</code>"
                    f" — R${spend:.2f} | {conv} conv"
                )
                if term.get('motivo'):
                    lines.append(f"   → <i>{_escape_html(term['motivo'])}</i>")
                lines.append("")

        if total_gasto > 0:
            lines.append(f"💰 Gasto nos termos sugeridos: R${total_gasto:.2f}/sem (~R${total_gasto * 4.3:.0f}/mês)")
            lines.append("")

        # Savings acumulado
        if savings and savings.get('total', 0) > 0:
            from datetime import datetime
            month_key = datetime.now().strftime('%Y-%m')
            month_savings = savings.get('by_month', {}).get(month_key, 0)
            if month_savings > 0:
                lines.append(f"📊 Savings acumulado: R${month_savings:.2f}/mês | R${savings['total']:.2f} total")
                lines.append("")

        text = "\n".join(lines)

        # Se mensagem muito longa, dividir em múltiplas mensagens (mantém motivo completo)
        if len(text) > 4000:
            parts = _split_message(lines)
            # Envia todas as partes antes dos botões (sem botões)
            for part_text in parts[:-1]:
                self._call("sendMessage", {
                    "chat_id": chat_id,
                    "text": part_text,
                    "parse_mode": "HTML",
                })
                time.sleep(0.3)  # Evita rate limit
            # Última parte será enviada abaixo com os botões
            text = parts[-1]

        # Botões inline
        callback_base = f"{client_slug}:{date_str}"
        keyboard = {
            "inline_keyboard": [
                [
                    {"text": "✅ Aprovar Todos", "callback_data": f"approve_all:{callback_base}"},
                    {"text": "📝 Selecionar", "callback_data": f"select:{callback_base}"},
                    {"text": "❌ Ignorar", "callback_data": f"ignore:{callback_base}"},
                ]
            ]
        }

        result = self._call("sendMessage", {
            "chat_id": chat_id,
            "text": text,
            "parse_mode": "HTML",
            "reply_markup": json.dumps(keyboard),
        })

        if result.get('ok'):
            msg_id = result['result']['message_id']
            print(f"[OK] Telegram enviado para {client_name} (msg_id={msg_id})")
            return msg_id

        print(f"[ERRO] Falha ao enviar Telegram para {client_name}")
        return 0

    def update_message_approved(self, chat_id: str, message_id: int,
                                 client_name: str, negated_terms: list,
                                 approved_by: str, savings: dict = None):
        """Atualiza mensagem após aprovação (remove botões, mostra lista com gasto)"""
        lines = [
            f"✅ <b>{_escape_html(client_name)}</b>",
            f"{len(negated_terms)} termos negativados por @{_escape_html(approved_by)}",
            "",
        ]

        total_spend = 0
        for i, t in enumerate(negated_terms, 1):
            if isinstance(t, str):
                lines.append(f"{i}. {_escape_html(t)}")
                continue

            term = t.get('term', '')
            match_type = t.get('match_type', 'PHRASE').lower()
            spend = t.get('spend', 0)
            clicks = t.get('clicks', 0)
            total_spend += spend

            # Match type legível
            mt_label = 'frase' if match_type == 'phrase' else 'exata'
            lines.append(f"{i}. <code>{_escape_html(term)}</code>")
            lines.append(f"    {mt_label} · R${spend:.2f} · {clicks} cliq")

        if total_spend > 0:
            lines.append("")
            lines.append(f"💰 Gasto bloqueado: R${total_spend:.2f}/sem (~R${total_spend * 4.3:.0f}/mês)")

        # Savings acumulado
        if savings and savings.get('total', 0) > 0:
            from datetime import datetime
            month_key = datetime.now().strftime('%Y-%m')
            month_savings = savings.get('by_month', {}).get(month_key, 0)
            if month_savings > 0:
                lines.append(f"📊 Savings: R${month_savings:.2f}/mês | R${savings['total']:.2f} total")

        text = "\n".join(lines)
        self._call("editMessageText", {
            "chat_id": chat_id,
            "message_id": message_id,
            "text": text,
            "parse_mode": "HTML",
        })

    def update_message_ignored(self, chat_id: str, message_id: int,
                                client_name: str, ignored_by: str,
                                ignored_terms: list = None):
        """Atualiza mensagem após ignorar (remove botões, lista termos no mesmo formato do approved)"""
        term_count = len(ignored_terms) if ignored_terms else 0
        lines = [
            f"📋 <b>{_escape_html(client_name)}</b>",
            f"{term_count} termos ignorados por @{_escape_html(ignored_by)}",
            "",
        ]

        if ignored_terms:
            total_spend = 0
            for i, t in enumerate(ignored_terms, 1):
                if isinstance(t, str):
                    lines.append(f"{i}. <code>{_escape_html(t)}</code>")
                    continue

                term = t.get('term', '')
                match_type = t.get('match_type', 'PHRASE').lower()
                spend = t.get('spend', 0)
                clicks = t.get('clicks', 0)
                total_spend += spend

                mt_label = 'frase' if match_type == 'phrase' else 'exata'
                lines.append(f"{i}. <code>{_escape_html(term)}</code>")
                lines.append(f"    {mt_label} · R${spend:.2f} · {clicks} cliq")

            if total_spend > 0:
                lines.append("")
                lines.append(f"💰 Gasto mantido: R${total_spend:.2f}/semana")

        text = "\n".join(lines)
        self._call("editMessageText", {
            "chat_id": chat_id,
            "message_id": message_id,
            "text": text,
            "parse_mode": "HTML",
        })

    def show_selection_keyboard(self, chat_id: str, message_id: int,
                                client_slug: str, terms: list,
                                selected: set, date_str: str = ""):
        """
        Mostra teclado inline com termos clicáveis (toggle ☐/✅).
        Substitui os botões originais da mensagem.

        Args:
            chat_id: ID do chat
            message_id: ID da mensagem original (com análise)
            client_slug: Slug do cliente para callback_data
            terms: Lista de dicts com termos (negativar + duvida)
            selected: Set de índices selecionados (1-indexed)
            date_str: Data para callback de cancelamento
        """
        keyboard = []
        for i, term in enumerate(terms, 1):
            prefix = "✅" if i in selected else "☐"
            label = f"{prefix} {i}. {term['term']}"
            # Truncar label se muito longo
            if len(label) > 45:
                label = label[:42] + "..."
            keyboard.append([{
                "text": label,
                "callback_data": f"t:{client_slug}:{i}",
            }])

        # Botão confirmar + cancelar
        count = len(selected)
        confirm_text = f"✅ Confirmar ({count})" if count > 0 else "✅ Confirmar"
        keyboard.append([
            {"text": confirm_text, "callback_data": f"done:{client_slug}"},
            {"text": "↩️ Cancelar", "callback_data": f"cancel:{client_slug}:{date_str}"},
        ])

        self._call("editMessageReplyMarkup", {
            "chat_id": chat_id,
            "message_id": message_id,
            "reply_markup": json.dumps({"inline_keyboard": keyboard}),
        })

    def restore_original_keyboard(self, chat_id: str, message_id: int,
                                   client_slug: str, date_str: str):
        """Restaura os 3 botões originais (Aprovar/Selecionar/Ignorar)"""
        callback_base = f"{client_slug}:{date_str}"
        keyboard = {
            "inline_keyboard": [
                [
                    {"text": "✅ Aprovar Todos", "callback_data": f"approve_all:{callback_base}"},
                    {"text": "📝 Selecionar", "callback_data": f"select:{callback_base}"},
                    {"text": "❌ Ignorar", "callback_data": f"ignore:{callback_base}"},
                ]
            ]
        }
        self._call("editMessageReplyMarkup", {
            "chat_id": chat_id,
            "message_id": message_id,
            "reply_markup": json.dumps(keyboard),
        })

    def answer_callback(self, callback_query_id: str, text: str = ""):
        """Responde ao callback query (remove loading do botão)"""
        self._call("answerCallbackQuery", {
            "callback_query_id": callback_query_id,
            "text": text,
        })

    def get_updates(self, offset: int = 0, timeout: int = 60) -> list:
        """Long polling para receber updates"""
        result = self._call("getUpdates", {
            "offset": offset,
            "timeout": timeout,
            "allowed_updates": ["callback_query"],
        }, timeout=timeout + 5)  # HTTP timeout > Telegram timeout
        return result.get('result', [])


def _split_message(lines: list, max_chars: int = 4000) -> list:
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
        # Linha numerada (novo termo) — fecha bloco anterior
        if line and len(line) > 2 and line[0].isdigit() and '. ' in line[:5]:
            if block:
                blocks.append(block)
            block = [line]
        # Linha de motivo (→) ou linha vazia após termo — pertence ao bloco
        elif block and (line.strip().startswith('→') or line.strip().startswith('→') or line == ''):
            block.append(line)
        else:
            # Cabeçalho ou outra linha — cada uma é seu próprio bloco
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

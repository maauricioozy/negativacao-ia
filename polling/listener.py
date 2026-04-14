"""
Long Polling Listener para callbacks do Telegram.
Roda 24/7 no servidor Contabo (212.56.34.107).

Escuta cliques nos botões:
- Aprovar Todos → aplica negativos via Google Ads API
- Selecionar → mostra termos como botões clicáveis (toggle ☐/✅)
- Ignorar → marca termos como bons
"""
import json
import os
import sys
import time
import threading

# Adicionar raiz do projeto ao path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import yaml
from dotenv import load_dotenv

from src.google_ads_client import GoogleAdsNegation
from src.term_tracker import TermTracker
from src.telegram_bot import TelegramBot


# Estado de seleção pendente: {chat_id: {user_id: {..., selected: set()}}}
SELECTION_STATE = {}
_SELECTION_STATE_FILE = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
    'termos_processados', '_selection_state.json'
)


def _load_selection_state():
    """Carrega estado de seleção do disco"""
    global SELECTION_STATE
    if os.path.exists(_SELECTION_STATE_FILE):
        try:
            with open(_SELECTION_STATE_FILE, 'r', encoding='utf-8') as f:
                raw = json.load(f)
            # Converter listas de selected de volta para sets e user_ids para int
            SELECTION_STATE = {}
            for chat_id, users in raw.items():
                SELECTION_STATE[chat_id] = {}
                for user_id, state in users.items():
                    state['selected'] = set(state.get('selected', []))
                    try:
                        SELECTION_STATE[chat_id][int(user_id)] = state
                    except (ValueError, TypeError):
                        SELECTION_STATE[chat_id][user_id] = state
        except Exception:
            SELECTION_STATE = {}


def _save_selection_state():
    """Salva estado de seleção em disco"""
    try:
        # Converter sets para listas para JSON
        serializable = {}
        for chat_id, users in SELECTION_STATE.items():
            serializable[chat_id] = {}
            for user_id, state in users.items():
                s = dict(state)
                s['selected'] = list(state.get('selected', set()))
                serializable[chat_id][user_id] = s
        os.makedirs(os.path.dirname(_SELECTION_STATE_FILE), exist_ok=True)
        with open(_SELECTION_STATE_FILE, 'w', encoding='utf-8') as f:
            json.dump(serializable, f, ensure_ascii=False, indent=2)
    except Exception as e:
        print(f"[AVISO] Erro ao salvar selection state: {e}")


def load_config():
    """Carrega configuração"""
    config_path = os.path.join(os.path.dirname(os.path.dirname(__file__)), 'config.yaml')
    with open(config_path, 'r', encoding='utf-8') as f:
        return yaml.safe_load(f)


def find_client_by_slug(config, slug):
    """Encontra cliente pelo slug no callback_data"""
    for c in config['clientes']:
        client_slug = c['nome'].lower().replace(' ', '-').replace('|', '').replace('.', '')[:40]
        if client_slug == slug:
            return c
    return None


def handle_approve_all(config, tracker, ads_clients, bot, callback_query):
    """Processa 'Aprovar Todos' — aplica todos os negativos sugeridos"""
    data = callback_query['data']
    parts = data.split(':')
    # approve_all:client-slug:DD/MM/YYYY
    if len(parts) < 3:
        return

    client_slug = parts[1]
    user = callback_query['from']
    username = user.get('username', user.get('first_name', 'desconhecido'))
    chat_id = str(callback_query['message']['chat']['id'])
    message_id = callback_query['message']['message_id']

    # Encontrar cliente
    client = find_client_by_slug(config, client_slug)
    if not client:
        bot.answer_callback(callback_query['id'], "Cliente não encontrado")
        return

    # Carregar pendentes
    pending = tracker.get_pending(client['nome'])
    if not pending:
        bot.answer_callback(callback_query['id'], "Nenhuma análise pendente")
        return

    analysis = pending.get('analysis', {})
    neg_list = analysis.get('negativar', [])

    if not neg_list:
        bot.answer_callback(callback_query['id'], "Nenhum termo para negativar")
        return

    # Aplicar negativos via Google Ads API (em todas as campanhas de cada termo)
    ads = ads_clients.get(client['agencia'])
    if ads:
        negatives_to_apply = [{
            'term': t['term'],
            'match_type': t.get('match_type', 'PHRASE'),
            'campaign_id': t.get('campaign_id', 0),
            'campaigns': t.get('campaigns', []),
        } for t in neg_list if t.get('campaign_id') or t.get('campaigns')]

        if negatives_to_apply:
            result = ads.apply_negatives(client['google_customer_id'], negatives_to_apply)
            success_count = result['success']
        else:
            success_count = 0
    else:
        success_count = 0

    # Registrar no tracker
    terms_to_keep = [t['term'] for t in analysis.get('manter', [])]
    terms_to_keep += [t['term'] for t in analysis.get('duvida', [])]
    tracker.approve_terms(client['nome'], neg_list, terms_to_keep, username)

    # Registrar savings (gasto semanal bloqueado)
    waste = sum(t.get('spend', 0) for t in neg_list)
    if waste > 0:
        tracker.record_savings(client['nome'], waste)
    savings = tracker.get_savings(client['nome'])

    bot.answer_callback(callback_query['id'], f"✅ {len(neg_list)} termos negativados!")
    bot.update_message_approved(chat_id, message_id, client['nome'], neg_list, username, savings)

    print(f"[OK] {client['nome']}: {len(neg_list)} negativados por @{username} (waste: R${waste:.2f})")


def handle_select(config, tracker, bot, callback_query):
    """Processa 'Selecionar' — mostra termos como botões clicáveis"""
    data = callback_query['data']
    parts = data.split(':')
    if len(parts) < 3:
        return

    client_slug = parts[1]
    date_str = parts[2] if len(parts) > 2 else ""
    chat_id = str(callback_query['message']['chat']['id'])
    message_id = callback_query['message']['message_id']
    user_id = callback_query['from']['id']

    # Buscar termos pendentes
    client = find_client_by_slug(config, client_slug)
    if not client:
        bot.answer_callback(callback_query['id'], "Cliente não encontrado")
        return

    pending = tracker.get_pending(client['nome'])
    if not pending:
        bot.answer_callback(callback_query['id'], "Nenhuma análise pendente")
        return

    analysis = pending.get('analysis', {})
    all_terms = analysis.get('negativar', []) + analysis.get('duvida', [])

    if not all_terms:
        bot.answer_callback(callback_query['id'], "Nenhum termo para selecionar")
        return

    # Salvar estado de seleção (com set de índices selecionados)
    if chat_id not in SELECTION_STATE:
        SELECTION_STATE[chat_id] = {}
    SELECTION_STATE[chat_id][user_id] = {
        'client_slug': client_slug,
        'message_id': message_id,
        'date_str': date_str,
        'selected': set(),
    }
    _save_selection_state()

    # Responder callback PRIMEIRO (remove spinner instantaneamente)
    bot.answer_callback(callback_query['id'], "Clique nos termos para selecionar")
    # Depois atualizar teclado
    bot.show_selection_keyboard(chat_id, message_id, client_slug, all_terms, set(), date_str)


def handle_toggle(config, tracker, bot, callback_query):
    """Processa toggle de um termo (☐ ↔ ✅)"""
    data = callback_query['data']
    parts = data.split(':')
    # t:client-slug:N
    if len(parts) < 3:
        return

    client_slug = parts[1]
    term_num = int(parts[2])
    chat_id = str(callback_query['message']['chat']['id'])
    message_id = callback_query['message']['message_id']
    user_id = callback_query['from']['id']

    # Verificar estado
    if chat_id not in SELECTION_STATE or user_id not in SELECTION_STATE[chat_id]:
        bot.answer_callback(callback_query['id'], "Sessão expirada. Clique 'Selecionar' de novo.")
        return

    state = SELECTION_STATE[chat_id][user_id]
    selected = state['selected']

    # Toggle
    if term_num in selected:
        selected.discard(term_num)
    else:
        selected.add(term_num)
    _save_selection_state()

    # Buscar termos para reconstruir teclado
    client = find_client_by_slug(config, client_slug)
    if not client:
        bot.answer_callback(callback_query['id'], "Erro")
        return

    pending = tracker.get_pending(client['nome'])
    if not pending:
        bot.answer_callback(callback_query['id'], "Erro")
        return

    analysis = pending.get('analysis', {})
    all_terms = analysis.get('negativar', []) + analysis.get('duvida', [])

    # Responder callback PRIMEIRO (feedback instantâneo)
    bot.answer_callback(callback_query['id'], f"{len(selected)} selecionado(s)")
    # Depois atualizar teclado
    bot.show_selection_keyboard(chat_id, message_id, client_slug, all_terms, selected, state.get('date_str', ''))


def handle_done(config, tracker, ads_clients, bot, callback_query):
    """Processa confirmação da seleção — aplica negativos selecionados"""
    data = callback_query['data']
    parts = data.split(':')
    # done:client-slug
    if len(parts) < 2:
        return

    client_slug = parts[1]
    chat_id = str(callback_query['message']['chat']['id'])
    message_id = callback_query['message']['message_id']
    user_id = callback_query['from']['id']
    user = callback_query['from']
    username = user.get('username', user.get('first_name', 'desconhecido'))

    # Verificar estado
    if chat_id not in SELECTION_STATE or user_id not in SELECTION_STATE[chat_id]:
        bot.answer_callback(callback_query['id'], "Sessão expirada")
        return

    state = SELECTION_STATE[chat_id].pop(user_id)
    _save_selection_state()
    selected = state['selected']

    if not selected:
        bot.answer_callback(callback_query['id'], "Nenhum termo selecionado!")
        # Restaurar estado para continuar selecionando
        if chat_id not in SELECTION_STATE:
            SELECTION_STATE[chat_id] = {}
        SELECTION_STATE[chat_id][user_id] = state
        _save_selection_state()
        return

    # Buscar dados
    client = find_client_by_slug(config, client_slug)
    if not client:
        bot.answer_callback(callback_query['id'], "Cliente não encontrado")
        return

    pending = tracker.get_pending(client['nome'])
    if not pending:
        bot.answer_callback(callback_query['id'], "Nenhuma análise pendente")
        return

    analysis = pending.get('analysis', {})
    neg_list = analysis.get('negativar', [])
    duvida_list = analysis.get('duvida', [])
    all_suggestable = neg_list + duvida_list

    # Separar selecionados e mantidos
    selected_terms = []
    kept_terms = []
    for i, term in enumerate(all_suggestable, 1):
        if i in selected:
            selected_terms.append(term)
        else:
            kept_terms.append(term['term'])

    for t in analysis.get('manter', []):
        kept_terms.append(t['term'])

    # Aplicar negativos via Google Ads API (em todas as campanhas de cada termo)
    ads = ads_clients.get(client['agencia'])
    if ads and selected_terms:
        negatives_to_apply = [{
            'term': t['term'],
            'match_type': t.get('match_type', 'PHRASE'),
            'campaign_id': t.get('campaign_id', 0),
            'campaigns': t.get('campaigns', []),
        } for t in selected_terms if t.get('campaign_id') or t.get('campaigns')]

        if negatives_to_apply:
            ads.apply_negatives(client['google_customer_id'], negatives_to_apply)

    # Registrar no tracker
    tracker.approve_terms(client['nome'], selected_terms, kept_terms, username)

    # Registrar savings
    waste = sum(t.get('spend', 0) for t in selected_terms)
    if waste > 0:
        tracker.record_savings(client['nome'], waste)
    savings = tracker.get_savings(client['nome'])

    bot.answer_callback(callback_query['id'], f"✅ {len(selected_terms)} termos negativados!")
    bot.update_message_approved(chat_id, message_id, client['nome'], selected_terms, username, savings)

    print(f"[OK] {client['nome']}: {len(selected_terms)} selecionados por @{username} (waste: R${waste:.2f})")


def handle_cancel(config, tracker, bot, callback_query):
    """Cancela seleção e restaura botões originais"""
    data = callback_query['data']
    parts = data.split(':')
    # cancel:client-slug:DD/MM/YYYY
    if len(parts) < 2:
        return

    client_slug = parts[1]
    date_str = parts[2] if len(parts) > 2 else ""
    chat_id = str(callback_query['message']['chat']['id'])
    message_id = callback_query['message']['message_id']
    user_id = callback_query['from']['id']

    # Limpar estado
    if chat_id in SELECTION_STATE and user_id in SELECTION_STATE[chat_id]:
        SELECTION_STATE[chat_id].pop(user_id)
        _save_selection_state()

    bot.answer_callback(callback_query['id'], "Seleção cancelada")
    bot.restore_original_keyboard(chat_id, message_id, client_slug, date_str)


def handle_ignore(config, tracker, bot, callback_query):
    """Processa 'Ignorar' — marca todos como bons"""
    data = callback_query['data']
    parts = data.split(':')
    if len(parts) < 3:
        return

    client_slug = parts[1]
    user = callback_query['from']
    username = user.get('username', user.get('first_name', 'desconhecido'))
    chat_id = str(callback_query['message']['chat']['id'])
    message_id = callback_query['message']['message_id']

    client = find_client_by_slug(config, client_slug)
    if not client:
        bot.answer_callback(callback_query['id'], "Cliente não encontrado")
        return

    pending = tracker.get_pending(client['nome'])
    if not pending:
        bot.answer_callback(callback_query['id'], "Nenhuma análise pendente")
        return

    analysis = pending.get('analysis', {})
    all_terms = []
    all_term_dicts = []
    for category in ['negativar', 'duvida', 'manter']:
        for t in analysis.get(category, []):
            all_terms.append(t['term'])
            all_term_dicts.append(t)

    bot.answer_callback(callback_query['id'], "⏭️ Termos ignorados")
    tracker.ignore_all(client['nome'], all_terms, username)
    bot.update_message_ignored(chat_id, message_id, client['nome'], username, all_term_dicts)

    print(f"[OK] {client['nome']}: todos ignorados por @{username}")



def poll_bot(agencia, bot, config, tracker, ads_clients):
    """Thread dedicada para polling de um bot. Processa callbacks instantaneamente."""
    print(f"[INFO] Thread {agencia} iniciada — aguardando callbacks...")

    # Buscar offset atual (pular updates antigos)
    try:
        old_updates = bot.get_updates(offset=0, timeout=1)
        if old_updates:
            offset = old_updates[-1]['update_id'] + 1
            print(f"[INFO] {agencia}: pulando {len(old_updates)} updates antigos")
        else:
            offset = 0
    except Exception:
        offset = 0

    while True:
        try:
            updates = bot.get_updates(offset=offset, timeout=30)

            for update in updates:
                update_id = update['update_id']
                offset = update_id + 1

                if 'callback_query' not in update:
                    continue

                cq = update['callback_query']
                data = cq.get('data', '')

                try:
                    if data.startswith('approve_all:'):
                        handle_approve_all(config, tracker, ads_clients, bot, cq)
                    elif data.startswith('select:'):
                        handle_select(config, tracker, bot, cq)
                    elif data.startswith('ignore:'):
                        handle_ignore(config, tracker, bot, cq)
                    elif data.startswith('t:'):
                        handle_toggle(config, tracker, bot, cq)
                    elif data.startswith('done:'):
                        handle_done(config, tracker, ads_clients, bot, cq)
                    elif data.startswith('cancel:'):
                        handle_cancel(config, tracker, bot, cq)
                except Exception as e:
                    print(f"[ERRO] {agencia} handler: {e}")
                    bot.answer_callback(cq['id'], "Erro interno")

        except Exception as e:
            print(f"[ERRO] Polling {agencia}: {e}")
            time.sleep(1)


def main():
    load_dotenv(os.path.join(os.path.dirname(os.path.dirname(__file__)), '.env'))

    config = load_config()
    tracker = TermTracker(os.path.join(os.path.dirname(os.path.dirname(__file__)), 'termos_processados'))

    # Restaurar estado de seleção (sobrevive a restarts)
    _load_selection_state()
    if SELECTION_STATE:
        print(f"[INFO] Estado de seleção restaurado ({sum(len(u) for u in SELECTION_STATE.values())} sessões ativas)")

    # Inicializar Google Ads clients
    ads_clients = {}
    for agencia in ['contentdoc', 'ethos']:
        ads_config = config['google_ads'][agencia]
        config_file = os.path.join(os.path.dirname(os.path.dirname(__file__)), ads_config['config_file'])
        try:
            ads_clients[agencia] = GoogleAdsNegation(config_file)
        except Exception as e:
            print(f"[AVISO] Google Ads {agencia} não inicializado: {e}")

    # Inicializar e startar threads por bot
    threads = []
    for agencia in ['contentdoc', 'ethos']:
        tg_config = config['telegram'][agencia]
        bot_token = os.getenv(tg_config['bot_token_env'])
        if not bot_token:
            print(f"[AVISO] Token não encontrado para {agencia}")
            continue

        bot = TelegramBot(bot_token)
        t = threading.Thread(
            target=poll_bot,
            args=(agencia, bot, config, tracker, ads_clients),
            daemon=True,
            name=f"poll-{agencia}",
        )
        t.start()
        threads.append(t)

    if not threads:
        print("[ERRO] Nenhum bot Telegram configurado")
        sys.exit(1)

    print(f"[INFO] Listener iniciado com {len(threads)} bots (threads paralelas)")

    # Manter main thread viva
    try:
        while True:
            time.sleep(60)
    except KeyboardInterrupt:
        print("\n[INFO] Listener encerrado")


if __name__ == '__main__':
    main()

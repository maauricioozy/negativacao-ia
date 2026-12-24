"""
Long Polling Listener para callbacks do Telegram.
Roda 24/7 no seu servidor.

Escuta cliques nos botões:
- Aprovar Todos → aplica a lista NEGATIVAR via Google Ads API
- Selecionar → mostra termos como botões clicáveis (toggle ☐/✅)
- Ignorar → registra as sugestões como recusadas

Um termo só é registrado como negativado depois que o Google confirma.
"""
import json
import os
import sys
import time
import threading

# Adicionar raiz do projeto ao path
RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RAIZ)

import yaml
from dotenv import load_dotenv

from src.google_ads_client import GoogleAdsNegation
from src.ngram_analyzer import weekly_spend
from src.term_tracker import TermTracker
from src.telegram_bot import TelegramBot


# Termos marcados em cada mensagem: {"chat:mensagem": {1, 3}}. Uma mensagem não mexe na seleção da outra
SELECTION = {}
_SELECTION_FILE = os.path.join(RAIZ, 'termos_processados', '_selection_state.json')


def _load_selection():
    """Carrega a seleção do disco, para sobreviver a um reinício"""
    try:
        with open(_SELECTION_FILE, 'r', encoding='utf-8') as f:
            SELECTION.update({k: set(v) for k, v in json.load(f).items() if isinstance(v, list)})
    except (OSError, ValueError):
        pass


def _save_selection():
    """Salva a seleção em disco"""
    try:
        with open(_SELECTION_FILE, 'w', encoding='utf-8') as f:
            json.dump({k: sorted(v) for k, v in list(SELECTION.items())}, f)
    except OSError as e:
        print(f"[AVISO] Erro ao salvar a seleção: {e}")


def load_config():
    """Carrega configuração"""
    with open(os.path.join(RAIZ, 'config.yaml'), 'r', encoding='utf-8') as f:
        return yaml.safe_load(f)


def find_analysis(config, tracker, chat_id, message_id):
    """
    Cliente e análise da mensagem clicada.

    Uma análise nova aposenta a mensagem anterior do mesmo cliente. Sem isso, o clique na antiga
    aplicaria a lista nova, que a pessoa não está vendo.
    """
    for client in config['clientes']:
        pending = tracker.get_pending(client['nome'])
        if pending and (str(pending['chat_id']), pending['message_id']) == (chat_id, message_id):
            return client, pending
    return None, None


def negate(ads_clients, client, terms):
    """Aplica os termos em todas as campanhas onde apareceram. Devolve o motivo da falha, ou '' se deu certo."""
    ads = ads_clients.get(client['agencia'])
    if not ads:
        return "a conta do Google Ads não está conectada"
    result = ads.apply_negatives(client['google_customer_id'], terms)
    if result['errors']:
        return f"o Google recusou {result['errors'][0]}"
    return "" if result['success'] else "não encontrei a campanha destes termos"


def handle_callback(config, tracker, ads_clients, bot, cq):
    """Leva cada clique para a ação do botão"""
    action, _, detail = cq['data'].partition(':')
    username = cq['from'].get('username') or cq['from'].get('first_name', 'desconhecido')
    chat_id, message_id = str(cq['message']['chat']['id']), cq['message']['message_id']

    client, pending = find_analysis(config, tracker, chat_id, message_id)
    if not client:
        bot.answer_callback(cq['id'], "Esta análise já foi decidida ou deu lugar a uma mais nova.", alert=True)
        return

    key = f"{chat_id}:{message_id}"
    analysis = pending['analysis']
    to_negate = analysis.get('negativar', [])
    suggested = to_negate + analysis.get('duvida', [])
    searches, days = pending['terms_data'], config['analise']['dias_lookback']
    name = client['nome']

    # Responder o clique vem sempre antes de mudar a mensagem: é o que tira o relógio do botão
    if action == 'select':
        SELECTION[key] = set()
        bot.answer_callback(cq['id'], "Toque nos termos para selecionar")
    elif action == 't':
        SELECTION[key] = SELECTION.get(key, set()) ^ {int(detail.rsplit(':', 1)[-1])}
        bot.answer_callback(cq['id'], f"{len(SELECTION[key])} selecionado(s)")
    if action in ('select', 't'):
        _save_selection()
        bot.show_selection_keyboard(chat_id, message_id, suggested, SELECTION[key])
        return

    if action == 'cancel':
        bot.answer_callback(cq['id'], "Seleção cancelada")
        bot.restore_original_keyboard(chat_id, message_id)

    elif action == 'ignore':
        bot.answer_callback(cq['id'], "⏭️ Sugestões ignoradas")
        tracker.approve_terms(name, [], [], username, rejected=suggested)
        bot.update_message_ignored(chat_id, message_id, name, username, suggested, weekly_spend(suggested, searches, days))
        print(f"[OK] {name}: {len(suggested)} sugestões ignoradas por @{username}")

    elif action in ('approve_all', 'done'):
        if action == 'approve_all':
            # Dúvida não é recusa: o termo fica como está e não volta a ser perguntado
            chosen, kept, refused = to_negate, [t['term'] for t in analysis.get('duvida', [])], []
        else:
            marked = SELECTION.get(key, set())
            chosen, kept = [t for i, t in enumerate(suggested, 1) if i in marked], []
            refused = [t for i, t in enumerate(suggested, 1) if i not in marked]
        if not chosen:
            bot.answer_callback(cq['id'], "Nenhum termo para negativar" if action == 'approve_all' else "Nenhum termo selecionado")
            return

        if reason := negate(ads_clients, client, chosen):
            # A análise continua pendente e os botões continuam na mensagem, para tentar de novo
            bot.answer_callback(cq['id'], f"Nada foi negativado: {reason}", alert=True)
            print(f"[ERRO] {name}: nada foi negativado, {reason}")
            return

        weekly = weekly_spend(chosen, searches, days)
        tracker.approve_terms(name, chosen, kept, username, rejected=refused)
        tracker.record_savings(name, weekly)
        bot.answer_callback(cq['id'], f"✅ Termos negativados: {len(chosen)}")
        bot.update_message_approved(chat_id, message_id, name, username, chosen, weekly, tracker.get_savings(name))
        print(f"[OK] {name}: {len(chosen)} negativados por @{username} (R$ {weekly:.2f} por semana)")

    SELECTION.pop(key, None)
    _save_selection()


def poll_bot(agencia, bot, tracker, ads_clients):
    """Thread dedicada para polling de um bot. Processa callbacks instantaneamente."""
    print(f"[INFO] Thread {agencia} iniciada, aguardando callbacks...")

    # Buscar offset atual (pular updates antigos)
    old_updates = bot.get_updates(offset=0, timeout=1)
    offset = old_updates[-1]['update_id'] + 1 if old_updates else 0
    if old_updates:
        print(f"[INFO] {agencia}: pulando {len(old_updates)} updates antigos")

    while True:
        for update in bot.get_updates(offset=offset, timeout=30):
            offset = update['update_id'] + 1
            if 'callback_query' not in update:
                continue
            try:
                # A configuração é lida a cada clique: cliente novo funciona sem reiniciar o listener
                handle_callback(load_config(), tracker, ads_clients, bot, update['callback_query'])
            except Exception as e:
                print(f"[ERRO] {agencia} handler: {type(e).__name__}: {e}")
                bot.answer_callback(update['callback_query']['id'], "Erro interno")


def main():
    os.chdir(RAIZ)  # o caminho da chave, no arquivo do Google Ads, parte da pasta do projeto
    load_dotenv('.env')

    config = load_config()
    tracker = TermTracker(os.path.join(RAIZ, 'termos_processados'))

    # Restaurar seleção (sobrevive a restarts)
    _load_selection()

    # Inicializar Google Ads clients
    ads_clients = {}
    for agencia in config['google_ads']:
        try:
            ads_clients[agencia] = GoogleAdsNegation(os.path.join(RAIZ, config['google_ads'][agencia]['config_file']))
        except Exception as e:
            print(f"[AVISO] Google Ads {agencia} não inicializado: {e}")

    # Inicializar e startar threads por bot
    threads = []
    for agencia in config['telegram']:
        bot_token = os.getenv(config['telegram'][agencia]['bot_token_env'])
        if not bot_token:
            print(f"[AVISO] Token não encontrado para {agencia}")
            continue

        t = threading.Thread(
            target=poll_bot,
            args=(agencia, TelegramBot(bot_token), tracker, ads_clients),
            daemon=True,
            name=f"poll-{agencia}",
        )
        t.start()
        threads.append(t)

    if not threads:
        print("[ERRO] Nenhum bot Telegram configurado")
        sys.exit(1)

    print(f"[INFO] Listener iniciado com {len(threads)} bots (threads paralelas)")

    # Manter main thread viva. Se uma thread cair, sair com erro: o Docker liga o listener de novo
    try:
        while all(t.is_alive() for t in threads):
            time.sleep(5)
    except KeyboardInterrupt:
        print("\n[INFO] Listener encerrado")
        return
    print("[ERRO] Um dos robôs parou de escutar")
    sys.exit(1)


if __name__ == '__main__':
    main()

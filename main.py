"""
Automação de Negativação de Termos de Pesquisa
Script principal: roda uma vez por dia, de segunda a sexta, pelo agendador do seu servidor.

Fluxo:
1. Lê config.yaml e filtra clientes do dia da semana atual
2. Para cada cliente:
   a. Puxa search terms dos últimos N dias
   b. Filtra termos já processados
   c. Lê contexto do Drive (Zoom + WhatsApp)
   d. Envia para IA analisar
   e. Confere as sugestões com os números da conta
   f. Envia sugestões no Telegram com botões
3. Se a análise de um cliente falhar, segue com os outros e avisa no Telegram
"""
import os
import sys
import time
from datetime import datetime, timedelta
from types import SimpleNamespace

import yaml
from dotenv import load_dotenv

from src.google_ads_client import GoogleAdsNegation
from src.term_tracker import TermTracker
from src.context_builder import ContextBuilder
from src.ai_analyzer import AIAnalyzer, review
from src.telegram_bot import TelegramBot
from src.ngram_analyzer import analyze_ngrams, format_for_prompt, weekly_spend

RAIZ = os.path.dirname(os.path.abspath(__file__))


def _env(nome):
    valor = os.getenv(nome)
    if not valor:
        raise RuntimeError(f"falta {nome} no .env")
    return valor


def open_bot(config, agencia):
    """Robô do Telegram de uma agência e o grupo onde ele escreve"""
    tg = config['telegram'][agencia]
    return TelegramBot(_env(tg['bot_token_env'])), tg['chat_id']


def show_groups(config):
    """Mostra o número de cada grupo do Telegram, para preencher o chat_id"""
    for agencia in config['telegram']:
        bot, _ = open_bot(config, agencia)
        grupos = bot.get_groups()
        for chat_id, nome in grupos.items():
            print(f'{agencia}: "{chat_id}"  {nome}')
        if not grupos:
            print(f"{agencia}: nenhum grupo encontrado. Mande /start@{bot.get_username()} no grupo e rode de novo.")


def connect(config, agencia):
    """Abre os serviços de uma agência. Tudo é conferido aqui, antes de gastar com a IA"""
    analise = config['analise']
    # Drive é opcional: sem a seção, a análise roda sem reuniões e conversas
    drive = (config.get('drive') or {}).get(agencia)
    bot, chat_id = open_bot(config, agencia)
    return SimpleNamespace(
        bot=bot,
        chat_id=chat_id,
        ai=AIAnalyzer(
            api_key=_env(f'ANTHROPIC_API_KEY_{agencia.upper()}'),
            model=analise['modelo_ia'],
            max_tokens=analise.get('max_tokens_resposta', 16000),
            effort=analise.get('esforco_ia'),
        ),
        ads=GoogleAdsNegation(os.path.join(RAIZ, config['google_ads'][agencia]['config_file'])),
        drive=ContextBuilder(os.path.join(RAIZ, drive['credentials_file'])) if drive else None,
    )


def aggregate(rows):
    """Junta as linhas do mesmo termo em campanhas diferentes: soma as métricas e lista as campanhas"""
    terms = {}
    for row in rows:
        term = terms.setdefault(row['term'].lower(), {
            'term': row['term'], 'campaign': row['campaign'],
            'spend': 0, 'clicks': 0, 'conversions': 0, 'campaigns': [],
        })
        for metric in ('spend', 'clicks', 'conversions'):
            term[metric] += row[metric]
        campaign = {'id': row['campaign_id'], 'name': row['campaign']}
        if campaign not in term['campaigns']:
            term['campaigns'].append(campaign)
    return list(terms.values())


def analyze_client(cliente, config, services, tracker, hoje):
    """Analisa os termos novos de um cliente. Devolve True se mandou sugestões no Telegram"""
    nome, customer_id = cliente['nome'], cliente['google_customer_id']
    dias = config['analise']['dias_lookback']

    # 1. Buscar os termos do período, os negativos que já existem e as palavras-chave pagas
    date_start = (hoje - timedelta(days=dias)).strftime('%Y-%m-%d')
    date_end = (hoje - timedelta(days=1)).strftime('%Y-%m-%d')  # até ontem
    print(f"  Buscando termos de {date_start} a {date_end}...")
    rows = services.ads.get_search_terms(customer_id, date_start, date_end)
    existing_negatives = services.ads.get_existing_negatives(customer_id)
    positive_keywords = services.ads.get_positive_keywords(customer_id)
    searches = aggregate(rows)
    print(f"  {len(searches)} termos, {len(existing_negatives)} negativos existentes, {len(positive_keywords)} keywords positivas")

    # 2. Filtrar termos já processados
    new_terms = aggregate(tracker.filter_new_terms(nome, rows, existing_negatives, positive_keywords))
    print(f"  {len(new_terms)} termos NOVOS (após filtro)")
    if not new_terms:
        return False

    # 3. Detectar padrões recorrentes
    ngram_config = config.get('ngram') or {}
    patterns = analyze_ngrams(
        new_terms,
        min_frequency=ngram_config.get('min_frequency', 2),
        max_results=ngram_config.get('max_results', 15),
    )
    print(f"  {len(patterns)} padrões n-gram detectados")

    # 4. Buscar contexto do Drive
    context = {}
    if services.drive and cliente.get('drive_folder'):
        print("  Buscando contexto do Drive...")
        context = services.drive.build_context(cliente['drive_folder'], config['drive'][cliente['agencia']]['clientes_root'])

    # 5. Analisar com IA
    print(f"  Analisando {len(new_terms)} termos com IA...")
    analysis = services.ai.analyze_terms(
        client_name=nome,
        search_terms=new_terms,
        context=context,
        history=tracker.get_history_for_ai(nome),
        existing_negatives=existing_negatives,
        location_targets=services.ads.get_location_targets(customer_id),
        positive_keywords=positive_keywords,
        ngram_patterns=format_for_prompt(patterns),
    )

    # 6. Conferir as sugestões com os números da conta
    protected = (config.get('protected_keywords_global') or []) + (cliente.get('protected_keywords') or [])
    analysis = review(analysis, new_terms, searches, positive_keywords, protected, tracker.get_refused_terms(nome))
    negativar, duvida, manter = analysis['negativar'], analysis['duvida'], analysis['manter']
    print(f"  Resultado: {len(negativar)} negativar, {len(duvida)} dúvida, {len(manter)} manter")

    if not negativar and not duvida:
        tracker.keep_terms(nome, [t['term'] for t in new_terms], 'sistema')
        print("  Todos os termos são bons, salvos como aprovados")
        return False

    # 7. Enviar para o Telegram e guardar a análise até alguém decidir
    message = services.bot.send_negation_message(
        chat_id=services.chat_id,
        client_name=nome,
        analysis=analysis,
        date_str=f"{hoje:%d/%m/%Y} · buscas dos últimos {dias} dias",
        weekly=weekly_spend(negativar, searches, dias),
        savings=tracker.get_savings(nome),
    )
    tracker.save_pending(nome, analysis, message['message_id'], message['chat']['id'], searches)
    tracker.keep_terms(nome, [t['term'] for t in manter], 'ia')
    return True


def main():
    """Roda as análises do dia. Devolve quantas falharam"""
    os.chdir(RAIZ)  # o caminho da chave, no arquivo do Google Ads, parte da pasta do projeto
    load_dotenv('.env')

    # Carregar config
    with open(os.path.join(RAIZ, 'config.yaml'), 'r', encoding='utf-8') as f:
        config = yaml.safe_load(f)

    if '--grupos' in sys.argv:
        show_groups(config)
        return 0

    # Dia da semana: 0=segunda, 4=sexta
    hoje = datetime.now()
    dia_semana = hoje.weekday()

    # Override via CLI: python main.py --day 0 --no-delay
    if '--day' in sys.argv:
        dia_semana = int(sys.argv[sys.argv.index('--day') + 1])

    if dia_semana > 4:
        print(f"[INFO] Hoje é fim de semana ({dia_semana}), nada a fazer.")
        return 0

    print(f"\n{'='*60}")
    print(f"  NEGATIVAÇÃO DE TERMOS - {hoje.strftime('%d/%m/%Y')}")
    print(f"  Dia da semana: {dia_semana} ({['Seg','Ter','Qua','Qui','Sex'][dia_semana]})")
    print(f"{'='*60}\n")

    # Filtrar clientes do dia
    clientes = [c for c in config['clientes'] if c['dia_semana'] == dia_semana]
    if not clientes:
        print("[INFO] Nenhum cliente agendado para hoje.")
        return 0

    print(f"[INFO] {len(clientes)} clientes para analisar hoje:")
    for c in clientes:
        print(f"  - {c['nome']} ({c['agencia']})")

    tracker = TermTracker(os.path.join(RAIZ, 'termos_processados'))
    delay_minutos = 0 if '--no-delay' in sys.argv else config['analise'].get('delay_entre_clientes_min', 0)
    services, falhas, enviados = {}, [], 0

    for i, cliente in enumerate(clientes):
        nome, agencia = cliente['nome'], cliente['agencia']
        print(f"\n--- {nome} ({agencia}) ---")
        try:
            if agencia not in services:
                services[agencia] = connect(config, agencia)
            enviados += analyze_client(cliente, config, services[agencia], tracker, hoje)
        except Exception as e:
            motivo = f"{e}" if isinstance(e, RuntimeError) else f"{type(e).__name__}: {e}"
            print(f"  [ERRO] {motivo}")
            falhas.append((agencia, nome, motivo))

        # Delay entre clientes (exceto o último)
        if delay_minutos > 0 and i < len(clientes) - 1:
            print(f"\n⏳ Aguardando {delay_minutos} min antes do próximo cliente...")
            time.sleep(delay_minutos * 60)

    # Sem este aviso, um acesso vencido pareceria uma semana sem nada para negativar
    for agencia in {f[0] for f in falhas}:
        try:
            bot, chat_id = open_bot(config, agencia)
            bot.send_failures(chat_id, [(nome, motivo) for a, nome, motivo in falhas if a == agencia])
        except Exception as e:
            print(f"[ERRO] Aviso de falha de {agencia} não enviado: {type(e).__name__}")

    # Resumo final
    print(f"\n{'='*60}")
    print(f"{datetime.now():%Y-%m-%d %H:%M:%S} RESUMO: {len(clientes)} clientes, {enviados} com sugestões, {len(falhas)} com erro")
    print(f"  Tokens IA: {sum(s.ai.total_input_tokens for s in services.values()):,} input, "
          f"{sum(s.ai.total_output_tokens for s in services.values()):,} output")
    print(f"{'='*60}\n")
    return len(falhas)


if __name__ == '__main__':
    sys.exit(1 if main() else 0)

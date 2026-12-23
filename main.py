"""
Automação de Negativação de Termos de Pesquisa
Script principal — roda via GitHub Actions seg-sex 09:00 BRT.

Fluxo:
1. Lê config.yaml e filtra clientes do dia da semana atual
2. Para cada cliente:
   a. Puxa search terms dos últimos N dias
   b. Filtra termos já processados
   c. Lê contexto do Drive (Zoom + WhatsApp)
   d. Envia para IA analisar
   e. Envia sugestões no Telegram com botões
"""
import os
import sys
import time
from datetime import datetime, timedelta

import yaml
from dotenv import load_dotenv

from src.google_ads_client import GoogleAdsNegation
from src.term_tracker import TermTracker
from src.context_builder import ContextBuilder
from src.ai_analyzer import AIAnalyzer, check_conflicts
from src.telegram_bot import TelegramBot
from src.ngram_analyzer import analyze_ngrams, format_for_prompt


def main():
    load_dotenv()

    # Carregar config
    config_path = os.path.join(os.path.dirname(__file__), 'config.yaml')
    with open(config_path, 'r', encoding='utf-8') as f:
        config = yaml.safe_load(f)

    # Dia da semana: 0=segunda, 4=sexta
    hoje = datetime.now()
    dia_semana = hoje.weekday()

    # Override via CLI: python main.py --day 0 --no-delay
    if '--day' in sys.argv:
        dia_semana = int(sys.argv[sys.argv.index('--day') + 1])

    if dia_semana > 4:
        print(f"[INFO] Hoje é fim de semana ({dia_semana}), nada a fazer.")
        return

    date_str = hoje.strftime('%d/%m/%Y')
    print(f"\n{'='*60}")
    print(f"  NEGATIVAÇÃO DE TERMOS - {date_str}")
    print(f"  Dia da semana: {dia_semana} ({['Seg','Ter','Qua','Qui','Sex'][dia_semana]})")
    print(f"{'='*60}\n")

    # Filtrar clientes do dia
    clientes = [c for c in config['clientes'] if c['dia_semana'] == dia_semana]
    if not clientes:
        print("[INFO] Nenhum cliente agendado para hoje.")
        return

    print(f"[INFO] {len(clientes)} clientes para analisar hoje:")
    for c in clientes:
        print(f"  - {c['nome']} ({c['agencia']})")
    print()

    # Período de análise
    dias_lookback = config['analise']['dias_lookback']
    date_end = (hoje - timedelta(days=1)).strftime('%Y-%m-%d')  # até ontem
    date_start = (hoje - timedelta(days=dias_lookback + 1)).strftime('%Y-%m-%d')

    # Inicializar componentes
    tracker = TermTracker(os.path.join(os.path.dirname(__file__), 'termos_processados'))

    # Cache de clientes Google Ads, Context Builders, AI Analyzers e Telegram por agência
    ads_clients = {}
    context_builders = {}
    telegram_bots = {}
    ai_analyzers = {}

    for agencia in config['google_ads']:
        # AI Analyzer (key separada por agência)
        api_key = os.getenv(f'ANTHROPIC_API_KEY_{agencia.upper()}')
        if api_key:
            ai_analyzers[agencia] = AIAnalyzer(
                api_key=api_key,
                model=config['analise']['modelo_ia'],
                max_tokens=config['analise'].get('max_tokens_resposta', 16000),
                effort=config['analise'].get('esforco_ia'),
            )

        ads_config = config['google_ads'][agencia]
        config_file = os.path.join(os.path.dirname(__file__), ads_config['config_file'])
        ads_clients[agencia] = GoogleAdsNegation(config_file)

        # Drive é opcional: sem a seção, a análise roda sem reuniões e conversas
        drive_config = (config.get('drive') or {}).get(agencia)
        if drive_config:
            creds_file = os.path.join(os.path.dirname(__file__), drive_config['credentials_file'])
            context_builders[agencia] = ContextBuilder(creds_file)

        tg_config = config['telegram'][agencia]
        bot_token = os.getenv(tg_config['bot_token_env'])
        if bot_token:
            telegram_bots[agencia] = {
                'bot': TelegramBot(bot_token),
                'chat_id': tg_config['chat_id'],
            }

    if not ai_analyzers:
        print("[ERRO] Nenhuma ANTHROPIC_API_KEY_* encontrada no .env")
        sys.exit(1)

    # Processar cada cliente
    total_enviados = 0
    total_sem_termos = 0
    delay_minutos = 0 if '--no-delay' in sys.argv else config['analise'].get('delay_entre_clientes_min', 0)

    for i, cliente in enumerate(clientes):
        nome = cliente['nome']
        agencia = cliente['agencia']
        customer_id = cliente['google_customer_id']
        drive_folder = cliente['drive_folder']

        print(f"\n--- {nome} ({agencia}) ---")

        ads = ads_clients.get(agencia)
        ai = ai_analyzers.get(agencia)
        if not ads:
            print(f"  [ERRO] Google Ads client não inicializado para {agencia}")
            continue
        if not ai:
            print(f"  [ERRO] AI Analyzer não inicializado para {agencia} (key ausente)")
            continue

        # 1. Buscar search terms
        print(f"  Buscando termos de {date_start} a {date_end}...")
        search_terms = ads.get_search_terms(customer_id, date_start, date_end)
        print(f"  {len(search_terms)} termos encontrados")

        if not search_terms:
            total_sem_termos += 1
            continue

        # 2. Buscar negativos existentes e keywords positivas
        existing_negatives = ads.get_existing_negatives(customer_id)
        positive_keywords = ads.get_positive_keywords(customer_id)
        print(f"  {len(existing_negatives)} negativos existentes, {len(positive_keywords)} keywords positivas")

        # 3. Filtrar termos já processados
        new_terms = tracker.filter_new_terms(nome, search_terms, existing_negatives, positive_keywords)
        print(f"  {len(new_terms)} termos NOVOS (após filtro)")

        if not new_terms:
            total_sem_termos += 1
            print(f"  Nenhum termo novo — pulando")
            continue

        # 3b. Agregar termos que aparecem em múltiplas campanhas
        aggregated = {}
        for t in new_terms:
            key = t['term'].lower()
            if key in aggregated:
                agg = aggregated[key]
                agg['spend'] += t['spend']
                agg['impressions'] += t['impressions']
                agg['clicks'] += t['clicks']
                agg['conversions'] += t['conversions']
                if t['campaign_id'] not in [c['id'] for c in agg['campaigns']]:
                    agg['campaigns'].append({'id': t['campaign_id'], 'name': t['campaign']})
            else:
                aggregated[key] = {
                    'term': t['term'],
                    'status': t['status'],
                    'campaign': t['campaign'],
                    'campaign_id': t['campaign_id'],
                    'ad_group': t.get('ad_group', ''),
                    'spend': t['spend'],
                    'impressions': t['impressions'],
                    'clicks': t['clicks'],
                    'conversions': t['conversions'],
                    'campaigns': [{'id': t['campaign_id'], 'name': t['campaign']}],
                }
        new_terms = list(aggregated.values())
        print(f"  {len(new_terms)} termos únicos (após agregação)")

        # 3c. Análise N-gram para detectar padrões recorrentes
        ngram_config = config.get('ngram', {})
        ngram_patterns_data = analyze_ngrams(
            new_terms,
            min_frequency=ngram_config.get('min_frequency', 2),
            max_results=ngram_config.get('max_results', 15),
        )
        ngram_str = format_for_prompt(ngram_patterns_data)
        if ngram_patterns_data:
            print(f"  {len(ngram_patterns_data)} padrões n-gram detectados")

        # 3d. Keywords protegidas
        protected_global = config.get('protected_keywords_global', [])
        protected_client = cliente.get('protected_keywords', [])
        all_protected = {p.lower() for p in protected_global + protected_client}

        # 4. Buscar segmentação geográfica
        print(f"  Buscando segmentação geográfica...")
        location_targets = ads.get_location_targets(customer_id)
        print(f"  {len(location_targets)} segmentações geográficas")

        # 5. Buscar contexto do Drive
        print(f"  Buscando contexto do Drive...")
        cb = context_builders.get(agencia)

        if cb and drive_folder:
            context = cb.build_context(drive_folder, config['drive'][agencia]['clientes_root'])
        else:
            context = {
                'zoom': 'Nenhuma reunião encontrada.',
                'whatsapp': 'Nenhuma conversa encontrada.',
            }

        # 6. Buscar histórico de decisões
        history = tracker.get_history_for_ai(nome)

        # 7. Analisar com IA
        print(f"  Analisando {len(new_terms)} termos com IA...")
        analysis = ai.analyze_terms(
            client_name=nome,
            search_terms=new_terms,
            context=context,
            history=history,
            existing_negatives=existing_negatives,
            location_targets=location_targets,
            positive_keywords=positive_keywords,
            ngram_patterns=ngram_str,
        )

        if not analysis:
            print(f"  [ERRO] Falha na análise IA — pulando")
            continue

        neg_count = len(analysis.get('negativar', []))
        duvida_count = len(analysis.get('duvida', []))
        manter_count = len(analysis.get('manter', []))
        print(f"  Resultado: {neg_count} negativar, {duvida_count} dúvida, {manter_count} manter")

        # 7b. Post-processamento: conflitos, protegidos, padrões
        if analysis.get('negativar'):
            # Conflict detection (negativos vs keywords positivas)
            conflicts = check_conflicts(analysis['negativar'], positive_keywords)
            if conflicts:
                conflict_terms_set = {c['negative'].lower() for c in conflicts}
                safe_neg = []
                for item in analysis['negativar']:
                    if item['term'].lower() in conflict_terms_set:
                        c = next(x for x in conflicts if x['negative'].lower() == item['term'].lower())
                        item['motivo'] = f"CONFLITO: bloqueia keyword '{c['positive']}'. " + (item.get('motivo') or '')
                        analysis.setdefault('duvida', []).append(item)
                    else:
                        safe_neg.append(item)
                analysis['negativar'] = safe_neg
                print(f"  ⚠️ {len(conflicts)} conflitos detectados → movidos para DÚVIDA")

            # Protected keywords check
            if all_protected and analysis.get('negativar'):
                safe_neg = []
                prot_count = 0
                for item in analysis['negativar']:
                    term_l = item['term'].lower()
                    blocked = next((p for p in all_protected if p in term_l), None)
                    if blocked and item.get('match_type', 'PHRASE') == 'PHRASE':
                        item['motivo'] = f"PROTEGIDO: contém '{blocked}'. " + (item.get('motivo') or '')
                        analysis.setdefault('duvida', []).append(item)
                        prot_count += 1
                    else:
                        safe_neg.append(item)
                analysis['negativar'] = safe_neg
                if prot_count:
                    print(f"  🛡️ {prot_count} termos protegidos → movidos para DÚVIDA")

            # Detect pattern suggestions (n-gram based, não são termos originais)
            terms_set = {t['term'].lower() for t in new_terms}
            all_campaigns = []
            seen_cids = set()
            for t in new_terms:
                for c in t.get('campaigns', [{'id': t['campaign_id'], 'name': t['campaign']}]):
                    if c.get('id') and c['id'] not in seen_cids:
                        seen_cids.add(c['id'])
                        all_campaigns.append(c)
            for item in analysis.get('negativar', []):
                if item['term'].lower() not in terms_set:
                    item['campaigns'] = all_campaigns
                    item['is_pattern'] = True

            # Update counts after post-processing
            new_neg = len(analysis.get('negativar', []))
            new_duv = len(analysis.get('duvida', []))
            if new_neg != neg_count or new_duv != duvida_count:
                print(f"  Pós-processado: {new_neg} negativar, {new_duv} dúvida")
                neg_count = new_neg
                duvida_count = new_duv

        # Se não há nada para negativar nem dúvida, salvar como aprovados e pular
        if neg_count == 0 and duvida_count == 0:
            terms_to_keep = [t['term'] for t in new_terms]
            tracker.ignore_all(nome, terms_to_keep, 'sistema')
            print(f"  Todos os termos são bons — salvos como aprovados")
            continue

        # 7. Enviar para Telegram
        tg = telegram_bots.get(agencia)
        if not tg:
            print(f"  [ERRO] Telegram bot não configurado para {agencia}")
            continue

        print(f"  Enviando para Telegram...")
        # Gerar slug seguro para callback_data (max 64 bytes no Telegram)
        client_slug = nome.lower().replace(' ', '-').replace('|', '').replace('.', '')[:40]

        # Buscar savings acumulado do cliente
        savings = tracker.get_savings(nome)

        msg_id = tg['bot'].send_negation_message(
            chat_id=tg['chat_id'],
            client_name=nome,
            client_slug=client_slug,
            analysis=analysis,
            date_str=date_str,
            savings=savings,
        )

        if msg_id:
            # Salvar como pendente
            tracker.save_pending(
                client_slug=nome,
                analysis=analysis,
                message_id=msg_id,
                chat_id=tg['chat_id'],
                terms_data=new_terms,
            )
            total_enviados += 1

            # Salvar termos "manter" como aprovados imediatamente
            terms_to_keep = [t['term'] for t in analysis.get('manter', [])]
            if terms_to_keep:
                filepath = tracker._get_filepath(nome)
                with tracker._file_lock(filepath):
                    data = tracker._load(nome)
                    now = datetime.now().isoformat()
                    for term in terms_to_keep:
                        data['aprovados'][term.lower()] = {'data': now, 'aprovado_por': 'ia'}
                    tracker._save(nome, data)

        # Delay entre clientes (exceto o último)
        if delay_minutos > 0 and i < len(clientes) - 1:
            print(f"\n⏳ Aguardando {delay_minutos} min antes do próximo cliente...")
            time.sleep(delay_minutos * 60)

    # Resumo final (timestamp no formato YYYY-MM-DD HH:MM:SS para o dashboard reconhecer)
    total_input = sum(a.get_token_usage()['input_tokens'] for a in ai_analyzers.values())
    total_output = sum(a.get_token_usage()['output_tokens'] for a in ai_analyzers.values())
    ts = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    print(f"\n{'='*60}")
    print(f"{ts} RESUMO — {len(clientes)} clientes, {total_enviados} enviados, {total_sem_termos} sem novos")
    print(f"  Tokens IA: {total_input:,} input, {total_output:,} output")
    print(f"{'='*60}\n")


if __name__ == '__main__':
    main()

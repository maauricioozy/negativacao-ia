"""
Módulo para rastrear termos já processados (anti-retrabalho).
Mantém JSON por cliente com termos negativados, aprovados e rejeitados.
"""
import json
import os
import time
from contextlib import contextmanager
from datetime import datetime

try:
    import fcntl
    _HAS_FCNTL = True
except ImportError:
    _HAS_FCNTL = False  # Windows


class TermTracker:
    """Rastreia termos já processados por cliente"""

    def __init__(self, storage_dir: str = "termos_processados"):
        self.storage_dir = storage_dir
        os.makedirs(storage_dir, exist_ok=True)

    def _get_filepath(self, client_slug: str) -> str:
        """Gera caminho do arquivo JSON para o cliente"""
        safe_name = client_slug.lower().replace(' ', '-').replace('|', '').replace('.', '')
        return os.path.join(self.storage_dir, f"{safe_name}.json")

    @contextmanager
    def _file_lock(self, filepath: str):
        """Lock de arquivo para evitar race condition entre analyzer e listener"""
        lockfile = filepath + '.lock'
        if _HAS_FCNTL:
            f = open(lockfile, 'w')
            try:
                fcntl.flock(f, fcntl.LOCK_EX)
                yield
            finally:
                fcntl.flock(f, fcntl.LOCK_UN)
                f.close()
        else:
            # Windows: retry simples com lockfile
            retries = 10
            while os.path.exists(lockfile) and retries > 0:
                time.sleep(0.1)
                retries -= 1
            if retries == 0:
                print(f"[WARN] Lock não liberado após 1s, prosseguindo: {lockfile}")
            try:
                with open(lockfile, 'x') as f:  # 'x' = create exclusive (falha se já existe)
                    f.write(str(os.getpid()))
                yield
            except FileExistsError:
                print(f"[WARN] Lock já existe (race condition), prosseguindo: {lockfile}")
                yield
            finally:
                try:
                    os.remove(lockfile)
                except OSError:
                    pass

    def _load(self, client_slug: str) -> dict:
        """Carrega dados do cliente"""
        filepath = self._get_filepath(client_slug)
        if os.path.exists(filepath):
            with open(filepath, 'r', encoding='utf-8') as f:
                return json.load(f)
        return {
            'negativados': {},
            'aprovados': {},
            'rejeitados': {},
            'pendentes': {},
        }

    def _save(self, client_slug: str, data: dict):
        """Salva dados do cliente"""
        filepath = self._get_filepath(client_slug)
        with open(filepath, 'w', encoding='utf-8') as f:
            json.dump(data, f, ensure_ascii=False, indent=2)

    def get_processed_terms(self, client_slug: str) -> set:
        """Retorna set de todos os termos já processados (negativados + aprovados + rejeitados)"""
        data = self._load(client_slug)
        terms = set()
        terms.update(data.get('negativados', {}).keys())
        terms.update(data.get('aprovados', {}).keys())
        terms.update(data.get('rejeitados', {}).keys())
        return terms

    def filter_new_terms(self, client_slug: str, search_terms: list,
                         existing_negatives: list, positive_keywords: list) -> list:
        """
        Filtra termos novos que ainda não foram processados.

        Args:
            client_slug: Identificador do cliente
            search_terms: Lista de dicts do Google Ads
            existing_negatives: Lista de dicts com negativos existentes
            positive_keywords: Lista de strings com keywords positivas

        Returns:
            Lista de search_terms filtrados (apenas novos)
        """
        processed = self.get_processed_terms(client_slug)
        neg_terms = {n['term'].lower() for n in existing_negatives}
        pos_terms = {k.lower() for k in positive_keywords}

        new_terms = []
        for st in search_terms:
            term_lower = st['term'].lower()

            # Pular se já processado
            if term_lower in processed:
                continue

            # Pular se já é negativo no Google
            if term_lower in neg_terms:
                continue

            # Pular se é keyword positiva
            if term_lower in pos_terms:
                continue

            # Pular se já foi negativado (status EXCLUDED no search_term_view)
            if st.get('status') == 'EXCLUDED':
                continue

            new_terms.append(st)

        return new_terms

    def save_pending(self, client_slug: str, analysis: dict, message_id: int,
                     chat_id: str, terms_data: list):
        """
        Salva análise pendente de aprovação.

        Args:
            client_slug: Identificador do cliente
            analysis: Resultado da análise da IA
            message_id: ID da mensagem no Telegram
            chat_id: ID do chat no Telegram
            terms_data: Dados completos dos termos (search terms + métricas)
        """
        filepath = self._get_filepath(client_slug)
        with self._file_lock(filepath):
            data = self._load(client_slug)
            data['pendentes'] = {
                'timestamp': datetime.now().isoformat(),
                'message_id': message_id,
                'chat_id': chat_id,
                'analysis': analysis,
                'terms_data': terms_data,
            }
            self._save(client_slug, data)

    def get_pending(self, client_slug: str) -> dict:
        """Retorna análise pendente do cliente"""
        data = self._load(client_slug)
        return data.get('pendentes', {})

    def approve_terms(self, client_slug: str, terms_to_negate: list,
                      terms_to_keep: list, approved_by: str):
        """
        Registra aprovação: termos negativados e termos mantidos (bons).

        Args:
            client_slug: Identificador do cliente
            terms_to_negate: Lista de dicts com termos que foram negativados
            terms_to_keep: Lista de strings com termos mantidos (bons)
            approved_by: Username de quem aprovou
        """
        filepath = self._get_filepath(client_slug)
        with self._file_lock(filepath):
            data = self._load(client_slug)
            now = datetime.now().isoformat()

            for term_info in terms_to_negate:
                term = term_info['term'].lower()
                data['negativados'][term] = {
                    'data': now,
                    'tipo': term_info.get('match_type', 'PHRASE'),
                    'motivo': term_info.get('motivo', ''),
                    'campanha': term_info.get('campaign', ''),
                    'aprovado_por': approved_by,
                }

            for term in terms_to_keep:
                term_lower = term.lower()
                data['aprovados'][term_lower] = {
                    'data': now,
                    'aprovado_por': approved_by,
                }

            # Limpar pendentes
            data['pendentes'] = {}
            self._save(client_slug, data)

    def ignore_all(self, client_slug: str, terms: list, ignored_by: str):
        """
        Marca todos os termos como aprovados (bons) quando o usuário ignora.
        """
        filepath = self._get_filepath(client_slug)
        with self._file_lock(filepath):
            data = self._load(client_slug)
            now = datetime.now().isoformat()

            for term in terms:
                term_lower = term.lower() if isinstance(term, str) else term['term'].lower()
                data['aprovados'][term_lower] = {
                    'data': now,
                    'aprovado_por': ignored_by,
                }

            data['pendentes'] = {}
            self._save(client_slug, data)

    def reject_term(self, client_slug: str, term: str, reason: str, rejected_by: str):
        """Registra rejeição de sugestão (IA sugeriu negativar mas usuário discordou)"""
        filepath = self._get_filepath(client_slug)
        with self._file_lock(filepath):
            data = self._load(client_slug)
            data['rejeitados'][term.lower()] = {
                'data': datetime.now().isoformat(),
                'motivo': reason,
                'rejeitado_por': rejected_by,
            }
            self._save(client_slug, data)

    def record_savings(self, client_slug: str, amount: float):
        """Registra savings (gasto bloqueado) após negativação aprovada"""
        if amount <= 0:
            return
        filepath = self._get_filepath(client_slug)
        with self._file_lock(filepath):
            data = self._load(client_slug)
            if 'savings' not in data:
                data['savings'] = {'total': 0, 'by_month': {}}
            month_key = datetime.now().strftime('%Y-%m')
            data['savings']['total'] = round(data['savings']['total'] + amount, 2)
            current = data['savings']['by_month'].get(month_key, 0)
            data['savings']['by_month'][month_key] = round(current + amount, 2)
            self._save(client_slug, data)

    def get_savings(self, client_slug: str) -> dict:
        """Retorna savings acumulado do cliente"""
        data = self._load(client_slug)
        return data.get('savings', {'total': 0, 'by_month': {}})

    def get_history_for_ai(self, client_slug: str) -> dict:
        """
        Retorna histórico de decisões para a IA aprender.
        Retorna últimas 50 negativações e rejeições.
        """
        data = self._load(client_slug)

        # Últimas negativações (para a IA entender padrões)
        neg = data.get('negativados', {})
        neg_sorted = sorted(neg.items(), key=lambda x: x[1].get('data', ''), reverse=True)[:50]

        # Rejeições (termos que a IA sugeriu negativar mas o usuário discordou)
        rej = data.get('rejeitados', {})
        rej_sorted = sorted(rej.items(), key=lambda x: x[1].get('data', ''), reverse=True)[:20]

        return {
            'negativados_recentes': [
                {'term': t, 'motivo': info.get('motivo', '')}
                for t, info in neg_sorted
            ],
            'rejeitados': [
                {'term': t, 'motivo': info.get('motivo', '')}
                for t, info in rej_sorted
            ],
        }

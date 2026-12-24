"""
Módulo para integração com Google Ads API
Extrai search terms e aplica negativos.
"""
import re

from google.ads.googleads.client import GoogleAdsClient
from google.ads.googleads.errors import GoogleAdsException

# Regras do Google para o texto de uma palavra-chave:
# https://developers.google.com/google-ads/api/docs/targeting/criteria
_REFUSED_SYMBOLS = re.compile(r'[,!@%^()={};~`<>?\\|×]')
_MAX_WORDS, _MAX_CHARS = 10, 80


def fit_to_google(term: str, match_type: str) -> tuple:
    """
    Ajusta uma busca às regras de palavra-chave, porque um único termo recusado derruba o lote inteiro.

    Símbolo recusado vira espaço. Busca comprida vira FRASE com as primeiras palavras, que também a bloqueia.
    """
    words = _REFUSED_SYMBOLS.sub(' ', term).split()
    kept = words[:_MAX_WORDS]
    while len(' '.join(kept)) > _MAX_CHARS:
        kept.pop()
    return ' '.join(kept), match_type if kept == words else 'PHRASE'


class GoogleAdsNegation:
    """Cliente Google Ads para extração de search terms e negativação"""

    def __init__(self, config_file: str):
        self.client = GoogleAdsClient.load_from_storage(config_file)

    def _search(self, customer_id: str, query: str) -> list:
        """Consulta a conta. Se o Google recusa, a análise do cliente para, em vez de seguir sem os dados"""
        try:
            service = self.client.get_service("GoogleAdsService")
            return list(service.search(customer_id=customer_id.replace('-', ''), query=query))
        except GoogleAdsException as ex:
            raise RuntimeError(f"o Google Ads recusou a consulta: {ex.failure.errors[0].message}") from ex

    def get_search_terms(self, customer_id: str, date_start: str, date_end: str) -> list:
        """
        Busca termos de pesquisa com gasto no período.

        Args:
            customer_id: ID do cliente (formato: 123-456-7890 ou 1234567890)
            date_start: Data inicial (YYYY-MM-DD)
            date_end: Data final (YYYY-MM-DD)

        Returns:
            Lista de dicts com termos de pesquisa e métricas, uma linha por campanha e grupo
        """
        rows = self._search(customer_id, f"""
            SELECT
                search_term_view.search_term,
                search_term_view.status,
                campaign.name,
                campaign.id,
                metrics.cost_micros,
                metrics.clicks,
                metrics.conversions
            FROM search_term_view
            WHERE segments.date BETWEEN '{date_start}' AND '{date_end}'
                AND metrics.cost_micros > 0
                AND campaign.status != 'REMOVED'
            ORDER BY metrics.cost_micros DESC
        """)
        return [{
            'term': row.search_term_view.search_term,
            'status': row.search_term_view.status.name,
            'campaign': row.campaign.name,
            'campaign_id': row.campaign.id,
            'spend': round(row.metrics.cost_micros / 1_000_000, 2),
            'clicks': row.metrics.clicks,
            'conversions': round(row.metrics.conversions, 1),
        } for row in rows]

    def get_existing_negatives(self, customer_id: str) -> list:
        """
        Busca keywords negativas já existentes nas campanhas.

        Returns:
            Lista de dicts com 'term', 'match_type' e 'campaign'
        """
        rows = self._search(customer_id, """
            SELECT
                campaign_criterion.keyword.text,
                campaign_criterion.keyword.match_type,
                campaign.name
            FROM campaign_criterion
            WHERE campaign_criterion.type = 'KEYWORD'
                AND campaign_criterion.negative = true
        """)
        return [{
            'term': row.campaign_criterion.keyword.text,
            'match_type': row.campaign_criterion.keyword.match_type.name,
            'campaign': row.campaign.name,
        } for row in rows]

    def get_positive_keywords(self, customer_id: str) -> list:
        """
        Busca as palavras-chave que o cliente paga. As negativas de grupo de anúncios ficam de fora.

        Returns:
            Lista de strings, em minúsculas e sem repetição
        """
        rows = self._search(customer_id, """
            SELECT
                ad_group_criterion.keyword.text
            FROM ad_group_criterion
            WHERE ad_group_criterion.type = 'KEYWORD'
                AND ad_group_criterion.negative = false
                AND ad_group_criterion.status != 'REMOVED'
        """)
        return sorted({row.ad_group_criterion.keyword.text.lower() for row in rows})

    def get_location_targets(self, customer_id: str) -> list:
        """
        Busca segmentação geográfica das campanhas ativas.
        Inclui tanto LOCATION (cidade/estado) quanto PROXIMITY (raio em km).

        Returns:
            Lista de dicts com 'campaign', 'location', 'negative'
        """
        customer_id = customer_id.replace('-', '')
        locations = []

        try:
            ga_service = self.client.get_service("GoogleAdsService")

            # 1. Location targeting (cidade/estado/país)
            query_loc = """
                SELECT
                    campaign.name,
                    campaign_criterion.location.geo_target_constant,
                    campaign_criterion.negative
                FROM campaign_criterion
                WHERE campaign_criterion.type = 'LOCATION'
                    AND campaign.status = 'ENABLED'
            """

            response = ga_service.search(customer_id=customer_id, query=query_loc)

            geo_constants = {}
            results_raw = []
            for row in response:
                geo_resource = row.campaign_criterion.location.geo_target_constant
                is_negative = row.campaign_criterion.negative
                results_raw.append({
                    'campaign': row.campaign.name,
                    'geo_resource': geo_resource,
                    'negative': is_negative,
                })
                geo_constants[geo_resource] = None

            if geo_constants:
                for geo_resource in geo_constants:
                    try:
                        geo_query = f"""
                            SELECT
                                geo_target_constant.name,
                                geo_target_constant.canonical_name
                            FROM geo_target_constant
                            WHERE geo_target_constant.resource_name = '{geo_resource}'
                        """
                        geo_response = ga_service.search(customer_id=customer_id, query=geo_query)
                        for geo_row in geo_response:
                            geo_constants[geo_resource] = {
                                'name': geo_row.geo_target_constant.name,
                                'canonical_name': geo_row.geo_target_constant.canonical_name,
                            }
                    except Exception:
                        continue

            for r in results_raw:
                geo_info = geo_constants.get(r['geo_resource'], {})
                locations.append({
                    'campaign': r['campaign'],
                    'location': geo_info.get('canonical_name', '') or geo_info.get('name', 'desconhecido'),
                    'negative': r['negative'],
                })

            # 2. Proximity targeting (raio em km)
            try:
                query_prox = """
                    SELECT
                        campaign.name,
                        campaign_criterion.proximity.address.city_name,
                        campaign_criterion.proximity.address.province_name,
                        campaign_criterion.proximity.address.street_address,
                        campaign_criterion.proximity.radius,
                        campaign_criterion.proximity.radius_units,
                        campaign_criterion.proximity.geo_point.latitude_in_micro_degrees,
                        campaign_criterion.proximity.geo_point.longitude_in_micro_degrees,
                        campaign_criterion.negative
                    FROM campaign_criterion
                    WHERE campaign_criterion.type = 'PROXIMITY'
                        AND campaign.status = 'ENABLED'
                """

                prox_response = ga_service.search(customer_id=customer_id, query=query_prox)

                for row in prox_response:
                    prox = row.campaign_criterion.proximity
                    city = prox.address.city_name or ''
                    province = prox.address.province_name or ''
                    radius = prox.radius
                    units = prox.radius_units.name if prox.radius_units else 'KM'

                    if city:
                        loc_str = f"{city}, {province} (raio de {radius:.0f} {units.lower()})"
                    else:
                        lat = prox.geo_point.latitude_in_micro_degrees / 1_000_000
                        lng = prox.geo_point.longitude_in_micro_degrees / 1_000_000
                        loc_str = f"Ponto ({lat:.4f}, {lng:.4f}), raio de {radius:.0f} {units.lower()}"

                    locations.append({
                        'campaign': row.campaign.name,
                        'location': loc_str,
                        'negative': row.campaign_criterion.negative,
                    })

            except Exception as e:
                # Proximity pode não existir para todas as contas
                print(f"  [AVISO] Proximity targets: {e}")

            return locations

        except GoogleAdsException as ex:
            print(f"[AVISO] Location targets para {customer_id}:")
            for error in ex.failure.errors:
                print(f"  {error.message}")
            return []
        except Exception as e:
            print(f"[AVISO] Location targets para {customer_id}: {e}")
            return []

    def apply_negatives(self, customer_id: str, negatives: list) -> dict:
        """
        Aplica keywords negativas na conta via API, em todas as campanhas de cada termo.
        O Google aplica tudo ou nada: se um termo é recusado, nenhum entra.

        Args:
            customer_id: ID do cliente
            negatives: Lista de dicts com 'term', 'match_type' ('PHRASE' ou 'EXACT')
                       e 'campaigns' (lista de {'id': ..., 'name': ...})

        Returns:
            dict com 'success': int, 'errors': list
        """
        customer_id = customer_id.replace('-', '')
        results = {'success': 0, 'errors': []}

        # (campanha, texto, tipo) -> termo original: dois termos podem virar o mesmo texto
        wanted = {}
        for neg in negatives:
            text, match_type = fit_to_google(neg['term'], neg.get('match_type', 'PHRASE'))
            for c in neg.get('campaigns', []):
                if c.get('id'):
                    wanted[c['id'], text, match_type] = neg['term']

        if not wanted:
            return results

        try:
            campaign_criterion_service = self.client.get_service("CampaignCriterionService")
            campaign_service = self.client.get_service("CampaignService")

            operations = []
            for cid, text, match_type in wanted:
                operation = self.client.get_type("CampaignCriterionOperation")
                criterion = operation.create
                criterion.campaign = campaign_service.campaign_path(customer_id, cid)
                criterion.negative = True
                criterion.keyword.text = text
                criterion.keyword.match_type = self.client.enums.KeywordMatchTypeEnum[match_type]
                operations.append(operation)

            response = campaign_criterion_service.mutate_campaign_criteria(
                customer_id=customer_id,
                operations=operations,
            )

            results['success'] = len(response.results)
            print(f"[OK] {results['success']} negativos aplicados para {customer_id}")

        except GoogleAdsException as ex:
            terms = list(wanted.values())
            for error in ex.failure.errors:
                # O primeiro passo do caminho do erro diz qual operação, e assim qual termo, o Google recusou
                path = error.location.field_path_elements
                term = f'"{terms[path[0].index]}": ' if path and path[0].field_name == 'operations' else ''
                results['errors'].append(term + error.message)
            print(f"[ERRO] Ao negativar para {customer_id}: {results['errors']}")
        except Exception as e:
            results['errors'].append(str(e))
            print(f"[ERRO] Inesperado ao negativar {customer_id}: {e}")

        return results

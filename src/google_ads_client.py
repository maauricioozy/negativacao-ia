"""
Módulo para integração com Google Ads API
Extrai search terms e aplica negativos.
"""
from google.ads.googleads.client import GoogleAdsClient
from google.ads.googleads.errors import GoogleAdsException


class GoogleAdsNegation:
    """Cliente Google Ads para extração de search terms e negativação"""

    def __init__(self, config_file: str):
        self.client = GoogleAdsClient.load_from_storage(config_file)

    def get_search_terms(self, customer_id: str, date_start: str, date_end: str) -> list:
        """
        Busca termos de pesquisa com gasto no período.

        Args:
            customer_id: ID do cliente (formato: 123-456-7890 ou 1234567890)
            date_start: Data inicial (YYYY-MM-DD)
            date_end: Data final (YYYY-MM-DD)

        Returns:
            Lista de dicts com termos de pesquisa e métricas
        """
        customer_id = customer_id.replace('-', '')
        ds = date_start.replace('-', '')
        de = date_end.replace('-', '')

        try:
            ga_service = self.client.get_service("GoogleAdsService")

            query = f"""
                SELECT
                    search_term_view.search_term,
                    search_term_view.status,
                    campaign.name,
                    campaign.id,
                    campaign.advertising_channel_type,
                    ad_group.name,
                    metrics.cost_micros,
                    metrics.impressions,
                    metrics.clicks,
                    metrics.conversions
                FROM search_term_view
                WHERE segments.date BETWEEN '{ds}' AND '{de}'
                    AND metrics.cost_micros > 0
                ORDER BY metrics.cost_micros DESC
            """

            response = ga_service.search(customer_id=customer_id, query=query)

            results = []
            for row in response:
                spend = row.metrics.cost_micros / 1_000_000
                campaign_type = row.campaign.advertising_channel_type.name
                results.append({
                    'term': row.search_term_view.search_term,
                    'status': row.search_term_view.status.name,
                    'campaign': row.campaign.name,
                    'campaign_id': row.campaign.id,
                    'campaign_type': campaign_type,
                    'ad_group': row.ad_group.name,
                    'spend': round(spend, 2),
                    'impressions': row.metrics.impressions,
                    'clicks': row.metrics.clicks,
                    'conversions': round(row.metrics.conversions, 1),
                })

            return results

        except GoogleAdsException as ex:
            print(f"[ERRO] Search terms para {customer_id}:")
            for error in ex.failure.errors:
                print(f"  {error.message}")
            return []
        except Exception as e:
            print(f"[ERRO] Inesperado em get_search_terms {customer_id}: {e}")
            return []

    def get_existing_negatives(self, customer_id: str) -> list:
        """
        Busca keywords negativas já existentes na conta.

        Returns:
            Lista de strings com os termos negativos atuais
        """
        customer_id = customer_id.replace('-', '')

        try:
            ga_service = self.client.get_service("GoogleAdsService")

            query = """
                SELECT
                    campaign_criterion.keyword.text,
                    campaign_criterion.keyword.match_type,
                    campaign.name
                FROM campaign_criterion
                WHERE campaign_criterion.type = 'KEYWORD'
                    AND campaign_criterion.negative = true
            """

            response = ga_service.search(customer_id=customer_id, query=query)

            negatives = []
            for row in response:
                negatives.append({
                    'term': row.campaign_criterion.keyword.text,
                    'match_type': row.campaign_criterion.keyword.match_type.name,
                    'campaign': row.campaign.name,
                })

            return negatives

        except GoogleAdsException as ex:
            print(f"[ERRO] Negativos existentes para {customer_id}:")
            for error in ex.failure.errors:
                print(f"  {error.message}")
            return []
        except Exception as e:
            print(f"[ERRO] Inesperado em get_existing_negatives {customer_id}: {e}")
            return []

    def get_positive_keywords(self, customer_id: str) -> list:
        """
        Busca keywords positivas (adicionadas) na conta.

        Returns:
            Lista de strings com os termos positivos
        """
        customer_id = customer_id.replace('-', '')

        try:
            ga_service = self.client.get_service("GoogleAdsService")

            query = """
                SELECT
                    ad_group_criterion.keyword.text,
                    ad_group_criterion.keyword.match_type
                FROM ad_group_criterion
                WHERE ad_group_criterion.type = 'KEYWORD'
                    AND ad_group_criterion.status != 'REMOVED'
            """

            response = ga_service.search(customer_id=customer_id, query=query)

            keywords = []
            for row in response:
                keywords.append(row.ad_group_criterion.keyword.text.lower())

            return list(set(keywords))

        except Exception as e:
            print(f"[AVISO] Keywords positivas para {customer_id}: {e}")
            return []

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
        Aplica keywords negativas na conta via API.
        Suporta 'campaigns' (lista) para aplicar em múltiplas campanhas por termo.

        Args:
            customer_id: ID do cliente
            negatives: Lista de dicts com 'term', 'match_type', e
                       'campaign_id' (single) ou 'campaigns' (lista de {'id': ..., 'name': ...})
                       match_type: 'PHRASE' ou 'EXACT'

        Returns:
            dict com 'success': int, 'errors': list
        """
        customer_id = customer_id.replace('-', '')
        results = {'success': 0, 'errors': []}

        if not negatives:
            return results

        try:
            campaign_criterion_service = self.client.get_service("CampaignCriterionService")

            operations = []
            for neg in negatives:
                # Coletar todos os campaign_ids (single ou múltiplos)
                campaign_ids = []
                if neg.get('campaigns'):
                    campaign_ids = [c['id'] for c in neg['campaigns'] if c.get('id')]
                elif neg.get('campaign_id'):
                    campaign_ids = [neg['campaign_id']]

                if not campaign_ids:
                    continue

                for cid in campaign_ids:
                    operation = self.client.get_type("CampaignCriterionOperation")
                    criterion = operation.create

                    criterion.campaign = self.client.get_service(
                        "CampaignService"
                    ).campaign_path(customer_id, cid)

                    criterion.negative = True
                    criterion.keyword.text = neg['term']

                    match_type_enum = self.client.enums.KeywordMatchTypeEnum
                    if neg.get('match_type', 'PHRASE') == 'EXACT':
                        criterion.keyword.match_type = match_type_enum.EXACT
                    else:
                        criterion.keyword.match_type = match_type_enum.PHRASE

                    operations.append(operation)

            if not operations:
                return results

            response = campaign_criterion_service.mutate_campaign_criteria(
                customer_id=customer_id,
                operations=operations,
            )

            results['success'] = len(response.results)
            print(f"[OK] {results['success']} negativos aplicados para {customer_id}")

        except GoogleAdsException as ex:
            for error in ex.failure.errors:
                results['errors'].append(error.message)
            print(f"[ERRO] Ao negativar para {customer_id}: {results['errors']}")
        except Exception as e:
            results['errors'].append(str(e))
            print(f"[ERRO] Inesperado ao negativar {customer_id}: {e}")

        return results

"""
Módulo para análise de termos de pesquisa com IA (Claude Sonnet).
Classifica termos como: NEGATIVAR, MANTER ou DÚVIDA.
"""
import json
import re
from typing import Dict, List, Optional

import anthropic


PROMPT_NEGATION = """Voce e um gestor de trafego pago SENIOR especializado em Google Ads para clinicas medicas e servicos profissionais no Brasil. Voce trabalha com essas contas ha meses e conhece cada cliente.

Sua tarefa: analisar termos de pesquisa e decidir quais devem ser NEGATIVADOS (bloqueados).

## CLIENTE: {client_name}

## CONTEXTO DO CLIENTE

### Reunioes recentes (ultimas 4 semanas)
{zoom_content}

### Conversas WhatsApp (ultimas 4 semanas)
{whatsapp_content}

## HISTORICO DE DECISOES ANTERIORES
### Termos ja negativados pelo gestor (para aprender o padrao):
{historico_negativados}

### Termos que o gestor REJEITOU negativar (NAO sugira novamente):
{historico_rejeitados}

## SEGMENTACAO GEOGRAFICA DAS CAMPANHAS (locais onde os anuncios aparecem):
{segmentacao_geografica}

## KEYWORDS POSITIVAS ATIVAS (termos que o cliente PAGA para aparecer — mostram os servicos desejados):
{keywords_positivas}

## NEGATIVOS JA EXISTENTES NA CONTA (nao sugerir duplicatas):
{negativos_existentes}

## TERMOS DE PESQUISA PARA ANALISAR:
{termos_lista}

## PADROES N-GRAM (fragmentos recorrentes nos termos acima)
{ngram_patterns}
Se um padrao aparece em varios termos irrelevantes, voce PODE sugerir negativar o PADRAO (a frase recorrente) em PHRASE match — bloqueia todas as variacoes de uma vez, mais eficiente que negativar termo por termo.

## REGRAS CRITICAS DE INFERENCIA

ANTES de classificar qualquer termo, faca essas deducoes:

1. **CAMPANHAS = SERVICOS**: Se um termo apareceu em uma campanha chamada "Teste Ergometrico", isso PROVA que o cliente oferece teste ergometrico. NAO coloque como duvida termos que correspondem a campanhas existentes.

2. **GEOGRAFIA — USE A SEGMENTACAO REAL**: Consulte a lista de SEGMENTACAO GEOGRAFICA acima. Se uma cidade/regiao aparece na segmentacao de alguma campanha, termos com essa localidade sao BONS (MANTER). Se a cidade NAO esta na segmentacao, o termo pode ser irrelevante (NEGATIVAR ou DUVIDA). NAO assuma — use os dados reais. IMPORTANTE: se houver segmentacao por RAIO (ex: "raio de 5 km"), as cidades proximas a esse ponto tambem sao cobertas. So negativa cidades que estao CLARAMENTE fora de todas as areas segmentadas.

3. **ESPECIALIDADE**: Se o cliente e cardiologista, termos como "cardiologista particular", "consulta cardiologista", "cardiologista perto de mim" sao OBVIAMENTE bons. MANTER sem duvida.

4. **INTENCAO COMERCIAL**: Termos com "particular", "agendar", "consulta", "telefone", "clinica" indicam alta intencao de compra. Sao BONS termos, mesmo com poucos cliques.

5. **PRECO NAO E RUIM**: Termos com "preco", "valor", "quanto custa" NAO sao necessariamente ruins. Muitos pacientes pesquisam preco antes de agendar. So negativa se o cliente explicitamente pediu nas conversas.

6. **AMOSTRA MINIMA**: Se um termo tem 1-3 cliques e 0 conversoes, isso NAO e evidencia de termo ruim. Amostra insuficiente. Classifique como MANTER (dar mais tempo) a menos que o termo seja claramente irrelevante.

7. **CONFLITO COM KEYWORDS**: NUNCA sugira negativar um termo/padrao que bloquearia uma keyword positiva ativa. Ex: negativar "cardiologista" em PHRASE bloquearia a keyword "cardiologista particular". Confira SEMPRE as keywords positivas acima.

## INSTRUCOES

1. Para cada termo, classifique como NEGATIVAR, MANTER ou DUVIDA
2. Para NEGATIVAR: indique o match_type e justificativa:
   - PHRASE: quando a PALAVRA/FRASE e universalmente irrelevante (ex: "gratis", "sus"). Bloqueia QUALQUER busca que contenha essa frase. Ideal para padroes n-gram recorrentes.
   - EXACT: quando APENAS aquele termo especifico e ruim, mas partes dele podem ser boas.
   Regra: prefira PHRASE para padroes recorrentes. Use EXACT quando ha risco de bloquear termos bons.
3. Se o termo tem mais de 80 caracteres, extraia a PALAVRA ou FRASE problematica (max 80 chars) que deve ser negativada, nao o termo inteiro
4. NAO sugira negativar termos que o gestor ja rejeitou no historico
5. Termos com conversoes DEVEM ser MANTIDOS (sem excecao)
6. Use DUVIDA apenas quando genuinamente nao conseguir decidir com as informacoes disponiveis — NAO use como "precaucao"
7. Seja ASSERTIVO: a maioria dos termos sera MANTER. So NEGATIVAR termos claramente irrelevantes.
8. Voce PODE sugerir negativar um PADRAO n-gram (fragmento recorrente) em vez de cada termo individual. Nesse caso, use o padrao como "term" e match_type "PHRASE". Mais eficiente quando varios termos compartilham a mesma palavra/frase irrelevante.

## CRITERIOS PARA NEGATIVAR (deve ser OBVIO):
- Especialidade/servico que o cliente CLARAMENTE nao oferece (ex: "dentista" para cardiologista)
- Termos com "gratis", "sus", "plano de saude" (se nas conversas/reunioes ficou claro que nao atende convenio)
- Nomes de concorrentes (outros medicos/clinicas especificos)
- Localizacoes DISTANTES (outro estado, outra regiao do pais)
- Termos completamente fora do contexto (ex: "receita de bolo" para medico)

## CRITERIOS PARA MANTER (padrao — na duvida, MANTER):
- Termos relacionados a especialidade do cliente
- Termos com conversoes (qualquer quantidade)
- Termos com poucos cliques (amostra insuficiente)
- Variacoes do nome do cliente ou da clinica
- Termos de servicos que aparecem nas campanhas
- Termos de cidades da regiao metropolitana
- Termos com intencao comercial (particular, agendar, telefone, preco)

## CRITERIOS PARA DUVIDA (usar com moderacao):
- Termo ambiguo que REALMENTE precisa de confirmacao humana
- Servico que nao aparece nas campanhas E nao foi mencionado nas conversas
- Localidade que nao e claramente na area de atendimento

Retorne APENAS um JSON valido (sem markdown, sem ```):

{{"negativar": [{{"term": "termo a negativar", "match_type": "PHRASE", "motivo": "justificativa curta", "spend": 0.00, "conversions": 0}}], "manter": [{{"term": "termo bom", "motivo": "justificativa curta"}}], "duvida": [{{"term": "termo duvidoso", "match_type": "PHRASE", "motivo": "por que tem duvida", "spend": 0.00, "conversions": 0}}]}}"""


class AIAnalyzer:
    """Analisa termos de pesquisa com Claude Sonnet"""

    def __init__(self, api_key: str, model: str = "claude-sonnet-5-6",
                 max_tokens: int = 16000, effort: Optional[str] = None):
        self.client = anthropic.Anthropic(api_key=api_key)
        self.model = model
        self.max_tokens = max_tokens
        self.effort = effort
        self.total_input_tokens = 0
        self.total_output_tokens = 0

    def analyze_terms(self, client_name: str, search_terms: list,
                      context: dict, history: dict,
                      existing_negatives: list,
                      location_targets: list = None,
                      positive_keywords: list = None,
                      ngram_patterns: str = "") -> Optional[dict]:
        """
        Analisa termos de pesquisa com contexto completo.

        Args:
            client_name: Nome do cliente
            search_terms: Lista de dicts com termos e métricas
            context: Dict com 'zoom' e 'whatsapp'
            history: Dict com 'negativados_recentes' e 'rejeitados'
            existing_negatives: Lista de dicts com negativos existentes
            location_targets: Lista de dicts com segmentação geográfica
            positive_keywords: Lista de strings com keywords positivas ativas

        Returns:
            Dict com 'negativar', 'manter', 'duvida' ou None se erro
        """
        # Formatar termos para o prompt
        termos_lines = []
        for t in search_terms:
            termos_lines.append(
                f"- \"{t['term']}\" | Campanha: {t['campaign']} | "
                f"Cliques: {t['clicks']} | Custo: R${t['spend']:.2f} | "
                f"Conversões: {t['conversions']}"
            )
        termos_str = '\n'.join(termos_lines) if termos_lines else "Nenhum termo novo."

        # Formatar histórico
        hist_neg = '\n'.join(
            f"- \"{h['term']}\" — {h.get('motivo', '')}"
            for h in history.get('negativados_recentes', [])
        ) or "Nenhum historico ainda."

        hist_rej = '\n'.join(
            f"- \"{h['term']}\" — {h.get('motivo', '')}"
            for h in history.get('rejeitados', [])
        ) or "Nenhuma rejeicao."

        # Formatar negativos existentes
        neg_existentes = '\n'.join(
            f"- \"{n['term']}\" [{n['match_type']}] em {n['campaign']}"
            for n in existing_negatives[:100]
        ) or "Nenhum negativo existente."

        # Formatar segmentação geográfica
        if location_targets:
            geo_lines = []
            seen = set()
            for loc in location_targets:
                key = f"{loc['campaign']}:{loc['location']}"
                if key not in seen:
                    seen.add(key)
                    tipo = "EXCLUÍDA" if loc.get('negative') else "INCLUÍDA"
                    geo_lines.append(f"- Campanha \"{loc['campaign']}\" → {loc['location']} ({tipo})")
            geo_str = '\n'.join(geo_lines)
        else:
            geo_str = "Segmentacao geografica nao disponivel."

        # Formatar keywords positivas
        if positive_keywords:
            kw_str = '\n'.join(f'- "{kw}"' for kw in positive_keywords[:80])
        else:
            kw_str = "Nenhuma keyword positiva encontrada."

        prompt = PROMPT_NEGATION.format(
            client_name=client_name,
            zoom_content=context.get('zoom', 'Nenhuma reunião encontrada.'),
            whatsapp_content=context.get('whatsapp', 'Nenhuma conversa encontrada.'),
            historico_negativados=hist_neg,
            historico_rejeitados=hist_rej,
            segmentacao_geografica=geo_str,
            keywords_positivas=kw_str,
            negativos_existentes=neg_existentes,
            termos_lista=termos_str,
            ngram_patterns=ngram_patterns or "Nenhum padrao recorrente detectado.",
        )

        try:
            params = {
                "model": self.model,
                "max_tokens": self.max_tokens,
                "messages": [{"role": "user", "content": prompt}],
            }
            if self.effort:
                params["output_config"] = {"effort": self.effort}
            response = self.client.messages.create(**params)

            self.total_input_tokens += response.usage.input_tokens
            self.total_output_tokens += response.usage.output_tokens

            if response.stop_reason == "max_tokens":
                print(f"[ERRO] Resposta cortada para {client_name}: "
                      f"aumente max_tokens_resposta no config.yaml")
                return None
            if response.stop_reason == "refusal":
                print(f"[ERRO] A IA recusou a análise de {client_name}")
                return None

            # A resposta pode começar com um bloco de raciocínio: usar só os de texto
            texto = "".join(b.text for b in response.content if b.type == "text")
            result = self._parse_response(texto)

            if result:
                # Enriquecer com métricas dos termos originais
                terms_map = {t['term'].lower(): t for t in search_terms}
                for category in ['negativar', 'duvida']:
                    for item in result.get(category, []):
                        original = terms_map.get(item['term'].lower(), {})
                        item['spend'] = item.get('spend', 0) or original.get('spend', 0)
                        item['conversions'] = item.get('conversions', 0) or original.get('conversions', 0)
                        item['clicks'] = original.get('clicks', 0)
                        item['campaign'] = original.get('campaign', '')
                        item['campaign_id'] = original.get('campaign_id', 0)
                        # Propagar lista de todas as campanhas onde o termo aparece
                        item['campaigns'] = original.get('campaigns', [{'id': item['campaign_id'], 'name': item['campaign']}])

            return result

        except anthropic.NotFoundError as e:
            print(f"[ERRO] O modelo {self.model} não está disponível. "
                  f"Troque modelo_ia no config.yaml. Detalhe: {e}")
            return None
        except Exception as e:
            print(f"[ERRO] Claude API para {client_name}: {e}")
            return None

    def _parse_response(self, text: str) -> Optional[dict]:
        """Tenta parsear JSON da resposta da IA com fallbacks"""
        # Tentar parse direto
        try:
            return json.loads(text)
        except json.JSONDecodeError:
            pass

        # Tentar extrair JSON de dentro de markdown
        json_match = re.search(r'```(?:json)?\s*(\{.*?\})\s*```', text, re.DOTALL)
        if json_match:
            try:
                return json.loads(json_match.group(1))
            except json.JSONDecodeError:
                pass

        # Tentar encontrar o JSON em qualquer lugar do texto
        brace_start = text.find('{')
        brace_end = text.rfind('}')
        if brace_start >= 0 and brace_end > brace_start:
            try:
                return json.loads(text[brace_start:brace_end + 1])
            except json.JSONDecodeError:
                pass

        print(f"[ERRO] Não foi possível parsear resposta da IA: {text[:200]}...")
        return None

    def get_token_usage(self) -> dict:
        """Retorna uso total de tokens na sessão"""
        return {
            'input_tokens': self.total_input_tokens,
            'output_tokens': self.total_output_tokens,
        }


def check_conflicts(negatives: list, positive_keywords: list) -> list:
    """
    Verifica se negativos propostos conflitam com keywords positivas ativas.

    PHRASE negative "X" bloqueia qualquer keyword que CONTENHA "X".
    EXACT negative "X" bloqueia apenas keyword exatamente igual a "X".

    Returns:
        Lista de dicts com 'negative', 'positive', 'match_type'
    """
    if not negatives or not positive_keywords:
        return []

    conflicts = []
    pos_lower = [kw.lower() for kw in positive_keywords]

    for neg in negatives:
        term = neg['term'].lower()
        match_type = neg.get('match_type', 'PHRASE')

        for pos_kw in pos_lower:
            conflict = False
            if match_type == 'EXACT' and term == pos_kw:
                conflict = True
            elif match_type == 'PHRASE' and term in pos_kw:
                conflict = True

            if conflict:
                conflicts.append({
                    'negative': neg['term'],
                    'positive': pos_kw,
                    'match_type': match_type,
                })
                break  # Um conflito por negativo já basta para flaggar

    return conflicts

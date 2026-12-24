"""
Módulo para análise de termos de pesquisa com IA (Claude Sonnet).
Classifica termos como: NEGATIVAR, MANTER ou DÚVIDA.
"""
import json
from typing import Optional

import anthropic

from src.ngram_analyzer import totals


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
                      ngram_patterns: str = "") -> dict:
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
            Dict com 'negativar', 'manter' e 'duvida'

        Raises:
            RuntimeError: a IA não respondeu o que foi pedido. A mensagem diz por quê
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
            f"- \"{h['term']}\": {h['motivo']}"
            for h in history['negativados_recentes']
        ) or "Nenhum historico ainda."

        hist_rej = '\n'.join(
            f"- \"{h['term']}\": {h['motivo']}"
            for h in history['rejeitados']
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

        params = {
            "model": self.model,
            "max_tokens": self.max_tokens,
            "messages": [{"role": "user", "content": prompt}],
        }
        if self.effort:
            params["output_config"] = {"effort": self.effort}
        try:
            response = self.client.messages.create(**params)
        except anthropic.NotFoundError as e:
            raise RuntimeError(f"o modelo {self.model} não está disponível: troque modelo_ia no config.yaml") from e

        self.total_input_tokens += response.usage.input_tokens
        self.total_output_tokens += response.usage.output_tokens

        if response.stop_reason == "max_tokens":
            raise RuntimeError("a resposta da IA foi cortada: aumente max_tokens_resposta no config.yaml")
        if response.stop_reason == "refusal":
            raise RuntimeError("a IA recusou esta análise")

        # A resposta pode começar com um bloco de raciocínio: usar só os de texto
        return self._parse_response("".join(b.text for b in response.content if b.type == "text"))

    def _parse_response(self, text: str) -> dict:
        """Lê o JSON da resposta da IA, sozinho ou no meio de outro texto"""
        try:
            return json.loads(text[text.find('{'):text.rfind('}') + 1])
        except json.JSONDecodeError as e:
            print(f"[ERRO] Resposta da IA: {text[:200]}...")
            raise RuntimeError("a IA respondeu fora do formato combinado") from e


def review(analysis: dict, new_terms: list, searches: list,
           positive_keywords: list, protected: list, refused: set) -> dict:
    """
    Confere as sugestões da IA com os números da conta, antes de a pessoa ver.

    Gasto, cliques e conversões vêm das buscas que o negativo bloqueia, nunca do que a IA escreveu.
    O que a pessoa já recusou não volta. O que pode custar venda vai para DÚVIDA, com o motivo.

    Args:
        analysis: Resposta da IA
        new_terms: Termos que a IA analisou, com 'campaigns'
        searches: Todas as buscas do período, inclusive as já decididas
        positive_keywords: Palavras-chave que o cliente paga
        protected: Palavras protegidas do config.yaml
        refused: Termos que a pessoa decidiu não negativar, em minúsculas
    """
    originals = {t['term'].lower(): t for t in new_terms}
    all_campaigns = list({c['id']: c for t in new_terms for c in t['campaigns']}.values())
    result = {'negativar': [], 'duvida': [], 'manter': analysis.get('manter') or []}

    for category in ('negativar', 'duvida'):
        for item in analysis.get(category) or []:
            term = item['term'].lower()
            if term in refused:
                continue
            item['match_type'] = 'EXACT' if item.get('match_type') == 'EXACT' else 'PHRASE'
            item.update(totals([item], searches))
            # Padrão não é uma busca da lista: vale para todas as campanhas da análise
            item['is_pattern'] = term not in originals
            item['campaigns'] = all_campaigns if item['is_pattern'] else originals[term]['campaigns']

            risk = _risk(item, positive_keywords, protected)
            if risk:
                item['motivo'] = f"{risk}. {item.get('motivo') or ''}".strip()
            result['duvida' if risk else category].append(item)

    return result


def _risk(item: dict, positive_keywords: list, protected: list) -> str:
    """Por que este negativo não pode entrar em "Aprovar Todos", ou '' se pode"""
    conflicts = check_conflicts([item], positive_keywords)
    if conflicts:
        return f"CONFLITO: bloqueia a palavra-chave '{conflicts[0]['positive']}'"
    word = next((p for p in protected if p.lower() in item['term'].lower()), None)
    if word:
        return f"PROTEGIDO: contém '{word}'"
    return "JÁ CONVERTEU" if item['conversions'] else ""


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

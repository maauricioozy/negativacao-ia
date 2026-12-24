"""
Análise de n-grams para identificar padrões recorrentes em termos de pesquisa.
Permite negativação por PHRASE match de padrões ao invés de termos individuais.
"""

# Stop words para 1-grams (comuns demais para serem úteis sozinhas)
STOP_WORDS = {
    'de', 'do', 'da', 'dos', 'das', 'em', 'no', 'na', 'nos', 'nas',
    'o', 'a', 'os', 'as', 'um', 'uma', 'uns', 'umas',
    'e', 'ou', 'para', 'por', 'com', 'que', 'se', 'como',
    'ao', 'me', 'mim', 'te', 'mais', 'muito',
}


def analyze_ngrams(search_terms, min_frequency=2, max_results=15):
    """
    Analisa n-grams dos termos de pesquisa e identifica padrões recorrentes.

    Args:
        search_terms: Lista de dicts com 'term', 'spend', 'clicks', 'conversions'
        min_frequency: Frequência mínima para considerar um padrão (default: 2)
        max_results: Máximo de padrões a retornar

    Returns:
        Lista de dicts com 'pattern', 'n', 'count', 'total_spend',
        'total_clicks', 'total_conversions', 'terms'
    """
    ngram_data = {}

    for t in search_terms:
        term = t['term'].lower().strip()
        spend = t.get('spend', 0)
        clicks = t.get('clicks', 0)
        conversions = t.get('conversions', 0)
        seen = set()

        words = term.split()
        for n in (1, 2, 3):
            if len(words) < n:
                continue
            for i in range(len(words) - n + 1):
                gram = ' '.join(words[i:i + n])

                # Pular stop words para 1-grams
                if n == 1 and gram in STOP_WORDS:
                    continue

                # Pular se gram == termo inteiro (não é padrão, é o próprio termo)
                if gram == term:
                    continue

                # Evitar contar mesmo gram 2x para o mesmo termo
                if gram in seen:
                    continue
                seen.add(gram)

                if gram not in ngram_data:
                    ngram_data[gram] = {
                        'pattern': gram,
                        'n': n,
                        'count': 0,
                        'total_spend': 0,
                        'total_clicks': 0,
                        'total_conversions': 0,
                        'terms': [],
                    }

                d = ngram_data[gram]
                d['count'] += 1
                d['total_spend'] += spend
                d['total_clicks'] += clicks
                d['total_conversions'] += conversions
                d['terms'].append(term)

    # Filtrar por frequência mínima
    patterns = [v for v in ngram_data.values() if v['count'] >= min_frequency]

    # Remover n-grams menores redundantes (substring de maiores com mesma frequência)
    patterns = _remove_redundant(patterns)

    # Ordenar por impacto (frequência * gasto)
    patterns.sort(key=lambda x: x['count'] * (x['total_spend'] + 1), reverse=True)

    # Arredondar valores
    for p in patterns:
        p['total_spend'] = round(p['total_spend'], 2)

    return patterns[:max_results]


def blocks(negative, term):
    """O negativo bloqueia esta busca? Frase pega quem contém as palavras na mesma ordem; exata, só a busca igual"""
    neg, term = negative['term'].lower(), term.lower()
    return neg == term if negative.get('match_type') == 'EXACT' else f' {neg} ' in f' {term} '


def totals(negatives, terms):
    """Soma gasto, cliques e conversões das buscas que estes negativos bloqueiam, sem contar a mesma busca duas vezes"""
    hit = [t for t in terms if any(blocks(n, t['term']) for n in negatives)]
    return {k: round(sum(t[k] for t in hit), 2) for k in ('spend', 'clicks', 'conversions')}


def weekly_spend(negatives, terms, days):
    """Gasto por semana das buscas que estes negativos bloqueiam. `terms` são as buscas dos últimos `days` dias"""
    return round(totals(negatives, terms)['spend'] * 7 / days, 2)


def _remove_redundant(patterns):
    """Remove n-grams menores que são substring de maiores com mesma frequência"""
    to_remove = set()
    for big in patterns:
        for small in patterns:
            if small['pattern'] == big['pattern']:
                continue
            if (small['n'] < big['n']
                    and small['pattern'] in big['pattern']
                    and small['count'] == big['count']):
                to_remove.add(small['pattern'])

    return [p for p in patterns if p['pattern'] not in to_remove]


def format_for_prompt(patterns):
    """Formata padrões n-gram para inclusão no prompt da IA"""
    if not patterns:
        return "Nenhum padrao recorrente detectado."

    lines = []
    for p in patterns:
        examples = ', '.join(f'"{t}"' for t in p['terms'][:3])
        if len(p['terms']) > 3:
            examples += f' (+{len(p["terms"]) - 3})'

        conv_note = ""
        if p['total_conversions'] > 0:
            conv_note = f" | {p['total_conversions']} conv!"

        lines.append(
            f'- "{p["pattern"]}" → {p["count"]} termos '
            f'(R${p["total_spend"]:.2f} | {p["total_clicks"]} cliq{conv_note})'
        )
        lines.append(f'  Termos: {examples}')

    return '\n'.join(lines)

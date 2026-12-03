"""Deterministic search helpers: synonyms, tokenising and fuzzy ranking.

This is the first step of the AI plan: a cheap, offline "smart" search that
needs no external model. It expands common Indian food synonyms and falls back
to fuzzy ranking when exact matches are thin.

The design is deliberately conservative. A language model is not used to
invent results; every suggestion comes from the food table.
"""
from __future__ import annotations

import difflib
import re

STOPWORDS = {"a", "an", "and", "of", "the", "with", "for", "in", "on", "some"}

# Each group is a set of interchangeable names. Matching any member finds all.
SYNONYM_GROUPS = [
    {"roti", "chapati", "chapatti", "phulka", "rotli"},
    {"curd", "yogurt", "yoghurt", "dahi"},
    {"paneer", "cottage cheese"},
    {"poha", "pohe", "flattened rice"},
    {"idli", "idly"},
    {"dosa", "dose", "dosai"},
    {"brinjal", "eggplant", "aubergine", "baingan"},
    {"okra", "bhindi", "ladyfinger", "lady finger"},
    {"chickpea", "chickpeas", "chana", "chole", "gram"},
    {"kidney bean", "kidney beans", "rajma"},
    {"lentil", "lentils", "dal", "daal", "dhal"},
    {"rice", "chawal"},
    {"wheat", "atta", "gehu"},
    {"chai", "tea"},
    {"coriander", "cilantro", "dhania"},
    {"cumin", "jeera"},
    {"turmeric", "haldi"},
    {"ghee", "clarified butter"},
    {"sugar", "cheeni"},
    {"salt", "namak"},
    {"milk", "doodh"},
    {"egg", "eggs", "anda"},
    {"chicken", "murgh"},
    {"fish", "machli"},
    {"banana", "kela"},
    {"apple", "seb"},
    {"mango", "aam"},
    {"potato", "aloo", "alu"},
    {"tomato", "tamatar"},
    {"onion", "pyaz", "pyaaz"},
    {"spinach", "palak"},
    {"cauliflower", "gobi"},
    {"cabbage", "patta gobi"},
    {"peas", "matar"},
    {"carrot", "gajar"},
    {"beetroot", "chukandar"},
    {"peanut", "groundnut", "moongphali"},
    {"sesame", "til", "gingelly"},
    {"mustard", "sarson", "rai"},
]

_SYNONYMS: dict[str, set[str]] = {}
for _group in SYNONYM_GROUPS:
    for _word in _group:
        _SYNONYMS.setdefault(_word, set()).update(_group)

_WORD_RE = re.compile(r"[a-z0-9]+")


def tokenize(value: str) -> list[str]:
    if not value:
        return []
    words = _WORD_RE.findall(value.lower())
    return [word for word in words if word not in STOPWORDS]


def expand(token: str) -> list[str]:
    """Return the token plus every synonym in its group."""
    return sorted({token, *_SYNONYMS.get(token, set())})


def query_terms(value: str) -> list[list[str]]:
    """One group of alternatives per token, for AND-of-OR matching."""
    return [expand(token) for token in tokenize(value)]


def normalise(value: str) -> str:
    return " ".join(tokenize(value))


def score(candidate: str, query: str) -> float:
    """A 0 to 1 relevance score. Exact and prefix matches rank highest."""
    cand = normalise(candidate)
    query = normalise(query)
    if not cand or not query:
        return 0.0
    if cand == query:
        return 1.0
    if cand.startswith(query):
        return 0.95
    if query in cand:
        return 0.85

    cand_tokens = cand.split()
    query_tokens = query.split()

    # Compare the query against the closest individual candidate token. This
    # lets "panner" find "Paneer, full fat" without rewarding long names.
    best_token = 0.0
    for candidate_token in cand_tokens:
        for query_token in query_tokens:
            best_token = max(
                best_token,
                difflib.SequenceMatcher(None, candidate_token, query_token).ratio(),
            )

    full = difflib.SequenceMatcher(None, cand, query).ratio()
    overlap = len(set(cand_tokens) & set(query_tokens)) / max(1, len(query_tokens))
    return max(full, best_token, overlap * 0.9)


def _sort_key(item, key):
    value = key(item)
    return str(value) if not isinstance(value, str) else value


def rank(items, query, key=lambda item: item, limit=None, threshold=0.45):
    scored = [(score(key(item), query), item) for item in items]
    scored.sort(key=lambda pair: (-pair[0], _sort_key(pair[1], key)))
    results = [item for value, item in scored if value > threshold]
    return results[:limit] if limit else results


def suggest(query: str, queryset, limit: int = 8):
    """Exact database matches first; fuzzy ranking only when they are thin."""
    from django.db.models import Q

    terms = query_terms(query)
    if not terms:
        return []

    condition = Q()
    for alternatives in terms:
        inner = Q()
        for term in alternatives:
            inner |= (
                Q(name__icontains=term)
                | Q(aliases__icontains=term)
                | Q(description__icontains=term)
                | Q(category__name__icontains=term)
            )
        condition &= inner

    def searchable(food):
        return f"{food.name} {food.aliases}"

    exact = list(queryset.filter(condition)[: limit * 4])
    if exact:
        return rank(exact, query, key=searchable, limit=limit)

    # No direct match: allow typo-tolerant results, but only close ones. This
    # keeps "panner" -> "Paneer" without padding the list with unrelated foods.
    pool = list(queryset[:400])
    return rank(pool, query, key=searchable, limit=limit, threshold=0.62)

import re

from .preprocessing import normalize_for_match


def skill_terms(skill) -> set[str]:
    return {term for term in (normalize_for_match(t) for t in [skill.name, *(skill.aliases or [])]) if term}


def find_skills(skills, *, cv_skills, cv_text: str) -> tuple[list, list]:
    known = {normalize_for_match(s) for s in cv_skills}
    text = normalize_for_match(cv_text)
    found, missing = [], []
    for skill in skills:
        terms = skill_terms(skill)
        hit = bool(terms & known) or any(_contains(text, term) for term in terms)
        (found if hit else missing).append(skill)
    return found, missing


def _contains(text: str, term: str) -> bool:
    return re.search(rf'(?<![a-z0-9]){re.escape(term)}(?![a-z0-9])', text) is not None

from collections.abc import Iterable

from common.utils import vn_slugify

from .models import Skill

SKILL_NAME_MAX_LENGTH = 100


def clean_skill_name(name) -> str:
    return ' '.join(str(name or '').split())[:SKILL_NAME_MAX_LENGTH]


def skill_slug(name: str) -> str:
    text = clean_skill_name(name).lower()
    text = text.replace('+', ' plus ').replace('#', ' sharp ').replace('.', ' dot ')
    return vn_slugify(text, 120)


def resolve_skills(names: Iterable[str]) -> list[Skill | None]:
    names = [clean_skill_name(n) for n in names]
    slugs = {n: skill_slug(n) for n in names if n}
    existing = {s.slug: s for s in Skill.objects.filter(slug__in=set(slugs.values()))}

    result = []
    for name in names:
        slug = slugs.get(name)
        if not slug:
            result.append(None)
            continue
        skill = existing.get(slug) or _find_by_alias(name)
        if skill is None:
            skill, _ = Skill.objects.get_or_create(slug=slug, defaults={'name': name, 'is_verified': False})
        existing[slug] = skill
        result.append(skill)
    return result


def _find_by_alias(name: str) -> Skill | None:
    target = name.lower()
    for skill in Skill.objects.filter(aliases__icontains=name):
        if any(str(alias).lower() == target for alias in skill.aliases):
            return skill
    return None

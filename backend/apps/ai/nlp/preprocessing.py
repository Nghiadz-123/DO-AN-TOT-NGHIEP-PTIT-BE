from apps.catalog.choices import JobLevel
from common.utils import strip_accents

MAX_PROMPT_CV_CHARS = 20_000
MAX_JOB_LINES = 20


def normalize_for_match(text: str) -> str:
    return ' '.join(strip_accents(text or '').lower().split())


def clip(text: str, limit: int) -> str:
    text = (text or '').strip()
    return text if len(text) <= limit else text[:limit].rstrip() + '…'


def lines(text: str) -> list[str]:
    return [line.strip(' \t-•*+') for line in (text or '').splitlines() if line.strip(' \t-•*+')]


def years(value) -> str:
    return f'{float(value or 0):g}'


def level_label(level: str) -> str:
    return JobLevel(level).label if level in JobLevel.values else (level or '')


def cv_prompt_text(cv) -> str:
    return clip(cv.raw_text, MAX_PROMPT_CV_CHARS)


def job_brief(job, *, max_lines: int = MAX_JOB_LINES) -> dict:
    job_skills = list(job.job_skills.all())
    return {
        'title': job.title,
        'company': job.company.name,
        'level': level_label(job.level),
        'min_years_experience': float(job.min_years_experience or 0),
        'required_skills': [js.skill.name for js in job_skills if js.is_required],
        'nice_to_have_skills': [js.skill.name for js in job_skills if not js.is_required],
        'responsibilities': lines(job.description)[:max_lines],
        'requirements': lines(job.requirements)[:max_lines],
        'location': job.location.name if job.location_id else None,
    }

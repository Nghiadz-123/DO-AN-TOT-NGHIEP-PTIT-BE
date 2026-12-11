from django.db.models import Q
from django.utils import timezone

from .models import JobStatus

PUBLISH, PAUSE, CLOSE, DELETE = 'publish', 'pause', 'close', 'delete'

ACTION_SOURCES = {
    PUBLISH: {JobStatus.DRAFT, JobStatus.PAUSED, JobStatus.CLOSED},
    PAUSE: {JobStatus.PUBLISHED},
    CLOSE: {JobStatus.PUBLISHED, JobStatus.PAUSED, JobStatus.EXPIRED},
}


def today():
    return timezone.localdate()


def effective_status(job) -> str:
    if job.status == JobStatus.PUBLISHED and job.deadline and job.deadline < today():
        return JobStatus.EXPIRED
    return job.status


def is_accepting_applications(job) -> bool:
    return not job.is_deleted and effective_status(job) == JobStatus.PUBLISHED


def can(action: str, job) -> bool:
    return effective_status(job) in ACTION_SOURCES[action]


def allowed_actions(job, *, has_applications: bool) -> list[str]:
    actions = [action for action in (PUBLISH, PAUSE, CLOSE) if can(action, job)]
    if not has_applications:
        actions.append(DELETE)
    return actions


def status_q(status: str, prefix: str = '') -> Q:
    def q(**lookups):
        return Q(**{f'{prefix}{field}': value for field, value in lookups.items()})

    if status == JobStatus.EXPIRED:
        return q(status=JobStatus.EXPIRED) | q(status=JobStatus.PUBLISHED, deadline__lt=today())
    if status == JobStatus.PUBLISHED:
        return q(status=JobStatus.PUBLISHED) & (q(deadline__isnull=True) | q(deadline__gte=today()))
    return q(status=status)

from apps.accounts.models import User
from apps.employers.models import Company
from apps.jobs.models import Job


def update_user(user: User, *, is_active: bool | None = None, role: str | None = None) -> User:
    fields = []
    if is_active is not None:
        user.is_active = is_active
        fields.append('is_active')
    if role is not None:
        user.role = role
        fields.append('role')
    if fields:
        user.save(update_fields=[*fields, 'updated_at'])
    return user


def set_company_verification(company: Company, verification_status: str) -> Company:
    company.verification_status = verification_status
    company.save(update_fields=['verification_status', 'updated_at'])
    return company


def set_job_status(job: Job, status: str) -> Job:
    job.status = status
    job.save(update_fields=['status', 'updated_at'])
    return job

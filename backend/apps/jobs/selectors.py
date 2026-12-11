from django.db.models import Count, Prefetch, Q

from apps.employers.models import Company

from . import workflow
from .models import Job, JobSkill, JobStatus

_SKILLS_PREFETCH = Prefetch('job_skills', queryset=JobSkill.objects.select_related('skill'))


def employer_jobs(company):
    return (
        Job.objects.filter(company=company)
        .select_related('company', 'location', 'industry', 'created_by')
        .prefetch_related(_SKILLS_PREFETCH)
        .annotate(
            applicant_count=Count('applications', distinct=True),
            new_applicant_count=Count('applications', filter=Q(applications__status='applied'), distinct=True),
        )
    )


def public_jobs():
    return (
        Job.objects.filter(workflow.status_q(JobStatus.PUBLISHED), company__deleted_at__isnull=True)
        .select_related('company', 'location', 'industry')
        .prefetch_related(_SKILLS_PREFETCH)
    )


def public_job_detail_queryset():
    return (
        Job.objects.exclude(status=JobStatus.DRAFT)
        .filter(company__deleted_at__isnull=True)
        .select_related('company', 'location', 'industry')
        .prefetch_related(_SKILLS_PREFETCH)
    )


def public_companies():
    open_jobs = workflow.status_q(JobStatus.PUBLISHED, prefix='jobs__') & Q(jobs__deleted_at__isnull=True)
    return Company.objects.select_related('location', 'industry').annotate(
        open_job_count=Count('jobs', filter=open_jobs, distinct=True)
    )

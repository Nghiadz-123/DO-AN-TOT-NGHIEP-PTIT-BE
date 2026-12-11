from django.db.models import Exists, OuterRef, Subquery

from apps.jobs import selectors as job_selectors

from .models import FavoriteCompany, FavoriteJob


def favorite_jobs(candidate):
    favorites = FavoriteJob.objects.filter(candidate=candidate, job=OuterRef('pk'))
    return (
        job_selectors.public_job_detail_queryset()
        .filter(Exists(favorites))
        .annotate(favorited_at=Subquery(favorites.values('created_at')[:1]))
        .order_by('-favorited_at')
    )


def favorite_companies(candidate):
    favorites = FavoriteCompany.objects.filter(candidate=candidate, company=OuterRef('pk'))
    return (
        job_selectors.public_companies()
        .filter(Exists(favorites))
        .annotate(favorited_at=Subquery(favorites.values('created_at')[:1]))
        .order_by('-favorited_at')
    )


def favorite_ids(candidate) -> dict:
    visible_jobs = job_selectors.public_job_detail_queryset()
    return {
        'jobs': list(
            FavoriteJob.objects.filter(candidate=candidate, job__in=visible_jobs).values_list('job_id', flat=True)
        ),
        'companies': list(
            FavoriteCompany.objects.filter(candidate=candidate, company__deleted_at__isnull=True)
            .values_list('company_id', flat=True)
        ),
    }

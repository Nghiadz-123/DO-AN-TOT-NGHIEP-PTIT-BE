from django.db.models import Q

from .models import CandidateProfile


def get_candidate_profile(user) -> CandidateProfile | None:
    if not user or not user.is_authenticated:
        return None
    return CandidateProfile.objects.select_related('user', 'location').filter(user=user).first()


def _active():
    return CandidateProfile.objects.filter(user__is_active=True, user__deleted_at__isnull=True)


def public_candidates():
    return _active().filter(is_public=True)


def discoverable_candidates(company):
    applied = CandidateProfile.objects.filter(applications__job__company=company).values('pk')
    return _active().filter(Q(is_public=True) | Q(pk__in=applied))

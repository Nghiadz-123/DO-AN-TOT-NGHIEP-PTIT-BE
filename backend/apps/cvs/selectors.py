from django.db.models import Count

from .models import CV, CVBuilderDocument


def candidate_cvs(candidate):
    return CV.objects.filter(candidate=candidate).annotate(application_count=Count('applications'))


def get_candidate_cv(candidate, cv_id) -> CV | None:
    return CV.objects.filter(candidate=candidate, pk=cv_id).first()


def get_default_cv(candidate) -> CV | None:
    return CV.objects.filter(candidate=candidate, is_default=True).first()


def get_builder_document(candidate) -> CVBuilderDocument | None:
    return CVBuilderDocument.objects.filter(candidate=candidate).first()

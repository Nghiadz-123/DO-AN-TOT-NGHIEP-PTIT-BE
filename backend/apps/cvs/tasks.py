from django.db import transaction

from .models import CV


def enqueue_parse(cv: CV) -> None:
    cv_id = cv.pk
    transaction.on_commit(lambda: parse_cv_task(cv_id), robust=True)


def parse_cv_task(cv_id) -> None:
    from .services import parse_cv

    cv = CV.objects.filter(pk=cv_id).first()
    if cv is None:
        return
    parse_cv(cv)

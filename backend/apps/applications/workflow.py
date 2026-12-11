from .models import ApplicationStatus as S

TRANSITIONS: dict[str, tuple[str, ...]] = {
    S.APPLIED: (S.SCREENING, S.INTERVIEW, S.REJECTED),
    S.SCREENING: (S.INTERVIEW, S.REJECTED),
    S.INTERVIEW: (S.OFFER, S.REJECTED),
    S.OFFER: (S.HIRED, S.REJECTED),
    S.REJECTED: (S.SCREENING,),
    S.HIRED: (),
    S.WITHDRAWN: (),
}

EMPLOYER_TARGET_STATUSES = (S.SCREENING, S.INTERVIEW, S.OFFER, S.HIRED, S.REJECTED)

IN_PROGRESS_STATUSES = (S.SCREENING, S.INTERVIEW, S.OFFER)

CANDIDATE_WITHDRAWABLE_STATUSES = (S.APPLIED, *IN_PROGRESS_STATUSES)


def allowed_transitions(status: str) -> list[str]:
    return list(TRANSITIONS.get(status, ()))


def can_transition(from_status: str, to_status: str) -> bool:
    return to_status in TRANSITIONS.get(from_status, ())


def can_withdraw(status: str) -> bool:
    return status in CANDIDATE_WITHDRAWABLE_STATUSES

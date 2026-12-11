from django.dispatch import Signal

job_published = Signal()
job_updated = Signal()
job_unpublished = Signal()
job_deleted = Signal()

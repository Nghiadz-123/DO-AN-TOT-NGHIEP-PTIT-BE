import logging

from apps.jobs import selectors as job_selectors

from .llm.exceptions import AINotConfiguredError
from .services import cv_analysis
from .vectorstore import indexer

logger = logging.getLogger(__name__)


def on_cv_deleted(sender, cv, **kwargs):
    try:
        cv_analysis.delete_cv_data(cv)
    except Exception:
        logger.exception('Không xóa được dữ liệu AI của CV %s', cv.pk)


def on_job_changed(sender, job, **kwargs):
    try:
        indexer.sync_jobs(job_selectors.public_jobs().filter(pk=job.pk))
    except AINotConfiguredError:
        logger.info('Chưa cấu hình AI nên chưa embedding tin %s', job.pk)
    except Exception:
        logger.warning('Không embedding được tin %s, sẽ thử lại khi có ứng viên dùng gợi ý', job.pk, exc_info=True)

import logging

from . import services

logger = logging.getLogger(__name__)


def on_application_submitted(sender, application, **kwargs):
    try:
        services.mark_applied(application)
    except Exception:
        logger.exception('Không cập nhật được thư mời cho hồ sơ %s', application.pk)

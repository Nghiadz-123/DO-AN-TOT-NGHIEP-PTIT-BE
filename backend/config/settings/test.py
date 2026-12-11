import tempfile
from pathlib import Path

from .base import *  # noqa: F401,F403
from .base import REST_FRAMEWORK


PASSWORD_HASHERS = ['django.contrib.auth.hashers.MD5PasswordHasher']

_tmp = Path(tempfile.mkdtemp(prefix='ats-test-'))
MEDIA_ROOT = _tmp / 'media'
PRIVATE_MEDIA_ROOT = _tmp / 'private_media'

REST_FRAMEWORK['DEFAULT_THROTTLE_RATES'] = {key: None for key in REST_FRAMEWORK['DEFAULT_THROTTLE_RATES']}
EMPLOYER_REQUIRE_VERIFIED_COMPANY = False
CANDIDATE_MAX_CVS = 10
GEMINI_API_KEY = ''

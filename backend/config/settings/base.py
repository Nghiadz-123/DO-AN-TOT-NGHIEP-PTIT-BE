"""Cấu hình chung cho mọi môi trường. Biến môi trường đọc từ backend/.env (xem .env.example)."""
from datetime import timedelta
from pathlib import Path

import environ

BASE_DIR = Path(__file__).resolve().parent.parent.parent  # thư mục backend/

env = environ.Env()
if (BASE_DIR / '.env').exists():
    environ.Env.read_env(BASE_DIR / '.env')

SECRET_KEY = env('DJANGO_SECRET_KEY', default='django-insecure-dev-only-change-me')
DEBUG = env.bool('DJANGO_DEBUG', default=False)
ALLOWED_HOSTS = env.list('DJANGO_ALLOWED_HOSTS', default=['localhost', '127.0.0.1'])

INSTALLED_APPS = [
    'django.contrib.admin',
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'django.contrib.sessions',
    'django.contrib.messages',
    'django.contrib.staticfiles',
    # Third-party
    'rest_framework',
    'rest_framework_simplejwt.token_blacklist',
    'django_filters',
    'corsheaders',
    'drf_spectacular',
    # Module nghiệp vụ (theo thứ tự phụ thuộc)
    'apps.accounts',
    'apps.catalog',
    'apps.employers',
    'apps.candidates',
    'apps.cvs',
    'apps.jobs',
    'apps.applications',
    'apps.favorites',
    'apps.invitations',
    'apps.talents',
    'apps.ai',
    'apps.administration',
]

MIDDLEWARE = [
    'django.middleware.security.SecurityMiddleware',
    'corsheaders.middleware.CorsMiddleware',
    'django.contrib.sessions.middleware.SessionMiddleware',
    'django.middleware.common.CommonMiddleware',
    'django.middleware.csrf.CsrfViewMiddleware',
    'django.contrib.auth.middleware.AuthenticationMiddleware',
    'django.contrib.messages.middleware.MessageMiddleware',
    'django.middleware.clickjacking.XFrameOptionsMiddleware',
]

ROOT_URLCONF = 'config.urls'

TEMPLATES = [
    {
        'BACKEND': 'django.template.backends.django.DjangoTemplates',
        'DIRS': [],
        'APP_DIRS': True,
        'OPTIONS': {
            'context_processors': [
                'django.template.context_processors.request',
                'django.contrib.auth.context_processors.auth',
                'django.contrib.messages.context_processors.messages',
            ],
        },
    },
]

WSGI_APPLICATION = 'config.wsgi.application'
ASGI_APPLICATION = 'config.asgi.application'

# --- Database: PostgreSQL (thông tin kết nối khai báo trong .env, xem .env.example) ---
DATABASES = {
    'default': {
        'ENGINE': 'django.db.backends.postgresql',
        'NAME': env('DB_NAME', default='ats_db'),
        'USER': env('DB_USER', default='postgres'),
        'PASSWORD': env('DB_PASSWORD', default=''),
        'HOST': env('DB_HOST', default='localhost'),
        'PORT': env('DB_PORT', default='5432'),
        'CONN_MAX_AGE': 60,
        'CONN_HEALTH_CHECKS': True,  # kết nối giữ lại bị server đóng thì tự mở lại
        'OPTIONS': {'connect_timeout': 5},  # sai host / server chưa chạy: báo lỗi sau 5 giây thay vì treo
    }
}

AUTH_USER_MODEL = 'accounts.User'

# Chính sách mật khẩu: >= 8 ký tự, có chữ in hoa + chữ số + ký tự đặc biệt, không giống tên tài khoản (email),
# không trùng mật khẩu đã dùng trong 30 ngày. Thứ tự = thứ tự thông báo lỗi (frontend hiện lỗi đầu tiên).
AUTH_PASSWORD_VALIDATORS = [
    {'NAME': 'apps.accounts.validators.MinimumLengthValidator', 'OPTIONS': {'min_length': 8}},
    {'NAME': 'apps.accounts.validators.PasswordComplexityValidator'},
    {'NAME': 'apps.accounts.validators.UsernameNotInPasswordValidator'},
    {'NAME': 'django.contrib.auth.password_validation.UserAttributeSimilarityValidator'},
    {'NAME': 'django.contrib.auth.password_validation.CommonPasswordValidator'},
    {'NAME': 'django.contrib.auth.password_validation.NumericPasswordValidator'},
    {'NAME': 'apps.accounts.validators.PasswordHistoryValidator', 'OPTIONS': {'days': 30}},
]

LANGUAGE_CODE = 'vi'
TIME_ZONE = 'Asia/Ho_Chi_Minh'
USE_I18N = True
USE_TZ = True

STATIC_URL = 'static/'
STATIC_ROOT = BASE_DIR / 'staticfiles'

# File công khai (logo công ty) phục vụ qua MEDIA_URL
MEDIA_URL = '/media/'
MEDIA_ROOT = BASE_DIR / 'media'
# File riêng tư (CV): không có URL công khai, chỉ tải qua API có kiểm tra quyền
PRIVATE_MEDIA_ROOT = BASE_DIR / 'private_media'

DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'

# --- Django REST Framework ---
REST_FRAMEWORK = {
    'DEFAULT_AUTHENTICATION_CLASSES': ('rest_framework_simplejwt.authentication.JWTAuthentication',),
    'DEFAULT_PERMISSION_CLASSES': ('rest_framework.permissions.IsAuthenticated',),
    'DEFAULT_PAGINATION_CLASS': 'common.pagination.StandardPagination',
    'PAGE_SIZE': 20,
    'DEFAULT_FILTER_BACKENDS': (
        'django_filters.rest_framework.DjangoFilterBackend',
        'rest_framework.filters.OrderingFilter',
    ),
    'DEFAULT_SCHEMA_CLASS': 'drf_spectacular.openapi.AutoSchema',
    'EXCEPTION_HANDLER': 'common.exceptions.custom_exception_handler',
    'DEFAULT_THROTTLE_RATES': {
        'auth': '20/min',
        'cv_upload': '30/hour',
        'invitation': '60/hour',  # nhà tuyển dụng gửi thư mời ứng tuyển
        'ai': '60/hour',  # ứng viên gọi chức năng AI (mỗi lần gọi tốn quota Gemini)
    },
    'COERCE_DECIMAL_TO_STRING': False,
}

SIMPLE_JWT = {
    'ACCESS_TOKEN_LIFETIME': timedelta(minutes=env.int('JWT_ACCESS_MINUTES', default=30)),
    'REFRESH_TOKEN_LIFETIME': timedelta(days=env.int('JWT_REFRESH_DAYS', default=7)),
    'ROTATE_REFRESH_TOKENS': True,
    'BLACKLIST_AFTER_ROTATION': True,
    'UPDATE_LAST_LOGIN': True,
    'AUTH_HEADER_TYPES': ('Bearer',),
}

CORS_ALLOWED_ORIGINS = env.list(
    'CORS_ALLOWED_ORIGINS', default=['http://localhost:3000', 'http://127.0.0.1:3000']
)
# Cho frontend đọc được tên file khi tải CV
CORS_EXPOSE_HEADERS = ['Content-Disposition']

SPECTACULAR_SETTINGS = {
    'TITLE': 'Smart ATS API',
    'DESCRIPTION': 'API nền tảng tuyển dụng (ATS). Giai đoạn 1: chức năng dành cho Nhà tuyển dụng. '
    'Giai đoạn 2: chức năng dành cho Ứng viên (hồ sơ, tải lên CV, ứng tuyển). '
    'Mở rộng: nhà tuyển dụng tìm ứng viên công khai CV, ứng viên phù hợp với tin tuyển dụng, thư mời ứng tuyển. '
    'AI cho ứng viên (Gemini): chấm điểm CV, gợi ý sửa CV, gợi ý việc làm.',
    'VERSION': '1.0.0',
    'SERVE_INCLUDE_SCHEMA': False,
    'COMPONENT_SPLIT_REQUEST': True,
    'SCHEMA_PATH_PREFIX': r'/api/v1',
    'ENUM_NAME_OVERRIDES': {
        'JobStatusEnum': 'apps.jobs.models.JobStatus',
        'JobInitialStatusEnum': ['draft', 'published'],
        'JobLevelEnum': 'apps.catalog.choices.JobLevel',
        'JobTypeEnum': 'apps.catalog.choices.JobType',
        'WorkModeEnum': 'apps.catalog.choices.WorkMode',
        'ApplicationStatusEnum': 'apps.applications.models.ApplicationStatus',
        'ApplicationTargetStatusEnum': ['screening', 'interview', 'offer', 'hired', 'rejected'],
        'RecruiterStatusEnum': 'apps.employers.models.RecruiterStatus',
        'CVParseStatusEnum': 'apps.cvs.models.CVParseStatus',
        'InvitationStatusEnum': 'apps.invitations.models.InvitationStatus',
    },
}

LOGGING = {
    'version': 1,
    'disable_existing_loggers': False,
    'handlers': {'console': {'class': 'logging.StreamHandler'}},
    'root': {'handlers': ['console'], 'level': 'INFO'},
    # Thư viện HTTP của google-genai ghi log mọi request ở mức INFO: chỉ giữ cảnh báo / lỗi
    'loggers': {'httpx': {'level': 'WARNING'}},
}

# --- Nghiệp vụ ---
# True: công ty phải được admin xác minh mới được đăng tin (đúng thiết kế DB); False tiện cho dev/demo
EMPLOYER_REQUIRE_VERIFIED_COMPANY = env.bool('EMPLOYER_REQUIRE_VERIFIED_COMPANY', default=False)
COMPANY_LOGO_MAX_SIZE = 2 * 1024 * 1024
# CV ứng viên: PDF/DOCX tối đa 5 MB (UC-03); số CV tối đa một ứng viên được lưu (không tính CV đã xóa)
CV_MAX_SIZE = 5 * 1024 * 1024
CANDIDATE_MAX_CVS = env.int('CANDIDATE_MAX_CVS', default=10)
# Số ngày link "Xem CV" trong file Excel danh sách ứng viên còn mở được (không cần đăng nhập); hết hạn thì xuất lại file
CV_LINK_MAX_AGE_DAYS = env.int('CV_LINK_MAX_AGE_DAYS', default=7)

# --- AI (apps.ai): cùng tên biến và model với prototype TestAI/.env ---
LLM_PROVIDER = env('LLM_PROVIDER', default='gemini')
GEMINI_API_KEY = env('GEMINI_API_KEY', default='')
# Nhiều model cách nhau dấu phẩy: model đầu quá tải / hết quota thì tự chuyển sang model sau
GEMINI_CHAT_MODELS = env.list(
    'GEMINI_CHAT_MODEL', default=['gemini-3.5-flash-lite', 'gemini-3.1-flash-lite', 'gemini-3.6-flash']
)
GEMINI_EMBED_MODEL = env('GEMINI_EMBED_MODEL', default='gemini-embedding-001')
AI_REQUEST_TIMEOUT = env.int('AI_REQUEST_TIMEOUT', default=60)  # giây, cho mỗi lần gọi Gemini

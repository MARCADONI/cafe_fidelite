from . import base
from .base import env
from .utils import copy_settings

copy_settings(globals(), base)

SECRET_KEY = env(
    "DJANGO_SECRET_KEY",
    default="postgres-test-secret-key-not-for-production",
)

TEST_DATABASE_URL = env(
    "TEST_DATABASE_URL",
    default="postgresql://postgres:postgres@127.0.0.1:5432/cafe_fidelite_test",
)

DATABASES = {
    "default": env.db("TEST_DATABASE_URL"),
}
DATABASES["default"]["ATOMIC_REQUESTS"] = True
DATABASES["default"]["CONN_HEALTH_CHECKS"] = True

PASSWORD_HASHERS = [
    "django.contrib.auth.hashers.MD5PasswordHasher",
]

EMAIL_BACKEND = "django.core.mail.backends.locmem.EmailBackend"

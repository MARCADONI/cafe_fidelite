from . import local
from .base import BASE_DIR
from .utils import copy_settings

copy_settings(globals(), local)

DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.sqlite3",
        "NAME": BASE_DIR / "migration_data" / "db_migration.sqlite3",
        "ATOMIC_REQUESTS": True,
    },
}

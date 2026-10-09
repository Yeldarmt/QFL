import os

from django.core.wsgi import get_wsgi_application

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings.prod")

application = get_wsgi_application()

# После `setup()`: гарду нужны настройки и база. Падение здесь роняет gunicorn на старте —
# громко, а не тихой записью чужих данных в стенд (AC-6.5).
from apps.providers.replay_stand import assert_stand_config  # noqa: E402

assert_stand_config()

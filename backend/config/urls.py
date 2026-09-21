from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import include, path
from drf_spectacular.views import SpectacularAPIView, SpectacularSwaggerView

urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/v1/", include("config.api_urls")),
    path("api/schema/", SpectacularAPIView.as_view(), name="schema"),
    path("api/docs/", SpectacularSwaggerView.as_view(url_name="schema"), name="docs"),
]

# Медиа раздаёт сам Django — только на разработке и только ради стенда: фото игроков там
# лежат у нас (`manage.py seed_mock_media`), потому что у источника они закрыты 403. На бою
# медиа приезжает ссылками от источника, раздавать нечего, и `static()` вне DEBUG сам отдаёт
# пустой список — условие здесь для того, кто читает, а не для Django.
if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)

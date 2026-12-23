from django.contrib import admin
from django.contrib.auth.views import LogoutView
from django.urls import path

from tracker import views

urlpatterns = [
    path("healthz", views.healthz, name="healthz"),
    path("pub", views.pub, name="pub"),
    path("entrar/", views.RateLimitedLogin.as_view(), name="login"),
    path("salir/", LogoutView.as_view(), name="logout"),
    path("", views.map_view, name="map"),
    path("web/state.json", views.state_json, name="state_json"),
    path("web/route.json", views.route_json, name="route_json"),
    path("web/map.pmtiles", views.tiles, name="tiles"),
    path("pedir/<int:subject_id>/", views.request_location, name="request_location"),
    path("historial/", views.history, name="history"),
    path("historial/punto/<int:point_id>/<str:action>/", views.point_action, name="point_action"),
    path("historial/recorrido/<int:ride_id>/tipo/", views.ride_type, name="ride_type"),
    path("compartir/", views.shares, name="shares"),
    path("compartir/<int:share_id>/detener/", views.share_stop, name="share_stop"),
    path("lecturas/", views.reads, name="reads"),
    path("lugares/", views.places, name="places"),
    path("lugares/<int:place_id>/<str:action>/", views.place_action, name="place_action"),
    path("alertas/", views.alerts, name="alerts"),
    path("alertas/reglas/<int:rule_id>/borrar/", views.rule_delete, name="rule_delete"),
    path("telefonos/", views.devices, name="devices"),
    path("telefonos/<int:device_id>/revocar/", views.device_revoke, name="device_revoke"),
    path("telefonos/<int:device_id>/eliminar/", views.device_delete, name="device_delete"),
    path("telefonos/<int:device_id>/nombre/", views.device_rename, name="device_rename"),
    path("telefonos/<int:device_id>/movimiento/", views.device_move_settings, name="device_move_settings"),
    path("perfil/", views.profile, name="profile"),
    path("perfil/clave/", views.OwnPasswordChange.as_view(), name="password_change"),
    path("personas/", views.people, name="people"),
    path("personas/<int:user_id>/telefono/", views.people_device, name="people_device"),
    path("personas/<int:user_id>/clave/", views.people_password, name="people_password"),
    path("personas/mover/<int:device_id>/", views.device_move, name="device_move"),
    path("tokens/", views.api_tokens, name="api_tokens"),
    path("tokens/<int:token_id>/revocar/", views.api_token_revoke, name="api_token_revoke"),
    path("api/v1/subjects", views.api_subjects, name="api_subjects"),
    path("api/v1/subjects/<int:subject_id>/latest", views.api_latest, name="api_latest"),
    path("metrics", views.metrics, name="metrics"),
    path("admin/", admin.site.urls),
]

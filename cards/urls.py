from django.http import HttpResponse
from django.urls import path

from . import views

urlpatterns = [
    path("health/", lambda request: HttpResponse("flashfang-ok"), name="health"),
    path("", views.library, name="library"),
    path("notebook/<int:pk>/", views.notebook_detail, name="notebook"),
    path("notebook/<int:pk>/<str:action>/", views.notebook_action, name="notebook_action"),
    path("subject/<int:pk>/", views.subject_detail, name="subject"),
<<<<<<< HEAD
    path("subject/<int:pk>/notes/", views.subject_notes, name="notes"),
=======
>>>>>>> ef76a9edc77000157c2d16fa9ba11a3aaedd2c4c
    path("subject/<int:pk>/<str:action>/", views.subject_action, name="subject_action"),
    path("card/<int:pk>/<str:action>/", views.card_action, name="card_action"),
    path("revise/", views.revise, name="revise"),
    path("streaks/", views.streaks, name="streaks"),
    path("upload/", views.upload, name="upload"),
    path("api/queue/", views.api_queue, name="api_queue"),
    path("api/review/", views.api_review, name="api_review"),
    path("api/import/", views.api_import, name="api_import"),
    path("api/tree/", views.api_tree, name="api_tree"),
    path("manifest.json", views.manifest, name="manifest"),
    path("sw.js", views.service_worker, name="sw"),
]
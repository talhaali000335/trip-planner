from django.urls import path
from rest_framework_simplejwt.views import TokenRefreshView

from . import views

urlpatterns = [
    path("health/", views.health),
    path("auth/register/", views.RegisterView.as_view()),
    path("auth/login/", views.LoginView.as_view()),
    path("auth/refresh/", TokenRefreshView.as_view()),
    path("trips/", views.TripListCreate.as_view()),
    path("trips/<uuid:pk>/", views.TripDetail.as_view()),
    path("trips/<uuid:pk>/decision/", views.TripDecision.as_view()),
]

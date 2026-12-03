from django.urls import path
from rest_framework_simplejwt.views import TokenObtainPairView, TokenRefreshView

from . import views

urlpatterns = [
    path("auth/register/", views.RegisterView.as_view()),
    path("auth/login/", TokenObtainPairView.as_view()),
    path("auth/refresh/", TokenRefreshView.as_view()),
    path("auth/me/", views.MeView.as_view()),
    path("projects/", views.ProjectList.as_view()),
    path("projects/<int:pk>/", views.ProjectDetail.as_view()),
    path("projects/<int:pk>/analyze/", views.AnalyzeView.as_view()),
    path("projects/<int:pk>/files/", views.FilesView.as_view()),
    path("projects/<int:pk>/members/", views.MemberList.as_view()),
    path("projects/<int:pk>/members/<int:member_id>/", views.MemberDetail.as_view()),
    path("projects/<int:pk>/chat/", views.ChatView.as_view()),
]

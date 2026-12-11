from django.urls import path
from rest_framework.routers import SimpleRouter

from .views import (
    ApplicationCvLinkView,
    CandidateApplicationViewSet,
    EmployerApplicationViewSet,
    EmployerDashboardView,
)

router = SimpleRouter()
router.register('employer/applications', EmployerApplicationViewSet, basename='employer-application')
router.register('candidate/applications', CandidateApplicationViewSet, basename='candidate-application')

urlpatterns = [
    path('employer/dashboard/', EmployerDashboardView.as_view(), name='employer-dashboard'),
    # Link "Xem CV" trong file Excel danh sách ứng viên (cv_links.py)
    path('cv-links/<str:token>/', ApplicationCvLinkView.as_view(), name='application-cv-link'),
    *router.urls,
]

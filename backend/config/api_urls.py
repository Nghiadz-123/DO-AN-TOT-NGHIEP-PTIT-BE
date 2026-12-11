from django.urls import include, path

urlpatterns = [
    path('', include('apps.accounts.urls')),
    path('', include('apps.catalog.urls')),
    path('', include('apps.employers.urls')),
    path('', include('apps.candidates.urls')),
    path('', include('apps.cvs.urls')),
    path('', include('apps.jobs.urls')),
    path('', include('apps.applications.urls')),
    path('', include('apps.favorites.urls')),
    path('', include('apps.talents.urls')),
    path('', include('apps.invitations.urls')),
    path('', include('apps.ai.urls')),
    path('', include('apps.administration.urls')),
]

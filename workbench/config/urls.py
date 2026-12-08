from django.contrib import admin
from django.urls import path

admin.site.site_header = "Dados curriculares · workbench"
admin.site.site_title = "Workbench"
admin.site.index_title = "Dados carregados de data/ e curation/"

urlpatterns = [path("", admin.site.urls)]

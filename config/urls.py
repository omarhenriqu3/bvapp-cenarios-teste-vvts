from django.contrib.auth.views import LoginView, LogoutView
from django.urls import path

from bvapp import views

urlpatterns = [
    path("", views.home, name="home"),
    path("entrar/", LoginView.as_view(template_name="bvapp/login.html"), name="login"),
    path("sair/", LogoutView.as_view(next_page="home"), name="logout"),
    path("faturas/", views.invoices, name="invoices"),
    path("faturas/nova/", views.invoice_create, name="invoice_create"),
    path("faturas/<int:pk>/pdf/", views.invoice_pdf, name="invoice_pdf"),
    path("faturas/<int:pk>/editar/", views.invoice_edit, name="invoice_edit"),
    path("faturas/<int:pk>/excluir/", views.invoice_delete, name="invoice_delete"),
    path("dashboard/", views.dashboard, name="dashboard"),
    path("medicoes/", views.measurements, name="measurements"),
    path("eventos/", views.events, name="events"),
]

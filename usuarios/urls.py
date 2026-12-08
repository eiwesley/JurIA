from django.urls import path

from . import views

urlpatterns = [
    path("cadastro/", views.cadastro, name="cadastro"),
    path("login/", views.login, name="login"),
    path("configuracoes/", views.configuracoes, name="configuracoes"),
    path("clientes/", views.clientes, name="clientes"),
    path("cliente/<int:id>", views.cliente, name="cliente"),
]

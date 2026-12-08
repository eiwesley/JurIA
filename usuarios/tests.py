from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse

from .models import Cliente


class ClientesViewTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username="advogado", password="senha123")
        self.other_user = User.objects.create_user(
            username="outro", password="senha123"
        )
        self.cliente_ativo = Cliente.objects.create(
            nome="Ana Silva",
            email="ana@example.com",
            tipo="PF",
            status=True,
            user=self.user,
        )
        Cliente.objects.create(
            nome="Empresa Beta",
            email="contato@beta.example",
            tipo="PJ",
            status=False,
            user=self.user,
        )
        Cliente.objects.create(
            nome="Ana Outra",
            email="outra@example.com",
            tipo="PF",
            status=True,
            user=self.other_user,
        )
        self.client.force_login(self.user)

    def test_dashboard_counts_only_current_users_clients(self):
        response = self.client.get(reverse("clientes"))

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context["total_clientes"], 2)
        self.assertEqual(response.context["clientes_ativos"], 1)
        self.assertEqual(response.context["clientes_inativos"], 1)
        self.assertEqual(response.context["clientes_pf"], 1)
        self.assertEqual(response.context["clientes_pj"], 1)
        self.assertContains(response, ">2</h2>")
        self.assertNotContains(response, "VIP")

    def test_search_and_status_filter_current_users_clients(self):
        response = self.client.get(
            reverse("clientes"), {"q": "ana", "status": "ativo"}
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            list(response.context["clientes"]), [self.cliente_ativo]
        )
        self.assertContains(response, "Ana Silva")
        self.assertNotContains(response, "Ana Outra")

    def test_empty_filter_shows_empty_state(self):
        response = self.client.get(reverse("clientes"), {"q": "inexistente"})

        self.assertContains(response, "Nenhum cliente encontrado")

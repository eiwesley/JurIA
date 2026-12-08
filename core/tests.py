from unittest.mock import patch

from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from ia.models import AnaliseJurisprudencia, Pergunta
from usuarios.models import Cliente, Documentos


class HomePageTests(TestCase):
    def test_home_page_is_available_to_visitors(self):
        response = self.client.get(reverse("home"))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Mais clareza no trabalho jurídico")
        self.assertContains(response, reverse("cadastro"))

    def test_authenticated_user_gets_dashboard_link(self):
        user = User.objects.create_user(username="advogado", password="senha123")
        self.client.force_login(user)

        response = self.client.get(reverse("home"))

        self.assertContains(response, "Acessar o dashboard")
        self.assertContains(response, reverse("dashboard"))

    def test_login_redirects_to_dashboard(self):
        User.objects.create_user(username="advogado", password="senha123")

        response = self.client.post(
            reverse("login"),
            {"username": "advogado", "senha": "senha123"},
        )

        self.assertRedirects(response, reverse("dashboard"))


class DashboardTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username="advogado", password="senha123")
        self.other_user = User.objects.create_user(username="outro", password="senha123")
        self.cliente = Cliente.objects.create(
            user=self.user,
            nome="Cliente do usuário",
            email="cliente@example.com",
            tipo="PF",
            status=True,
        )
        self.other_cliente = Cliente.objects.create(
            user=self.other_user,
            nome="Cliente de outra conta",
            email="outro@example.com",
            tipo="PJ",
            status=True,
        )

    def test_dashboard_requires_login(self):
        response = self.client.get(reverse("dashboard"))

        self.assertRedirects(
            response, f"{reverse('login')}?next={reverse('dashboard')}"
        )

    def test_dashboard_counts_only_data_owned_by_current_user(self):
        with (
            patch("usuarios.signals.ocr_and_markdown_file"),
            patch("usuarios.signals.rag_documentos"),
        ):
            documento = Documentos.objects.create(
                cliente=self.cliente,
                tipo="C",
                arquivo="documentos/contrato.pdf",
                data_upload=timezone.now(),
                content="Conteúdo do contrato",
            )
            outro_documento = Documentos.objects.create(
                cliente=self.other_cliente,
                tipo="C",
                arquivo="documentos/outro.pdf",
                data_upload=timezone.now(),
                content="Outro conteúdo",
            )

        Pergunta.objects.create(cliente=self.cliente, pergunta="Pergunta própria")
        Pergunta.objects.create(
            cliente=self.other_cliente, pergunta="Pergunta de outra conta"
        )
        AnaliseJurisprudencia.objects.create(
            documento=documento, indice_risco=20, classificacao="Baixo"
        )
        AnaliseJurisprudencia.objects.create(
            documento=outro_documento, indice_risco=85, classificacao="Crítico"
        )

        self.client.force_login(self.user)
        response = self.client.get(reverse("dashboard"))

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context["total_clientes"], 1)
        self.assertEqual(response.context["clientes_ativos"], 1)
        self.assertEqual(response.context["total_documentos"], 1)
        self.assertEqual(response.context["total_perguntas"], 1)
        self.assertEqual(response.context["total_analises"], 1)
        self.assertContains(response, "Cliente do usuário")
        self.assertNotContains(response, "Cliente de outra conta")

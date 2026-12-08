from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse


class HomePageTests(TestCase):
    def test_home_page_is_available_to_visitors(self):
        response = self.client.get(reverse("home"))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Mais clareza no trabalho jurídico")
        self.assertContains(response, reverse("cadastro"))

    def test_authenticated_user_gets_client_dashboard_link(self):
        user = User.objects.create_user(username="advogado", password="senha123")
        self.client.force_login(user)

        response = self.client.get(reverse("home"))

        self.assertContains(response, "Acessar meus clientes")
        self.assertContains(response, reverse("clientes"))

import json
from types import SimpleNamespace
from unittest.mock import Mock, patch

from cryptography.fernet import Fernet
from django.contrib.auth.models import User
from django.test import TestCase, override_settings
from django.urls import reverse

from .models import Cliente, ConfiguracaoAdvogado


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


class ConfiguracaoAdvogadoTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username="advogado", password="senha123")
        self.encryption_key = Fernet.generate_key().decode("ascii")
        self.settings_override = override_settings(
            EVOLUTION_CONFIG_ENCRYPTION_KEY=self.encryption_key
        )
        self.settings_override.enable()
        self.addCleanup(self.settings_override.disable)

    def test_settings_page_requires_login(self):
        response = self.client.get(reverse("configuracoes"))

        self.assertEqual(response.status_code, 302)

    def test_saves_encrypted_key_and_keeps_existing_key_when_blank(self):
        self.client.force_login(self.user)
        form_data = {
            "evolution_base_url": "https://evolution.example.com/",
            "evolution_instance": "Escritorio",
            "evolution_api_key": "chave-privada",
            "company_data": "Atendimento de segunda a sexta.",
        }

        response = self.client.post(reverse("configuracoes"), form_data)

        self.assertRedirects(response, reverse("configuracoes"))
        config = ConfiguracaoAdvogado.objects.get(user=self.user)
        encrypted_key = config.evolution_api_key_encrypted
        self.assertNotEqual(encrypted_key, form_data["evolution_api_key"])
        self.assertEqual(config.get_evolution_api_key(), "chave-privada")

        form_data["evolution_api_key"] = ""
        response = self.client.post(reverse("configuracoes"), form_data)

        self.assertRedirects(response, reverse("configuracoes"))
        config.refresh_from_db()
        self.assertEqual(config.evolution_api_key_encrypted, encrypted_key)
        self.assertEqual(config.get_evolution_api_key(), "chave-privada")

        response = self.client.get(reverse("configuracoes"))
        self.assertContains(response, f"?token={config.webhook_token}")
        self.assertNotContains(response, "chave-privada")

    def test_rejects_invalid_encryption_key(self):
        self.client.force_login(self.user)
        with override_settings(EVOLUTION_CONFIG_ENCRYPTION_KEY="invalid-fernet-key"):
            response = self.client.post(
                reverse("configuracoes"),
                {
                    "evolution_base_url": "https://evolution.example.com",
                    "evolution_instance": "Escritorio",
                    "evolution_api_key": "chave-privada",
                    "company_data": "",
                },
            )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "não é uma chave Fernet válida.")
        self.assertFalse(ConfiguracaoAdvogado.objects.filter(user=self.user).exists())

    def test_webhook_uses_only_configuration_matching_its_token(self):
        self.client.force_login(self.user)
        config = ConfiguracaoAdvogado.objects.create(
            user=self.user,
            evolution_base_url="https://evolution.example.com",
            evolution_instance="Escritorio",
            company_data="Atendimento jurídico.",
        )
        config.set_evolution_api_key("chave-privada")
        config.save()
        payload = {
            "data": {
                "key": {
                    "fromMe": False,
                    "remoteJid": "5511999999999@s.whatsapp.net",
                },
                "message": {"conversation": "Olá"},
            }
        }
        agent = Mock()
        agent.run.return_value = SimpleNamespace(content="Olá, como posso ajudar?")
        evolution_response = SimpleNamespace(ok=True, status_code=200)

        with (
            patch("ia.views.SecretariaAI.build_agent", return_value=agent) as build_agent,
            patch("ia.views.SendMessage") as send_message,
        ):
            send_message.return_value.send_message.return_value = evolution_response
            response = self.client.post(
                f"{reverse('webhook_whatsapp')}?token={config.webhook_token}",
                data=json.dumps(payload),
                content_type="application/json",
            )

        self.assertEqual(response.status_code, 200)
        build_agent.assert_called_once_with(
            session_id="5511999999999",
            company_context="Atendimento jurídico.",
        )
        send_message.assert_called_once_with(
            "https://evolution.example.com", "chave-privada"
        )
        send_message.return_value.send_message.assert_called_once_with(
            "Escritorio",
            {"number": "5511999999999", "text": "Olá, como posso ajudar?"},
        )

    def test_webhook_rejects_unknown_token(self):
        response = self.client.post(reverse("webhook_whatsapp"))

        self.assertEqual(response.status_code, 403)

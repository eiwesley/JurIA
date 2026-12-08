from urllib.parse import urlsplit

from cryptography.fernet import Fernet
from django import forms
from django.conf import settings
from django.core.exceptions import ValidationError


class ConfiguracaoAdvogadoForm(forms.Form):
    evolution_base_url = forms.URLField(
        label="URL base da Evolution API",
        max_length=500,
        widget=forms.URLInput(
            attrs={
                "class": "w-full rounded-xl border border-slate-200 px-4 py-3 text-sm focus:border-indigo-400 focus:outline-none focus:ring-4 focus:ring-indigo-100",
                "placeholder": "https://sua-evolution-api.com",
                "autocomplete": "url",
            }
        ),
    )
    evolution_instance = forms.CharField(
        label="Nome da instância",
        max_length=100,
        widget=forms.TextInput(
            attrs={
                "class": "w-full rounded-xl border border-slate-200 px-4 py-3 text-sm focus:border-indigo-400 focus:outline-none focus:ring-4 focus:ring-indigo-100",
                "placeholder": "MinhaInstancia",
                "autocomplete": "off",
            }
        ),
    )
    evolution_api_key = forms.CharField(
        label="API Key",
        max_length=500,
        required=False,
        widget=forms.PasswordInput(
            attrs={
                "class": "w-full rounded-xl border border-slate-200 px-4 py-3 text-sm focus:border-indigo-400 focus:outline-none focus:ring-4 focus:ring-indigo-100",
                "placeholder": "Informe a chave da Evolution API",
                "autocomplete": "new-password",
            },
            render_value=False,
        ),
    )
    company_data = forms.CharField(
        label="Dados da empresa",
        required=False,
        max_length=10000,
        widget=forms.Textarea(
            attrs={
                "class": "min-h-40 w-full rounded-xl border border-slate-200 px-4 py-3 text-sm focus:border-indigo-400 focus:outline-none focus:ring-4 focus:ring-indigo-100",
                "placeholder": "Descreva serviços, áreas de atuação, valores, horários e informações importantes para o atendimento.",
                "rows": 6,
            }
        ),
    )

    def __init__(self, *args, configuracao=None, **kwargs):
        self.configuracao = configuracao
        initial = kwargs.setdefault("initial", {})
        if configuracao:
            initial.setdefault("evolution_base_url", configuracao.evolution_base_url)
            initial.setdefault("evolution_instance", configuracao.evolution_instance)
            initial.setdefault("company_data", configuracao.company_data)
            api_key_required = not configuracao.has_evolution_api_key
        else:
            api_key_required = True
        super().__init__(*args, **kwargs)
        self.fields["evolution_api_key"].required = api_key_required

    def clean_evolution_base_url(self):
        base_url = self.cleaned_data["evolution_base_url"].rstrip("/")
        parsed_url = urlsplit(base_url)
        if parsed_url.scheme not in {"http", "https"} or not parsed_url.hostname:
            raise ValidationError("Informe uma URL HTTP ou HTTPS válida.")
        if parsed_url.username or parsed_url.password:
            raise ValidationError("Não inclua credenciais diretamente na URL.")
        return base_url

    def clean(self):
        cleaned_data = super().clean()
        if cleaned_data.get("evolution_api_key"):
            key = settings.EVOLUTION_CONFIG_ENCRYPTION_KEY
            if not key:
                self.add_error(
                    "evolution_api_key",
                    "Configure EVOLUTION_CONFIG_ENCRYPTION_KEY no arquivo .env antes de salvar.",
                )
            else:
                try:
                    Fernet(key.encode("ascii"))
                except (UnicodeEncodeError, ValueError):
                    self.add_error(
                        "evolution_api_key",
                        "EVOLUTION_CONFIG_ENCRYPTION_KEY não é uma chave Fernet válida.",
                    )
        return cleaned_data

    def save(self, configuracao):
        configuracao.evolution_base_url = self.cleaned_data["evolution_base_url"]
        configuracao.evolution_instance = self.cleaned_data["evolution_instance"]
        configuracao.company_data = self.cleaned_data["company_data"]
        api_key = self.cleaned_data["evolution_api_key"]
        if api_key:
            configuracao.set_evolution_api_key(api_key)
        configuracao.save()
        return configuracao

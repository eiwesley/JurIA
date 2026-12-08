# Create your models here.
import uuid

from cryptography.fernet import Fernet, InvalidToken
from django.contrib.auth.models import User
from django.conf import settings
from django.core.exceptions import ImproperlyConfigured
from django.db import models
from martor.models import MartorField


def _evolution_key_cipher():
    key = settings.EVOLUTION_CONFIG_ENCRYPTION_KEY
    if not key:
        raise ImproperlyConfigured(
            "Configure EVOLUTION_CONFIG_ENCRYPTION_KEY antes de salvar a chave da Evolution API."
        )
    try:
        return Fernet(key.encode("ascii"))
    except (UnicodeEncodeError, ValueError) as error:
        raise ImproperlyConfigured(
            "EVOLUTION_CONFIG_ENCRYPTION_KEY deve ser uma chave Fernet válida."
        ) from error


class Cliente(models.Model):
    TIPO_CHOICES = [  # noqa: RUF012
        ("PF", "Pessoa Física"),
        ("PJ", "Pessoa Jurídica"),
    ]
    nome = models.CharField(max_length=255)
    email = models.EmailField(max_length=255)
    tipo = models.CharField(max_length=2, choices=TIPO_CHOICES, default="PF")
    status = models.BooleanField(default=True)
    user = models.ForeignKey(User, on_delete=models.CASCADE)

    def __str__(self):
        return self.nome


class Documentos(models.Model):
    TIPO_CHOICES = [  # noqa: RUF012
        ("C", "Contrato"),
        ("P", "Petição"),
        ("CONT", "Contestação"),
        ("R", "Recursos"),
        ("O", "Outro"),
    ]
    cliente = models.ForeignKey(Cliente, on_delete=models.CASCADE)
    tipo = models.CharField(max_length=255, choices=TIPO_CHOICES, default="O")
    arquivo = models.FileField(upload_to="documentos/")
    data_upload = models.DateTimeField()
    content = MartorField()

    def __str__(self):
        return self.tipo


class ConfiguracaoAdvogado(models.Model):
    user = models.OneToOneField(
        User, on_delete=models.CASCADE, related_name="configuracao_advogado"
    )
    evolution_base_url = models.URLField(max_length=500, blank=True)
    evolution_instance = models.CharField(max_length=100, blank=True)
    evolution_api_key_encrypted = models.TextField(blank=True)
    company_data = models.TextField(blank=True)
    webhook_token = models.UUIDField(
        default=uuid.uuid4, unique=True, editable=False
    )
    updated_at = models.DateTimeField(auto_now=True)

    @property
    def has_evolution_api_key(self):
        return bool(self.evolution_api_key_encrypted)

    def set_evolution_api_key(self, api_key):
        self.evolution_api_key_encrypted = _evolution_key_cipher().encrypt(
            api_key.encode("utf-8")
        ).decode("ascii")

    def get_evolution_api_key(self):
        if not self.evolution_api_key_encrypted:
            return ""
        try:
            return _evolution_key_cipher().decrypt(
                self.evolution_api_key_encrypted.encode("ascii")
            ).decode("utf-8")
        except InvalidToken as error:
            raise ImproperlyConfigured(
                "A chave Fernet não corresponde à configuração Evolution já salva."
            ) from error

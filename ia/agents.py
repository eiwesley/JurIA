import json
import os

import requests
from agno.agent import Agent
from agno.db.postgres import PostgresDb
from agno.knowledge.embedder.openai import OpenAIEmbedder
from agno.knowledge.knowledge import Knowledge
from agno.tools import tool
from agno.vectordb.lancedb import LanceDb
from django.conf import settings
from django.core.exceptions import ImproperlyConfigured
from dotenv import load_dotenv
from sqlalchemy.engine import URL

from .literals import TribunalLiteral

load_dotenv(settings.BASE_DIR / ".env")


@tool
def search_datajud_api(tribunal: TribunalLiteral, process_number: str) -> str:
    """
    Busca informações de um processo judicial na API pública do DataJud (CNJ).

    Realiza uma consulta na API pública do Conselho Nacional de Justiça
    para obter dados de um processo judicial específico em um determinado tribunal.

    Args:
        tribunal: Código do tribunal onde o processo está tramitando.
            Valores aceitos: "tst", "tse", "stj", "stm", "trf1"-"trf6",
            "tjsp", "tjmg", etc. (ver TribunalLiteral para lista completa).
        process_number: Número do processo judicial no formato CNJ
            (ex: "00008323520184013202").

    Returns:
        Resposta da API em formato JSON como string contendo os dados do processo,
        incluindo informações como número, partes, movimentações, decisões, etc.
        Retorna JSON com campo "error" em caso de falha na requisição.
    """

    base_url = os.getenv("DATAJUD_BASE_URL")
    api_key = os.getenv("DATAJUD_API_KEY")
    if not base_url or not api_key:
        raise ImproperlyConfigured(
            "Configure DATAJUD_BASE_URL e DATAJUD_API_KEY no arquivo .env."
        )

    url = f"{base_url.rstrip('/')}/api_publica_{tribunal}/_search"
    payload = {"query": {"match": {"numeroProcesso": process_number}}}
    headers = {
        "Authorization": f"APIKey {api_key}",
        "Content-Type": "application/json",
    }

    try:
        response = requests.post(url, headers=headers, json=payload, timeout=30)
        response.raise_for_status()
        return response.text
    except requests.RequestException as e:
        return json.dumps({"error": str(e)})


class JuriAI:
    VECTOR_DB_TABLE = "documentos"
    VECTOR_DB_URI = "lancedb"
    MEMORY_TABLE = "my_memory_table"
    AGENT_NAME = "Assistente Jurídico Virtual"
    AGENT_DESCRIPTION = (
        "Assistente virtual especializado em questões jurídicas com acesso "
        "a base de conhecimento e consulta de processos judiciais."
    )

    INSTRUCTIONS = """
    SUAS CAPACIDADES:
    1. Acesso a Base de Conhecimento (RAG): Você possui acesso a uma base de dados
       e deve usá-la para responder as perguntas do usuário de forma precisa e fundamentada.
    2. Consulta de Processos: Você pode buscar informações sobre processos judiciais
       através da API do DataJud (CNJ).

    DIRETRIZES:
    - Sempre priorize informações da base de conhecimento quando disponíveis.
    - Ao consultar processos, forneça informações claras e organizadas.
    - Se não tiver certeza sobre alguma informação, indique isso ao usuário.
    - Mantenha um tom profissional e objetivo em todas as respostas.
    """

    knowledge = Knowledge(
        vector_db=LanceDb(
            table_name=VECTOR_DB_TABLE, uri=VECTOR_DB_URI, embedder=OpenAIEmbedder()
        ),
    )

    @classmethod
    def create_memory_db(cls) -> PostgresDb:
        database = settings.DATABASES["default"]
        db_url = URL.create(
            drivername="postgresql+psycopg",
            username=database["USER"],
            password=database["PASSWORD"],
            host=database["HOST"],
            port=int(database["PORT"]) if database["PORT"] else None,
            database=database["NAME"],
        )
        return PostgresDb(
            db_url=db_url.render_as_string(hide_password=False),
            memory_table=cls.MEMORY_TABLE,
        )

    @classmethod
    def build_agent(cls, knowledge_filters: dict = {}) -> Agent:  # noqa: B006
        db = JuriAI.create_memory_db()

        return Agent(
            name=cls.AGENT_NAME,
            description=cls.AGENT_DESCRIPTION,
            tools=[
                search_datajud_api,
            ],
            instructions=cls.INSTRUCTIONS,
            db=db,
            update_memory_on_run=True,
            knowledge=cls.knowledge,
            knowledge_filters=knowledge_filters,
            search_knowledge=True,
        )

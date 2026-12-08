import json
import logging
import time
from collections.abc import Iterator
from uuid import UUID

import requests
from agno.agent import RunEvent, RunOutput, RunOutputEvent
from django.contrib import messages
from django.contrib.messages import constants
from django.http import JsonResponse, StreamingHttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.csrf import csrf_exempt

from ia.agent_langchain import JurisprudenciaAI
from usuarios.models import Cliente, ConfiguracaoAdvogado, Documentos

from .agents import JuriAI, SecretariaAI
from .models import AnaliseJurisprudencia, ContextRag, Pergunta
from .wrapper_evolution_api import SendMessage

logger = logging.getLogger(__name__)


@csrf_exempt
def chat(request, id):
    cliente = Cliente.objects.get(id=id)
    if request.method == "GET":
        return render(request, "chat.html", {"cliente": cliente})
    elif request.method == "POST":
        pergunta = request.POST.get("pergunta")
        pergunta_model = Pergunta(pergunta=pergunta, cliente=cliente)
        pergunta_model.save()
        return JsonResponse({"id": pergunta_model.id})


@csrf_exempt
def stream_resposta(request):
    id_pergunta = request.POST.get("id_pergunta")
    pergunta = get_object_or_404(Pergunta, id=id_pergunta)

    def gerar_resposta():

        agent = JuriAI.build_agent(
            knowledge_filters={"cliente_id": pergunta.cliente.id}
        )

        stream: Iterator[RunOutputEvent] = agent.run(
            pergunta.pergunta, stream=True, stream_events=True
        )
        for chunk in stream:
            if chunk.event == RunEvent.run_content:
                yield str(chunk.content)
            if chunk.event == RunEvent.tool_call_completed:
                context = ContextRag(
                    content=chunk.tool.result,
                    tool_name=chunk.tool.tool_name,
                    tool_args=chunk.tool.tool_args,
                    pergunta=pergunta,
                )
                context.save()

    response = StreamingHttpResponse(
        gerar_resposta(), content_type="text/plain; charset=utf-8"
    )
    response["Cache-Control"] = "no-cache"
    response["X-Accel-Buffering"] = "no"

    return response


def ver_referencias(request, id):
    pergunta = get_object_or_404(Pergunta, id=id)
    contextos = ContextRag.objects.filter(pergunta=pergunta)
    return render(
        request, "ver_referencias.html", {"pergunta": pergunta, "contextos": contextos}
    )


def analise_jurisprudencia(request, id):
    documento = get_object_or_404(Documentos, id=id)
    analise = AnaliseJurisprudencia.objects.filter(documento=documento).first()
    return render(
        request,
        "analise_jurisprudencia.html",
        {"documento": documento, "analise": analise},
    )


def processar_analise(request, id):
    if request.method != "POST":
        messages.add_message(request, constants.ERROR, "Método não permitido.")
        return redirect("analise_jurisprudencia", id=id)

    try:
        documento = get_object_or_404(Documentos, id=id)
        start_time = time.time()

        agent = JurisprudenciaAI()
        response = agent.run(documento.content)

        processing_time = int(time.time() - start_time)

        indice = response.indice_risco
        if indice <= 30:
            classificacao = "Baixo"
        elif indice <= 60:
            classificacao = "Médio"
        elif indice <= 80:
            classificacao = "Alto"
        else:
            classificacao = "Crítico"

        analise, created = AnaliseJurisprudencia.objects.update_or_create(  # noqa: RUF059
            documento=documento,
            defaults={
                "indice_risco": indice,
                "classificacao": classificacao,
                "erros_coerencia": response.erros_coerencia,
                "riscos_juridicos": response.riscos_juridicos,
                "problemas_formatacao": response.problemas_formatacao,
                "red_flags": response.red_flags,
                "tempo_processamento": processing_time,
            },
        )

        if created:
            messages.add_message(
                request, constants.SUCCESS, "Análise realizada e salva com sucesso!"
            )
        else:
            messages.add_message(
                request, constants.SUCCESS, "Análise atualizada com sucesso!"
            )

        return redirect("analise_jurisprudencia", id=id)
    except Exception as e:  # noqa: BLE001
        messages.add_message(
            request, constants.ERROR, f"Erro ao processar análise: {e!s}"
        )
        return redirect("analise_jurisprudencia", id=id)


@csrf_exempt
def webhook_whatsapp(request):
    raw_token = request.GET.get("token")
    try:
        webhook_token = UUID(raw_token or "")
    except (TypeError, ValueError):
        return JsonResponse({"error": "Webhook não autorizado."}, status=403)

    configuracao = ConfiguracaoAdvogado.objects.filter(
        webhook_token=webhook_token
    ).first()
    if configuracao is None:
        return JsonResponse({"error": "Webhook não autorizado."}, status=403)

    try:
        data = json.loads(request.body)
    except json.JSONDecodeError:
        logger.warning("Payload JSON inválido recebido no webhook WhatsApp.")
        return JsonResponse(
            {"error": "O corpo da requisição deve conter um JSON válido."},
            status=400,
        )

    payload = data.get("data") if isinstance(data, dict) else None
    key = payload.get("key") if isinstance(payload, dict) else None
    message_data = payload.get("message") if isinstance(payload, dict) else None
    if not isinstance(key, dict) or not isinstance(message_data, dict):
        return JsonResponse({"error": "Payload de mensagem inválido."}, status=400)
    if key.get("fromMe"):
        return JsonResponse({"status": "ignored"})

    remote_jid = key.get("remoteJid")
    if not isinstance(remote_jid, str) or not remote_jid:
        return JsonResponse({"error": "Remetente ausente no payload."}, status=400)

    extended_text = message_data.get("extendedTextMessage")
    message = (
        extended_text.get("text")
        if isinstance(extended_text, dict)
        else message_data.get("conversation")
    )
    if not isinstance(message, str) or not message.strip():
        return JsonResponse({"status": "ignored"})

    phone = remote_jid.split("@", maxsplit=1)[0]

    agent = SecretariaAI.build_agent(
        session_id=phone,
        company_context=configuracao.company_data,
    )
    response: RunOutput = agent.run(message)
    response_text = str(response.content or "")
    evolution_api = SendMessage(
        configuracao.evolution_base_url,
        configuracao.get_evolution_api_key(),
    )
    try:
        evolution_response = evolution_api.send_message(
            configuracao.evolution_instance,
            {"number": phone, "text": response_text},
        )
    except requests.RequestException:
        logger.exception("Falha de comunicação com a Evolution API configurada.")
        return JsonResponse(
            {"error": "Não foi possível comunicar com a Evolution API."},
            status=502,
        )

    if not evolution_response.ok:
        logger.error(
            "Evolution API returned HTTP %s while sending a WhatsApp message.",
            evolution_response.status_code,
        )
        return JsonResponse(
            {"error": "Falha ao enviar a mensagem pela Evolution API."},
            status=502,
        )

    return JsonResponse({"response": response_text})

from django.contrib.auth.decorators import login_required
from django.shortcuts import render

from ia.models import AnaliseJurisprudencia, Pergunta
from usuarios.models import Cliente, Documentos


@login_required(login_url="login")
def dashboard(request):
    clientes = Cliente.objects.filter(user=request.user)
    documentos = Documentos.objects.filter(cliente__user=request.user)
    perguntas = Pergunta.objects.filter(cliente__user=request.user)
    analises = AnaliseJurisprudencia.objects.filter(
        documento__cliente__user=request.user
    )

    return render(
        request,
        "dashboard.html",
        {
            "total_clientes": clientes.count(),
            "clientes_ativos": clientes.filter(status=True).count(),
            "total_documentos": documentos.count(),
            "total_perguntas": perguntas.count(),
            "total_analises": analises.count(),
            "clientes_recentes": clientes.order_by("-id")[:5],
            "documentos_recentes": documentos.select_related("cliente")
            .order_by("-data_upload")[:5],
            "analises_recentes": analises.select_related(
                "documento", "documento__cliente"
            ).order_by("-data_criacao")[:5],
        },
    )

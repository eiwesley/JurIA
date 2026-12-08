from django.contrib import auth, messages
from django.contrib.auth import authenticate
from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import User
from django.contrib.messages import constants
from django.db.models import Q

# Create your views here.
from django.shortcuts import redirect, render, reverse

from .forms import ConfiguracaoAdvogadoForm
from .models import Cliente, ConfiguracaoAdvogado, Documentos


def cadastro(request):
    if request.method == "GET":
        return render(request, "cadastro.html")
    elif request.method == "POST":
        username = request.POST.get("username")
        senha = request.POST.get("senha")
        confirmar_senha = request.POST.get("confirmar_senha")

        if senha != confirmar_senha:
            messages.add_message(
                request, constants.ERROR, "Senha e confirmar senha não são iguais."
            )
            return redirect("cadastro")

        if len(senha) < 6:
            messages.add_message(
                request, constants.ERROR, "Sua senha deve ter pelo meno 6 caracteres."
            )
            return redirect("cadastro")

        users = User.objects.filter(username=username)

        if users.exists():
            messages.add_message(
                request, constants.ERROR, "Já existe um usuário com esse username."
            )
            return redirect("cadastro")

        User.objects.create_user(username=username, password=senha)

        return redirect("login")


def login(request):
    if request.method == "GET":
        return render(request, "login.html")
    elif request.method == "POST":
        username = request.POST.get("username")
        senha = request.POST.get("senha")

        user = authenticate(username=username, password=senha)
        if user is not None:
            auth.login(request, user)
            return redirect("dashboard")
        else:
            messages.add_message(
                request, constants.ERROR, "Usuário ou senha inválidos."
            )
            return redirect("login")


@login_required
def configuracoes(request):
    configuracao = ConfiguracaoAdvogado.objects.filter(user=request.user).first()

    if request.method == "POST":
        form = ConfiguracaoAdvogadoForm(
            request.POST, configuracao=configuracao
        )
        if form.is_valid():
            configuracao = configuracao or ConfiguracaoAdvogado(user=request.user)
            form.save(configuracao)
            messages.add_message(
                request, constants.SUCCESS, "Configurações salvas com sucesso."
            )
            return redirect("configuracoes")
    else:
        form = ConfiguracaoAdvogadoForm(configuracao=configuracao)

    webhook_url = ""
    if configuracao:
        webhook_url = (
            f"{request.build_absolute_uri(reverse('webhook_whatsapp'))}"
            f"?token={configuracao.webhook_token}"
        )

    return render(
        request,
        "configuracoes_evolution.html",
        {
            "form": form,
            "configuracao": configuracao,
            "webhook_url": webhook_url,
        },
    )


@login_required
def clientes(request):
    if request.method == "GET":
        clientes_usuario = Cliente.objects.filter(user=request.user)
        clientes = clientes_usuario
        busca = request.GET.get("q", "").strip()
        filtro_status = request.GET.get("status", "")

        if busca:
            clientes = clientes.filter(
                Q(nome__icontains=busca) | Q(email__icontains=busca)
            )

        if filtro_status == "ativo":
            clientes = clientes.filter(status=True)
        elif filtro_status == "inativo":
            clientes = clientes.filter(status=False)

        return render(
            request,
            "clientes.html",
            {
                "clientes": clientes,
                "busca": busca,
                "filtro_status": filtro_status,
                "total_clientes": clientes_usuario.count(),
                "clientes_ativos": clientes_usuario.filter(status=True).count(),
                "clientes_inativos": clientes_usuario.filter(status=False).count(),
                "clientes_pf": clientes_usuario.filter(tipo="PF").count(),
                "clientes_pj": clientes_usuario.filter(tipo="PJ").count(),
            },
        )
    elif request.method == "POST":
        nome = request.POST.get("nome")
        email = request.POST.get("email")
        tipo = request.POST.get("tipo")
        status = request.POST.get("status") == "on"

        Cliente.objects.create(
            nome=nome, email=email, tipo=tipo, status=status, user=request.user
        )

        messages.add_message(
            request, constants.SUCCESS, "Cliente cadastrado com sucesso!"
        )
        return redirect("clientes")


def cliente(request, id):
    cliente = Cliente.objects.get(id=id)
    if request.method == "GET":
        documentos = Documentos.objects.filter(cliente=cliente)
        return render(
            request, "cliente.html", {"cliente": cliente, "documentos": documentos}
        )
    elif request.method == "POST":
        tipo = request.POST.get("tipo")
        documento = request.FILES.get("documento")
        data = request.POST.get("data")

        documentos = Documentos(
            cliente=cliente, tipo=tipo, arquivo=documento, data_upload=data
        )
        documentos.save()

        return redirect(reverse("cliente", kwargs={"id": cliente.id}))

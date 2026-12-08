# JurIA

Aplicação web em Django para apoiar o atendimento de um escritório de advocacia. O projeto reúne cadastro de clientes e documentos, chat com busca em documentos (RAG), consulta de processos no DataJud/CNJ, análise assistida de documentos jurídicos e atendimento pelo WhatsApp com a Evolution API.

> **Estado do projeto:** aplicação em desenvolvimento. As configurações atuais não são adequadas para produção sem ajustes de segurança e operação.

## Funcionalidades implementadas

- Cadastro e login de usuários com autenticação do Django.
- Cadastro de clientes e upload de documentos.
- Extração de texto de documentos com Docling e conversão para Markdown.
- Indexação do conteúdo dos documentos em LanceDB para consulta pelo chat.
- Chat jurídico com streaming, memória Agno em PostgreSQL, consulta DataJud e registro dos contextos retornados pelas ferramentas.
- Análise estruturada de documentos jurídicos com índice de risco, classificação, riscos, problemas de coerência/formatação e *red flags*.
- Configuração individual da Evolution API por advogado, com credencial criptografada, dados da empresa e URL de webhook exclusiva.
- Webhook do WhatsApp para receber mensagens, consultar o agente `SecretariaAI` e responder pela instância Evolution configurada pelo advogado.
- Ferramentas Google Calendar disponíveis para o agente da secretaria, quando as credenciais OAuth estão configuradas.
- Administração Django e editor Markdown Martor.

## Tecnologias e serviços

- **Python** e **Django 6**: aplicação web, ORM, autenticação e administração.
- **PostgreSQL 17**: banco da aplicação e memória dos agentes Agno.
- **Agno**: agentes `JuriAI` e `SecretariaAI`, ferramentas, busca de conhecimento e memória.
- **LanceDB**: armazenamento vetorial local dos documentos e da base de conhecimento da empresa.
- **OpenAI**: modelos dos agentes e geração de embeddings.
- **LangChain**: análise estruturada de documentos com `gpt-4.1-mini`.
- **Docling**: conversão de arquivos para Markdown, incluindo OCR quando aplicável.
- **Evolution API 2.3.8**: integração de WhatsApp configurada pelo Compose.
- **Django-Q2**: instalado e configurado, mas o processamento de documentos atual é síncrono; não é necessário iniciar `qcluster` para o fluxo existente.

As versões das bibliotecas Python estão fixadas em [`requirements.txt`](requirements.txt). O projeto usa Django 6 e requer Python 3.12 ou superior; o ambiente de desenvolvimento atual usa Python 3.14.

## Arquitetura resumida

```text
Upload de documento
  └─ signal post_save
       ├─ Docling converte o arquivo para Markdown
       └─ conteúdo é indexado na tabela LanceDB "documentos"

Chat jurídico
  └─ JuriAI
       ├─ busca no LanceDB com filtro pelo cliente
       ├─ consulta opcional ao DataJud/CNJ
       ├─ grava memórias no PostgreSQL
       └─ transmite a resposta e registra contextos das ferramentas

WhatsApp
  └─ Evolution API → /ia/webhook_whatsapp/?token=<token individual> → SecretariaAI
       ├─ consulta a tabela LanceDB "empresa", se populada
       ├─ recebe os dados da empresa configurados pelo advogado como contexto
       ├─ pode usar ferramentas Google Calendar
       └─ envia a resposta pela Evolution API e instância daquele advogado
```

## Requisitos

- Python 3.12 ou superior (o ambiente de desenvolvimento atual usa 3.14).
- Podman com `podman compose` (ou Docker Compose).
- Chave da OpenAI para usar os agentes, embeddings e análise.
- Acesso a PostgreSQL — o Compose do projeto inicia um container local.
- Opcional: credenciais do Google Calendar, chave DataJud e configuração da Evolution API para habilitar essas integrações.

## Configuração local (Windows / PowerShell)

### 1. Criar e ativar um ambiente virtual

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
```

### 2. Instalar as dependências

```powershell
python -m pip install --upgrade pip
pip install -r requirements.txt
```

### 3. Criar e preencher o `.env`

```powershell
Copy-Item .env.example .env
```

Preencha as variáveis necessárias. Não coloque credenciais reais no README nem as versione.

| Variável | Uso |
| --- | --- |
| `POSTGRES_DB`, `POSTGRES_USER`, `POSTGRES_PASSWORD` | Banco utilizado pelo Django e pelos serviços do Compose. Mantenha os valores consistentes entre eles. |
| `POSTGRES_HOST`, `POSTGRES_PORT` | Conexão do Django com o PostgreSQL. No desenvolvimento local, o host costuma ser `127.0.0.1`. |
| `OPENAI_API_KEY` | Obrigatória para os modelos e embeddings. |
| `DATAJUD_BASE_URL`, `DATAJUD_API_KEY` | Necessárias para a ferramenta de consulta ao DataJud. |
| `CLIENT_SECRET_GOOGLE_API` | Nome-base do arquivo JSON OAuth do Google, sem a extensão `.json`. O arquivo correspondente deve ficar na raiz do projeto. |
| `AUTHENTICATION_API_KEY` | Chave de autenticação da Evolution API incluída no Compose do projeto. |
| `EVOLUTION_CONFIG_ENCRYPTION_KEY` | Chave Fernet usada para criptografar as chaves Evolution informadas pelos usuários. Gere uma com `python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"`. |

Mantenha `EVOLUTION_CONFIG_ENCRYPTION_KEY` privada e persistente: perder ou trocar essa chave sem recriptografar os dados impede a leitura das credenciais Evolution já salvas.

O `DEBUG` e o `SECRET_KEY` do Django **não são carregados do `.env` atualmente**: estão definidos em [`core/settings.py`](core/settings.py). Não use essa configuração como está em produção.

### 4. Iniciar PostgreSQL e, opcionalmente, Evolution API

Inicie apenas o banco:

```powershell
podman compose up -d postgres
```

Para iniciar também a Evolution API:

```powershell
podman compose up -d evolution-api
```

O Compose publica o PostgreSQL na porta definida por `POSTGRES_PORT` (5432 por padrão) e a Evolution API em `http://localhost:8081`. O container da Evolution usa o serviço `postgres` pela rede interna do Compose e um schema separado (`evolution_api`). A configuração do Django usa o schema padrão do banco; o Agno cria o schema `ai` para suas tabelas.

Verifique os serviços e consulte logs:

```powershell
podman compose ps
podman compose logs --tail 100 postgres
podman compose logs --tail 100 evolution-api
```

### 5. Preparar o banco e iniciar o Django

```powershell
python manage.py migrate
python manage.py createsuperuser
python manage.py runserver
```

A aplicação fica em `http://127.0.0.1:8000`. A rota `/` apresenta a página inicial e `/dashboard/` mostra o painel autenticado.

## Primeiro uso

1. Acesse `/usuarios/cadastro/` e crie um usuário.
2. Entre por `/usuarios/login/`.
3. Após o login, você será direcionado ao `/dashboard/`, que mostra os indicadores e atividades recentes da sua conta.
4. Abra `/usuarios/clientes/` para cadastrar e gerenciar clientes.
5. Abra **Integrações** (`/usuarios/configuracoes/`) e informe a URL base, o nome da instância e a API Key da sua Evolution. Configure `EVOLUTION_CONFIG_ENCRYPTION_KEY` antes de salvar a primeira chave.
6. Copie a URL de webhook exclusiva apresentada após salvar e cadastre-a na configuração de webhook da sua instância Evolution. A URL contém um token privado que identifica a conta.
7. No detalhe do cliente, envie um documento. O processamento Docling e a indexação no LanceDB ocorrem durante o salvamento e podem demorar.
8. Abra `/ia/chat/<id-do-cliente>` para conversar sobre o conteúdo indexado ou consultar um processo.
9. Para analisar um documento, abra `/ia/analise_jurisprudencia/<id-do-documento>` e envie a análise pelo formulário.

## WhatsApp e Google Calendar

### Evolution API

- Cada advogado configura sua própria URL base, API Key e nome exato da instância na tela **Integrações** (`/usuarios/configuracoes/`).
- Copie a URL de webhook gerada para aquela conta e configure-a na respectiva instância. Ela contém um token individual usado para encaminhar a mensagem às credenciais corretas; trate a URL como uma credencial privada.
- A `EVOLUTION_CONFIG_ENCRYPTION_KEY` precisa estar configurada no ambiente Django para criptografar e ler as API Keys guardadas no banco.
- Em desenvolvimento, a Evolution está publicada em `http://localhost:8081`. Para que o container alcance o Django executado no host, use um endereço de host acessível ao container ou exponha o servidor por um túnel.
- O webhook atual espera texto no formato `data.message.extendedTextMessage.text`. Outros tipos de mensagem, como mídia ou texto em formato diferente, ainda não são tratados.
- A variável `AUTHENTICATION_API_KEY` autentica a instância Evolution embarcada no Compose; as credenciais usadas para responder mensagens são as que cada advogado salvou na aplicação.

### Google Calendar

Coloque o JSON de credenciais OAuth na raiz do projeto e defina `CLIENT_SECRET_GOOGLE_API` com o nome do arquivo sem `.json`. Por exemplo, para `google-oauth.json`, configure `CLIENT_SECRET_GOOGLE_API=google-oauth`. O agente valida a configuração quando é criado.

### Base de conhecimento da empresa

O agente `SecretariaAI` consulta a tabela LanceDB `empresa`. O projeto não inclui um fluxo de administração para popular essa base; ela precisa ser carregada separadamente para que o agente responda com informações específicas da empresa.

## Rotas

| Método | Rota | Descrição |
| --- | --- | --- |
| GET | `/` | Página inicial pública |
| GET | `/dashboard/` | Painel geral autenticado, com indicadores e atividades recentes do usuário |
| GET/POST | `/usuarios/cadastro/` | Cadastro de usuário |
| GET/POST | `/usuarios/login/` | Login |
| GET/POST | `/usuarios/configuracoes/` | Configura URL, instância, API Key e dados da empresa para a Evolution |
| GET/POST | `/usuarios/clientes/` | Listagem e cadastro de clientes |
| GET/POST | `/usuarios/cliente/<id>` | Detalhe do cliente e envio de documentos |
| GET/POST | `/ia/chat/<id>` | Tela do chat e criação de pergunta |
| POST | `/ia/stream_response/` | Gera resposta do agente jurídico em streaming |
| GET | `/ia/ver_referencias/<id>` | Contextos de ferramentas registrados para a pergunta |
| GET | `/ia/analise_jurisprudencia/<id>` | Exibe análise do documento |
| POST | `/ia/processar_analise/<id>` | Executa ou atualiza a análise |
| POST | `/ia/webhook_whatsapp/` | Recebe mensagem da Evolution e envia resposta |
| — | `/admin/` | Administração Django |
| — | `/martor/` | Rotas do editor Martor |

## Modelos principais

- **Cliente**: nome, e-mail, tipo (PF/PJ), status e usuário associado.
- **Documentos**: cliente, tipo, arquivo, data de upload e conteúdo em Markdown.
- **ConfiguracaoAdvogado**: configurações Evolution individuais, API Key criptografada, dados da empresa e token de webhook.
- **Pergunta**: pergunta enviada no chat e cliente associado.
- **ContextRag**: conteúdo, nome e argumentos de uma ferramenta chamada durante o chat.
- **AnaliseJurisprudencia**: índice e classificação de risco, listas de achados, duração e datas da análise.

As memórias dos agentes ficam no PostgreSQL. Os nomes configurados são `my_memory_table` para `JuriAI` e `secretaria_memory_table` para `SecretariaAI`, no schema `ai`; o Agno cria as tabelas quando grava memórias. Os documentos enviados ficam em `media/documentos/`, e o LanceDB usa o diretório local `lancedb/`.

## Comandos úteis

```powershell
python manage.py check
python manage.py makemigrations
python manage.py migrate
python manage.py test

podman compose ps
podman compose logs -f evolution-api
podman compose logs -f postgres
```

## Limitações e cuidados

- O processamento de documentos é síncrono no signal de `post_save`; arquivos grandes podem prolongar ou interromper a requisição de upload. Embora Django-Q2 esteja instalado, o fluxo atual não enfileira essas funções.
- Algumas views de cliente e IA não exigem login nem verificam se o registro pertence ao usuário autenticado. O token na URL do webhook funciona como credencial de acesso e deve permanecer privado.
- `SECRET_KEY` está fixa e `DEBUG=True` em `core/settings.py`; configure segredos, `DEBUG=False`, `ALLOWED_HOSTS` e origens CSRF antes de qualquer implantação.
- O Compose contém PostgreSQL e Evolution API, mas **não** contém um container para o Django nem uma configuração de implantação em produção.
- O processamento e as respostas de IA dependem de serviços externos e podem gerar custos.

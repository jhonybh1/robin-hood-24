
#!/usr/bin/env python3
"""
ROBIN HOOD 24 — RADAR DE EMPREGOS
Filtra vagas remotas compatíveis com atividades administrativas
e digitais. Não confirma contratação nem elegibilidade legal.
"""

import csv
import json
import re
import html
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

PASTA = Path("dados")
PASTA.mkdir(exist_ok=True)

ARQUIVO_CSV = PASTA / "empregos.csv"
ARQUIVO_JSON = PASTA / "estado_empregos.json"

FONTES = {
    "Remotive": "https://remotive.com/api/remote-jobs?limit=100",
    "Arbeitnow": "https://www.arbeitnow.com/api/job-board-api?page=1"
}

# Cargos diretamente relacionados ao perfil informado
CARGOS_PRIORITARIOS = [
    r"administrative assistant",
    r"admin assistant",
    r"office assistant",
    r"virtual assistant",
    r"data entry",
    r"back office",
    r"office administrator",
    r"operations assistant",
    r"project assistant",
    r"research assistant",
    r"document controller",
    r"document specialist",
    r"data coordinator",
    r"administrative coordinator",
    r"excel specialist",
    r"spreadsheet"
]

# Atividades possíveis, mas que exigem avaliação individual
CARGOS_ANALISE = [
    r"customer support",
    r"customer service",
    r"content reviewer",
    r"content moderator",
    r"transcription",
    r"transcriber",
    r"proofreader",
    r"linguistic",
    r"data annotator",
    r"data annotation",
    r"ai evaluator",
    r"ai trainer",
    r"researcher",
    r"quality assurance",
    r"copywriter"
]

# Cargos incompatíveis com o perfil operacional informado
CARGOS_DESCARTAR = [
    r"developer",
    r"engineer",
    r"programmer",
    r"software architect",
    r"full.stack",
    r"devops",
    r"medical",
    r"physician",
    r"nurse",
    r"doctor",
    r"lawyer",
    r"attorney",
    r"accountant",
    r"senior manager",
    r"director",
    r"sales development",
    r"cybersecurity",
    r"data scientist",
    r"machine learning engineer"
]

IDIOMAS = [
    "portuguese",
    "português",
    "spanish",
    "espanhol",
    "español"
]

COLUNAS = [
    "fonte",
    "cargo",
    "empresa",
    "tipo_contrato",
    "localizacao_anunciada",
    "elegibilidade_portugal",
    "idioma_exigido",
    "salario_anunciado",
    "publicado_em",
    "compatibilidade_perfil",
    "pontuacao",
    "classificacao",
    "motivo_classificacao",
    "url_oficial",
    "verificado_em_utc"
]


def consultar(url):
    pedido = urllib.request.Request(
        url,
        headers={"User-Agent": "RobinHood24/2.0"}
    )
    with urllib.request.urlopen(pedido, timeout=30) as resposta:
        return json.loads(resposta.read().decode("utf-8"))


def limpar(texto):
    texto = re.sub(r"<[^>]+>", " ", str(texto or ""))
    texto = html.unescape(texto)
    return re.sub(r"\s+", " ", texto).strip()


def obter_remotive():
    dados = consultar(FONTES["Remotive"])
    return dados.get("jobs", [])


def obter_arbeitnow():
    dados = consultar(FONTES["Arbeitnow"])
    if isinstance(dados, list):
        return dados
    return dados.get("data", [])


def corresponde(texto, padroes):
    return [
        p for p in padroes
        if re.search(p, texto, re.IGNORECASE)
    ]


def analisar_localizacao(local):
    local = str(local or "").lower()

    if "worldwide" in local or "anywhere" in local:
        return "Possível a partir de Portugal; confirmar com empregador"

    if "portugal" in local:
        return "Portugal mencionado; confirmar condições"

    if any(x in local for x in ["europe", "emea", "eu countries"]):
        return "Região europeia; Portugal não confirmado"

    if any(x in local for x in [
        "united states", "usa", "u.s.", "canada",
        "australia", "india", "brazil only"
    ]):
        return "Restrição geográfica aparente; descartar"

    if not local:
        return "Localização não informada; elegibilidade desconhecida"

    if local.strip() == "remote":
        return "Remoto sem país definido; confirmar Portugal"

    return "Portugal não confirmado"


def analisar_idioma(texto):
    texto = texto.lower()

    ingles = [
        r"fluent english",
        r"native english",
        r"english required",
        r"professional english",
        r"advanced english",
        r"english c1",
        r"english b2",
        r"excellent english",
        r"written and spoken english",
        r"business english"
    ]

    encontrados = corresponde(texto, ingles)

    if encontrados:
        return "Inglês exigido ou indicado"

    idiomas = [idioma for idioma in IDIOMAS if idioma in texto]

    if idiomas:
        return "Português/espanhol mencionado; confirmar nível"

    return "Idioma não confirmado no anúncio"


def analisar(vaga, fonte):
    titulo = limpar(vaga.get("title", ""))
    empresa = limpar(
        vaga.get("company_name", vaga.get("company", ""))
    )
    descricao = limpar(vaga.get("description", ""))
    tags = limpar(vaga.get("tags", ""))

    texto = f"{titulo} {descricao} {tags}".lower()
    titulo_lower = titulo.lower()

    url = vaga.get("url", "")

    if not str(url).startswith("https://"):
        return None

    # Confirmar que a vaga é remota
    remoto = (
        fonte == "Remotive"
        or vaga.get("remote") is True
    )

    if not remoto:
        return None

    # Primeiro, excluir profissões incompatíveis
    incompatibilidades = corresponde(
        titulo_lower, CARGOS_DESCARTAR
    )

    if incompatibilidades:
        return None

    prioridade = corresponde(
        titulo_lower, CARGOS_PRIORITARIOS
    )

    analise = corresponde(
        titulo_lower, CARGOS_ANALISE
    )

    # Não aceitar uma vaga apenas porque menciona Excel
    if not prioridade and not analise:
        return None

    local = (
        vaga.get("candidate_required_location")
        or vaga.get("location")
        or ""
    )

    elegibilidade = analisar_localizacao(local)

    if "descartar" in elegibilidade.lower():
        return None

    idioma = analisar_idioma(texto)

    if prioridade:
        classificacao = "Prioridade de análise"
        motivo = "Cargo diretamente relacionado a tarefas administrativas"
        pontos = 80
    else:
        classificacao = "Análise manual"
        motivo = "Atividade digital possível; experiência e requisitos a confirmar"
        pontos = 50

    if "não confirmado" in elegibilidade.lower() or \
       "desconhecida" in elegibilidade.lower():
        pontos -= 25

    if "Inglês exigido" in idioma:
        pontos -= 20

    if "Português/espanhol mencionado" in idioma:
        pontos += 10

    pontos = max(0, min(pontos, 100))

    return {
        "fonte": fonte,
        "cargo": titulo,
        "empresa": empresa,
        "tipo_contrato": vaga.get("job_type", ""),
        "localizacao_anunciada": local,
        "elegibilidade_portugal": elegibilidade,
        "idioma_exigido": idioma,
        "salario_anunciado": vaga.get("salary", ""),
        "publicado_em": (
            vaga.get("publication_date")
            or vaga.get("created_at")
            or ""
        ),
        "compatibilidade_perfil": (
            "Cargo administrativo"
            if prioridade else "Atividade digital para análise"
        ),
        "pontuacao": pontos,
        "classificacao": classificacao,
        "motivo_classificacao": motivo,
        "url_oficial": url,
        "verificado_em_utc": datetime.now(
            timezone.utc
        ).isoformat(timespec="seconds")
    }


def main():
    resultados = []
    fontes = {}
    erros = []

    consultas = [
        ("Remotive", obter_remotive),
        ("Arbeitnow", obter_arbeitnow)
    ]

    for nome, funcao in consultas:
        try:
            vagas = funcao()
            fontes[nome] = len(vagas)

            for vaga in vagas:
                resultado = analisar(vaga, nome)

                if resultado:
                    resultados.append(resultado)

        except Exception as erro:
            fontes[nome] = 0
            erros.append(f"{nome}: {str(erro)}")

    unicos = {}

    for vaga in resultados:
        chave = vaga["url_oficial"].lower()
        unicos[chave] = vaga

    resultados = sorted(
        unicos.values(),
        key=lambda x: -x["pontuacao"]
    )

    with ARQUIVO_CSV.open(
        "w", newline="", encoding="utf-8-sig"
    ) as arquivo:
        escritor = csv.DictWriter(
            arquivo, fieldnames=COLUNAS
        )
        escritor.writeheader()
        escritor.writerows(resultados)

    resumo = {
        "ultima_execucao_utc": datetime.now(
            timezone.utc
        ).isoformat(timespec="seconds"),
        "fontes_consultadas": fontes,
        "oportunidades_encontradas": len(resultados),
        "prioridade_de_analise": sum(
            1 for v in resultados
            if v["classificacao"] == "Prioridade de análise"
        ),
        "analise_manual": sum(
            1 for v in resultados
            if v["classificacao"] == "Análise manual"
        ),
        "erros": erros,
        "aviso": (
            "A classificação é automática. Não confirma "
            "contratação em Portugal, autorização legal para "
            "trabalhar, pagamento ou disponibilidade de vagas. "
            "Consultar sempre o anúncio e o empregador."
        )
    }

    ARQUIVO_JSON.write_text(
        json.dumps(resumo, ensure_ascii=False, indent=2),
        encoding="utf-8"
    )

    print(json.dumps(resumo, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()

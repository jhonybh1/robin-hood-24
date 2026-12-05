
#!/usr/bin/env python3
"""
ROBIN HOOD 24 — Radar de Empregos Remotos
Pesquisa vagas públicas e faz triagem conservadora.
Não se candidata, não paga taxas e não garante contratação.
"""

import csv
import json
import re
import html
import urllib.request
import urllib.parse
from datetime import datetime, timezone
from pathlib import Path

PASTA = Path("dados")
PASTA.mkdir(exist_ok=True)

ARQUIVO_CSV = PASTA / "empregos.csv"
ARQUIVO_JSON = PASTA / "estado_empregos.json"

REMOTIVE_URL = "https://remotive.com/api/remote-jobs?limit=100"
ARBEITNOW_URL = "https://www.arbeitnow.com/api/job-board-api?page=1"

PALAVRAS = [
    "excel", "spreadsheet", "data entry", "data annotation",
    "data labeling", "administrative", "admin assistant",
    "virtual assistant", "research", "internet research",
    "document", "back office", "operations assistant",
    "portuguese", "portuguese speaker", "spanish",
    "spanish speaker", "transcription", "proofreading",
    "content reviewer", "ai trainer", "ai evaluator",
    "quality assurance", "customer support",
    "customer service", "annotation", "linguistic",
    "remote assistant", "project assistant"
]

COLUNAS = [
    "fonte", "cargo", "empresa", "tipo_contrato",
    "localizacao_anunciada", "elegibilidade_portugal",
    "salario_anunciado", "publicado_em", "idioma",
    "compatibilidade_perfil", "pontuacao",
    "classificacao", "url_oficial", "verificado_em_utc"
]


def consultar(url):
    pedido = urllib.request.Request(
        url,
        headers={"User-Agent": "RobinHood24/1.0"}
    )
    with urllib.request.urlopen(pedido, timeout=30) as resposta:
        return json.loads(resposta.read().decode("utf-8"))


def limpar(texto):
    texto = re.sub(r"<[^>]+>", " ", str(texto or ""))
    texto = html.unescape(texto)
    return re.sub(r"\s+", " ", texto).strip()


def obter_vagas_remotive():
    dados = consultar(REMOTIVE_URL)
    return dados.get("jobs", [])


def obter_vagas_arbeitnow():
    dados = consultar(ARBEITNOW_URL)

    if isinstance(dados, list):
        return dados

    return dados.get("data", [])


def elegibilidade(localizacao):
    local = str(localizacao or "").lower()

    if "worldwide" in local or "anywhere" in local:
        return "Portugal indicado como possível; confirmar contrato"

    if "portugal" in local:
        return "Portugal mencionado; confirmar condições"

    if "europe" in local or "emea" in local:
        return "Região europeia; confirmar aceitação de Portugal"

    if not local:
        return "Não informado"

    return "Não confirmado para Portugal"


def idioma_requisito(texto):
    texto = texto.lower()

    padroes = [
        r"fluent english",
        r"native english",
        r"english required",
        r"c1 english",
        r"advanced english",
        r"professional english"
    ]

    if any(re.search(p, texto) for p in padroes):
        return "Inglês exigido ou indicado; verificar nível"

    if "portuguese" in texto or "spanish" in texto:
        return "Português ou espanhol mencionado; confirmar nível"

    return "Verificar idioma no anúncio"


def analisar(vaga, fonte):
    titulo = limpar(vaga.get("title", ""))
    empresa = limpar(
        vaga.get("company_name", vaga.get("company", ""))
    )

    descricao = limpar(vaga.get("description", ""))
    tags = limpar(vaga.get("tags", ""))
    texto = f"{titulo} {descricao} {tags}".lower()

    local = (
        vaga.get("candidate_required_location")
        or vaga.get("location")
        or ""
    )

    url = vaga.get("url", "")

    if not url.startswith("https://"):
        return None

    # O radar procura apenas oportunidades remotas.
    remoto = fonte == "Remotive" or vaga.get("remote") is True

    if not remoto:
        return None

    encontradas = [
        palavra for palavra in PALAVRAS
        if palavra in texto
    ]

    if not encontradas:
        return None

    pontos = min(len(set(encontradas)) * 10, 100)

    portugal = elegibilidade(local)
    idioma = idioma_requisito(texto)

    if portugal.startswith("Portugal indicado"):
        classificacao = "Prioridade de análise"
    elif portugal.startswith("Portugal mencionado"):
        classificacao = "Verificar condições"
    else:
        classificacao = "Elegibilidade não confirmada"

    return {
        "fonte": fonte,
        "cargo": titulo,
        "empresa": empresa,
        "tipo_contrato": vaga.get("job_type", ""),
        "localizacao_anunciada": local,
        "elegibilidade_portugal": portugal,
        "salario_anunciado": vaga.get("salary", ""),
        "publicado_em": (
            vaga.get("publication_date")
            or vaga.get("created_at")
            or ""
        ),
        "idioma": idioma,
        "compatibilidade_perfil": ", ".join(sorted(set(encontradas))),
        "pontuacao": pontos,
        "classificacao": classificacao,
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
        ("Remotive", obter_vagas_remotive),
        ("Arbeitnow", obter_vagas_arbeitnow)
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

    # Eliminar anúncios duplicados pelo endereço.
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
        "erros": erros,
        "aviso": (
            "Compatibilidade automática não confirma contratação, "
            "elegibilidade legal, pagamento ou disponibilidade. "
            "Consultar sempre o anúncio oficial."
        )
    }

    ARQUIVO_JSON.write_text(
        json.dumps(resumo, ensure_ascii=False, indent=2),
        encoding="utf-8"
    )

    print(json.dumps(resumo, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()


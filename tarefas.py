
import csv
import json
from datetime import datetime, timezone
from pathlib import Path
from urllib.request import Request, urlopen
from urllib.error import URLError, HTTPError

PASTA = Path("dados")
PASTA.mkdir(exist_ok=True)

FONTES = [
    {
        "nome": "Falaí Pesquisas",
        "url": "https://www.falai.com.vc/",
        "pais_de_pagamento": "Brasil",
        "pagamento": "PIX",
        "minimo": "R$ 20",
        "prazo": "Até 10 dias úteis",
        "custo": "Gratuito, segundo o site oficial",
        "elegibilidade_fora_brasil": "Não confirmado",
        "status": "Regras publicadas; confirmar elegibilidade",
        "observacao": "Pagamento depende de pesquisas válidas e saldo mínimo."
    },
    {
        "nome": "Exdata Instituto",
        "url": "https://participe.exdata.com.br/",
        "pais_de_pagamento": "Brasil",
        "pagamento": "Definido em cada pesquisa",
        "minimo": "Não informado",
        "prazo": "Não informado",
        "custo": "Gratuito, segundo o site oficial",
        "elegibilidade_fora_brasil": "Não confirmado",
        "status": "Pagamento precisa ser confirmado por convite",
        "observacao": "Pode haver remuneração ou sorteio, conforme a pesquisa."
    },
    {
        "nome": "Inside Brasil",
        "url": "https://www.insidebrasil.net/",
        "pais_de_pagamento": "Brasil",
        "pagamento": "PIX anunciado no site",
        "minimo": "Não informado",
        "prazo": "Não informado",
        "custo": "Cadastro anunciado como gratuito",
        "elegibilidade_fora_brasil": "Não confirmado",
        "status": "Confirmar regras e condições de saque",
        "observacao": "Não há garantia de convites ou ganhos."
    }
]

def verificar_site(url):
    try:
        pedido = Request(
            url,
            headers={"User-Agent": "RobinHood24-Radar/1.0"}
        )
        with urlopen(pedido, timeout=15) as resposta:
            return f"Online - HTTP {resposta.status}"
    except HTTPError as erro:
        return f"HTTP {erro.code}"
    except URLError:
        return "Não foi possível confirmar"
    except Exception:
        return "Erro na verificação"

agora = datetime.now(timezone.utc).isoformat(timespec="seconds")

colunas = [
    "nome", "url", "pais_de_pagamento", "pagamento",
    "minimo", "prazo", "custo",
    "elegibilidade_fora_brasil", "status",
    "observacao", "site_status", "ultima_verificacao_utc"
]

for fonte in FONTES:
    fonte["site_status"] = verificar_site(fonte["url"])
    fonte["ultima_verificacao_utc"] = agora

arquivo = PASTA / "tarefas_remuneradas.csv"

with arquivo.open("w", newline="", encoding="utf-8-sig") as f:
    escritor = csv.DictWriter(f, fieldnames=colunas)
    escritor.writeheader()
    escritor.writerows(FONTES)

resumo = {
    "ultima_execucao_utc": agora,
    "fontes_cadastradas": len(FONTES),
    "aviso": (
        "Site online não significa oportunidade aberta, "
        "elegibilidade confirmada ou pagamento garantido."
    )
}

with (PASTA / "estado_tarefas.json").open("w", encoding="utf-8") as f:
    json.dump(resumo, f, ensure_ascii=False, indent=2)

print(f"Radar de tarefas executado: {len(FONTES)} fontes.")
print(f"Arquivo criado: {arquivo}")


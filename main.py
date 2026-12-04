
#!/usr/bin/env python3
"""
ROBIN HOOD 24 — Radar Financeiro
Recolhe programas públicos e classifica oportunidades.
Não testa sistemas, não envia relatórios e não movimenta dinheiro.
"""

import csv
import json
import re
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

DATA_URL = "https://hacking.community/api/directory/programs/dataset.json"
OUT = Path("dados")
OUT.mkdir(exist_ok=True)

ALL_CSV = OUT / "oportunidades.csv"
PRIORITY_CSV = OUT / "prioridade_financeira.csv"
VALIDATION_CSV = OUT / "validacao_manual.csv"
NO_REWARD_CSV = OUT / "sem_recompensa_confirmada.csv"
STATE_PATH = OUT / "estado.json"

FIELDS = [
    "nome", "plataforma", "url_oficial",
    "recompensa_financeira", "recompensa_minima",
    "recompensa_maxima", "facilidade_participacao",
    "aceita_portugal", "custo_entrada",
    "prioridade", "pontuacao", "ultimo_verificado"
]


def fetch_json():
    req = urllib.request.Request(
        DATA_URL,
        headers={"User-Agent": "RobinHood24-Radar/0.2"}
    )
    with urllib.request.urlopen(req, timeout=30) as response:
        return json.loads(response.read().decode("utf-8"))


def walk_records(obj):
    if isinstance(obj, dict):
        if (
            any(k in obj for k in ("name", "program_name", "title"))
            and any(k in obj for k in ("url", "program_url", "source_url"))
        ):
            yield obj

        for value in obj.values():
            yield from walk_records(value)

    elif isinstance(obj, list):
        for item in obj:
            yield from walk_records(item)


def first(record, *keys, default=""):
    for key in keys:
        value = record.get(key)
        if value is not None and value != "":
            return value
    return default


def truthy(value):
    if isinstance(value, bool):
        return value

    return str(value).strip().lower() in {
        "true", "1", "yes", "sim", "cash", "paid"
    }


def text_value(value):
    if isinstance(value, (list, dict)):
        return json.dumps(value, ensure_ascii=False).lower()

    return str(value or "").lower()


def classify(record):
    # Recompensa financeira
    reward_flag = first(
        record, "offers_bounties", "pays_bounty",
        "pays_cash", "bounty", default=False
    )

    minimum = first(
        record, "min_bounty", "minimum_bounty", default=""
    )
    maximum = first(
        record, "max_bounty", "maximum_bounty",
        "top_reward", default=""
    )

    reward = truthy(reward_flag) or bool(minimum) or bool(maximum)

    # Países e regiões
    country_info = text_value(first(
        record, "countries", "country", "regions",
        "region", "eligibility", "geographic_scope",
        "location", default=""
    ))

    excluded = any(term in country_info for term in [
        "portugal not eligible",
        "portugal excluded",
        "excluding portugal",
        "portugal prohibited"
    ])

    worldwide = any(term in country_info for term in [
        "worldwide", "global", "all countries",
        "any country", "world wide"
    ])

    portugal_named = bool(re.search(
        r"\bportugal\b|\bpt\b", country_info
    ))

    if excluded:
        portugal = "Não aceita"
    elif worldwide or portugal_named:
        portugal = "Indicado como elegível; confirmar regras"
    else:
        portugal = "Não confirmado"

    # Custos de entrada
    fee_info = text_value(first(
        record, "fees", "entry_fee", "cost",
        "costs", "pricing", "registration_fee", default=""
    ))

    if any(term in fee_info for term in [
        "no fee", "free", "no cost", "sem custo",
        "free to join", "no entry fee"
    ]):
        fee = "Sem custo indicado"
    elif any(term in fee_info for term in [
        "fee required", "paid membership",
        "registration fee", "payment required"
    ]):
        fee = "Custo indicado"
    else:
        fee = "Não confirmado"

    # Facilidade de participação
    difficulty = text_value(first(
        record, "difficulty", "complexity",
        "skill_level", "experience_required", default=""
    ))

    if any(term in difficulty for term in [
        "beginner", "easy", "iniciante", "fácil"
    ]):
        ease = "Indicada como fácil"
    elif any(term in difficulty for term in [
        "advanced", "expert", "hard",
        "avançado", "difícil"
    ]):
        ease = "Exige experiência"
    else:
        ease = "Não avaliada"

    # Pontuação conservadora
    score = 0

    if reward:
        score += 40

    if portugal.startswith("Indicado"):
        score += 30

    if fee == "Sem custo indicado":
        score += 20

    if ease == "Indicada como fácil":
        score += 10

    if reward and not excluded:
        priority = "Analisar primeiro"
    elif reward:
        priority = "Fora de Portugal"
    else:
        priority = "Sem recompensa confirmada"

    return {
        "recompensa_financeira": (
            "Sim, anunciada" if reward else "Não confirmada"
        ),
        "recompensa_minima": str(minimum),
        "recompensa_maxima": str(maximum),
        "facilidade_participacao": ease,
        "aceita_portugal": portugal,
        "custo_entrada": fee,
        "prioridade": priority,
        "pontuacao": score
    }


def save_csv(path, rows):
    with path.open("w", newline="", encoding="utf-8-sig") as file:
        writer = csv.DictWriter(file, fieldnames=FIELDS)
        writer.writeheader()
        writer.writerows(rows)


def main():
    raw = fetch_json()
    unique = {}

    for record in walk_records(raw):
        url = str(first(
            record, "url", "program_url", "source_url"
        )).strip()

        if not url.startswith(("http://", "https://")):
            continue

        name = str(first(
            record, "name", "program_name", "title",
            default="Programa sem nome"
        ))

        key = url.lower()

        result = classify(record)

        unique[key] = {
            "nome": name,
            "plataforma": str(first(
                record, "platform", "source", "host"
            )),
            "url_oficial": url,
            **result,
            "ultimo_verificado": str(first(
                record, "last_verified", "updated_at"
            ))
        }

    rows = sorted(
        unique.values(),
        key=lambda row: (
            -row["pontuacao"],
            row["nome"].lower()
        )
    )

    priority = [
        row for row in rows
        if row["recompensa_financeira"] == "Sim, anunciada"
        and row["aceita_portugal"] != "Não aceita"
    ]

    validation = [
        row for row in priority
        if row["aceita_portugal"] == "Não confirmado"
        or row["custo_entrada"] == "Não confirmado"
        or row["facilidade_participacao"] == "Não avaliada"
    ]

    no_reward = [
        row for row in rows
        if row["recompensa_financeira"] == "Não confirmada"
    ]

    save_csv(ALL_CSV, rows)
    save_csv(PRIORITY_CSV, priority)
    save_csv(VALIDATION_CSV, validation)
    save_csv(NO_REWARD_CSV, no_reward)

    report = {
        "ultima_execucao_utc": datetime.now(
            timezone.utc
        ).isoformat(timespec="seconds"),
        "total_programas": len(rows),
        "com_recompensa_anunciada": len(priority),
        "para_validacao_manual": len(validation),
        "sem_recompensa_confirmada": len(no_reward),
        "nota": (
            "Classificação automática baseada nos dados publicados. "
            "Elegibilidade em Portugal, custos e pagamentos devem "
            "ser confirmados nas regras oficiais de cada programa."
        ),
        "ficheiros_gerados": [
            str(ALL_CSV),
            str(PRIORITY_CSV),
            str(VALIDATION_CSV),
            str(NO_REWARD_CSV)
        ]
    }

    STATE_PATH.write_text(
        json.dumps(report, ensure_ascii=False, indent=2),
        encoding="utf-8"
    )

    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()

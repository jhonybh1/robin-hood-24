#!/usr/bin/env python3
"""
ROBIN HOOD 24 — Radar público de oportunidades (MVP)
Apenas recolhe e organiza dados públicos de programas de recompensa.
NÃO testa sistemas, NÃO envia relatórios e NÃO movimenta dinheiro.
"""
import csv
import json
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

DATA_URL = "https://hacking.community/api/directory/programs/dataset.json"
OUT = Path("dados")
OUT.mkdir(exist_ok=True)
CSV_PATH = OUT / "oportunidades.csv"
STATE_PATH = OUT / "estado.json"

def fetch_json():
    req = urllib.request.Request(
        DATA_URL,
        headers={"User-Agent": "RobinHood24-Radar/0.1 (public dataset monitor)"}
    )
    with urllib.request.urlopen(req, timeout=30) as response:
        return json.loads(response.read().decode("utf-8"))

def walk_records(obj):
    """Procura registos em estruturas JSON sem assumir um único formato."""
    if isinstance(obj, dict):
        if any(k in obj for k in ("name", "program_name", "title")) and any(
            k in obj for k in ("url", "program_url", "source_url")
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
    return str(value).strip().lower() in {"true", "1", "yes", "sim", "cash", "paid"}

def main():
    raw = fetch_json()
    records = list(walk_records(raw))
    # Deduplicar por URL oficial.
    unique = {}
    for r in records:
        url = str(first(r, "url", "program_url", "source_url")).strip()
        if not url.startswith(("http://", "https://")):
            continue
        name = str(first(r, "name", "program_name", "title", default="Programa sem nome"))
        key = url.lower()
        unique[key] = {
            "nome": name,
            "plataforma": str(first(r, "platform", "source", "host", default="")),
            "url_oficial": url,
            "paga_recompensa": truthy(first(r, "offers_bounties", "pays_bounty", "pays_cash", default=False)),
            "recompensa_minima": str(first(r, "min_bounty", "minimum_bounty", default="")),
            "recompensa_maxima": str(first(r, "max_bounty", "maximum_bounty", "top_reward", default="")),
            "ultimo_verificado": str(first(r, "last_verified", "updated_at", default="")),
        }

    old = {}
    if CSV_PATH.exists():
        with CSV_PATH.open("r", newline="", encoding="utf-8") as f:
            for row in csv.DictReader(f):
                old[row["url_oficial"].lower()] = row

    now = datetime.now(timezone.utc).isoformat(timespec="seconds")
    new_keys = set(unique) - set(old)
    changed_keys = {
        k for k in set(unique) & set(old)
        if unique[k] != {field: old[k].get(field, "") for field in unique[k]}
    }

    fields = ["nome", "plataforma", "url_oficial", "paga_recompensa",
              "recompensa_minima", "recompensa_maxima", "ultimo_verificado"]
    with CSV_PATH.open("w", newline="", encoding="utf-8-sig") as f:
        writer = csv.DictWriter(f, fieldnames=fields)
        writer.writeheader()
        for row in sorted(unique.values(), key=lambda x: (not x["paga_recompensa"], x["nome"].lower())):
            writer.writerow(row)

    paying = sum(1 for r in unique.values() if r["paga_recompensa"])
    report = {
        "ultima_execucao_utc": now,
        "registos_unicos": len(unique),
        "programas_com_recompensa_assinalada": paying,
        "novos_desde_execucao_anterior": len(new_keys),
        "alterados_desde_execucao_anterior": len(changed_keys),
        "aviso": "Listagem informativa. Confirmar sempre a política oficial, elegibilidade, âmbito e regras antes de qualquer teste."
    }
    STATE_PATH.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))
    print(f"CSV atualizado: {CSV_PATH}")

if __name__ == "__main__":
    main()

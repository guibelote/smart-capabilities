"""Valida os dados externos incluídos e reproduz a métrica BPI exibida no app.

Execute na raiz do projeto com o ambiente Python de build:
    .venv\\Scripts\\python.exe validar_dados_externos.py

Este script não treina nem avalia um modelo de ML no Desharnais.
"""
from __future__ import annotations

import csv
from pathlib import Path

import pandas as pd

from process_mining import calcular_metricas


ROOT = Path(__file__).resolve().parent
DATA = ROOT / "dados_externos"
DESHARNAIS = DATA / "desharnais.csv"
BPI = DATA / "bpi2019_eventos.csv"


def csv_rows(path: Path) -> int:
    with path.open("r", encoding="utf-8-sig", newline="") as stream:
        return max(0, sum(1 for _ in csv.reader(stream)) - 1)


def main() -> None:
    if not DESHARNAIS.is_file() or not BPI.is_file():
        raise FileNotFoundError("Os CSVs Desharnais e BPI devem estar em dados_externos/.")

    desharnais_rows = csv_rows(DESHARNAIS)
    bpi_rows = csv_rows(BPI)
    if desharnais_rows != 81:
        raise AssertionError(f"Esperadas 81 linhas Desharnais; encontradas {desharnais_rows}.")
    if bpi_rows != 1_595_923:
        raise AssertionError(f"Esperadas 1.595.923 linhas BPI; encontradas {bpi_rows}.")

    sample = pd.read_csv(BPI, nrows=25_000)
    metrics = calcular_metricas(sample)
    expected = {
        "throughput_medio_horas": 102.6,
        "throughput_medio_dias": 4.3,
        "estagio_gargalo": "Vendor creates debit memo",
    }
    for key, value in expected.items():
        if metrics.get(key) != value:
            raise AssertionError(f"{key}: esperado {value!r}, obtido {metrics.get(key)!r}.")

    print(f"Desharnais: {desharnais_rows} linhas; arquivo conferido, sem avaliação de ML.")
    print(f"BPI: {bpi_rows} linhas; amostra processada: {len(sample)} eventos.")
    print(
        "BPI Process Mining: throughput médio "
        f"{metrics['throughput_medio_horas']:.1f} h ({metrics['throughput_medio_dias']:.1f} dias); "
        f"gargalo: {metrics['estagio_gargalo']}."
    )


if __name__ == "__main__":
    main()

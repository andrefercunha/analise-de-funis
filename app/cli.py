"""Interface de linha de comandos: analisa URLs e imprime o relatório em PT-PT."""

from __future__ import annotations

import argparse
import json
import sys

from app.analyse import analisar


def _texto(analise) -> str:
    linhas = [
        "REDNA · Analisador de funis (ferramenta interna)",
        "",
        "URLs de partida:",
        *[f"  - {url}" for url in analise.seed_urls],
        "",
        "Mapa do funil",
        "-------------",
    ]
    for passo in analise.mapa:
        marca = "visível" if passo.visivel else "não visível"
        destino = passo.url or "—"
        linhas.append(f"- {passo.etiqueta} [{marca}]: {destino}")
        linhas.append(f"    {passo.nota}")

    linhas += ["", "O que existe", "------------"]
    for pilar in analise.existe:
        linhas.append(f"- {pilar.etiqueta}: {pilar.estado} — {pilar.resumo}")
        for ev in pilar.evidencia[:3]:
            linhas.append(f"    · {ev}")

    linhas += ["", "O que falta ou está quebrado", "----------------------------"]
    if not analise.lacunas:
        linhas.append("- Nada de óbvio para além do que o HTML permite ver.")
    for lacuna in analise.lacunas:
        linhas.append(f"- ({lacuna.tipo}) {lacuna.texto}")

    linhas += ["", "Potencial (apenas qualitativo)", "-------------------------------", analise.potencial, "", "Avisos"]
    for aviso in analise.avisos:
        linhas.append(f"- {aviso}")
    return "\n".join(linhas) + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Analisa páginas públicas de um funil de vendas (HTML visível, sem métricas inventadas).",
    )
    parser.add_argument("urls", nargs="+", help="Um ou mais URLs (máx. 5)")
    parser.add_argument("--json", action="store_true", help="Escreve JSON em vez de texto")
    args = parser.parse_args(argv)

    analise = analisar(args.urls[:5])
    if args.json:
        sys.stdout.write(analise.model_dump_json(indent=2) + "\n")
    else:
        sys.stdout.write(_texto(analise))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

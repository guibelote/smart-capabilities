"""
process_mining.py
Módulo de Process Mining para análise de logs de eventos Kanban/DevOps.
Calcula Throughput Time (Vazão), taxa de Retrabalho, Estágio Gargalo
e grafo de transição direta (Directly-Follows Graph - DFG).
Fundamentado em Wik (2025) e Mendes et al. (2018).
"""
from __future__ import annotations

import numpy as np
import pandas as pd

ESTAGIOS = ["Backlog", "Em Andamento", "Em Revisão", "Concluído"]


def simular_log_eventos(df_tarefas: pd.DataFrame, prob_retrabalho: float = 0.2) -> pd.DataFrame:
    """Simulador legado V1 para compatibilidade de testes."""
    eventos = []
    t0 = pd.Timestamp("2026-03-01 09:00")

    for _, tarefa in df_tarefas.iterrows():
        duracao_total_horas = max(tarefa.get("prazo_previsto_dias", 1), 0.5) * 8
        tempo_atual = t0 + pd.Timedelta(hours=np.random.randint(0, 40))

        estagios_percorridos = ["Backlog", "Em Andamento"]
        if np.random.random() < prob_retrabalho:
            estagios_percorridos += ["Em Revisão", "Em Andamento", "Em Revisão", "Concluído"]
        else:
            estagios_percorridos += ["Em Revisão", "Concluído"]

        fatia = duracao_total_horas / (len(estagios_percorridos) - 1)
        for estagio in estagios_percorridos:
            eventos.append({
                "tarefa_id": tarefa.get("tarefa_id", f"T-{_}"),
                "estagio": estagio,
                "timestamp": tempo_atual,
            })
            tempo_atual += pd.Timedelta(hours=max(fatia * np.random.uniform(0.7, 1.3), 0.5))

    return pd.DataFrame(eventos).sort_values(["tarefa_id", "timestamp"]).reset_index(drop=True)


def calcular_metricas(log_eventos: pd.DataFrame) -> dict:
    """
    Analisa um log de eventos e extrai métricas de processo.
    Suporta formato V2 (case_id, activity, timestamp_start, timestamp_end)
    e formato V1 legado (tarefa_id, estagio, timestamp).
    """
    if log_eventos.empty:
        return {
            "throughput_medio_horas": 0.0,
            "throughput_medio_dias": 0.0,
            "pct_retrabalho": 0.0,
            "estagio_gargalo": "N/A",
            "media_por_estagio": {},
            "transicoes": [],
            "total_casos": 0,
        }

    df = log_eventos.copy()

    # Identificar formato V2 (com timestamp_start e timestamp_end)
    if "timestamp_start" in df.columns and "timestamp_end" in df.columns:
        df["t_start"] = pd.to_datetime(df["timestamp_start"])
        df["t_end"] = pd.to_datetime(df["timestamp_end"])
        case_col = "case_id" if "case_id" in df.columns else "tarefa_id"
        act_col = "activity" if "activity" in df.columns else "estagio"

        # Duração de cada evento individual
        df["duracao_horas"] = (df["t_end"] - df["t_start"]).dt.total_seconds() / 3600.0
        df["duracao_horas"] = df["duracao_horas"].clip(lower=0.1)

        # 1. Throughput por projeto / caso (Lead Time Total)
        por_caso = df.groupby(case_col).agg(
            inicio=("t_start", "min"),
            fim=("t_end", "max"),
            qtd_eventos=(act_col, "count"),
        )
        por_caso["throughput_horas"] = (por_caso["fim"] - por_caso["inicio"]).dt.total_seconds() / 3600.0
        throughput_medio_h = float(por_caso["throughput_horas"].mean()) if not por_caso.empty else 0.0

        # 2. Retrabalho: casos com atividades de "Retrabalho" ou repetição de atividade
        tem_retrabalho_nome = df[df[act_col].astype(str).str.contains("Retrabalho|Correção", case=False, na=False)][case_col].unique()
        contagem_ativ = df.groupby([case_col, act_col]).size().unstack(fill_value=0)
        tem_repeticao = contagem_ativ[(contagem_ativ > 1).any(axis=1)].index.unique()
        casos_retrabalho = set(tem_retrabalho_nome).union(set(tem_repeticao))
        total_casos = df[case_col].nunique()
        pct_retrabalho = (len(casos_retrabalho) / total_casos * 100.0) if total_casos else 0.0

        # 3. Média de tempo por atividade / estágio (identificação de gargalo)
        media_por_estagio = df.groupby(act_col)["duracao_horas"].mean().sort_values(ascending=False)
        gargalo = str(media_por_estagio.index[0]) if not media_por_estagio.empty else "N/A"

        # 4. Transições (Directly-Follows Graph)
        transicoes_dict: dict[tuple[str, str], list[float]] = {}
        for _, group in df.groupby(case_col):
            sorted_events = group.sort_values("t_start").reset_index(drop=True)
            for i in range(len(sorted_events) - 1):
                from_act = sorted_events.loc[i, act_col]
                to_act = sorted_events.loc[i + 1, act_col]
                queue_h = max(0.0, (sorted_events.loc[i + 1, "t_start"] - sorted_events.loc[i, "t_end"]).total_seconds() / 3600.0)
                pair = (from_act, to_act)
                transicoes_dict.setdefault(pair, []).append(queue_h)

        transicoes = [
            {
                "de": pair[0],
                "para": pair[1],
                "frequencia": len(queues),
                "tempo_espera_medio_horas": round(float(np.mean(queues)), 1),
            }
            for pair, queues in sorted(transicoes_dict.items(), key=lambda x: len(x[1]), reverse=True)
        ]

        return {
            "throughput_medio_horas": round(throughput_medio_h, 1),
            "throughput_medio_dias": round(throughput_medio_h / 24.0, 1),
            "pct_retrabalho": round(pct_retrabalho, 1),
            "estagio_gargalo": gargalo,
            "media_por_estagio": media_por_estagio.round(1).to_dict(),
            "transicoes": transicoes,
            "total_casos": total_casos,
        }

    # Formato Legado V1 (com timestamp único)
    df["timestamp"] = pd.to_datetime(df.get("timestamp", pd.Timestamp.now()))
    case_col = "tarefa_id" if "tarefa_id" in df.columns else "case_id"
    estagio_col = "estagio" if "estagio" in df.columns else "activity"

    throughput_por_tarefa = df.groupby(case_col)["timestamp"].agg(["min", "max"])
    throughput_por_tarefa["throughput_horas"] = (
        (throughput_por_tarefa["max"] - throughput_por_tarefa["min"]).dt.total_seconds() / 3600.0
    )
    throughput_medio = float(throughput_por_tarefa["throughput_horas"].mean()) if not throughput_por_tarefa.empty else 0.0

    contagem_estagios = df.groupby([case_col, estagio_col]).size().unstack(fill_value=0)
    tarefas_com_retrabalho = (contagem_estagios.get("Em Andamento", 0) > 1).sum() if "Em Andamento" in contagem_estagios else 0
    total_tarefas = df[case_col].nunique()
    pct_retrabalho = (tarefas_com_retrabalho / total_tarefas * 100.0) if total_tarefas else 0.0

    tempos_por_estagio = []
    for _, grupo in df.groupby(case_col):
        grupo = grupo.sort_values("timestamp").reset_index(drop=True)
        for i in range(len(grupo) - 1):
            tempos_por_estagio.append({
                "estagio": grupo.loc[i, estagio_col],
                "duracao_horas": (grupo.loc[i + 1, "timestamp"] - grupo.loc[i, "timestamp"]).total_seconds() / 3600.0,
            })
    df_tempos = pd.DataFrame(tempos_por_estagio)
    media_por_estagio = (
        df_tempos.groupby("estagio")["duracao_horas"].mean().sort_values(ascending=False)
        if not df_tempos.empty else pd.Series(dtype=float)
    )
    gargalo = str(media_por_estagio.index[0]) if not media_por_estagio.empty else "N/A"

    return {
        "throughput_medio_horas": round(throughput_medio, 1),
        "throughput_medio_dias": round(throughput_medio / 24.0, 1),
        "pct_retrabalho": round(pct_retrabalho, 1),
        "estagio_gargalo": gargalo,
        "media_por_estagio": media_por_estagio.round(1).to_dict(),
        "transicoes": [],
        "total_casos": total_tarefas,
    }


def gerar_diagrama_mermaid(gargalo: str, media_estagios: dict[str, float] | None = None) -> str:
    """Gera o código Mermaid do fluxo de trabalho destacando o gargalo e retrabalho."""
    lines = [
        "graph LR",
        "  Start([Início Demanda]) --> Briefing[Briefing / Discovery]",
        "  Briefing --> UX[UX/UI Figma]",
        "  UX --> DevFront[Dev Frontend]",
        "  UX --> DevBack[Dev Backend]",
        "  DevFront --> QA[QA & Testes]",
        "  DevBack --> QA",
        "  QA -.->|Detecção de Bug| Rework[Retrabalho / Correção]",
        "  Rework -.-> DevBack",
        "  Rework -.-> DevFront",
        "  QA --> Deploy[Deploy & Homologação]",
        "  Deploy --> EndNode([Projeto Entregue])",
        "  classDef default fill:#1e293b,stroke:#475569,stroke-width:1px,color:#f8fafc;",
        "  classDef bottleneck fill:#7f1d1d,stroke:#ef4444,stroke-width:2px,color:#fee2e2;",
        "  classDef rework fill:#78350f,stroke:#f59e0b,stroke-width:2px,color:#fef3c7,stroke-dasharray: 5 5;",
    ]
    mapa_nos = {
        "frontend": "DevFront",
        "backend": "DevBack",
        "qa": "QA",
        "testes": "QA",
        "ux": "UX",
        "figma": "UX",
        "retrabalho": "Rework",
        "briefing": "Briefing",
        "deploy": "Deploy",
    }
    applied = False
    for k, no in mapa_nos.items():
        if k in gargalo.lower():
            lines.append(f"  class {no} bottleneck;")
            applied = True
            break
    if not applied:
        lines.append("  class QA bottleneck;")
    lines.append("  class Rework rework;")
    return "\n".join(lines)

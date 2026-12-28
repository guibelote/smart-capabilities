"""
allocation.py
Despacho inteligente de subtarefas por competência + carga + prazo.

Uso:
    from allocation import planejar_projeto
    cronograma, resumo = planejar_projeto(
        "Site Institucional",
        "2026-10-15",
        equipe=gerar_equipe(),
    )
"""
from __future__ import annotations
from pathlib import Path
import joblib
import numpy as np
import pandas as pd

from data_generator import TEMPLATES, gerar_equipe
from ml_model import ModelBundle, prever_prazos, MODEL_PATH

def _business_hours(start: pd.Timestamp, hours: float) -> tuple[pd.Timestamp, pd.Timestamp]:
    """Agenda em horário comercial (09:00–18:00), pulando fins de semana."""
    cur = pd.Timestamp(start)
    if cur.weekday() >= 5:
        cur = cur + pd.offsets.BDay(1)
        cur = cur.normalize() + pd.Timedelta(hours=9)
    if cur.hour < 9:
        cur = cur.normalize() + pd.Timedelta(hours=9)
    if cur.hour >= 18:
        cur = (cur.normalize() + pd.offsets.BDay(1) + pd.Timedelta(hours=9))
    remaining = float(hours)
    start_out = cur
    while remaining > 1e-9:
        if cur.weekday() >= 5:
            cur = cur.normalize() + pd.offsets.BDay(1) + pd.Timedelta(hours=9)
        end_day = cur.normalize() + pd.Timedelta(hours=18)
        available = max(0.0, (end_day-cur).total_seconds()/3600)
        if remaining <= available:
            cur += pd.Timedelta(hours=remaining)
            remaining = 0
        else:
            remaining -= available
            cur = cur.normalize() + pd.offsets.BDay(1) + pd.Timedelta(hours=9)
    return start_out, cur

def _load_model(model_path: str | Path = MODEL_PATH):
    if Path(model_path).exists():
        return joblib.load(model_path)
    # Facilita execução direta após clone do repositório.
    from data_generator import gerar_historico
    from ml_model import treinar_modelo
    return treinar_modelo(gerar_historico(400))

def _normalizar_equipe(equipe: pd.DataFrame) -> pd.DataFrame:
    e = equipe.copy()
    required = {"membro","cargo"}
    if not required.issubset(e.columns):
        raise ValueError(f"A equipe precisa conter {required}.")
    if "senioridade" not in e: e["senioridade"] = "Pleno"
    if "capacidade_horas_semana" not in e: e["capacidade_horas_semana"] = 40
    if "horas_ocupadas_semana" not in e: e["horas_ocupadas_semana"] = 0.0
    if "especialidades" not in e: e["especialidades"] = e["cargo"]
    if "ativo" not in e: e["ativo"] = True
    return e[e["ativo"].astype(bool)].reset_index(drop=True)

def decompor_demanda(tipo_servico: str) -> pd.DataFrame:
    if tipo_servico not in TEMPLATES:
        raise ValueError(f"Serviço inválido. Opções: {list(TEMPLATES)}")
    return pd.DataFrame([
        {"ordem": i+1, "atividade": a, "cargo": role, "senioridade_ideal": senior,
         "horas_estimadas": float(h)}
        for i,(a,role,senior,h) in enumerate(TEMPLATES[tipo_servico])
    ])

def alocar_ia(df_tarefas_com_prazo: pd.DataFrame, df_equipe: pd.DataFrame) -> tuple[pd.DataFrame, dict]:
    """Compatibilidade: aloca tarefas por menor carga entre candidatos compatíveis."""
    e = _normalizar_equipe(df_equipe)
    carga = dict(zip(e["membro"], e["horas_ocupadas_semana"].astype(float)))
    out = df_tarefas_com_prazo.copy()
    escolhidos = []
    for _, t in out.sort_values("prazo_previsto_dias", ascending=False).iterrows():
        candidates = e[e["cargo"].eq(t.get("cargo", ""))]
        if candidates.empty: candidates = e
        chosen = min(candidates["membro"], key=lambda x: carga.get(x,0))
        carga[chosen] += float(t.get("horas_estimadas", t["prazo_previsto_dias"]*8))
        escolhidos.append((t.name, chosen))
    for idx,name in escolhidos: out.loc[idx,"alocado_para_ia"] = name
    return out, {k: round(v,1) for k,v in carga.items()}

def calcular_desequilibrio(carga_dict: dict) -> float:
    values = list(carga_dict.values())
    return round(max(values)-min(values),1) if values else 0.0

def planejar_projeto(tipo_servico: str, prazo_desejado, equipe: pd.DataFrame | None = None,
                     complexidade: int | None = None, prioridade: int = 2,
                     dependencia_externa: int = 0,
                     model_path: str | Path = MODEL_PATH,
                     data_inicio=None) -> tuple[pd.DataFrame, dict]:
    """
    Pipeline operacional:
    1) carrega o modelo;
    2) estima risco e throughput;
    3) decompõe via template;
    4) aloca por cargo + senioridade + menor ocupação;
    5) agenda respeitando dependências e capacidade semanal.
    """
    e = _normalizar_equipe(equipe if equipe is not None else gerar_equipe())
    tarefas = decompor_demanda(tipo_servico)
    total_h = tarefas["horas_estimadas"].sum()
    if complexidade is None:
        # Heurística explícita apenas para entrada: não é o modelo de ML.
        complexidade = int(np.clip(round(1 + total_h / 45), 1, 5))

    modelo = _load_model(model_path)
    media_exp = float(np.average(
        e.get("experiencia", pd.Series([3]*len(e))),
        weights=np.maximum(e["capacidade_horas_semana"] - e["horas_ocupadas_semana"], 1)
    ))
    X = pd.DataFrame([{
        "tipo_servico": tipo_servico, "complexidade": complexidade,
        "experiencia_equipe": media_exp, "tamanho_equipe": len(e),
        "prioridade": prioridade, "tem_dependencia_externa": dependencia_externa,
        "ocupacao_equipe": float((e["horas_ocupadas_semana"]/e["capacidade_horas_semana"]).mean()),
        "horas_estimadas": total_h
    }])
    pred = prever_prazos(modelo, X, media_exp, len(e)).iloc[0]
    prazo_modelo = float(pred["prazo_previsto_dias"])
    risco = str(pred["risco_atraso"]); prob = float(pred["prob_atraso"])

    # Escolha de recurso: cargo é requisito obrigatório; senioridade/especialidade
    # entram como critérios e a ocupação semanal é penalizada.
    carga = dict(zip(e["membro"], e["horas_ocupadas_semana"].astype(float)))
    cap = dict(zip(e["membro"], e["capacidade_horas_semana"].astype(float)))
    rows = []
    for _, t in tarefas.iterrows():
        candidates = e[e["cargo"].eq(t["cargo"])].copy()
        if candidates.empty:
            raise ValueError(f"Não há colaborador ativo para o cargo '{t['cargo']}'.")
        def score(r):
            occupation = carga[r.membro] / max(cap[r.membro], 1)
            senior_penalty = 0 if r.senioridade == t["senioridade_ideal"] else .25
            return occupation + senior_penalty
        candidates = candidates.copy()
        # Preferimos quem consegue absorver a tarefa sem ultrapassar a capacidade semanal.
        candidates["carga_projetada"] = candidates.apply(
            lambda r: carga[r["membro"]] + float(t["horas_estimadas"]) *
            {"Junior":1.18,"Pleno":1.0,"Senior":.90}.get(r["senioridade"],1.0), axis=1)
        feasible = candidates[candidates["carga_projetada"] <= candidates["capacidade_horas_semana"]]
        pool = feasible if not feasible.empty else candidates
        person = pool.loc[pool.apply(score, axis=1).idxmin()]
        member = person["membro"]
        # Ajuste de duração pela senioridade real.
        factor = {"Junior":1.18,"Pleno":1.0,"Senior":.90}.get(person.senioridade,1.0)
        hours = float(t["horas_estimadas"]) * factor
        rows.append({**t.to_dict(), "responsavel":member, "horas_planejadas":round(hours,2),
                     "ocupacao_antes_pct":round(carga[member]/max(cap[member],1)*100,1)})
        carga[member] += hours

    # Dependência: a subtarefa i só inicia após i-1. Recurso também só pode
    # iniciar quando estiver disponível após sua carga já comprometida.
    start = pd.Timestamp(data_inicio) if data_inicio is not None else pd.Timestamp.now().normalize() + pd.Timedelta(hours=9)
    resource_end = {}
    for i,row in enumerate(rows):
        member = row["responsavel"]
        dependency_start = start if i == 0 else rows[i-1]["data_fim"]
        resource_start = resource_end.get(member, start)
        actual_start = max(pd.Timestamp(dependency_start), pd.Timestamp(resource_start))
        s,e_dt = _business_hours(actual_start, row["horas_planejadas"])
        row["data_inicio"] = s
        row["data_fim"] = e_dt
        resource_end[member] = e_dt

    cronograma = pd.DataFrame(rows)
    deadline = pd.Timestamp(prazo_desejado)
    project_end = pd.Timestamp(cronograma["data_fim"].max())
    resumo = {
        "tipo_servico": tipo_servico,
        "prazo_desejado": deadline,
        "prazo_estimado_modelo_dias": round(prazo_modelo,1),
        "data_final_planejada": project_end,
        "dias_calendario_ate_final": round((project_end-start).total_seconds()/86400,1),
        "probabilidade_atraso": round(prob,3),
        "risco_atraso": risco,
        "horas_totais": round(float(cronograma["horas_planejadas"].sum()),1),
        "cumpre_prazo": bool(project_end.normalize() <= deadline.normalize()),
        "carga_final_por_colaborador": {k: round(v,1) for k,v in carga.items()},
    }
    return cronograma, resumo

def despachar_demanda(*args, **kwargs):
    """Alias em português para integração com app/API."""
    return planejar_projeto(*args, **kwargs)

if __name__ == "__main__":
    equipe = gerar_equipe()
    cronograma, resumo = planejar_projeto("Site Institucional", pd.Timestamp.today()+pd.Timedelta(days=30), equipe)
    print(pd.DataFrame(cronograma))
    print(resumo)

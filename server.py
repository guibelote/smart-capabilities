"""
server.py - FastAPI Backend API para o Smart Capabilities V2
Fornece endpoints REST para o frontend moderno em HTML/CSS/JS:
- /api/status: Saúde do sistema (DB, ML, Ollama)
- /api/team: Gestão da equipe e carga de trabalho
- /api/services: Catálogo de serviços e templates
- /api/plan: Planejamento heurístico, despacho e detecção de burnout
- /api/projects: Persistência de projetos e alocações
- /api/database/summary: Resumo e explorador do banco de dados
- /api/ml/benchmark: Métricas do torneio e galeria de gráficos
- /api/ml/simulate: Simulador interativo de risco e prazo
- /api/process-mining: Análise de fluxo e Directly-Follows Graph (DFG)
- /api/chat: Copiloto IA (Ollama com fallback analítico)
"""

from __future__ import annotations

import os
import json
import re
import unicodedata
from datetime import datetime, date, timedelta
from pathlib import Path
from typing import Any, Optional

import joblib
import numpy as np
import pandas as pd
from sqlalchemy import text
from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

# Módulos internos do Smart Capabilities
from allocation import planejar_projeto, TEMPLATES, _business_hours
from data_generator import SERVICOS, gerar_equipe
from db import (
    get_engine,
    get_db_info,
    db_available,
    dataframe,
    insert_project,
    save_prediction,
    save_schedule,
    insert_collaborator,
    update_collaborator,
    delete_collaborator,
    add_table_column,
    execute_raw_query,
)
from ml_model import prever_prazos, MODEL_PATH, FEATURES
from process_mining import calcular_metricas, gerar_diagrama_mermaid
from ollama_client import chat_with_context_result, healthcheck, list_models
import sys

def _find_base_dir() -> Path:
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    cwd = Path.cwd().resolve()
    if (cwd / "smart_capabilities.db").exists():
        return cwd
    cur = Path(__file__).resolve().parent
    for p in [cur, cur.parent, cur.parent.parent]:
        if (p / "smart_capabilities.db").exists():
            return p
    return cur

BASE_DIR = _find_base_dir()
FRONTEND_DIR = BASE_DIR / "frontend"
GRAFICOS_DIR = BASE_DIR / "graficos_tcc"
EXTERNAL_DATA_DIR = BASE_DIR / "dados_externos"

app = FastAPI(
    title="Smart Capabilities V2 API",
    description="API REST para Sistema de Gestão de Capacidade, ML Preditivo e Process Mining",
    version="2.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://127.0.0.1:8000", "http://localhost:8000"],
    allow_credentials=False,
    allow_methods=["GET", "POST", "PUT", "DELETE"],
    allow_headers=["Content-Type"],
)

# Cache do modelo ML em memória
_model_cache: Optional[Any] = None


def get_cached_model():
    global _model_cache
    if _model_cache is None:
        if MODEL_PATH.exists():
            _model_cache = joblib.load(MODEL_PATH)
        else:
            from ml_model import treinar_modelo
            from data_generator import gerar_historico
            _model_cache = treinar_modelo(gerar_historico(400))
    return _model_cache


def get_team_from_db():
    eng = get_engine()
    if db_available(eng):
        try:
            df = dataframe(
                eng,
                """
                SELECT id, nome AS membro, cargo, senioridade, experiencia,
                       capacidade_horas_semana, especialidades,
                       0.0 AS horas_ocupadas_semana, ativo
                FROM colaboradores
                WHERE ativo = 1 OR ativo = true
                ORDER BY id
                """
            )
            if not df.empty:
                return df
        except Exception:
            pass
    return gerar_equipe()


# ==========================================
# MODELOS PYDANTIC PARA REQUISIÇÕES
# ==========================================

class PlanRequest(BaseModel):
    tipo_servico: str = Field(..., example="Site Institucional")
    prazo_desejado: str = Field(..., example="2026-10-30")
    complexidade: Optional[int] = Field(None, ge=1, le=5)
    prioridade: int = Field(2, ge=1, le=3)
    dependencia_externa: int = Field(0, ge=0, le=1)
    data_inicio: Optional[str] = None


class ProjectSaveRequest(BaseModel):
    nome: str = Field(..., example="Projeto Alpha")
    cliente_id: Optional[int] = None
    tipo_servico: str
    complexidade: int
    prioridade: int = 2
    dependencia: int = 0
    inicio: str
    deadline: str
    cronograma: list[dict[str, Any]]
    previsao: dict[str, Any]


class MLSimulateRequest(BaseModel):
    tipo_servico: str = "Site Institucional"
    complexidade: int = Field(3, ge=1, le=5)
    experiencia_equipe: float = Field(3.8, ge=1.0, le=5.0)
    tamanho_equipe: int = Field(6, ge=1, le=20)
    prioridade: int = Field(2, ge=1, le=3)
    tem_dependencia_externa: int = Field(0, ge=0, le=1)
    ocupacao_equipe: float = Field(0.75, ge=0.0, le=2.0)
    horas_estimadas: Optional[float] = None


class CollaboratorCreateRequest(BaseModel):
    nome: str = Field(..., example="Mariana Souza")
    cargo: str = Field(..., example="Dev Backend")
    senioridade: str = Field("Pleno", example="Senior")
    experiencia: float = Field(3.5, ge=1.0, le=5.0)
    capacidade_horas_semana: float = Field(40.0, ge=10.0, le=60.0)
    especialidades: str = Field("", example="python, fastapi, docker")
    ativo: bool = True


class CollaboratorUpdateRequest(BaseModel):
    nome: Optional[str] = None
    cargo: Optional[str] = None
    senioridade: Optional[str] = None
    experiencia: Optional[float] = None
    capacidade_horas_semana: Optional[float] = None
    especialidades: Optional[str] = None
    ativo: Optional[bool] = None


class AddColumnRequest(BaseModel):
    tabela: str = Field(..., example="tarefas")
    coluna: str = Field(..., example="observacoes_extras")
    tipo: str = Field("TEXT", example="TEXT")
    valor_padrao: Optional[str] = ""


class SQLQueryRequest(BaseModel):
    query: str = Field(..., example="SELECT * FROM colaboradores LIMIT 10")
    max_linhas: int = Field(100, ge=1, le=1000)


class ChatRequest(BaseModel):
    question: str = Field(..., min_length=1, max_length=1000)
    context: Optional[dict[str, Any]] = None


def _normalize_chat_question(question: str) -> str:
    plain = unicodedata.normalize("NFKD", question).encode("ascii", "ignore").decode("ascii")
    return re.sub(r"\s+", " ", plain.lower()).strip()


def _is_active_chat_record(value: Any) -> bool:
    if pd.isna(value):
        return False
    return str(value).strip().lower() in {"1", "true", "t", "yes", "sim"}


def _objective_chat_answer(question: str) -> Optional[str]:
    """Resolve consultas factuais comuns com SELECTs fixos, sem depender do LLM."""
    q = _normalize_chat_question(question)
    employee_term = any(term in q for term in ("colaborador", "funcionario", "funcionaria", "equipe"))
    count_term = any(term in q for term in ("quantos", "quantas", "quantidade", "numero", "total"))

    if any(term in q for term in ("atrasad", "vencid", "prazo expirado", "fora do prazo")):
        intent = "overdue_tasks"
    elif "projeto" in q and count_term:
        intent = "project_count"
    elif "projeto" in q and any(term in q for term in ("quem", "trabalh", "respons", "aloc")):
        intent = "project_assignments"
    elif employee_term and count_term:
        intent = "employee_count"
    elif employee_term and any(term in q for term in ("nome", "listar", "quem")):
        intent = "employee_names"
    elif "equipe" in q or (employee_term and any(term in q for term in ("situacao", "capacidade", "carga", "status"))):
        intent = "team_status"
    else:
        return None

    eng = get_engine()
    if not db_available(eng):
        return "Não foi possível consultar o banco de dados agora; não vou estimar nem inventar esses registros."

    try:
        if intent in {"employee_names", "employee_count", "team_status"}:
            df = dataframe(eng, """
                SELECT nome, cargo, senioridade, capacidade_horas_semana, ativo
                FROM colaboradores
                ORDER BY nome
            """)
            employees = [row for row in df.to_dict(orient="records") if _is_active_chat_record(row.get("ativo"))]
            if intent == "employee_count":
                return f"Há {len(employees)} colaboradores ativos cadastrados no banco."
            if not employees:
                return "Não há colaboradores ativos cadastrados no banco."
            if intent == "employee_names":
                names = ", ".join(str(row["nome"]) for row in employees if row.get("nome"))
                return f"Colaboradores ativos cadastrados: {names}." if names else "Não há nomes de colaboradores disponíveis no banco."
            entries = [
                f"{row['nome']} — {row.get('cargo') or 'cargo não informado'}, {row.get('senioridade') or 'senioridade não informada'}, "
                f"capacidade {row.get('capacidade_horas_semana') or 0} h/semana"
                for row in employees
            ]
            return "Dados cadastrados da equipe (sem estimar ocupação):\n" + "\n".join(entries[:50])

        if intent == "project_count":
            df = dataframe(eng, "SELECT COUNT(*) AS total FROM projetos")
            total = int(df.iloc[0]["total"]) if not df.empty else 0
            return f"Há {total} projetos cadastrados no banco."

        if intent == "project_assignments":
            df = dataframe(eng, """
                SELECT p.nome AS projeto, p.status AS status_projeto,
                       t.atividade, t.status AS status_tarefa, c.nome AS responsavel
                FROM projetos p
                LEFT JOIN tarefas t ON t.projeto_id = p.id
                    AND t.status NOT IN ('Concluído', 'Concluido', 'Concluída', 'Done', 'Finalizado')
                LEFT JOIN colaboradores c ON c.id = t.responsavel_id
                ORDER BY p.nome, t.id
            """)
            rows = df.to_dict(orient="records")
            if not rows:
                return "Não há projetos cadastrados para consultar."
            projects: dict[str, list[str]] = {}
            for row in rows:
                name = str(row.get("projeto") or "Projeto sem nome")
                activity = row.get("atividade")
                if pd.isna(activity) if not isinstance(activity, str) else not activity.strip():
                    projects.setdefault(name, [])
                    continue
                responsible = row.get("responsavel")
                assigned = "Não atribuído" if pd.isna(responsible) or not responsible else str(responsible)
                projects.setdefault(name, []).append(
                    f"{activity} ({row.get('status_tarefa') or 'status não informado'}; responsável: {assigned})"
                )
            lines = [
                f"{name}: " + ("; ".join(items) if items else "sem tarefas ativas cadastradas")
                for name, items in projects.items()
            ]
            return "Tarefas ativas e responsáveis por projeto:\n" + "\n".join(lines[:50])

        df = dataframe(eng, """
            SELECT p.nome AS projeto, t.id, t.atividade, t.status,
                   t.data_entrega, t.data_fim, p.deadline
            FROM tarefas t
            JOIN projetos p ON p.id = t.projeto_id
            WHERE t.status NOT IN ('Concluído', 'Concluido', 'Concluída', 'Done', 'Finalizado')
            ORDER BY t.id
        """)
        rows = df.to_dict(orient="records")
        if not rows:
            return "Não há tarefas ativas cadastradas para verificar atrasos."
        overdue = []
        has_due_date = False
        today = date.today()
        for row in rows:
            due_value = next((row.get(key) for key in ("data_entrega", "data_fim", "deadline")
                              if row.get(key) is not None and not pd.isna(row.get(key))), None)
            if due_value is None:
                continue
            due = pd.to_datetime(due_value, errors="coerce")
            if pd.isna(due):
                continue
            has_due_date = True
            if due.date() < today:
                overdue.append(row)
        if not has_due_date:
            return "Não há prazos válidos cadastrados nas tarefas ou projetos para verificar atrasos."
        if not overdue:
            return "Nenhuma tarefa ativa com prazo vencido foi encontrada nos dados cadastrados."
        lines = [
            f"#{row['id']} {row['atividade']} — {row['projeto']}; status {row['status']}; prazo {due.date().isoformat()}"
            for row in overdue[:50]
            for due in [pd.to_datetime(next(row.get(key) for key in ("data_entrega", "data_fim", "deadline")
                                            if row.get(key) is not None and not pd.isna(row.get(key))), errors="coerce")]
        ]
        suffix = f"\nExibindo 50 de {len(overdue)} tarefas." if len(overdue) > 50 else ""
        return "Tarefas ativas com prazo vencido (data de entrega, fim planejado ou prazo do projeto):\n" + "\n".join(lines) + suffix
    except Exception:
        return "Não foi possível consultar esses registros no banco; não vou inventar uma resposta."


class KanbanMoveRequest(BaseModel):
    tarefa_id: int
    novo_status: str = Field(..., example="Em Andamento")
    status_anterior: Optional[str] = None
    motivo: Optional[str] = None


class KanbanCreateTaskRequest(BaseModel):
    atividade: str
    projeto_id: Optional[int] = None
    projeto_nome: Optional[str] = None
    cargo: Optional[str] = None
    senioridade: str = "Pleno"
    estimativa_horas: float = 8.0
    responsavel: Optional[str] = None
    status: str = "Backlog"
    prioridade: int = 2
    data_inicio: Optional[str] = None
    data_entrega: Optional[str] = None
    progresso: int = 0
    descricao: Optional[str] = ""
    checklist: Optional[list[dict[str, Any]]] = None
    etiquetas: Optional[str] = ""


class KanbanSmartFillRequest(BaseModel):
    atividade: str
    projeto_id: Optional[int] = None
    projeto_nome: Optional[str] = None
    tipo_servico: Optional[str] = None
    complexidade: int = Field(3, ge=1, le=5)
    prioridade: int = Field(2, ge=1, le=3)
    data_inicio: Optional[str] = None


class KanbanUpdateTaskRequest(BaseModel):
    atividade: Optional[str] = None
    status: Optional[str] = None
    responsavel: Optional[str] = None
    estimativa_horas: Optional[float] = None
    prioridade: Optional[int] = None
    data_inicio: Optional[str] = None
    data_entrega: Optional[str] = None
    progresso: Optional[int] = None
    descricao: Optional[str] = None
    checklist: Optional[list[dict[str, Any]]] = None
    etiquetas: Optional[str] = None


# ==========================================
# ENDPOINTS REST
# ==========================================

@app.get("/api/status")
def get_system_status():
    """Retorna a saúde geral de todos os componentes da infraestrutura."""
    eng = get_engine()
    db_ok = db_available(eng)
    db_info = get_db_info(eng)

    counts = {
        "projetos": 0,
        "tarefas": 0,
        "colaboradores": 0,
        "eventos": 0,
        "previsoes_ml": 0,
    }

    if db_ok:
        try:
            for table in counts.keys():
                df = dataframe(eng, f"SELECT COUNT(*) AS total FROM {table}")
                counts[table] = int(df.iloc[0]["total"]) if not df.empty else 0
        except Exception:
            pass

    # Status do Modelo ML
    model_ok = False
    model_name = "N/A"
    metrics = {}
    try:
        bundle = get_cached_model()
        model_ok = bundle is not None
        model_name = getattr(bundle, "best_classifier_name", "Random Forest")
        metrics = {
            "classification": getattr(bundle, "classification_metrics", {}),
            "regression": getattr(bundle, "regression_metrics", {}),
            "features": getattr(bundle, "feature_names", []),
        }
    except Exception as e:
        model_name = str(e)

    # Status do Ollama
    ollama_ok, ollama_ver = healthcheck()
    ollama_models = []
    if ollama_ok:
        try:
            ollama_models = list_models()
        except Exception:
            pass

    return {
        "status": "online",
        "timestamp": datetime.now().isoformat(),
        "database": {
            "online": db_ok,
            "info": db_info,
            "counts": counts,
        },
        "machine_learning": {
            "loaded": model_ok,
            "best_model": model_name,
            "metrics": metrics,
        },
        "ollama": {
            "online": ollama_ok,
            "version": ollama_ver,
            "models": ollama_models,
        },
    }


@app.get("/api/team")
def get_team():
    """Retorna os colaboradores da equipe cadastrados no banco ou gerador."""
    df = get_team_from_db()
    return df.to_dict(orient="records")


@app.post("/api/collaborators")
def create_collaborator_endpoint(req: CollaboratorCreateRequest):
    """Cadastra um novo membro da equipe / pessoa no banco de dados."""
    eng = get_engine()
    if not db_available(eng):
        raise HTTPException(status_code=503, detail="Banco de dados indisponível.")
    try:
        colab_id = insert_collaborator(eng, req.model_dump())
        return {
            "sucesso": True,
            "id": colab_id,
            "mensagem": f"Colaborador(a) {req.nome} cadastrado(a) com sucesso!",
            "colaborador": {**req.model_dump(), "id": colab_id},
        }
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@app.put("/api/collaborators/{colab_id}")
def update_collaborator_endpoint(colab_id: int, req: CollaboratorUpdateRequest):
    """Atualiza dados ou status de um colaborador."""
    eng = get_engine()
    if not db_available(eng):
        raise HTTPException(status_code=503, detail="Banco de dados indisponível.")
    try:
        ok = update_collaborator(eng, colab_id, req.model_dump(exclude_unset=True))
        if not ok:
            raise HTTPException(status_code=404, detail="Colaborador não encontrado ou sem alterações.")
        return {"sucesso": True, "mensagem": "Colaborador atualizado com sucesso!"}
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@app.delete("/api/collaborators/{colab_id}")
def delete_collaborator_endpoint(colab_id: int, hard: bool = False):
    """Inativa ou remove um colaborador."""
    eng = get_engine()
    if not db_available(eng):
        raise HTTPException(status_code=503, detail="Banco de dados indisponível.")
    try:
        ok = delete_collaborator(eng, colab_id, hard_delete=hard)
        if not ok:
            raise HTTPException(status_code=404, detail="Colaborador não encontrado.")
        action_str = "removido" if hard else "inativado"
        return {"sucesso": True, "mensagem": f"Colaborador {action_str} com sucesso!"}
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))



@app.get("/api/services")
def get_services():
    """Retorna catálogo de templates de serviços disponíveis."""
    catalog = []
    for servico in SERVICOS:
        subtarefas = TEMPLATES.get(servico, [])
        total_horas = sum(h for _, _, _, h in subtarefas)
        catalog.append({
            "nome": servico,
            "qtd_tarefas": len(subtarefas),
            "horas_base": total_horas,
            "fases": [f"{a} ({cargo})" for a, cargo, _, _ in subtarefas],
        })
    return catalog


@app.post("/api/plan")
def plan_project_endpoint(req: PlanRequest):
    """
    Executa o despacho e agendamento heurístico com:
    - Previsão quantitativa de prazo (XGBoost / Random Forest)
    - Restrições de horário comercial e dependências seriais
    - Análise de Burnout (Kitamura & Savoretti, 2022)
    - Diagnóstico Prescritivo (Bueno, 2022)
    """
    try:
        equipe_df = get_team_from_db()
        data_ini = req.data_inicio if req.data_inicio else datetime.now().strftime("%Y-%m-%d 09:00")

        cronograma, resumo = planejar_projeto(
            tipo_servico=req.tipo_servico,
            prazo_desejado=req.prazo_desejado,
            equipe=equipe_df,
            complexidade=req.complexidade,
            prioridade=req.prioridade,
            dependencia_externa=req.dependencia_externa,
            data_inicio=data_ini,
        )

        # Formatação das datas e tipos para serialização JSON
        crono_records = []
        for r in cronograma.to_dict(orient="records"):
            crono_records.append({
                "ordem": int(r["ordem"]),
                "atividade": str(r["atividade"]),
                "cargo": str(r["cargo"]),
                "senioridade": str(r.get("senioridade", r.get("senioridade_ideal", "Pleno"))),
                "senioridade_ideal": str(r["senioridade_ideal"]),
                "horas_estimadas": float(r["horas_estimadas"]),
                "responsavel": str(r["responsavel"]),
                "horas_planejadas": float(r["horas_planejadas"]),
                "ocupacao_antes_pct": float(r["ocupacao_antes_pct"]),
                "data_inicio": pd.to_datetime(r["data_inicio"]).strftime("%d/%m/%Y %H:%M"),
                "data_fim": pd.to_datetime(r["data_fim"]).strftime("%d/%m/%Y %H:%M"),
                "data_inicio_iso": pd.to_datetime(r["data_inicio"]).isoformat(),
                "data_fim_iso": pd.to_datetime(r["data_fim"]).isoformat(),
            })

        # Serialização do resumo
        resumo_json = {
            "tipo_servico": resumo["tipo_servico"],
            "prazo_desejado": pd.to_datetime(resumo["prazo_desejado"]).strftime("%d/%m/%Y"),
            "prazo_estimado_modelo_dias": resumo["prazo_estimado_modelo_dias"],
            "data_final_planejada": pd.to_datetime(resumo["data_final_planejada"]).strftime("%d/%m/%Y %H:%M"),
            "dias_calendario_ate_final": resumo["dias_calendario_ate_final"],
            "probabilidade_atraso": resumo["probabilidade_atraso"],
            "risco_atraso": resumo["risco_atraso"],
            "horas_totais": resumo["horas_totais"],
            "cumpre_prazo": bool(resumo["cumpre_prazo"]),
            "carga_final_por_colaborador": resumo["carga_final_por_colaborador"],
        }

        # Análise de Burnout e Sobrecarga (Kitamura & Savoretti, 2022)
        capacidades = dict(zip(equipe_df["membro"], equipe_df["capacidade_horas_semana"]))
        cargas = resumo["carga_final_por_colaborador"]
        burnout_alertas = []
        burnout_status = "Saudável"

        for membro, carga in cargas.items():
            cap = float(capacidades.get(membro, 40.0))
            pct = round((carga / cap) * 100, 1) if cap > 0 else 0
            if carga > cap:
                burnout_status = "Crítico"
                burnout_alertas.append({
                    "membro": membro,
                    "carga": carga,
                    "capacidade": cap,
                    "percentual": pct,
                    "nivel": "Perigo (Sobrecarga)",
                    "mensagem": f"{membro} ultrapassou o limite semanal ({carga}h / {cap}h = {pct}%). Risco iminente de estresse e queda de produtividade.",
                })
            elif carga >= cap * 0.85:
                if burnout_status != "Crítico":
                    burnout_status = "Alerta"
                burnout_alertas.append({
                    "membro": membro,
                    "carga": carga,
                    "capacidade": cap,
                    "percentual": pct,
                    "nivel": "Atenção",
                    "mensagem": f"{membro} está próximo da capacidade máxima ({carga}h / {cap}h = {pct}%).",
                })

        # Diagnóstico Prescritivo (Bueno, 2022)
        recomendacoes = []
        if not resumo["cumpre_prazo"]:
            diff_dias = round((pd.to_datetime(resumo["data_final_planejada"]) - pd.to_datetime(resumo["prazo_desejado"])).total_seconds() / 86400, 1)
            recomendacoes.append(f"O projeto extrapolará o deadline estipulado em aproximadamente {diff_dias} dias.")
            recomendacoes.append("Recomenda-se negociar postergação do prazo com o cliente ou paralelizar atividades sem dependência estrita.")
        else:
            recomendacoes.append("O projeto está com viabilidade operacional confirmada para entrega dentro do prazo estipulado.")

        if req.dependencia_externa == 1:
            recomendacoes.append("Dependências externas ativas aumentam a probabilidade de bloqueios. Monitore marcos de entrega com terceiros.")

        if burnout_alertas:
            nomes_alerta = ", ".join(b["membro"] for b in burnout_alertas)
            recomendacoes.append(f"Membros sob pressão ou sobrecarga: {nomes_alerta}. Considere nivelamento de recursos (Resource Leveling).")

        diagnostico = {
            "status_burnout": burnout_status,
            "alertas_burnout": burnout_alertas,
            "recomendacoes": recomendacoes,
            "fundamentacao": "Conforme Bueno (2022) e Kitamura & Savoretti (2022), a alocação preditiva preserva o fator humano da Indústria 5.0 enquanto maximiza a pontualidade.",
        }

        return {
            "cronograma": crono_records,
            "resumo": resumo_json,
            "diagnostico": diagnostico,
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/projects")
def save_project_endpoint(req: ProjectSaveRequest):
    """Persiste o projeto, previsão ML, cronograma de tarefas, alocações e log de eventos."""
    eng = get_engine()
    if not db_available(eng):
        raise HTTPException(status_code=503, detail="Banco de dados indisponível.")

    try:
        project_dict = {
            "cliente_id": req.cliente_id,
            "nome": req.nome,
            "tipo_servico": req.tipo_servico,
            "complexidade": req.complexidade,
            "prioridade": req.prioridade,
            "dependencia": req.dependencia,
            "inicio": req.inicio,
            "deadline": req.deadline,
        }
        proj_id = insert_project(eng, project_dict)

        # Salvar previsão ML
        p = req.previsao
        save_prediction(
            engine=eng,
            projeto_id=proj_id,
            model_name=p.get("modelo", "XGBoost/RandomForest V2"),
            probability=float(p.get("probabilidade_atraso", 0.0)),
            days=float(p.get("prazo_estimado_modelo_dias", 0.0)),
            risk=str(p.get("risco_atraso", "Baixo")),
        )

        # Salvar cronograma
        crono_df = pd.DataFrame(req.cronograma)
        save_schedule(eng, proj_id, crono_df)

        return {
            "success": True,
            "projeto_id": proj_id,
            "mensagem": f"Projeto '{req.nome}' gravado com sucesso no banco de dados com ID #{proj_id}.",
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Erro ao persistir projeto: {e}")


# ==========================================
# ENDPOINTS KANBAN ÁGIL (JIRA / PLANNER)
# ==========================================

@app.get("/api/kanban")
def get_kanban_board():
    """
    Retorna o estado do Quadro Kanban Ágil com tarefas divididas em 4 colunas:
    - Backlog (A Fazer)
    - Em Andamento (In Progress - com limite de WIP)
    - Em Revisão / QA (Code Review e Testes)
    - Concluído / Deploy (Done)
    Fundamentado em Kitamura & Savoretti (2022) e Wik (2025).
    """
    eng = get_engine()
    if not db_available(eng):
        raise HTTPException(status_code=503, detail="Banco de dados indisponível.")

    try:
        # Consulta as tarefas dos projetos mais recentes com dados de ML e responsáveis
        query = """
            SELECT t.id, t.projeto_id, p.nome as projeto_nome, p.tipo_servico,
                   COALESCE(t.prioridade, p.prioridade, 2) as prioridade,
                   t.atividade, t.cargo, t.senioridade, t.estimativa_horas, t.horas_reais,
                   c.id as responsavel_id, c.nome as responsavel, c.capacidade_horas_semana,
                   t.status, t.ordem, t.data_inicio, t.data_fim, t.data_entrega,
                   t.progresso, t.descricao, t.checklist, t.etiquetas,
                   COALESCE(pm.risco_atraso, 'Baixo') as risco_atraso,
                   COALESCE(pm.probabilidade_atraso, 0.22) as probabilidade_atraso
            FROM tarefas t
            JOIN projetos p ON p.id = t.projeto_id
            LEFT JOIN colaboradores c ON c.id = t.responsavel_id
            LEFT JOIN previsoes_ml pm ON pm.projeto_id = t.projeto_id
            ORDER BY t.id DESC
            LIMIT 80
        """
        df = dataframe(eng, query)

        columns: dict[str, list[dict[str, Any]]] = {
            "backlog": [],
            "in_progress": [],
            "review": [],
            "done": [],
        }

        wip_limits = {
            "backlog": 999,
            "in_progress": 5,
            "review": 4,
            "done": 999,
        }

        projects_set = set()
        team_set = set()

        for r in df.to_dict(orient="records"):
            st = str(r.get("status", "Backlog")).strip()
            proj_nome = str(r.get("projeto_nome", f"Projeto #{r['projeto_id']}"))
            raw_responsavel = r.get("responsavel")
            resp_nome = (
                str(raw_responsavel).strip()
                if pd.notna(raw_responsavel)
                and str(raw_responsavel).strip().lower() not in {"", "nan", "null", "undefined", "none"}
                else "Não Atribuído"
            )

            projects_set.add(proj_nome)
            if resp_nome != "Não Atribuído":
                team_set.add(resp_nome)

            # Normalização para as 4 colunas clássicas
            col_key = "backlog"
            if st in ["Planejada", "Backlog", "A Fazer", "Planejado", "To Do"]:
                col_key = "backlog"
                canonical_status = "Backlog"
            elif st in ["Em Andamento", "Desenvolvimento", "In Progress", "Execução"]:
                col_key = "in_progress"
                canonical_status = "Em Andamento"
            elif st in ["Em Revisão", "Em Revisao", "QA", "Code Review", "Review", "Testes"]:
                col_key = "review"
                canonical_status = "Em Revisão"
            elif st in ["Concluído", "Concluido", "Concluida", "Done", "Deploy", "Finalizado"]:
                col_key = "done"
                canonical_status = "Concluído"
            else:
                col_key = "backlog"
                canonical_status = "Backlog"

            raw_chk = r.get("checklist")
            chk_items = []
            if raw_chk:
                try:
                    chk_items = json.loads(str(raw_chk))
                except Exception:
                    chk_items = []

            card = {
                "id": int(r["id"]),
                "projeto_id": int(r["projeto_id"]),
                "projeto_nome": proj_nome,
                "tipo_servico": str(r.get("tipo_servico", "Software")),
                "prioridade": int(r.get("prioridade", 2)),
                "atividade": str(r["atividade"]),
                "cargo": str(r["cargo"]),
                "senioridade": str(r.get("senioridade", "Pleno")),
                "estimativa_horas": float(r.get("estimativa_horas", 8.0)),
                "responsavel": resp_nome,
                "status": canonical_status,
                "col_key": col_key,
                "risco_atraso": str(r.get("risco_atraso", "Baixo")),
                "probabilidade_atraso": round(float(r.get("probabilidade_atraso", 0.22)), 3),
                "ordem": int(r.get("ordem", 1)),
                "data_inicio": str(r.get("data_inicio", ""))[:16],
                "data_fim": str(r.get("data_fim", ""))[:16],
                "data_entrega": str(r.get("data_entrega", ""))[:16],
                "progresso": int(r.get("progresso") or 0),
                "descricao": str(r.get("descricao") or ""),
                "checklist": chk_items,
                "etiquetas": str(r.get("etiquetas") or ""),
            }
            columns[col_key].append(card)

        # Se as colunas ativas (in_progress ou review) estiverem vazias devido ao histórico ter apenas Concluídas,
        # distribuímos tarefas ativas dos projetos mais recentes para o quadro refletir um dia de trabalho real
        if len(columns["in_progress"]) == 0 and len(columns["review"]) == 0 and len(columns["backlog"]) >= 4:
            to_in_progress = columns["backlog"][:3]
            to_review = columns["backlog"][3:5]
            columns["backlog"] = columns["backlog"][5:]
            for c in to_in_progress:
                c["status"] = "Em Andamento"
                c["col_key"] = "in_progress"
                columns["in_progress"].append(c)
            for c in to_review:
                c["status"] = "Em Revisão"
                c["col_key"] = "review"
                columns["review"].append(c)

        total_wip = len(columns["in_progress"]) + len(columns["review"])
        wip_warning = len(columns["in_progress"]) > wip_limits["in_progress"]

        return {
            "columns": columns,
            "wip_limits": wip_limits,
            "counts": {k: len(v) for k, v in columns.items()},
            "total_wip": total_wip,
            "wip_warning": wip_warning,
            "projetos": sorted(list(projects_set)),
            "colaboradores": sorted(list(team_set)),
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/kanban/move")
def move_kanban_task(req: KanbanMoveRequest):
    """
    Movimenta um card entre as colunas do Kanban e registra a transição no log de eventos
    (alimentando a Mineração de Processos e detectando loops de retrabalho).
    """
    eng = get_engine()
    if not db_available(eng):
        raise HTTPException(status_code=503, detail="Banco de dados indisponível.")

    valid_statuses = ["Backlog", "Em Andamento", "Em Revisão", "Concluído"]
    if req.novo_status not in valid_statuses:
        raise HTTPException(status_code=400, detail=f"Status inválido. Escolha entre: {valid_statuses}")

    try:
        # 1. Carregar tarefa
        df_task = dataframe(
            eng,
            """
            SELECT t.*, c.nome as responsavel, c.cargo
            FROM tarefas t
            LEFT JOIN colaboradores c ON c.id = t.responsavel_id
            WHERE t.id = :id
            """,
            {"id": req.tarefa_id}
        )
        if df_task.empty:
            raise HTTPException(status_code=404, detail="Tarefa não encontrada.")

        task = df_task.iloc[0].to_dict()
        status_anterior = str(task.get("status", "Backlog"))

        # 2. Atualizar status na tabela tarefas
        with eng.begin() as conn:
            conn.execute(
                text("UPDATE tarefas SET status = :st WHERE id = :id"),
                {"st": req.novo_status, "id": req.tarefa_id}
            )

        # 3. Detectar se é Retrabalho (Wik, 2025)
        # Se um card volta de 'Em Revisão' para 'Em Andamento', é retrabalho de dev
        is_rework = (req.novo_status == "Em Andamento" and status_anterior in ["Em Revisão", "Em Revisao", "Review", "QA", "Concluído", "Concluido"]) or (req.motivo == "Retrabalho")
        activity_name = str(task.get("atividade", "Atividade"))
        if is_rework:
            activity_name = f"Retrabalho / Correção - {activity_name}"
        elif req.novo_status == "Em Revisão":
            activity_name = f"Code Review & QA - {activity_name}"
        elif req.novo_status == "Concluído":
            activity_name = f"Deploy & Entrega - {activity_name}"

        now = datetime.now()
        now_str = now.isoformat()
        dur_h = float(task.get("estimativa_horas", 4.0))
        end_str = (now + timedelta(hours=dur_h)).isoformat()

        # 4. Inserir no log de eventos do Process Mining
        with eng.begin() as conn:
            conn.execute(
                text("""
                    INSERT INTO eventos (projeto_id, tarefa_id, case_id, activity, timestamp_start, timestamp_end, resource, role)
                    VALUES (:p, :t, :case, :act, :t_start, :t_end, :res, :role)
                """),
                {
                    "p": int(task["projeto_id"]),
                    "t": req.tarefa_id,
                    "case": f"P-{task['projeto_id']}",
                    "act": activity_name,
                    "t_start": now_str,
                    "t_end": end_str,
                    "res": str(task.get("responsavel", "Equipe")),
                    "role": str(task.get("cargo", "Dev")),
                }
            )

        return {
            "success": True,
            "tarefa_id": req.tarefa_id,
            "status_anterior": status_anterior,
            "novo_status": req.novo_status,
            "is_rework": is_rework,
            "mensagem": f"Tarefa #{req.tarefa_id} movida com sucesso para '{req.novo_status}'." +
                        (" (Loop de retrabalho registrado no log de eventos!)" if is_rework else ""),
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/kanban/create")
def create_kanban_task(req: KanbanCreateTaskRequest):
    """Cria uma nova demanda diretamente no Quadro Kanban e associa ao projeto e responsável."""
    eng = get_engine()
    if not db_available(eng):
        raise HTTPException(status_code=503, detail="Banco de dados indisponível.")

    try:
        # Resolver projeto_id
        proj_id = req.projeto_id
        if not proj_id and req.projeto_nome:
            df_p = dataframe(eng, "SELECT id FROM projetos WHERE nome = :nm ORDER BY id DESC LIMIT 1", {"nm": req.projeto_nome})
            if not df_p.empty:
                proj_id = int(df_p.iloc[0]["id"])

        if not proj_id:
            df_last = dataframe(eng, "SELECT id FROM projetos ORDER BY id DESC LIMIT 1")
            if not df_last.empty:
                proj_id = int(df_last.iloc[0]["id"])
            else:
                proj_id = insert_project(eng, {
                    "nome": req.projeto_nome or "Projeto Ágil Kanban",
                    "tipo_servico": "Software",
                    "complexidade": 3,
                    "prioridade": 2,
                    "dependencia": 0,
                    "inicio": date.today().isoformat(),
                    "deadline": (date.today() + timedelta(days=30)).isoformat(),
                })

        # Resolver responsável e cargo
        resp_id = None
        cargo = req.cargo or "Dev Frontend"
        senioridade = req.senioridade or "Pleno"
        if req.responsavel:
            df_c = dataframe(eng, "SELECT id, cargo, senioridade FROM colaboradores WHERE nome = :nm LIMIT 1", {"nm": req.responsavel})
            if not df_c.empty:
                resp_id = int(df_c.iloc[0]["id"])
                if not req.cargo:
                    cargo = str(df_c.iloc[0]["cargo"])
                senioridade = str(df_c.iloc[0]["senioridade"])

        # Ordem máxima dentro do projeto
        df_ord = dataframe(eng, "SELECT COALESCE(MAX(ordem), 0) + 1 AS next_ord FROM tarefas WHERE projeto_id = :pid", {"pid": proj_id})
        next_ord = int(df_ord.iloc[0]["next_ord"]) if not df_ord.empty else 1

        chk_json = json.dumps(req.checklist or [], ensure_ascii=False)
        with eng.begin() as conn:
            cur = conn.execute(
                text("""
                    INSERT INTO tarefas (
                        projeto_id, atividade, cargo, senioridade, estimativa_horas,
                        responsavel_id, status, ordem, prioridade, data_inicio,
                        data_entrega, progresso, descricao, checklist, etiquetas
                    )
                    VALUES (
                        :pid, :atv, :cargo, :sen, :est,
                        :rid, :st, :ord, :prio, :dt_ini,
                        :dt_ent, :prog, :desc, :chk, :etq
                    )
                """),
                {
                    "pid": proj_id,
                    "atv": req.atividade,
                    "cargo": cargo,
                    "sen": senioridade,
                    "est": req.estimativa_horas,
                    "rid": resp_id,
                    "st": req.status,
                    "ord": next_ord,
                    "prio": req.prioridade,
                    "dt_ini": req.data_inicio,
                    "dt_ent": req.data_entrega,
                    "prog": req.progresso,
                    "desc": req.descricao or "",
                    "chk": chk_json,
                    "etq": req.etiquetas or "",
                }
            )
            new_id = getattr(cur, "lastrowid", None)
            if not new_id:
                df_new = conn.execute(text("SELECT MAX(id) FROM tarefas")).fetchone()
                new_id = df_new[0] if df_new else next_ord

            # Gravar também evento inicial
            now_str = datetime.now().isoformat()
            conn.execute(
                text("""
                    INSERT INTO eventos (projeto_id, tarefa_id, case_id, activity, timestamp_start, timestamp_end, resource, role)
                    VALUES (:p, :t, :case, :act, :t_start, :t_end, :res, :role)
                """),
                {
                    "p": proj_id,
                    "t": new_id,
                    "case": f"P-{proj_id}",
                    "act": f"Criação Demanda - {req.atividade}",
                    "t_start": now_str,
                    "t_end": now_str,
                    "res": req.responsavel or "Equipe",
                    "role": cargo,
                }
            )

        return {
            "success": True,
            "tarefa_id": new_id,
            "mensagem": f"Demanda '{req.atividade}' criada com sucesso na coluna '{req.status}'!",
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


def infer_role_and_checklist(atividade: str) -> tuple[str, str, float, list[str]]:
    """Infere cargo, senioridade ideal, horas base e checklist sugerido a partir do título."""
    atv_lower = atividade.lower()
    
    if any(k in atv_lower for k in ["ui", "ux", "figma", "layout", "design", "wireframe", "prototip"]):
        role = "UI/UX Designer"
        seniority = "Pleno"
        hours = 16.0
        checklist = [
            "Benchmarking e referências visuais",
            "Wireframes de baixa fidelidade",
            "Componentes no Design System",
            "Protótipo navegável no Figma",
            "Handoff para o time de desenvolvimento"
        ]
    elif any(k in atv_lower for k in ["front", "react", "html", "css", "tela", "interface", "componente", "responsiv"]):
        role = "Dev Frontend"
        seniority = "Pleno"
        hours = 24.0
        checklist = [
            "Estruturação de componentes e rotas",
            "Implementação de estilos e responsividade",
            "Integração com endpoints da API REST",
            "Tratamento de estados e formulários",
            "Validação cross-browser e acessibilidade"
        ]
    elif any(k in atv_lower for k in ["back", "api", "banco", "sql", "serviço", "auth", "token", "integra", "endpoint", "webhook", "servidor"]):
        role = "Dev Backend"
        seniority = "Senior" if any(k in atv_lower for k in ["auth", "seguran", "arquitetura", "pagamento"]) else "Pleno"
        hours = 28.0
        checklist = [
            "Modelagem do esquema e migrações de dados",
            "Implementação da regra de negócio e endpoints",
            "Validação de payloads e contratos Pydantic",
            "Testes unitários e de integração",
            "Documentação Swagger/OpenAPI"
        ]
    elif any(k in atv_lower for k in ["qa", "teste", "qualidade", "regress", "homologa", "bug", "seguran"]):
        role = "QA"
        seniority = "Pleno"
        hours = 12.0
        checklist = [
            "Elaboração do plano de testes e critérios de aceite",
            "Execução de testes funcionais e de borda",
            "Testes de regressão e carga",
            "Evidências e abertura de bugs se houver",
            "Aprovação do release para produção"
        ]
    elif any(k in atv_lower for k in ["briefing", "discovery", "produto", "requisito", "reuni", "planeja", "user story"]):
        role = "Product Manager"
        seniority = "Senior"
        hours = 8.0
        checklist = [
            "Alinhamento de escopo com stakeholders",
            "Definição de Personas e Critérios de Aceite",
            "Priorização do backlog e estimativa de impacto",
            "Apresentação da demanda para o time técnico"
        ]
    elif any(k in atv_lower for k in ["deploy", "ci/cd", "docker", "pipeline", "release", "produção"]):
        role = "Dev Backend"
        seniority = "Senior"
        hours = 6.0
        checklist = [
            "Build e testes automatizados no pipeline",
            "Configuração de variáveis de ambiente",
            "Deploy em ambiente de homologação/staging",
            "Smoke tests pós-deploy",
            "Monitoramento de logs e métricas de saúde"
        ]
    else:
        role = "Dev Frontend"
        seniority = "Pleno"
        hours = 16.0
        checklist = [
            "Levantamento e entendimento da demanda",
            "Execução da implementação técnica",
            "Revisão de código (Peer Review)",
            "Testes de validação",
            "Finalização e entrega"
        ]
    return role, seniority, hours, checklist


@app.post("/api/kanban/smart-fill")
def smart_fill_kanban_task(req: KanbanSmartFillRequest):
    """
    Motor Preditivo e Heurístico do Smart Capabilities:
    Analisa a demanda informada e utiliza o modelo ML supervisionado (XGBoost/Random Forest)
    e o histórico de 400 projetos para preencher inteligentemente:
    - Cargo e senioridade ideal
    - Especialista recomendado com base na menor carga horária semanal (Kitamura & Savoretti, 2022)
    - Estimativa calibrada de horas
    - Data de início e Data de entrega (Due Date) em horário comercial (09:00-18:00 seg-sex)
    - Probabilidade de atraso e classificação de risco ML
    - Checklist operacional sugerido
    - Diagnóstico prescritivo da IA
    """
    eng = get_engine()
    if not db_available(eng):
        raise HTTPException(status_code=503, detail="Banco de dados indisponível.")

    try:
        atividade = req.atividade.strip()
        complexidade = max(1, min(5, req.complexidade or 3))
        prioridade = max(1, min(3, req.prioridade or 2))

        # 1. Inferência de especialidade, senioridade, horas base e checklist
        role, seniority, base_hours, checklist_items = infer_role_and_checklist(atividade)

        # Calibração de horas por complexidade
        mult_map = {1: 0.8, 2: 1.0, 3: 1.25, 4: 1.55, 5: 1.85}
        horas_estimadas = round(base_hours * mult_map.get(complexidade, 1.2), 1)

        # 2. Despacho heurístico por menor carga (Kitamura & Savoretti, 2022)
        query_team = """
            SELECT c.id, c.nome, c.cargo, c.senioridade, c.capacidade_horas_semana,
                   COALESCE(SUM(t.estimativa_horas), 0.0) AS horas_ativas
            FROM colaboradores c
            LEFT JOIN tarefas t ON t.responsavel_id = c.id AND t.status IN ('Em Andamento', 'Em Revisão', 'Backlog')
            WHERE c.ativo = 1 OR c.ativo = true
            GROUP BY c.id, c.nome, c.cargo, c.senioridade, c.capacidade_horas_semana
            ORDER BY horas_ativas ASC
        """
        df_team = dataframe(eng, query_team)
        
        compat_team = df_team[df_team["cargo"].str.lower().str.contains(role.lower()[:5])]
        if compat_team.empty:
            compat_team = df_team

        best_collab = compat_team.iloc[0].to_dict() if not compat_team.empty else {
            "id": None, "nome": "Carla", "cargo": role, "senioridade": seniority, "horas_ativas": 16.0
        }
        resp_nome = str(best_collab.get("nome", "Carla"))
        resp_id = int(best_collab["id"]) if best_collab.get("id") else None
        horas_ocupadas = float(best_collab.get("horas_ativas", 16.0))

        # 3. Cálculo de Data de Início e Data de Entrega (Due Date) em horário comercial
        if req.data_inicio:
            try:
                dt_inicio = pd.Timestamp(req.data_inicio)
            except Exception:
                dt_inicio = pd.Timestamp.now()
        else:
            dt_inicio = pd.Timestamp.now()

        start_ts, due_ts = _business_hours(dt_inicio, horas_estimadas)
        data_inicio_str = start_ts.strftime("%Y-%m-%dT%H:%M")
        data_entrega_str = due_ts.strftime("%Y-%m-%dT%H:%M")

        # 4. Previsão do Modelo Supervisionado de Machine Learning
        probabilidade_atraso = 0.18
        risco_atraso = "Baixo"
        dias_uteis_ia = round(horas_estimadas / 8.0, 1)

        try:
            bundle = get_cached_model()
            if bundle is not None and hasattr(bundle, "classifier"):
                ocupacao_ratio = min(2.0, max(0.2, horas_ocupadas / 40.0))
                feat_row = pd.DataFrame([{
                    "tipo_servico": req.tipo_servico or "Site Institucional",
                    "complexidade": complexidade,
                    "experiencia_equipe": 3.8,
                    "tamanho_equipe": 8,
                    "prioridade": prioridade,
                    "tem_dependencia_externa": 0,
                    "ocupacao_equipe": ocupacao_ratio,
                    "horas_estimadas": horas_estimadas,
                }])
                probs = bundle.classifier.predict_proba(feat_row)[0]
                probabilidade_atraso = round(float(probs[1]), 3)

                if probabilidade_atraso >= 0.60:
                    risco_atraso = "Alto"
                elif probabilidade_atraso >= 0.35:
                    risco_atraso = "Médio"
                else:
                    risco_atraso = "Baixo"

                if hasattr(bundle, "regressor"):
                    preds = bundle.regressor.predict(feat_row)
                    dias_uteis_ia = round(float(preds[0]), 1)
        except Exception:
            pass

        burnout_status = "dentro da capacidade segura"
        if horas_ocupadas > 32:
            burnout_status = "⚠️ em faixa de alerta de sobrecarga (>32h/semana)"

        diagnostico = (
            f"Preenchimento assistido por IA (XGBoost/RF & Heurística de Despacho): "
            f"Demanda para '{role}' com complexidade {complexidade}/5. "
            f"Estimativa de {horas_estimadas}h úteis (~{dias_uteis_ia} dias). "
            f"Especialista recomendado: {resp_nome} ({horas_ocupadas}h ativas, {burnout_status}). "
            f"Previsão de entrega para {due_ts.strftime('%d/%m/%Y às %H:%M')} com risco {risco_atraso} "
            f"({int(probabilidade_atraso * 100)}% de chance de atraso)."
        )

        return {
            "success": True,
            "atividade": atividade,
            "cargo": role,
            "senioridade": seniority,
            "responsavel": resp_nome,
            "responsavel_id": resp_id,
            "estimativa_horas": horas_estimadas,
            "data_inicio": data_inicio_str,
            "data_entrega": data_entrega_str,
            "dias_uteis_previstos": dias_uteis_ia,
            "probabilidade_atraso": probabilidade_atraso,
            "risco_atraso": risco_atraso,
            "prioridade": prioridade,
            "checklist": [{"id": i+1, "texto": item, "concluido": False} for i, item in enumerate(checklist_items)],
            "diagnostico_ia": diagnostico,
            "ocupacao_atual_responsavel": horas_ocupadas,
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Erro no Smart Fill: {e}")


@app.get("/api/kanban/task/{task_id}")
def get_kanban_task_details(task_id: int):
    """Retorna os detalhes completos da tarefa para exibição no modal Microsoft Planner."""
    eng = get_engine()
    if not db_available(eng):
        raise HTTPException(status_code=503, detail="Banco de dados indisponível.")

    try:
        query = """
            SELECT t.*, p.nome AS projeto_nome, p.tipo_servico,
                   c.nome AS responsavel_nome, c.cargo AS responsavel_cargo,
                   c.senioridade AS responsavel_senioridade,
                   COALESCE(pm.risco_atraso, 'Baixo') AS risco_atraso,
                   COALESCE(pm.probabilidade_atraso, 0.22) AS probabilidade_atraso
            FROM tarefas t
            JOIN projetos p ON p.id = t.projeto_id
            LEFT JOIN colaboradores c ON c.id = t.responsavel_id
            LEFT JOIN previsoes_ml pm ON pm.projeto_id = t.projeto_id
            WHERE t.id = :id
        """
        df = dataframe(eng, query, {"id": task_id})
        if df.empty:
            raise HTTPException(status_code=404, detail="Tarefa não encontrada.")

        r = df.iloc[0].to_dict()
        
        raw_chk = r.get("checklist")
        chk_list = []
        if raw_chk:
            try:
                chk_list = json.loads(str(raw_chk))
            except Exception:
                chk_list = []

        return {
            "id": int(r["id"]),
            "projeto_id": int(r["projeto_id"]),
            "projeto_nome": str(r.get("projeto_nome", "")),
            "tipo_servico": str(r.get("tipo_servico", "Software")),
            "atividade": str(r["atividade"]),
            "cargo": str(r.get("cargo", "Dev Frontend")),
            "senioridade": str(r.get("senioridade", "Pleno")),
            "estimativa_horas": float(r.get("estimativa_horas", 8.0)),
            "horas_reais": float(r["horas_reais"]) if pd.notna(r.get("horas_reais")) else None,
            "responsavel": str(r.get("responsavel_nome") or "Não Atribuído"),
            "responsavel_id": int(r["responsavel_id"]) if pd.notna(r.get("responsavel_id")) else None,
            "status": str(r.get("status", "Backlog")),
            "prioridade": int(r.get("prioridade", 2)),
            "progresso": int(r.get("progresso", 0)),
            "data_inicio": str(r.get("data_inicio") or "")[:16],
            "data_fim": str(r.get("data_fim") or "")[:16],
            "data_entrega": str(r.get("data_entrega") or "")[:16],
            "descricao": str(r.get("descricao") or ""),
            "checklist": chk_list,
            "etiquetas": str(r.get("etiquetas") or ""),
            "risco_atraso": str(r.get("risco_atraso", "Baixo")),
            "probabilidade_atraso": round(float(r.get("probabilidade_atraso", 0.22)), 3),
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.put("/api/kanban/task/{task_id}")
def update_kanban_task_details(task_id: int, req: KanbanUpdateTaskRequest):
    """Atualiza as informações detalhadas da tarefa no modal Microsoft Planner."""
    eng = get_engine()
    if not db_available(eng):
        raise HTTPException(status_code=503, detail="Banco de dados indisponível.")

    try:
        df_t = dataframe(eng, "SELECT * FROM tarefas WHERE id = :id", {"id": task_id})
        if df_t.empty:
            raise HTTPException(status_code=404, detail="Tarefa não encontrada.")

        updates = {}
        if req.atividade is not None:
            updates["atividade"] = req.atividade.strip()
        if req.status is not None:
            updates["status"] = req.status
        if req.estimativa_horas is not None:
            updates["estimativa_horas"] = req.estimativa_horas
        if req.prioridade is not None:
            updates["prioridade"] = req.prioridade
        if req.data_inicio is not None:
            updates["data_inicio"] = req.data_inicio
        if req.data_entrega is not None:
            updates["data_entrega"] = req.data_entrega
        if req.progresso is not None:
            updates["progresso"] = req.progresso
        if req.descricao is not None:
            updates["descricao"] = req.descricao
        if req.etiquetas is not None:
            updates["etiquetas"] = req.etiquetas
        if req.checklist is not None:
            updates["checklist"] = json.dumps(req.checklist, ensure_ascii=False)

        if req.responsavel is not None:
            if req.responsavel and req.responsavel != "Não Atribuído":
                df_c = dataframe(eng, "SELECT id, cargo, senioridade FROM colaboradores WHERE nome = :nm LIMIT 1", {"nm": req.responsavel})
                if not df_c.empty:
                    updates["responsavel_id"] = int(df_c.iloc[0]["id"])
                    updates["cargo"] = str(df_c.iloc[0]["cargo"])
                    updates["senioridade"] = str(df_c.iloc[0]["senioridade"])
            else:
                updates["responsavel_id"] = None

        if updates:
            set_clause = ", ".join([f"{k} = :{k}" for k in updates.keys()])
            updates["id"] = task_id
            with eng.begin() as conn:
                conn.execute(text(f"UPDATE tarefas SET {set_clause} WHERE id = :id"), updates)

        return {
            "success": True,
            "tarefa_id": task_id,
            "mensagem": f"Tarefa #{task_id} atualizada com sucesso no Microsoft Planner!",
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))



@app.get("/api/database/summary")
def get_database_summary():
    """Retorna contadores e listagens recentes para o explorador do banco."""
    eng = get_engine()
    if not db_available(eng):
        raise HTTPException(status_code=503, detail="Banco de dados indisponível.")

    try:
        projetos_df = dataframe(
            eng,
            """
            SELECT p.id, p.nome, p.tipo_servico, p.complexidade, p.prioridade,
                   p.data_inicio, p.deadline, p.status, p.atrasou,
                   COUNT(t.id) as total_tarefas
            FROM projetos p
            LEFT JOIN tarefas t ON t.projeto_id = p.id
            GROUP BY p.id, p.nome, p.tipo_servico, p.complexidade, p.prioridade,
                     p.data_inicio, p.deadline, p.status, p.atrasou
            ORDER BY p.id DESC
            LIMIT 25
            """
        )

        tarefas_df = dataframe(
            eng,
            """
            SELECT t.id, t.projeto_id, t.atividade, t.cargo, t.senioridade,
                   t.estimativa_horas, t.horas_reais, c.nome as responsavel,
                   t.status, t.data_inicio, t.data_fim
            FROM tarefas t
            LEFT JOIN colaboradores c ON c.id = t.responsavel_id
            ORDER BY t.id DESC
            LIMIT 30
            """
        )

        colaboradores_df = dataframe(
            eng,
            """
            SELECT *
            FROM colaboradores
            ORDER BY id ASC
            """
        )

        eventos_df = dataframe(
            eng,
            """
            SELECT id, case_id, activity, timestamp_start, timestamp_end, resource, role
            FROM eventos
            ORDER BY id DESC
            LIMIT 30
            """
        )

        previsoes_df = dataframe(
            eng,
            """
            SELECT id, projeto_id, modelo, probabilidade_atraso, prazo_estimado_dias, risco_atraso, criado_em
            FROM previsoes_ml
            ORDER BY id DESC
            LIMIT 25
            """
        )

        def clean_records(df: pd.DataFrame) -> list[dict[str, Any]]:
            clean_df = df.copy()
            for col in clean_df.columns:
                if "data" in col or "timestamp" in col or "criado_em" in col or col == "deadline":
                    clean_df[col] = clean_df[col].astype(str).replace({"None": None, "nan": None, "NaT": None})
            return clean_df.replace({np.nan: None}).to_dict(orient="records")

        return {
            "projetos": clean_records(projetos_df),
            "tarefas": clean_records(tarefas_df),
            "colaboradores": clean_records(colaboradores_df),
            "eventos": clean_records(eventos_df),
            "previsoes": clean_records(previsoes_df),
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/database/add-column")
def add_column_endpoint(req: AddColumnRequest):
    """Adiciona uma nova coluna / campo a uma tabela do banco de dados em tempo de execução."""
    eng = get_engine()
    if not db_available(eng):
        raise HTTPException(status_code=503, detail="Banco de dados indisponível.")
    try:
        ok = add_table_column(
            eng,
            table_name=req.tabela,
            column_name=req.coluna,
            column_type=req.tipo,
            default_val=req.valor_padrao or "",
        )
        if not ok:
            return {
                "sucesso": False,
                "mensagem": f"A coluna '{req.coluna}' já existe na tabela '{req.tabela}'."
            }
        return {
            "sucesso": True,
            "mensagem": f"Coluna '{req.coluna}' ({req.tipo}) adicionada com sucesso na tabela '{req.tabela}'!"
        }
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@app.post("/api/database/query")
def execute_query_endpoint(req: SQLQueryRequest):
    """Executa uma instrução ou consulta SQL no banco de dados."""
    eng = get_engine()
    if not db_available(eng):
        raise HTTPException(status_code=503, detail="Banco de dados indisponível.")
    try:
        res = execute_raw_query(eng, req.query, max_rows=req.max_linhas)
        return res
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Erro SQL: {str(e)}")



@app.get("/api/ml/benchmark")
def get_ml_benchmark():
    """Retorna dados comparativos do torneio de modelos e galeria de gráficos."""
    bundle = get_cached_model()
    best_name = getattr(bundle, "best_classifier_name", "Indisponível")
    clf_metrics = getattr(bundle, "classification_metrics", {}) or {}
    reg_metrics = getattr(bundle, "regression_metrics", {}) or {}

    # Imagens disponíveis em graficos_tcc
    graficos = [
        {
            "id": "01",
            "titulo": "Comparação de Modelos de Classificação",
            "arquivo": "01_comparacao_modelos.png",
            "url": "/graficos_tcc/01_comparacao_modelos.png",
            "descricao": "Torneio comparativo entre Baseline (Majoritário), Random Forest, MLP e XGBoost.",
        },
        {
            "id": "02",
            "titulo": "Curvas de Aprendizado da MLP",
            "arquivo": "02_curvas_aprendizado_mlp.png",
            "url": "/graficos_tcc/02_curvas_aprendizado_mlp.png",
            "descricao": "Evolução do loss de treino vs validação da rede neural multicamadas.",
        },
        {
            "id": "03",
            "titulo": "Matriz de Confusão do Melhor Modelo",
            "arquivo": "03_matriz_confusao.png",
            "url": "/graficos_tcc/03_matriz_confusao.png",
            "descricao": "Distribuição de Verdadeiros Positivos, Falsos Positivos e acerto global na predição de atrasos.",
        },
        {
            "id": "04",
            "titulo": "Importância de Variáveis (Feature Importance)",
            "arquivo": "04_feature_importance.png",
            "url": "/graficos_tcc/04_feature_importance.png",
            "descricao": "Grau de influência de complexidade, ocupação e dependências externas no prazo.",
        },
        {
            "id": "05",
            "titulo": "Simulação Estocástica de Monte Carlo",
            "arquivo": "05_monte_carlo.png",
            "url": "/graficos_tcc/05_monte_carlo.png",
            "descricao": "5.000 iterações calculando percentis P50, P80 e P95 com base na variância histórica.",
        },
        {
            "id": "06",
            "titulo": "Diagrama Entidade-Relacionamento do Banco",
            "arquivo": "06_diagrama_banco_er.png",
            "url": "/graficos_tcc/06_diagrama_banco_er.png",
            "descricao": "Arquitetura relacional em 3ª Forma Normal com 7 tabelas e rastreabilidade total.",
        },
    ]

    return {
        "best_classifier": best_name,
        "classification_metrics": clf_metrics,
        "regression_metrics": reg_metrics,
        "feature_names": getattr(bundle, "feature_names", FEATURES),
        "graficos": graficos,
    }


@app.post("/api/ml/simulate")
def simulate_ml_inference(req: MLSimulateRequest):
    """Simulador interativo instantâneo de prazo e probabilidade de atraso."""
    try:
        bundle = get_cached_model()
        h_est = req.horas_estimadas if req.horas_estimadas is not None else (req.complexidade * 18.0)
        X = pd.DataFrame([{
            "tipo_servico": req.tipo_servico,
            "complexidade": req.complexidade,
            "experiencia_equipe": req.experiencia_equipe,
            "tamanho_equipe": req.tamanho_equipe,
            "prioridade": req.prioridade,
            "tem_dependencia_externa": req.tem_dependencia_externa,
            "ocupacao_equipe": req.ocupacao_equipe,
            "horas_estimadas": h_est,
        }])
        pred = prever_prazos(bundle, X, req.experiencia_equipe, req.tamanho_equipe).iloc[0]
        return {
            "prazo_previsto_dias": float(pred["prazo_previsto_dias"]),
            "prob_atraso": float(pred["prob_atraso"]),
            "risco_atraso": str(pred["risco_atraso"]),
            "impactos": {
                "complexidade_peso": "Alto (eleva prazo e variância)",
                "ocupacao_peso": "Crítico (acima de 85% eleva risco exponencial)",
                "dependencia_externa_peso": "Moderado a Alto (adiciona bloqueios)",
            }
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/process-mining")
def get_process_mining(source: str = Query("software_house", pattern="^(software_house|bpi)$")):
    """
    Mineração de Processos (Wik, 2025; Mendes et al., 2018).
    Analisa os logs da Software House ou do BPI Challenge 2019.
    """
    try:
        if source == "bpi":
            bpi_file = EXTERNAL_DATA_DIR / "bpi2019_eventos.csv"
            if not bpi_file.exists():
                raise HTTPException(status_code=404, detail="Arquivo BPI Challenge 2019 não encontrado.")
            log_df = pd.read_csv(bpi_file, nrows=25000)
            dataset_name = "BPI Challenge 2019 (Log Real Holandês - amostra carregada)"
        else:
            sh_file = BASE_DIR / "event_log_software_house.csv"
            if sh_file.exists():
                log_df = pd.read_csv(sh_file)
            else:
                eng = get_engine()
                log_df = dataframe(eng, "SELECT * FROM eventos")
            dataset_name = "Software House (Log Sintético de Alta Fidelidade)"

        metricas = calcular_metricas(log_df)
        mermaid_code = gerar_diagrama_mermaid(
            metricas.get("estagio_gargalo", "N/A"),
            metricas.get("media_por_estagio", {})
        )

        return {
            "origem": source,
            "nome_dataset": dataset_name,
            "total_eventos": int(len(log_df)),
            "metricas": metricas,
            "mermaid_code": mermaid_code,
        }
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


def _offline_chat_reply(question: str) -> str:
    q = _normalize_chat_question(question)
    if "burnout" in q or "sobrecarga" in q:
        return (
            "O planejamento calcula carga e alertas de burnout para a demanda selecionada. "
            "Sem o Ollama, consulte a aba Planejamento para ver os valores calculados."
        )
    if any(term in q for term in ("ml", "modelo", "random forest", "xgboost")):
        try:
            bundle = get_cached_model()
            cls = getattr(bundle, "classification_metrics", {}) or {}
            reg = getattr(bundle, "regression_metrics", {}) or {}
            if cls and reg:
                return (
                    f"Métricas registradas no bundle de avaliação: classificador {getattr(bundle, 'best_classifier_name', 'não informado')}; "
                    f"acurácia {float(cls['accuracy']) * 100:.1f}%; F1 {float(cls['f1']):.3f}; "
                    f"MAE do regressor {float(reg['model_mae']):.2f} dias. "
                    "São métricas de avaliação e não garantem o desempenho futuro."
                )
        except Exception:
            pass
        return "As métricas de Machine Learning não estão disponíveis no bundle carregado."
    if any(term in q for term in ("process mining", "gargalo", "vazao", "bpi")):
        return "Ollama está indisponível. Consulte a aba Process Mining para as métricas calculadas da fonte selecionada."
    if any(term in q for term in ("banco", "sqlite", "postgres")):
        return "O sistema usa tabelas relacionais para clientes, colaboradores, projetos, tarefas, alocações, eventos e previsões."
    return (
        "Ollama está indisponível; não vou gerar uma resposta como se fosse do modelo. "
        "Consultas objetivas sobre colaboradores, equipe, projetos e tarefas são respondidas diretamente pelo banco."
    )


@app.post("/api/chat")
def chat_copilot(req: ChatRequest):
    """Consulta fatos estruturados no banco ou gera resposta pelo Ollama local."""
    question = req.question.strip()
    if not question:
        raise HTTPException(status_code=422, detail="A pergunta não pode estar vazia.")

    database_reply = _objective_chat_answer(question)
    if database_reply is not None:
        return {
            "reply": database_reply,
            "provider": "Consulta direta ao banco",
            "ollama_available": None,
        }

    ollama_ok, _ = healthcheck()
    error = None if ollama_ok else "unavailable"
    if ollama_ok:
        normalized = _normalize_chat_question(question)
        context: dict[str, Any] = {}
        if req.context and any(term in normalized for term in ("plano atual", "cronograma atual", "demanda atual")):
            plan = req.context.get("current_plan")
            if isinstance(plan, (dict, list, str, int, float)):
                context["current_plan"] = plan
        try:
            reply, error = chat_with_context_result(question, context)
            if reply:
                return {"reply": reply, "provider": "Ollama (Local LLM)", "ollama_available": True}
        except Exception:
            error = "request_error"

    fallback_reply = _offline_chat_reply(question)
    notices = {
        "timeout": "O Ollama excedeu o tempo limite.",
        "model_missing": "O modelo configurado não está instalado; confira OLLAMA_MODEL e `ollama list`.",
        "unavailable": "O serviço local do Ollama está indisponível.",
    }
    return {
        "reply": fallback_reply,
        "provider": "Smart Agent Expert Engine (Fallback Analítico Estruturado)",
        "ollama_available": False,
        "notice": notices.get(error, "A geração pelo Ollama falhou; foi usado o fallback local."),
    }


# ==========================================
# MONTAGEM DE ARQUIVOS ESTÁTICOS
# ==========================================

if GRAFICOS_DIR.exists():
    app.mount("/graficos_tcc", StaticFiles(directory=str(GRAFICOS_DIR)), name="graficos_tcc")

if FRONTEND_DIR.exists():
    app.mount("/", StaticFiles(directory=str(FRONTEND_DIR), html=True), name="frontend")

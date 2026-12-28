from __future__ import annotations

import os
import re
from datetime import datetime
from pathlib import Path
from typing import Any

import pandas as pd
from sqlalchemy import create_engine, text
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
DATABASE_URL = os.getenv("DATABASE_URL", "")
SQLITE_PATH = BASE_DIR / "smart_capabilities.db"
SQLITE_URL = f"sqlite:///{SQLITE_PATH.as_posix()}"

SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS clientes (
    id SERIAL PRIMARY KEY,
    nome VARCHAR(160) NOT NULL,
    criado_em TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
CREATE TABLE IF NOT EXISTS colaboradores (
    id SERIAL PRIMARY KEY,
    nome VARCHAR(120) UNIQUE NOT NULL,
    cargo VARCHAR(80) NOT NULL,
    senioridade VARCHAR(30) NOT NULL,
    experiencia NUMERIC(4,2) DEFAULT 3,
    capacidade_horas_semana NUMERIC(6,2) NOT NULL DEFAULT 40,
    especialidades TEXT DEFAULT '',
    ativo BOOLEAN NOT NULL DEFAULT TRUE
);
CREATE TABLE IF NOT EXISTS projetos (
    id SERIAL PRIMARY KEY,
    cliente_id INTEGER REFERENCES clientes(id),
    nome VARCHAR(200) NOT NULL,
    tipo_servico VARCHAR(100) NOT NULL,
    complexidade INTEGER NOT NULL,
    prioridade INTEGER NOT NULL DEFAULT 2,
    tem_dependencia_externa INTEGER NOT NULL DEFAULT 0,
    data_inicio DATE,
    deadline DATE,
    data_conclusao DATE,
    status VARCHAR(40) NOT NULL DEFAULT 'Planejado',
    atrasou BOOLEAN,
    criado_em TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
CREATE TABLE IF NOT EXISTS tarefas (
    id SERIAL PRIMARY KEY,
    projeto_id INTEGER NOT NULL REFERENCES projetos(id) ON DELETE CASCADE,
    atividade VARCHAR(200) NOT NULL,
    cargo VARCHAR(80) NOT NULL,
    senioridade VARCHAR(30) NOT NULL,
    estimativa_horas NUMERIC(8,2) NOT NULL,
    horas_reais NUMERIC(8,2),
    responsavel_id INTEGER REFERENCES colaboradores(id),
    status VARCHAR(40) NOT NULL DEFAULT 'Planejada',
    data_inicio TIMESTAMPTZ,
    data_fim TIMESTAMPTZ,
    ordem INTEGER NOT NULL,
    descricao TEXT DEFAULT '',
    prioridade INTEGER DEFAULT 2,
    checklist TEXT DEFAULT '[]',
    data_entrega TIMESTAMPTZ,
    progresso INTEGER DEFAULT 0,
    etiquetas TEXT DEFAULT ''
);
CREATE TABLE IF NOT EXISTS eventos (
    id BIGSERIAL PRIMARY KEY,
    projeto_id INTEGER REFERENCES projetos(id) ON DELETE CASCADE,
    tarefa_id INTEGER REFERENCES tarefas(id) ON DELETE CASCADE,
    case_id VARCHAR(120) NOT NULL,
    activity VARCHAR(200) NOT NULL,
    timestamp_start TIMESTAMPTZ NOT NULL,
    timestamp_end TIMESTAMPTZ NOT NULL,
    resource VARCHAR(120),
    role VARCHAR(80)
);
CREATE TABLE IF NOT EXISTS previsoes_ml (
    id BIGSERIAL PRIMARY KEY,
    projeto_id INTEGER REFERENCES projetos(id) ON DELETE CASCADE,
    modelo VARCHAR(100) NOT NULL,
    probabilidade_atraso NUMERIC(8,6) NOT NULL,
    prazo_estimado_dias NUMERIC(10,2) NOT NULL,
    risco_atraso VARCHAR(20) NOT NULL,
    criado_em TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
CREATE TABLE IF NOT EXISTS alocacoes (
    id BIGSERIAL PRIMARY KEY,
    projeto_id INTEGER REFERENCES projetos(id) ON DELETE CASCADE,
    tarefa_id INTEGER REFERENCES tarefas(id) ON DELETE CASCADE,
    colaborador_id INTEGER REFERENCES colaboradores(id),
    horas_alocadas NUMERIC(8,2) NOT NULL,
    criado_em TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
CREATE INDEX IF NOT EXISTS idx_eventos_projeto ON eventos(projeto_id);
CREATE INDEX IF NOT EXISTS idx_tarefas_projeto ON tarefas(projeto_id);
CREATE INDEX IF NOT EXISTS idx_previsoes_projeto ON previsoes_ml(projeto_id);
"""


def get_engine(prefer_sqlite: bool = False) -> Engine:
    """
    Retorna o Engine SQLAlchemy.
    Se PostgreSQL estiver acessível, conecta nele.
    Caso contrário, faz fallback automático e transparente para SQLite local (smart_capabilities.db).
    """
    if not prefer_sqlite and DATABASE_URL and "postgresql" in DATABASE_URL:
        try:
            pg_engine = create_engine(
                DATABASE_URL,
                pool_pre_ping=True,
                future=True,
                connect_args={"connect_timeout": 2},
            )
            with pg_engine.connect() as conn:
                conn.execute(text("SELECT 1"))
            return pg_engine
        except Exception:
            pass

    # Fallback transparente para SQLite
    return create_engine(SQLITE_URL, future=True)


def get_db_info(engine: Engine | None = None) -> dict[str, str]:
    eng = engine or get_engine()
    is_sqlite = eng.dialect.name == "sqlite"
    return {
        "tipo": "SQLite (local)" if is_sqlite else "PostgreSQL (Docker)",
        "dialeto": eng.dialect.name,
        "detalhe": str(SQLITE_PATH.name) if is_sqlite else DATABASE_URL.split("@")[-1],
    }


def init_db(engine: Engine | None = None) -> None:
    eng = engine or get_engine()
    is_sqlite = eng.dialect.name == "sqlite"
    sql = SCHEMA_SQL
    if is_sqlite:
        sql = re.sub(r"\b(BIG)?SERIAL PRIMARY KEY\b", "INTEGER PRIMARY KEY AUTOINCREMENT", sql)
        sql = sql.replace("TIMESTAMPTZ", "TIMESTAMP").replace("NOW()", "CURRENT_TIMESTAMP")

    with eng.begin() as conn:
        for statement in sql.split(";"):
            if statement.strip():
                conn.execute(text(statement))
    ensure_extended_columns(eng)


def ensure_extended_columns(engine: Engine | None = None) -> None:
    """Garante que as colunas estendidas do Microsoft Planner existam na tabela tarefas."""
    eng = engine or get_engine()
    is_sqlite = eng.dialect.name == "sqlite"
    ts_type = "TIMESTAMP" if is_sqlite else "TIMESTAMPTZ"
    columns_to_add = [
        ("descricao", "TEXT DEFAULT ''"),
        ("prioridade", "INTEGER DEFAULT 2"),
        ("checklist", "TEXT DEFAULT '[]'"),
        ("data_entrega", ts_type),
        ("progresso", "INTEGER DEFAULT 0"),
        ("etiquetas", "TEXT DEFAULT ''"),
    ]
    with eng.begin() as conn:
        for col, col_type in columns_to_add:
            try:
                conn.execute(text(f"ALTER TABLE tarefas ADD COLUMN {col} {col_type}"))
            except Exception:
                pass


def db_available(engine: Engine | None = None) -> bool:
    try:
        eng = engine or get_engine()
        with eng.connect() as conn:
            conn.execute(text("SELECT 1"))
        return True
    except Exception:
        return False


def seed_team(engine: Engine | None = None) -> None:
    eng = engine or get_engine()
    team = [
        ("Ana", "Product Manager", "Senior", 4.5, 32, "produto,discovery"),
        ("Bruno", "UI/UX Designer", "Pleno", 3.5, 36, "ux,ui,prototipacao"),
        ("Carla", "Dev Frontend", "Senior", 4.7, 40, "frontend,react"),
        ("Diego", "Dev Frontend", "Pleno", 3.7, 40, "frontend,css"),
        ("Elisa", "Dev Backend", "Senior", 4.8, 40, "backend,api,python"),
        ("Fabio", "Dev Backend", "Pleno", 3.6, 40, "backend,api,sql"),
        ("Gabriela", "QA", "Senior", 4.6, 36, "qa,seguranca,automacao"),
        ("Henrique", "QA", "Pleno", 3.4, 36, "qa,testes"),
    ]
    sql = text("""INSERT INTO colaboradores(nome,cargo,senioridade,experiencia,capacidade_horas_semana,especialidades)
                  VALUES (:nome,:cargo,:senioridade,:experiencia,:capacidade,:especialidades)
                  ON CONFLICT (nome) DO NOTHING""")
    with eng.begin() as conn:
        for r in team:
            conn.execute(sql, dict(zip(["nome","cargo","senioridade","experiencia","capacidade","especialidades"], r)))


def dataframe(engine: Engine, query: str, params: dict[str, Any] | None = None) -> pd.DataFrame:
    return pd.read_sql(text(query), engine, params=params or {})


def insert_project(engine: Engine, project: dict[str, Any]) -> int:
    sql = text("""INSERT INTO projetos(cliente_id,nome,tipo_servico,complexidade,prioridade,tem_dependencia_externa,data_inicio,deadline,status)
                  VALUES (:cliente_id,:nome,:tipo_servico,:complexidade,:prioridade,:dependencia,:inicio,:deadline,'Planejado')
                  RETURNING id""")
    with engine.begin() as conn:
        payload = dict(project)
        if "inicio" in payload and hasattr(payload["inicio"], "isoformat"):
            payload["inicio"] = payload["inicio"].isoformat()
        if "deadline" in payload and hasattr(payload["deadline"], "isoformat"):
            payload["deadline"] = payload["deadline"].isoformat()
        return int(conn.execute(sql, payload).scalar_one())


def save_prediction(engine: Engine, projeto_id: int, model_name: str, probability: float, days: float, risk: str) -> None:
    with engine.begin() as conn:
        conn.execute(text("""INSERT INTO previsoes_ml(projeto_id,modelo,probabilidade_atraso,prazo_estimado_dias,risco_atraso)
                            VALUES (:p,:m,:prob,:days,:risk)"""),
                     {"p": projeto_id, "m": model_name, "prob": probability, "days": days, "risk": risk})


def save_schedule(engine: Engine, projeto_id: int, schedule: pd.DataFrame) -> None:
    with engine.begin() as conn:
        for _, r in schedule.iterrows():
            h = float(r.get("horas_planejadas", r.get("horas_estimadas", 0.0)))
            dt_ini = pd.to_datetime(r["data_inicio"]).isoformat()
            dt_fim = pd.to_datetime(r["data_fim"]).isoformat()
            sen = r.get("senioridade", r.get("senioridade_ideal", "Pleno"))
            row = {
                "p": projeto_id, "a": r["atividade"], "cargo": r["cargo"], "sen": sen,
                "h": h, "resp": r["responsavel"], "ordem": int(r["ordem"]),
                "ini": dt_ini, "fim": dt_fim
            }
            task_id = conn.execute(text("""INSERT INTO tarefas(projeto_id,atividade,cargo,senioridade,estimativa_horas,responsavel_id,status,data_inicio,data_fim,ordem)
                                          VALUES (:p,:a,:cargo,:sen,:h,(SELECT id FROM colaboradores WHERE nome=:resp),'Planejada',:ini,:fim,:ordem)
                                          RETURNING id"""), row).scalar_one()
            conn.execute(text("""INSERT INTO alocacoes(projeto_id,tarefa_id,colaborador_id,horas_alocadas)
                                VALUES (:p,:t,(SELECT id FROM colaboradores WHERE nome=:resp),:h)"""), {"p": projeto_id, "t": task_id, "resp": r["responsavel"], "h": h})
            conn.execute(text("""INSERT INTO eventos(projeto_id,tarefa_id,case_id,activity,timestamp_start,timestamp_end,resource,role)
                                VALUES (:p,:t,:case,:a,:ini,:fim,:resp,:cargo)"""), {"p": projeto_id, "t": task_id, "case": f"P-{projeto_id}", "a": r["atividade"], "ini": dt_ini, "fim": dt_fim, "resp": r["responsavel"], "cargo": r["cargo"]})


def insert_collaborator(engine: Engine, data: dict[str, Any]) -> int:
    """Insere um novo colaborador no banco de dados."""
    is_sqlite = engine.dialect.name == "sqlite"
    nome = str(data.get("nome", "")).strip()
    cargo = str(data.get("cargo", "Desenvolvedor")).strip()
    senioridade = str(data.get("senioridade", "Pleno")).strip()
    try:
        experiencia = float(data.get("experiencia", 3.0))
    except (ValueError, TypeError):
        experiencia = 3.0
    try:
        capacidade = float(data.get("capacidade_horas_semana", 40.0))
    except (ValueError, TypeError):
        capacidade = 40.0
    especialidades = str(data.get("especialidades", "")).strip()
    ativo = 1 if data.get("ativo", True) else 0

    if not nome:
        raise ValueError("O nome do colaborador é obrigatório.")

    sql = text("""
        INSERT INTO colaboradores (nome, cargo, senioridade, experiencia, capacidade_horas_semana, especialidades, ativo)
        VALUES (:nome, :cargo, :senioridade, :experiencia, :capacidade, :especialidades, :ativo)
    """)
    with engine.begin() as conn:
        conn.execute(sql, {
            "nome": nome,
            "cargo": cargo,
            "senioridade": senioridade,
            "experiencia": experiencia,
            "capacidade": capacidade,
            "especialidades": especialidades,
            "ativo": ativo,
        })
        if is_sqlite:
            row_id = conn.execute(text("SELECT last_insert_rowid()")).scalar()
            return int(row_id) if row_id else 0
        else:
            row_id = conn.execute(text("SELECT currval(pg_get_serial_sequence('colaboradores','id'))")).scalar()
            return int(row_id) if row_id else 0


def update_collaborator(engine: Engine, colab_id: int, data: dict[str, Any]) -> bool:
    """Atualiza dados de um colaborador."""
    set_clauses = []
    params: dict[str, Any] = {"id": colab_id}

    for key, col in [
        ("nome", "nome"),
        ("cargo", "cargo"),
        ("senioridade", "senioridade"),
        ("experiencia", "experiencia"),
        ("capacidade_horas_semana", "capacidade_horas_semana"),
        ("especialidades", "especialidades"),
        ("ativo", "ativo"),
    ]:
        if key in data:
            set_clauses.append(f"{col} = :{key}")
            val = data[key]
            if key == "ativo":
                val = 1 if val else 0
            elif key in ("experiencia", "capacidade_horas_semana"):
                try:
                    val = float(val)
                except (ValueError, TypeError):
                    pass
            params[key] = val

    if not set_clauses:
        return False

    sql = text(f"UPDATE colaboradores SET {', '.join(set_clauses)} WHERE id = :id")
    with engine.begin() as conn:
        result = conn.execute(sql, params)
        return result.rowcount > 0


def delete_collaborator(engine: Engine, colab_id: int, hard_delete: bool = False) -> bool:
    """Inativa ou remove um colaborador."""
    with engine.begin() as conn:
        if hard_delete:
            res = conn.execute(text("DELETE FROM colaboradores WHERE id = :id"), {"id": colab_id})
        else:
            res = conn.execute(text("UPDATE colaboradores SET ativo = 0 WHERE id = :id"), {"id": colab_id})
        return res.rowcount > 0


def add_table_column(engine: Engine, table_name: str, column_name: str, column_type: str = "TEXT", default_val: str = "") -> bool:
    """
    Adiciona uma nova coluna a uma tabela existente com sanitização estrita de identificadores.
    Suporta tabelas: 'tarefas', 'colaboradores', 'projetos', 'clientes', 'eventos'.
    """
    valid_tables = {"tarefas", "colaboradores", "projetos", "clientes", "eventos", "previsoes_ml", "alocacoes"}
    clean_table = table_name.strip().lower()
    if clean_table not in valid_tables:
        raise ValueError(f"Tabela inválida: {table_name}. Tabelas permitidas: {', '.join(sorted(valid_tables))}")

    clean_col = re.sub(r"[^a-zA-Z0-9_]", "", column_name.strip().lower())
    if not clean_col:
        raise ValueError("Nome da coluna inválido.")

    valid_types = {"TEXT", "INTEGER", "NUMERIC", "BOOLEAN", "TIMESTAMP", "VARCHAR(255)"}
    clean_type = column_type.strip().upper()
    if clean_type not in valid_types:
        clean_type = "TEXT"

    is_sqlite = engine.dialect.name == "sqlite"
    with engine.begin() as conn:
        if is_sqlite:
            pragma = conn.execute(text(f"PRAGMA table_info({clean_table})")).fetchall()
            existing = [row[1] for row in pragma]
            if clean_col in existing:
                return False  # Já existe
        else:
            check = conn.execute(
                text("SELECT column_name FROM information_schema.columns WHERE table_name = :t AND column_name = :c"),
                {"t": clean_table, "c": clean_col}
            ).fetchone()
            if check:
                return False

        default_clause = ""
        if default_val is not None and default_val != "":
            if clean_type in ("TEXT", "VARCHAR(255)"):
                safe_def = str(default_val).replace("'", "''")
                default_clause = f" DEFAULT '{safe_def}'"
            elif clean_type in ("INTEGER", "NUMERIC", "BOOLEAN"):
                default_clause = f" DEFAULT {default_val}"

        sql = f"ALTER TABLE {clean_table} ADD COLUMN {clean_col} {clean_type}{default_clause}"
        conn.execute(text(sql))
        return True


def execute_raw_query(engine: Engine, query: str, max_rows: int = 100) -> dict[str, Any]:
    """
    Executa comandos ou consultas SQL com retorno amigável para o explorador do front.
    """
    q_trimmed = query.strip()
    if not re.match(r"(?is)^SELECT\b", q_trimmed):
        raise ValueError("O explorador permite somente consultas SELECT.")
    is_select = True

    with engine.begin() as conn:
        res = conn.execute(text(query))
        if is_select and res.returns_rows:
            columns = list(res.keys())
            raw_rows = res.fetchmany(max_rows)
            rows = []
            for r in raw_rows:
                rows.append([str(val) if val is not None else None for val in r])
            return {
                "tipo": "SELECT",
                "colunas": columns,
                "linhas": rows,
                "total_retornado": len(rows),
                "sucesso": True,
            }
        else:
            return {
                "tipo": "COMMAND",
                "linhas_afetadas": res.rowcount if hasattr(res, "rowcount") else 0,
                "sucesso": True,
            }


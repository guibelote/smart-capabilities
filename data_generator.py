"""
data_generator.py
Geração de dados sintéticos para o TCC "Smart Capabilities".

Objetivo científico:
- representar 12 meses de operação de uma Software House;
- gerar dados de projeto/tarefa com causalidade controlada;
- introduzir ruído de produção: complexidade, sobrecarga e retrabalho;
- gerar um event log no formato clássico de Process Mining.

Execução:
    python data_generator.py
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import numpy as np
import pandas as pd

SEED = 42
RNG = np.random.default_rng(SEED)
BASE_DIR = Path(__file__).resolve().parent

SERVICOS = [
    "Landing Page", "Site Institucional", "E-commerce", "App Mobile MVP",
    "SaaS / Sistema Web", "Integração de API", "Manutenção de Software / Hotfix",
    "Otimização de Performance / Refatoração", "Discovery Técnico / Consultoria",
    "Auditoria de QA e Segurança",
]

# (atividade, papel, senioridade ideal, horas base)
TEMPLATES: dict[str, list[tuple[str, str, str, float]]] = {
    "Landing Page": [
        ("Briefing", "Product Manager", "Pleno", 4), ("UI no Figma", "UI/UX Designer", "Pleno", 10),
        ("Desenvolvimento Frontend", "Dev Frontend", "Pleno", 18), ("QA", "QA", "Pleno", 6), ("Deploy", "Dev Frontend", "Pleno", 3)],
    "Site Institucional": [
        ("Briefing", "Product Manager", "Pleno", 6), ("UI no Figma", "UI/UX Designer", "Pleno", 18),
        ("Desenvolvimento Frontend", "Dev Frontend", "Pleno", 28), ("Desenvolvimento Backend", "Dev Backend", "Pleno", 20),
        ("QA", "QA", "Pleno", 10), ("Deploy", "Dev Backend", "Pleno", 4)],
    "E-commerce": [
        ("Discovery e Briefing", "Product Manager", "Senior", 10), ("UX/UI no Figma", "UI/UX Designer", "Senior", 28),
        ("Frontend", "Dev Frontend", "Pleno", 50), ("Backend", "Dev Backend", "Senior", 55),
        ("Integrações de Pagamento", "Dev Backend", "Senior", 28), ("QA", "QA", "Pleno", 24), ("Deploy", "Dev Backend", "Pleno", 6)],
    "App Mobile MVP": [
        ("Discovery", "Product Manager", "Pleno", 8), ("UX/UI", "UI/UX Designer", "Pleno", 24),
        ("App Mobile", "Dev Frontend", "Pleno", 55), ("API Backend", "Dev Backend", "Pleno", 35),
        ("QA Mobile", "QA", "Pleno", 18), ("Deploy", "Dev Backend", "Pleno", 6)],
    "SaaS / Sistema Web": [
        ("Discovery", "Product Manager", "Senior", 12), ("UX/UI", "UI/UX Designer", "Pleno", 30),
        ("Frontend", "Dev Frontend", "Pleno", 65), ("Backend", "Dev Backend", "Senior", 70),
        ("Integração", "Dev Backend", "Pleno", 25), ("QA", "QA", "Pleno", 30), ("Deploy", "Dev Backend", "Senior", 8)],
    "Integração de API": [
        ("Levantamento Técnico", "Product Manager", "Pleno", 5), ("Contrato e Arquitetura", "Dev Backend", "Senior", 12),
        ("Implementação", "Dev Backend", "Pleno", 28), ("Testes de Integração", "QA", "Pleno", 12), ("Deploy", "Dev Backend", "Pleno", 4)],
    "Manutenção de Software / Hotfix": [
        ("Triagem", "Product Manager", "Pleno", 3), ("Análise de Causa", "Dev Backend", "Pleno", 5),
        ("Correção", "Dev Backend", "Pleno", 12), ("Teste de Regressão", "QA", "Pleno", 6), ("Deploy", "Dev Backend", "Pleno", 2)],
    "Otimização de Performance / Refatoração": [
        ("Diagnóstico", "Dev Backend", "Senior", 8), ("Plano de Refatoração", "Dev Backend", "Senior", 8),
        ("Implementação", "Dev Backend", "Senior", 28), ("Teste de Performance", "QA", "Senior", 12), ("Deploy", "Dev Backend", "Senior", 4)],
    "Discovery Técnico / Consultoria": [
        ("Kickoff", "Product Manager", "Senior", 4), ("Levantamento", "Dev Backend", "Senior", 12),
        ("Análise UX", "UI/UX Designer", "Senior", 8), ("Proposta Técnica", "Dev Backend", "Senior", 10),
        ("Apresentação", "Product Manager", "Senior", 4)],
    "Auditoria de QA e Segurança": [
        ("Escopo da Auditoria", "QA", "Senior", 6), ("Plano de Testes", "QA", "Senior", 10),
        ("Execução de Testes", "QA", "Senior", 28), ("Análise de Segurança", "Dev Backend", "Senior", 18),
        ("Relatório", "QA", "Senior", 10), ("Apresentação", "Product Manager", "Senior", 4)],
}

TEAM = [
    ("Ana", "Product Manager", "Produto", "Senior"),
    ("Bruno", "UI/UX Designer", "Design", "Pleno"),
    ("Carla", "Dev Frontend", "Frontend", "Senior"),
    ("Diego", "Dev Frontend", "Frontend", "Pleno"),
    ("Elisa", "Dev Backend", "Backend", "Senior"),
    ("Fabio", "Dev Backend", "Backend", "Pleno"),
    ("Gabriela", "QA", "QA", "Senior"),
    ("Henrique", "QA", "QA", "Pleno"),
]
ROLE_CAPACITY = {"Product Manager": 32, "UI/UX Designer": 36, "Dev Frontend": 40, "Dev Backend": 40, "QA": 36}

def gerar_equipe(nomes: list[str] | None = None) -> pd.DataFrame:
    rows = TEAM if nomes is None else [x for x in TEAM if x[0] in nomes]
    return pd.DataFrame([
        {"membro": n, "cargo": cargo, "time": time, "senioridade": senior,
         "experiencia": {"Junior": 2, "Pleno": 3, "Senior": 5}[senior],
         "capacidade_horas_semana": ROLE_CAPACITY[cargo]}
        for n, cargo, time, senior in rows
    ])

def _resource_for(role: str, preferred_seniority: str, idx: int) -> tuple[str, str]:
    candidates = [x for x in TEAM if x[1] == role]
    ideal = [x for x in candidates if x[3] == preferred_seniority]
    chosen = (ideal or candidates)[idx % len(ideal or candidates)]
    return chosen[0], chosen[3]

def gerar_historico(n_projetos: int = 400, inicio: str = "2025-09-01") -> pd.DataFrame:
    """Gera uma linha por subtarefa, preservando variáveis de projeto para ML."""
    inicio_dt = pd.Timestamp(inicio)
    rows = []
    for p in range(n_projetos):
        service = SERVICOS[p % len(SERVICOS)] if p < len(SERVICOS) else RNG.choice(SERVICOS)
        template = TEMPLATES[service]
        complexity = int(RNG.choice([1,2,3,4,5], p=[.10,.22,.34,.24,.10]))
        priority = int(RNG.integers(1, 4))
        team_size = int(RNG.integers(2, 7))
        external = int(RNG.random() < (0.12 + 0.08 * (complexity >= 4)))
        experience = float(RNG.choice([2,3,5], p=[.15,.55,.30]))
        overload = float(max(0, RNG.normal(0.75 + 0.11*complexity, 0.18)))
        start = inicio_dt + pd.Timedelta(days=float(RNG.uniform(0, 365)))
        project_rows = []
        for idx, (activity, role, seniority, base_h) in enumerate(template):
            resource, actual_seniority = _resource_for(role, seniority, p + idx)
            seniority_factor = {"Junior": 1.18, "Pleno": 1.0, "Senior": .90}[actual_seniority]
            # Efeito controlado de produção: complexidade + sobrecarga + ruído.
            expected = base_h * (0.78 + 0.14*complexity) * seniority_factor
            expected *= (1 + 0.18*external)
            noise = float(RNG.lognormal(mean=0, sigma=0.18))
            actual = expected * noise * (1 + max(0, overload - .75)*.55)
            bug = int(role == "QA" and RNG.random() < (0.05 + .06*complexity))
            rework = round(max(0, actual * RNG.uniform(.35, .9))) if bug else 0.0
            actual += rework
            project_rows.append((idx, activity, role, resource, actual, rework))
        total_hours = sum(x[4] for x in project_rows)
        # Gargalo de capacidade: aproximação do tempo de calendário.
        calendar_days = total_hours / (max(1.0, team_size * 5.2)) * (1 + .25*max(0, overload-1))
        calendar_days *= (1 + .10*external*complexity)
        calendar_days += float(RNG.normal(0, 1.2))
        calendar_days = max(0.5, calendar_days)
        # Divisor calibrado empiricamente (via simulação, ver validar_calibracao.py)
        # para que a taxa média de atraso do histórico sintético convirja para
        # ~50%, valor reportado pelo PMI Pulse of the Profession (2015): 50%
        # dos projetos não são concluídos dentro do prazo inicialmente
        # estabelecido. Isso não torna os dados reais, mas ancora o parâmetro
        # em uma estatística publicada em vez de um valor arbitrário.
        promised_days = max(1.0, total_hours/(team_size*5.65) * (1 + .08*priority) + RNG.normal(0, 1.0))
        delayed = int(calendar_days > promised_days)
        project_id = f"P{p+1:04d}"
        for idx, activity, role, resource, actual, rework in project_rows:
            rows.append({
                "project_id": project_id, "tarefa_id": f"{project_id}-T{idx+1:02d}",
                "tipo_servico": service, "atividade": activity, "cargo": role,
                "senioridade_ideal": template[idx][2], "complexidade": complexity,
                "experiencia_equipe": experience, "tamanho_equipe": team_size,
                "prioridade": priority, "tem_dependencia_externa": external,
                "ocupacao_equipe": round(overload, 3), "horas_estimadas": round(template[idx][3], 2),
                "horas_reais": round(actual, 2), "horas_retrabalho": round(rework, 2),
                "prazo_prometido_dias": round(promised_days, 2), "duracao_projeto_dias": round(calendar_days, 2),
                "atrasado": delayed, "data_inicio": start.date().isoformat(),
                "recurso": resource,
            })
    return pd.DataFrame(rows)

def gerar_event_log(df: pd.DataFrame, inicio_hora: int = 9) -> pd.DataFrame:
    """Converte tarefas em event log: case_id, activity, start/end, resource, role."""
    events = []
    for project_id, group in df.groupby("project_id", sort=False):
        cursor = pd.Timestamp(group["data_inicio"].iloc[0]).replace(hour=inicio_hora)
        for _, task in group.sort_values("tarefa_id").iterrows():
            dur = max(float(task["horas_reais"]), .5)
            queue = float(RNG.uniform(0, min(8, 2 + task["complexidade"])))
            start = cursor + pd.Timedelta(hours=queue)
            end = start + pd.Timedelta(hours=dur)
            events.append({"case_id": project_id, "activity": task["atividade"],
                           "timestamp_start": start, "timestamp_end": end,
                           "resource": task["recurso"], "role": task["cargo"]})
            if task["horas_retrabalho"] > 0:
                rs = end + pd.Timedelta(hours=RNG.uniform(.5, 3))
                re = rs + pd.Timedelta(hours=float(task["horas_retrabalho"]))
                events.append({"case_id": project_id, "activity": "Retrabalho / Correção",
                               "timestamp_start": rs, "timestamp_end": re,
                               "resource": task["recurso"], "role": task["cargo"]})
            cursor = end
    return pd.DataFrame(events).sort_values(["case_id", "timestamp_start"]).reset_index(drop=True)

def gerar_novas_tarefas(n_tarefas: int = 15, membros_equipe: list[str] | None = None) -> pd.DataFrame:
    # Mantém compatibilidade com o protótipo antigo.
    services = RNG.choice(SERVICOS, n_tarefas)
    return pd.DataFrame({
        "tarefa_id": [f"NOVA{i:03d}" for i in range(n_tarefas)],
        "nome_tarefa": [f"Tarefa {i+1}" for i in range(n_tarefas)],
        "tipo_servico": services,
        "complexidade": RNG.integers(1, 6, n_tarefas),
        "prioridade": RNG.integers(1, 4, n_tarefas),
        "tem_dependencia_externa": RNG.integers(0, 2, n_tarefas),
    })

def main() -> None:
    df = gerar_historico(400)
    log = gerar_event_log(df)
    df.to_csv(BASE_DIR / "historico_projetos.csv", index=False)
    log.to_csv(BASE_DIR / "event_log_software_house.csv", index=False)
    print(f"historico_projetos.csv: {len(df)} subtarefas / {df.project_id.nunique()} projetos")
    print(f"event_log_software_house.csv: {len(log)} eventos")

if __name__ == "__main__":
    main()

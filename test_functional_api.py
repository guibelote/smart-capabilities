"""Smoke tests for API flows using an isolated temporary SQLite database."""
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from uuid import uuid4
from unittest.mock import Mock

import db
import ollama_client
import server


class FunctionalApiTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory(
            prefix="smart-capabilities-test-", dir=Path(__file__).parent
        )
        self.db_path = Path(self.temp_dir.name) / "test.db"
        self.old_db_values = (db.DATABASE_URL, db.SQLITE_PATH, db.SQLITE_URL)
        db.DATABASE_URL = ""
        db.SQLITE_PATH = self.db_path
        db.SQLITE_URL = f"sqlite:///{self.db_path.as_posix()}"
        self.engine = db.get_engine(prefer_sqlite=True)
        db.init_db(self.engine)
        db.seed_team(self.engine)
        self.engine_patch = patch.object(
            server, "get_engine", side_effect=lambda *args, **kwargs: self.engine
        )
        self.engine_patch.start()
        self.test_prefix = f"TEST-TCC-FINAL-{uuid4().hex[:10]}"

    def tearDown(self):
        self.engine_patch.stop()
        self.engine.dispose()
        db.DATABASE_URL, db.SQLITE_PATH, db.SQLITE_URL = self.old_db_values
        self.temp_dir.cleanup()

    def test_database_query_rejects_write_and_preserves_rows(self):
        before = db.dataframe(self.engine, "SELECT COUNT(*) AS total FROM colaboradores").iloc[0]["total"]
        with self.assertRaises(server.HTTPException) as raised:
            server.execute_query_endpoint(server.SQLQueryRequest(query="DELETE FROM colaboradores"))
        self.assertEqual(raised.exception.status_code, 400)
        after = db.dataframe(self.engine, "SELECT COUNT(*) AS total FROM colaboradores").iloc[0]["total"]
        self.assertEqual(after, before)

    def test_project_and_kanban_changes_persist_after_reopen(self):
        project_payload = {
            "nome": f"{self.test_prefix}-PROJECT",
            "tipo_servico": "Landing Page",
            "complexidade": 3,
            "prioridade": 2,
            "dependencia": 0,
            "inicio": "2026-10-23",
            "deadline": "2026-11-20",
            "previsao": {
                "modelo": "TEST-TCC-FINAL",
                "probabilidade_atraso": 0.1,
                "prazo_estimado_modelo_dias": 4.0,
                "risco_atraso": "Baixo",
            },
            "cronograma": [{
                "ordem": 1,
                "atividade": f"{self.test_prefix}-SCHEDULE",
                "cargo": "Dev Frontend",
                "senioridade_ideal": "Pleno",
                "responsavel": "Diego",
                "horas_planejadas": 2.0,
                "data_inicio": "2026-10-23T09:00:00",
                "data_fim": "2026-10-23T11:00:00",
            }],
        }
        saved = server.save_project_endpoint(server.ProjectSaveRequest(**project_payload))
        project_id = saved["projeto_id"]

        created = server.create_kanban_task(server.KanbanCreateTaskRequest(**{
            "atividade": f"{self.test_prefix}-TASK",
            "projeto_id": project_id,
            "cargo": "Dev Frontend",
            "senioridade": "Pleno",
            "estimativa_horas": 3.0,
            "responsavel": "Diego",
            "status": "Backlog",
            "prioridade": 2,
            "progresso": 0,
        }))
        task_id = created["tarefa_id"]

        updated = server.update_kanban_task_details(task_id, server.KanbanUpdateTaskRequest(**{
            "atividade": f"{self.test_prefix}-TASK-UPDATED",
            "progresso": 50,
        }))
        self.assertTrue(updated["success"])

        # Dispose and recreate the engine; a fresh connection must read the same file.
        self.engine.dispose()
        self.engine = db.get_engine(prefer_sqlite=True)
        recovered = server.get_kanban_task_details(task_id)
        self.assertEqual(recovered["atividade"], f"{self.test_prefix}-TASK-UPDATED")
        self.assertEqual(recovered["progresso"], 50)

        query = server.execute_query_endpoint(server.SQLQueryRequest(**{
            "query": "SELECT COUNT(*) AS total FROM projetos",
            "max_linhas": 10,
        }))
        self.assertEqual(query["linhas"][0][0], "1")

        recovered_project = db.dataframe(
            self.engine, "SELECT nome FROM projetos WHERE id = :id", {"id": project_id}
        )
        self.assertEqual(recovered_project.iloc[0]["nome"], project_payload["nome"])

    def test_planning_ml_database_process_mining_and_offline_chat(self):
        plan = server.plan_project_endpoint(server.PlanRequest(**{
            "tipo_servico": "Landing Page",
            "prazo_desejado": "2026-11-20",
            "complexidade": 3,
            "prioridade": 2,
            "dependencia_externa": 0,
            "data_inicio": "2026-10-23 09:00",
        }))
        self.assertTrue(plan["cronograma"])

        benchmark = server.get_ml_benchmark()
        self.assertGreaterEqual(benchmark["classification_metrics"]["accuracy"], 0)
        simulated = server.simulate_ml_inference(server.MLSimulateRequest(**{
            "tipo_servico": "Landing Page",
            "complexidade": 3,
            "experiencia_equipe": 3.8,
            "tamanho_equipe": 6,
            "prioridade": 2,
            "tem_dependencia_externa": 0,
            "ocupacao_equipe": 0.75,
        }))
        self.assertGreaterEqual(simulated["prob_atraso"], 0)

        summary = server.get_database_summary()
        self.assertEqual(len(summary["colaboradores"]), 8)
        mining = server.get_process_mining("software_house")
        self.assertGreater(mining["metricas"]["total_casos"], 0)
        expected_events = len(server.pd.read_csv(server.BASE_DIR / "event_log_software_house.csv"))
        self.assertEqual(mining["total_eventos"], expected_events)

        bpi_path = server.EXTERNAL_DATA_DIR / "bpi2019_eventos.csv"
        bpi = server.get_process_mining("bpi")
        expected_bpi_events = len(server.pd.read_csv(bpi_path, nrows=25000))
        self.assertEqual(bpi["total_eventos"], expected_bpi_events)
        self.assertIn("amostra", bpi["nome_dataset"].lower())

        with patch.object(server, "healthcheck", return_value=(False, "offline")):
            chat = server.chat_copilot(server.ChatRequest(question="explique o modelo de ML"))
        self.assertIn("Fallback Analítico", chat["provider"])
        self.assertIn("Métricas registradas no bundle de avaliação", chat["reply"])
        self.assertIn("XGBoost", chat["reply"])

    def test_kanban_normalizes_missing_assignees_without_losing_valid_names(self):
        rows = [
            {"id": 1, "projeto_id": 1, "projeto_nome": "Projeto QA", "tipo_servico": "Landing Page",
             "prioridade": 2, "atividade": "Sem responsável", "cargo": "Dev Frontend",
             "senioridade": "Pleno", "estimativa_horas": 8.0, "responsavel": None,
             "status": "Backlog", "ordem": 1},
            {"id": 2, "projeto_id": 1, "projeto_nome": "Projeto QA", "tipo_servico": "Landing Page",
             "prioridade": 2, "atividade": "Responsável válido", "cargo": "Dev Backend",
             "senioridade": "Pleno", "estimativa_horas": 8.0, "responsavel": "Ana",
             "status": "Backlog", "ordem": 2},
        ]
        with patch.object(server, "dataframe", return_value=server.pd.DataFrame(rows)):
            board = server.get_kanban_board()

        cards = board["columns"]["backlog"]
        self.assertEqual(cards[0]["responsavel"], "Não Atribuído")
        self.assertEqual(cards[1]["responsavel"], "Ana")
        self.assertNotIn("Não Atribuído", board["colaboradores"])

    def test_copilot_fallback_when_ollama_fails_during_chat(self):
        # Healthcheck indica online, mas a chamada do chat falha durante a requisição
        with patch.object(server, "healthcheck", return_value=(True, "0.1.28")):
            with patch.object(
                server,
                "chat_with_context_result",
                return_value=(None, "unavailable"),
            ):
                chat = server.chat_copilot(
                    server.ChatRequest(question="explique em termos gerais o planejamento de software")
                )
        self.assertIn("Fallback Analítico", chat["provider"])
        self.assertFalse(chat["ollama_available"])

    def test_chat_returns_real_names_from_isolated_database(self):
        expected = db.dataframe(
            self.engine,
            "SELECT nome FROM colaboradores WHERE ativo = 1 ORDER BY nome",
        )["nome"].tolist()
        with patch.object(server, "healthcheck", side_effect=AssertionError("consulta factual não deve chamar Ollama")):
            result = server.chat_copilot(server.ChatRequest(question="Pode trazer os nomes dos funcionários?"))

        self.assertEqual(result["provider"], "Consulta direta ao banco")
        for name in expected:
            self.assertIn(name, result["reply"])

    def test_chat_reports_count_and_insufficient_task_data(self):
        count = server.chat_copilot(server.ChatRequest(question="Quantos funcionários temos?"))
        self.assertIn("8 colaboradores ativos", count["reply"])

        overdue = server.chat_copilot(server.ChatRequest(question="Quais tarefas estão atrasadas?"))
        self.assertIn("Não há tarefas ativas cadastradas", overdue["reply"])

    def test_chat_resolves_project_assignees_from_relationships(self):
        with self.engine.begin() as conn:
            collaborator_id = conn.execute(db.text(
                "SELECT id FROM colaboradores WHERE ativo = 1 ORDER BY id LIMIT 1"
            )).scalar_one()
            conn.execute(db.text("""
                INSERT INTO projetos (nome, tipo_servico, complexidade, prioridade, tem_dependencia_externa, status)
                VALUES ('Projeto Chat QA', 'Landing Page', 2, 2, 0, 'Em Andamento')
            """))
            project_id = conn.execute(db.text(
                "SELECT id FROM projetos WHERE nome = 'Projeto Chat QA'"
            )).scalar_one()
            conn.execute(db.text("""
                INSERT INTO tarefas (projeto_id, atividade, cargo, senioridade, estimativa_horas,
                                     responsavel_id, status, ordem)
                VALUES (:project_id, 'Revisar integração', 'Dev Backend', 'Pleno', 4,
                        :collaborator_id, 'Em Andamento', 1)
            """), {"project_id": project_id, "collaborator_id": collaborator_id})
            collaborator_name = conn.execute(db.text(
                "SELECT nome FROM colaboradores WHERE id = :id"
            ), {"id": collaborator_id}).scalar_one()

        result = server.chat_copilot(server.ChatRequest(question="Quem está trabalhando em cada projeto?"))
        self.assertIn("Projeto Chat QA", result["reply"])
        self.assertIn(collaborator_name, result["reply"])
        self.assertIn("Revisar integração", result["reply"])

    def test_chat_uses_ollama_reply_when_available(self):
        with patch.object(server, "healthcheck", return_value=(True, "0.1.28")):
            with patch.object(server, "chat_with_context_result", return_value=("Resposta gerada pelo modelo.", None)):
                result = server.chat_copilot(server.ChatRequest(question="Explique o conceito de capacidade operacional."))
        self.assertEqual(result["reply"], "Resposta gerada pelo modelo.")
        self.assertEqual(result["provider"], "Ollama (Local LLM)")
        self.assertTrue(result["ollama_available"])

    def test_ollama_client_handles_timeout_and_missing_model(self):
        messages = [{"role": "user", "content": "Olá"}]
        with patch.object(ollama_client.requests, "post", side_effect=ollama_client.requests.Timeout("private detail")) as post:
            reply, error = ollama_client.chat_result(messages)
        self.assertIsNone(reply)
        self.assertEqual(error, "timeout")
        self.assertEqual(post.call_args.kwargs["json"]["stream"], False)
        self.assertEqual(post.call_args.kwargs["json"]["model"], ollama_client.OLLAMA_MODEL)
        self.assertNotIn("private detail", ollama_client._offline_message(error))

        missing_model = Mock(status_code=404)
        http_error = ollama_client.requests.HTTPError(response=missing_model)
        with patch.object(ollama_client.requests, "post", side_effect=http_error):
            reply, error = ollama_client.chat_result(messages)
        self.assertIsNone(reply)
        self.assertEqual(error, "model_missing")

    def test_ollama_client_sends_non_streaming_chat_and_extracts_reply(self):
        response = Mock()
        response.json.return_value = {"message": {"content": "Resposta local."}}
        messages = [{"role": "user", "content": "Olá"}]

        with patch.object(ollama_client.requests, "post", return_value=response) as post:
            reply, error = ollama_client.chat_result(messages)

        self.assertEqual(reply, "Resposta local.")
        self.assertIsNone(error)
        self.assertEqual(post.call_args.args[0], f"{ollama_client.OLLAMA_URL}/api/chat")
        self.assertEqual(post.call_args.kwargs["json"]["messages"], messages)
        self.assertFalse(post.call_args.kwargs["json"]["stream"])
        self.assertEqual(post.call_args.kwargs["json"]["model"], ollama_client.OLLAMA_MODEL)
        self.assertEqual(post.call_args.kwargs["json"]["options"]["num_predict"], 256)
        self.assertGreaterEqual(post.call_args.kwargs["timeout"], 1)


if __name__ == "__main__":
    unittest.main()

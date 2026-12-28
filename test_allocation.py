"""Testes das regras determinísticas de horário e despacho."""
import unittest

import pandas as pd

from allocation import _business_hours, decompor_demanda, planejar_projeto
from data_generator import gerar_equipe
from ml_model import MODEL_PATH, _classification_summary


class ClassificationMetricSelectionTests(unittest.TestCase):
    def test_selected_classifier_metrics_do_not_use_first_sorted_row(self):
        # The baseline has higher F1 and sorts first, while XGBoost is the
        # selected production classifier after excluding baseline rows.
        metrics = pd.DataFrame([
            {"modelo": "Baseline (Majoritário)", "accuracy": .51, "f1": .6755},
            {"modelo": "XGBoost", "accuracy": .67, "f1": .6526},
        ])
        self.assertEqual(_classification_summary(metrics, "XGBoost"),
                         {"accuracy": .67, "f1": .6526})


class BusinessHoursTests(unittest.TestCase):
    def test_start_before_business_hours_is_moved_to_nine(self):
        start, end = _business_hours(pd.Timestamp("2026-10-23 08:00"), 2)
        self.assertEqual(start, pd.Timestamp("2026-10-23 09:00"))
        self.assertEqual(end, pd.Timestamp("2026-10-23 11:00"))

    def test_work_is_carried_over_weekend(self):
        start, end = _business_hours(pd.Timestamp("2026-10-23 17:00"), 10)
        self.assertEqual(start, pd.Timestamp("2026-10-23 17:00"))
        self.assertEqual(end, pd.Timestamp("2026-10-26 18:00"))

    def test_weekend_start_moves_to_monday(self):
        start, end = _business_hours(pd.Timestamp("2026-10-24 12:00"), 1)
        self.assertEqual(start, pd.Timestamp("2026-10-26 09:00"))
        self.assertEqual(end, pd.Timestamp("2026-10-26 10:00"))

    def test_unknown_service_is_rejected(self):
        with self.assertRaises(ValueError):
            decompor_demanda("Serviço inexistente para teste")


class PlanningIntegrationTests(unittest.TestCase):
    @unittest.skipUnless(MODEL_PATH.exists(), "best_model.joblib ausente")
    def test_plan_respects_roles_working_hours_and_dependencies(self):
        team = gerar_equipe()
        roles = dict(zip(team["membro"], team["cargo"]))
        schedule, summary = planejar_projeto(
            "Landing Page",
            "2026-11-30",
            equipe=team,
            complexidade=3,
            data_inicio="2026-10-23 17:00",
        )

        self.assertEqual(len(schedule), len(decompor_demanda("Landing Page")))
        self.assertGreater(summary["horas_totais"], 0)
        for i, task in schedule.iterrows():
            start = pd.Timestamp(task["data_inicio"])
            end = pd.Timestamp(task["data_fim"])
            self.assertLess(start.weekday(), 5)
            self.assertLess(end.weekday(), 5)
            self.assertGreaterEqual(start.hour, 9)
            self.assertLessEqual(end.hour, 18)
            self.assertEqual(roles[task["responsavel"]], task["cargo"])
            if i:
                self.assertGreaterEqual(start, pd.Timestamp(schedule.iloc[i - 1]["data_fim"]))


if __name__ == "__main__":
    unittest.main()

import os
import unittest
import tempfile
import openpyxl

from graph.workflow import run_project_graph, build_project_health_graph
from graph.state import create_initial_state
from graph.nodes import (
    load_project_data_node,
    validate_project_data_node,
    review_health_status_node,
    human_review_node,
)
from graph.edges import (
    route_after_validation,
    route_after_review,
    route_by_rag_status,
    route_after_human_review,
)


class TestLangGraphProjectHealth(unittest.TestCase):
    def setUp(self):
        self.test_dir = tempfile.mkdtemp()
        self.project_plans_dir = os.path.join(os.path.dirname(__file__), "..", "project_plans")
        self.healthy_file = os.path.join(self.project_plans_dir, "healthy_project.xlsx")
        self.delayed_file = os.path.join(self.project_plans_dir, "delayed_project.xlsx")
        self.critical_file = os.path.join(self.project_plans_dir, "critical_project.xlsx")

    # Test 1: Healthy Project
    def test_healthy_project_green(self):
        state = run_project_graph(self.healthy_file, outdir=self.test_dir)
        self.assertEqual(state.get("validation_status"), "VALID")
        self.assertEqual(state.get("rag_status"), "GREEN")
        self.assertTrue(state.get("rag_score") <= 30)
        self.assertTrue(os.path.exists(state.get("report_path")))

    # Test 2: Delayed Project
    def test_delayed_project_amber(self):
        state = run_project_graph(self.delayed_file, outdir=self.test_dir)
        self.assertEqual(state.get("validation_status"), "VALID")
        self.assertEqual(state.get("rag_status"), "AMBER")
        self.assertTrue(31 <= state.get("rag_score") <= 60)

    # Test 3: Critical Project (Hard Trigger & RED)
    def test_critical_project_red(self):
        state = run_project_graph(self.critical_file, outdir=self.test_dir)
        self.assertEqual(state.get("validation_status"), "VALID")
        self.assertEqual(state.get("rag_status"), "RED")
        self.assertTrue(state.get("rag_score") >= 61 or len(state.get("hard_trigger")) > 0)
        self.assertEqual(state.get("human_approval_status"), "APPROVED")

    # Test 4: Missing Project Name Fallback
    def test_missing_project_name_fallback(self):
        temp_path = os.path.join(self.test_dir, "unnamed_project.xlsx")
        wb = openpyxl.Workbook()
        ws = wb.active
        ws.title = "Summary"
        ws.append(["Project Manager", "Test PM"])
        ws.append(["% Complete", 0.8])
        ws_plan = wb.create_sheet("Plan")
        ws_plan.append(["Task Name", "Status"])
        ws_plan.append(["Task 1", "Completed"])
        wb.save(temp_path)

        state = run_project_graph(temp_path, outdir=self.test_dir)
        self.assertEqual(state.get("validation_status"), "VALID")
        p = state.get("project_data")
        self.assertIsNotNone(p)
        self.assertIn("unnamed", p.project_name.lower())

    # Test 5: Invalid Project File Handling
    def test_invalid_project_file(self):
        invalid_path = os.path.join(self.test_dir, "nonexistent.xlsx")
        state = run_project_graph(invalid_path, outdir=self.test_dir)
        self.assertEqual(state.get("validation_status"), "INVALID")
        self.assertIn("File not found", state.get("error_message"))
        self.assertTrue(os.path.exists(state.get("report_path")))

    # Test 6: Quality Review Loop Node & Edge
    def test_review_loop_retry(self):
        test_state = {
            "reasoning": "",  # Blank reasoning to trigger review failure
            "rag_status": "RED",
            "hard_trigger": "Overdue critical tasks",
            "retry_count": 1,
        }
        res = review_health_status_node(test_state)
        self.assertEqual(res["review_status"], "NEEDS_REVISION")

        route = route_after_review({"review_status": "NEEDS_REVISION", "retry_count": 1})
        self.assertEqual(route, "retry")

        route_approved = route_after_review({"review_status": "APPROVED", "retry_count": 1, "rag_status": "GREEN"})
        self.assertEqual(route_approved, "normal")

        route_red = route_after_review({"review_status": "APPROVED", "retry_count": 1, "rag_status": "RED"})
        self.assertEqual(route_red, "red")

    # Test 7: Human Review Escalation Edge
    def test_human_review_edge(self):
        route_red = route_by_rag_status({"rag_status": "RED"})
        self.assertEqual(route_red, "red")

        route_green = route_by_rag_status({"rag_status": "GREEN"})
        self.assertEqual(route_green, "normal")

        hitl_approved = route_after_human_review({"human_approval_status": "APPROVED"})
        self.assertEqual(hitl_approved, "approved")

        hitl_rejected = route_after_human_review({"human_approval_status": "REJECTED"})
        self.assertEqual(hitl_rejected, "rejected")


if __name__ == "__main__":
    unittest.main()

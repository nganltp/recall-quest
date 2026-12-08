import unittest
from unittest.mock import Mock

from backend.agents.curriculum_agent import Curriculum, Topic
from backend.orchestrators.content_workflow import build_content_workflow


class ContentWorkflowTests(unittest.TestCase):
    def test_workflow_returns_structured_curriculum(self):
        curriculum = Curriculum(
            subject="Python", topics=[Topic(name="Basics", subtopics=["Variables"])]
        )
        agent = Mock()
        agent.run.return_value = curriculum

        saver = Mock(return_value=42)
        result = build_content_workflow(agent, saver, question_agent=Mock()).invoke({"subject": " Python "})

        agent.run.assert_called_once_with("Python")
        self.assertEqual(result["curriculum"], curriculum)
        saver.assert_called_once_with(curriculum, result["questions"])
        self.assertEqual(result["subject_id"], 42)

    def test_database_failure_propagates(self):
        agent = Mock()
        saver = Mock(side_effect=RuntimeError("Database unavailable"))
        with self.assertRaisesRegex(RuntimeError, "Database unavailable"):
            build_content_workflow(agent, saver, question_agent=Mock()).invoke({"subject": "Python"})

    def test_empty_subject_does_not_call_agent(self):
        agent = Mock()
        with self.assertRaisesRegex(ValueError, "Subject must not be empty"):
            build_content_workflow(agent).invoke({"subject": "  "})
        agent.run.assert_not_called()

    def test_agent_failure_propagates(self):
        agent = Mock()
        agent.run.side_effect = ValueError("No complete curriculum")
        with self.assertRaisesRegex(ValueError, "No complete curriculum"):
            build_content_workflow(agent).invoke({"subject": "Python"})
        agent.run.assert_called_once()


if __name__ == "__main__":
    unittest.main()

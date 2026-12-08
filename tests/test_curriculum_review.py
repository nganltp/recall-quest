"""Verify that question generation requires explicit curriculum approval."""

import unittest
from unittest.mock import Mock, patch

from backend.agents.curriculum_agent import Curriculum, Topic
from backend import server


class CurriculumReviewTests(unittest.TestCase):
    def setUp(self):
        self.curriculum = Curriculum(subject="Python", topics=[Topic(name="Basics", subtopics=["Variables"])])
        server.JOBS.clear()
        server.JOBS["job"] = {"status": "queued", "subject": "Python"}

    def tearDown(self):
        server.JOBS.clear()

    @patch.object(server, "save_curriculum")
    @patch.object(server, "QuestionAgent")
    @patch.object(server, "CurriculumAgent")
    def test_generation_stops_for_review(self, curriculum_agent, question_agent, save):
        curriculum_agent.return_value.run.return_value = self.curriculum
        server.generate("job", "Python")
        self.assertEqual(server.JOBS["job"]["status"], "review")
        self.assertEqual(server.JOBS["job"]["curriculum"], self.curriculum.model_dump())
        question_agent.assert_not_called()
        save.assert_not_called()

    def handler(self, action):
        handler = object.__new__(server.Handler)
        handler.path = f"/api/jobs/job/{action}"
        handler.send_json = Mock()
        return handler

    @patch.object(server.WORKER, "submit")
    def test_approval_uses_edited_curriculum_once(self, submit):
        server.JOBS["job"].update(status="review", curriculum=self.curriculum.model_dump())
        edited = {"subject": "Python", "topics": [{"name": "Functions", "subtopics": ["Arguments", "Return values"]}]}
        handler = self.handler("approve")
        handler.review_curriculum(edited)
        self.assertEqual(server.JOBS["job"]["status"], "queued")
        approved = submit.call_args.args[3]
        self.assertEqual(approved.topics[0].name, "Functions")
        self.assertEqual(approved.topics[0].subtopics, ["Arguments", "Return values"])
        handler.review_curriculum(edited)
        self.assertEqual(handler.send_json.call_args.args[0], 409)
        submit.assert_called_once()

    @patch.object(server.WORKER, "submit")
    def test_save_draft_does_not_start_questions(self, submit):
        server.JOBS["job"]["status"] = "review"
        self.handler("draft").review_curriculum(self.curriculum.model_dump())
        self.assertEqual(server.JOBS["job"]["status"], "review")
        submit.assert_not_called()

    @patch.object(server.WORKER, "submit")
    def test_discard_does_not_start_questions(self, submit):
        server.JOBS["job"]["status"] = "review"
        self.handler("discard").review_curriculum({})
        self.assertEqual(server.JOBS["job"]["status"], "discarded")
        submit.assert_not_called()

    @patch.object(server, "save_curriculum")
    @patch.object(server, "QuestionAgent")
    def test_question_failure_restores_review(self, question_agent, save):
        question_agent.return_value.run.side_effect = ValueError("Incomplete generation")
        server.JOBS["job"]["curriculum"] = self.curriculum.model_dump()
        server.generate("job", "Python", self.curriculum)
        self.assertEqual(server.JOBS["job"]["status"], "review")
        self.assertEqual(server.JOBS["job"]["curriculum"], self.curriculum.model_dump())
        save.assert_not_called()

    @patch.object(server, "save_curriculum", return_value=42)
    @patch.object(server, "QuestionAgent")
    @patch.object(server, "CurriculumAgent")
    def test_approved_curriculum_is_not_regenerated(self, curriculum_agent, question_agent, save):
        question_agent.return_value.run.return_value = []
        server.generate("job", "Python", self.curriculum)
        curriculum_agent.assert_not_called()
        save.assert_called_once_with(self.curriculum, [])
        self.assertEqual(server.JOBS["job"]["subject_id"], 42)
        self.assertEqual(server.JOBS["job"]["status"], "completed")

    def test_invalid_reviews_rejected(self):
        invalid_topics = [[], [{"name": " ", "subtopics": ["A"]}], [{"name": "Basics", "subtopics": []}], [{"name": "Basics", "subtopics": ["A", " a "]}], [{"name": "Basics", "subtopics": ["A"]}, {"name": "basics", "subtopics": ["B"]}]]
        for topics in invalid_topics:
            with self.subTest(topics=topics), self.assertRaises(ValueError):
                server.validate_review({"subject": "Python", "topics": topics}, "Python")


if __name__ == "__main__":
    unittest.main()

"""Check generation failures, validation, and transaction boundaries."""

import unittest
from unittest.mock import Mock, patch, MagicMock

from pydantic import ValidationError
from backend.agents.curriculum_agent import Curriculum, Topic
from backend.agents.question_agent import Question, SubtopicQuestions
from backend.orchestrators.content_workflow import build_content_workflow
from backend.repositories.curriculum_repository import save_curriculum


class SubjectGenerationTests(unittest.TestCase):
    def setUp(self):
        self.curriculum = Curriculum(subject="Python", topics=[Topic(name="Basics", subtopics=["Variables"])])
        self.question = Question(content="Which value is an integer?", options=["1", "None", "[]", "{}"], correct_answer=0, explanation="1 is an integer.", difficulty="easy")
        self.groups = [SubtopicQuestions(topic_index=0, subtopic_index=0, questions=[self.question])]

    def test_generates_questions_before_saving(self):
        curriculum_agent = Mock()
        curriculum_agent.run.return_value = self.curriculum
        question_agent = Mock()
        question_agent.run.return_value = self.groups
        saver = Mock(return_value=42)
        progress = Mock()
        result = build_content_workflow(curriculum_agent, saver, question_agent, progress).invoke({"subject": "Python"})
        question_agent.run.assert_called_once_with(self.curriculum, progress=progress)
        saver.assert_called_once_with(self.curriculum, self.groups)
        self.assertEqual(result["subject_id"], 42)

    def test_failed_questions_do_not_save_partial_subject(self):
        curriculum_agent = Mock()
        curriculum_agent.run.return_value = self.curriculum
        question_agent = Mock()
        question_agent.run.side_effect = ValueError("Incomplete questions")
        saver = Mock()
        with self.assertRaisesRegex(ValueError, "Incomplete questions"):
            build_content_workflow(curriculum_agent, saver, question_agent).invoke({"subject": "Python"})
        saver.assert_not_called()

    def test_invalid_answers_are_rejected(self):
        for update in ({"correct_answer": 4}, {"options": ["A", "A", "C", "D"]}):
            with self.assertRaises(ValidationError):
                Question.model_validate(self.question.model_dump() | update)

    @patch("backend.repositories.curriculum_repository.get_connection")
    def test_questions_use_persisted_subtopic_id(self, connect):
        connection = MagicMock()
        connect.return_value = connection
        cursor = connection.__enter__.return_value.cursor.return_value.__enter__.return_value
        cursor.fetchone.side_effect = [(12,), (23,), (34,)]
        self.assertEqual(save_curriculum(self.curriculum, self.groups), 12)
        sql, params = cursor.execute.call_args.args
        self.assertIn("INSERT INTO questions", sql)
        self.assertEqual(params[0], 34)
        self.assertEqual(params[3].obj, 0)
        connection.__exit__.assert_called_once_with(None, None, None)

    @patch("backend.repositories.curriculum_repository.get_connection")
    def test_question_insert_failure_exits_transaction_with_error(self, connect):
        connection = MagicMock()
        connect.return_value = connection
        cursor = connection.__enter__.return_value.cursor.return_value.__enter__.return_value
        cursor.fetchone.side_effect = [(12,), (23,), (34,)]
        cursor.execute.side_effect = [None, None, None, RuntimeError("Insert failed")]
        with self.assertRaisesRegex(RuntimeError, "Insert failed"):
            save_curriculum(self.curriculum, self.groups)
        self.assertIs(connection.__exit__.call_args.args[0], RuntimeError)


if __name__ == "__main__":
    unittest.main()

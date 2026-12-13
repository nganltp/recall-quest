import unittest
from unittest.mock import Mock

from pydantic import ValidationError

from backend.agents.curriculum_agent import Curriculum
from backend.agents.question_agent import QuestionAgent, QuestionBatch


class QuestionRetryTest(unittest.TestCase):
    def setUp(self):
        self.agent = QuestionAgent.__new__(QuestionAgent)
        self.agent.model = "test"
        self.agent.client = Mock()
        self.parse = self.agent.client.responses.parse
        self.curriculum = Curriculum(subject="Math", topics=[dict(name="Numbers", subtopics=["A", "B"])])
        question = dict(content="1+1?", options=list("1234"), correct_answer=1,
                        difficulty="easy", explanation="Two")
        self.good = Mock(status="completed", output_parsed=QuestionBatch(questions=[question] * 3))
        with self.assertRaises(ValidationError) as caught:
            QuestionBatch(questions=[dict(question, options=list("1123"))] * 3)
        self.invalid = caught.exception

    def test_retries_only_invalid_subtopic(self):
        self.parse.side_effect = [self.good, self.invalid, self.good]
        self.assertEqual(len(self.agent.run(self.curriculum)), 2)
        self.assertEqual([c.kwargs["input"][-1] for c in self.parse.call_args_list], list("ABB"))

    def test_stops_after_one_retry(self):
        self.parse.side_effect = self.invalid
        with self.assertRaises(ValidationError):
            self.agent.run(self.curriculum)
        self.assertEqual(self.parse.call_count, 2)

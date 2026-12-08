"""Verify explicit approval boundaries in the subject workflow."""
import unittest
from unittest.mock import Mock, patch
from backend.api import server
from backend.agents.curriculum_agent import Curriculum, Topic
from backend.services.subject_icons import suggest_icon

class CurriculumReviewTests(unittest.TestCase):
    def setUp(self):
        self.curriculum=Curriculum(subject='Python',topics=[Topic(name='Basics',subtopics=['Variables'])])
        self.job={'subject':'Python','icon':'code','status':'setup','curriculum':self.curriculum.model_dump()}
        self.handler=object.__new__(server.Handler)
        self.handler.send_json=Mock()

    @patch.object(server,'save_draft')
    @patch.object(server,'load_draft')
    @patch.object(server,'QuestionAgent')
    @patch.object(server,'CurriculumAgent')
    def test_curriculum_stops_before_questions(self,agent,questions,load,save):
        load.return_value=self.job
        agent.return_value.run.return_value=self.curriculum
        server.generate('job','curriculum')
        self.assertEqual(save.call_args.args[1]['status'],'curriculum_review')
        questions.assert_not_called()

    @patch.object(server,'save_approved_questions')
    @patch.object(server,'save_draft')
    @patch.object(server,'load_draft')
    @patch.object(server,'QuestionAgent')
    def test_questions_stop_before_saving(self,agent,load,save,persist):
        load.return_value=self.job
        agent.return_value.run.return_value=[]
        server.generate('job','questions')
        self.assertEqual(save.call_args.args[1]['status'],'questions_review')
        persist.assert_not_called()

    @patch.object(server.WORKER,'submit')
    @patch.object(server,'save_approved_curriculum')
    @patch.object(server,'load_draft')
    def test_curriculum_approval_saves_without_generating(self,load,save,submit):
        self.job['status']='curriculum_review'
        load.return_value=self.job
        save.return_value=dict(self.job,status='curriculum_saved',subject_id=42)
        self.handler.review_action('job','approve',self.curriculum.model_dump())
        save.assert_called_once()
        submit.assert_not_called()

    @patch.object(server,'load_draft')
    @patch.object(server.WORKER,'submit')
    def test_out_of_order_generation_rejected(self,submit,load):
        load.return_value=self.job
        self.handler.review_action('job','generate-questions',{})
        self.assertEqual(self.handler.send_json.call_args.args[0],409)
        submit.assert_not_called()

    def test_invalid_curriculum_rejected(self):
        for topics in ([],[{'name':' ','subtopics':['A']}],[{'name':'Basics','subtopics':['A','a']}]):
            with self.assertRaises(ValueError):
                server.validate_review({'subject':'Python','topics':topics},'Python')

    def test_invalid_question_group_rejected(self):
        with self.assertRaises(ValueError):
            server.validate_questions({'questions':[]},self.curriculum.model_dump())
        with self.assertRaises(ValueError):
            server.validate_questions({'questions':[{'topic_index':-1,'subtopic_index':0,'questions':[]}]},self.curriculum.model_dump())

    def test_subject_icon_suggestions(self):
        self.assertEqual(suggest_icon('Machine Learning'),'brain')
        self.assertEqual(suggest_icon('Python'),'code')
        self.assertEqual(suggest_icon('Biology'),'leaf')

if __name__=='__main__':
    unittest.main()

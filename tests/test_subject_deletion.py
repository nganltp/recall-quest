"""Verify safe, atomic subject deletion."""
import unittest
from unittest.mock import patch
from backend.repositories.review_repository import delete_subject

class SubjectDeletionTests(unittest.TestCase):
    @patch('backend.repositories.review_repository.get_connection')
    def test_delete_hierarchy_in_dependency_order(self, connect):
        connection=connect.return_value.__enter__.return_value
        connection.execute.return_value.fetchone.side_effect=[(5,),None]
        connection.execute.return_value.fetchall.return_value=[]
        delete_subject(5)
        tables=[call.args[0].split()[2] for call in connection.execute.call_args_list if call.args[0].startswith('DELETE')]
        self.assertEqual(tables,['questions','subtopics','topics','content_drafts','subjects'])

    @patch('backend.repositories.review_repository.get_connection')
    def test_active_generation_prevents_deletion(self, connect):
        connection=connect.return_value.__enter__.return_value
        connection.execute.return_value.fetchone.return_value=(5,)
        connection.execute.return_value.fetchall.return_value=[('job',{'status':'running'})]
        with self.assertRaisesRegex(ValueError,'generation'):
            delete_subject(5)
        self.assertFalse(any(call.args[0].startswith('DELETE') for call in connection.execute.call_args_list))

    @patch('backend.repositories.review_repository.get_connection')
    def test_history_prevents_deletion(self, connect):
        connection=connect.return_value.__enter__.return_value
        connection.execute.return_value.fetchone.side_effect=[(5,),(1,)]
        connection.execute.return_value.fetchall.return_value=[]
        with self.assertRaisesRegex(ValueError,'practice history'):
            delete_subject(5)
        self.assertFalse(any(call.args[0].startswith('DELETE') for call in connection.execute.call_args_list))

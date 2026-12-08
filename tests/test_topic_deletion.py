"""Protect subject boundaries and history when deleting a topic."""
import unittest
from unittest.mock import MagicMock, patch
from backend.repositories.review_repository import delete_topic

class TopicDeletionTests(unittest.TestCase):
    @patch('backend.repositories.review_repository.get_connection')
    def test_missing_topic_does_not_delete(self, connect):
        connection=connect.return_value.__enter__.return_value
        connection.execute.return_value.fetchone.return_value=None
        with self.assertRaisesRegex(ValueError,'Topic not found'):
            delete_topic(1,2)
        self.assertEqual(connection.execute.call_count,1)

    @patch('backend.repositories.review_repository.get_connection')
    def test_history_prevents_deletion(self, connect):
        connection=connect.return_value.__enter__.return_value
        connection.execute.return_value.fetchone.side_effect=[(2,),(1,)]
        connection.execute.return_value.fetchall.return_value=[]
        with self.assertRaisesRegex(ValueError,'practice history'):
            delete_topic(1,2)
        self.assertFalse(any('DELETE FROM' in call.args[0] for call in connection.execute.call_args_list))

    @patch('backend.repositories.review_repository.get_connection')
    def test_deletes_children_before_topic(self, connect):
        connection=connect.return_value.__enter__.return_value
        connection.execute.return_value.fetchone.side_effect=[(2,),None]
        connection.execute.return_value.fetchall.return_value=[]
        delete_topic(1,2)
        deletes=[call.args[0] for call in connection.execute.call_args_list if 'DELETE FROM' in call.args[0]]
        self.assertTrue(deletes[0].startswith('DELETE FROM questions'))
        self.assertTrue(deletes[1].startswith('DELETE FROM subtopics'))
        self.assertTrue(deletes[2].startswith('DELETE FROM topics'))

if __name__=='__main__':
    unittest.main()

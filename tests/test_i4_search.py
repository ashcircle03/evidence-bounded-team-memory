from types import SimpleNamespace
from unittest.mock import patch
import unittest

from team_memory.retrieval.official_history import relevant_records, semantic_retrieval


class IntentSearch(unittest.TestCase):
    def test_routes(self):
        embeddings = SimpleNamespace(get_query_embedding=lambda _: [1.],
                                     get_text_embedding_batch=lambda ts: [[1.]] * len(ts))
        snapshot = dict(id='s', revision=2, proposals=[], sources=[dict(id='a', text='station'),
                                                       dict(id='b', text='station adopted')])
        def search():
            return relevant_records(SimpleNamespace(embed_model=embeddings), snapshot,
                                    dict(text='station'), [], 2, SimpleNamespace(record=lambda *_: None))
        for label, ids in [('fact', 'a'), ('pair', 'ab'), ('operation', 'ba'), ('mixed', '')]:
            with patch('team_memory.answering.routing.route', return_value=label):
                self.assertEqual(search(), (None, []))
                with semantic_retrieval():
                    history, spans = search()
                    self.assertIsNone(history)
                    self.assertEqual(''.join(s['source_id'] for s in spans), ids)
        with patch('team_memory.answering.routing.route', return_value='official'), semantic_retrieval():
            self.assertEqual(search()[0]['kind'], 'official_history')

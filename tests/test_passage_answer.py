from team_memory.answering.passage_answer import source_groups


def test_disambiguated_titles_must_match_the_question():
    records = {
        'e1': 'City Cup (cycling)\nThe riders race in May.',
        'e2': 'City Cup (rowing)\nThe regatta is held in June.',
        'e3': 'Coastal Cup (tennis)\nThe first match starts in July.',
    }
    assert source_groups('When is the City Cup held?', records) == {
        'City Cup (cycling)': ['e1'], 'City Cup (rowing)': ['e2'],
    }
    assert source_groups('When is the Coastal Cup held?', records) == {}


def test_environment_scopes_must_share_owner_and_metric():
    records = {
        'a': '운영팀 공지\n다운로드 한도는 앱 기준 40개이다.',
        'b': '운영팀 공지\n웹 환경에서는 다운로드 한도를 80개로 정했다.',
        'c': '물류팀 공지\n오프라인 환경에서는 다운로드 한도를 2개로 정했다.',
        'd': '운영팀 공지\n시험 환경에서는 업로드 한도를 20개로 정했다.',
    }
    assert source_groups('운영팀의 다운로드 한도는 무엇인가요?', records) == {
        '앱': ['a'], '웹': ['b'],
    }


def test_partial_document_scope_excludes_other_chunks_of_the_named_document():
    records = {'a': 'City Cup (rowing) race summary', 'b': 'City Cup starts today',
               'c': 'The City Cup cycling event closed yesterday.'}
    assert source_groups('What sport is the City Cup associated with?', records,
                         {'a': 'rowing', 'b': 'rowing', 'c': 'cycling'}) == {
        'City Cup (rowing)': ['a'], 'City Cup': ['c'],
    }


def test_scope_reader_cannot_cite_the_other_documents_date():
    from types import SimpleNamespace
    import json

    from team_memory.answering.passage_answer import refine

    calls = []

    def chat(messages, **kwargs):
        packet = json.loads(messages[-1].content)
        calls.append(set(packet['passages']))
        # The model repeats the first date and passage on both calls.
        raw = json.dumps({'sufficient': True, 'finding': {
            'passage': 'a/0', 'answer': 'June 1924', 'value': 'June 1924',
        }})
        return SimpleNamespace(message=SimpleNamespace(content=raw))

    original = {'outcome': 'answered'}
    bundle = {'query': {'text': 'When did River Club open?'}, 'evidence': [
        {'id': 'a', 'source_id': 'one', 'kind': 'source', 'quote': 'River Club (chess) opened in June 1924.'},
        {'id': 'b', 'source_id': 'two', 'kind': 'source', 'quote': 'River Club (rowing) opened in May 1982.'},
    ]}
    assert refine(SimpleNamespace(llm=SimpleNamespace(chat=chat)), bundle, original, {}) is original
    assert calls == [{'a/0'}, {'b/0'}]


def test_location_requires_an_affirmative_unambiguous_first_person_record():
    from team_memory.answering.passage_answer import visit_location

    query = 'Where does my uncle Paul live?'
    packet = {'e1/0': "user: I'm thinking of visiting my uncle Paul in New York soon."}
    claim = visit_location(query, packet)
    assert claim.text == 'You mentioned visiting your uncle Paul in New York.'
    assert claim.support[0].id == 'e1'
    assert visit_location(query, {'a': "user: I'm not visiting my uncle Paul in New York."}) is None
    assert visit_location(query, {**packet, 'b': "user: I am visiting my uncle Paul in Boston."}) is None

import unittest
from transfer.scope import focus,ask
from transfer.live import retry

class Scope(unittest.TestCase):
    def test_question_order(self):
        for q in ('What is the ferry fare? Discuss art.', 'Discuss art. What is the ferry fare?'):
            self.assertEqual(focus(q,['Ferry fare 4 EUR.']),('What is the ferry fare?','selected'))

    def test_no_selection_when_ambiguous(self):
        q='Which ferry? Which bus?'
        for d in ('Ferry and bus timetable.', 'Lunch menu'):
            ans=ask(q,[d],lambda _:self.fail('Clarification required'))
            self.assertEqual(ans['route'],'clarify')
            self.assertEqual(ans['raw'],'')

    def test_intact_single_request(self):
        q='When is orientation?'
        self.assertEqual(focus(q,['Opening times']), (q,'single'))

    def test_calculation_is_permitted(self):
        def gen(m):return dict(truncated=False,raw='7')
        out=retry('How many seats in total?',[dict(id='r1',title='Seats',body='First bus 3 and second bus 4.')],None,gen,scoped=True)
        self.assertEqual(out['answer'],'7')

    def test_incomplete_answer(self):
        def gen(m):return dict(truncated=True,raw='9')
        out=retry('How many seats?',[dict(id='r1',title='Bus',body='9 seats.')],None,gen,scoped=True)
        self.assertEqual(out['status'],'incomplete')
        self.assertEqual(out['answer'],'UNKNOWN')

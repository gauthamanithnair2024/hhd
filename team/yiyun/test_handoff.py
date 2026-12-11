"""Run: python3 -m unittest discover -s team/yiyun -v
Live Ollama: python3 team/yiyun/test_handoff.py --live
"""
import copy
import json
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from llm import handoff
CASES = json.loads(Path(__file__).with_name('cases.json').read_text())


def check_case(test, case, result):
    test.assertEqual(set(result), {'subject', 'body', 'priority'})
    test.assertEqual(result['priority'], case['priority'])
    if 'subject_starts_with' in case:
        test.assertTrue(result['subject'].startswith(case['subject_starts_with']))
    if 'subject_not_starts_with' in case:
        test.assertFalse(result['subject'].startswith(case['subject_not_starts_with']))
    for value in case['body_must_contain']:
        test.assertIn(value, result['body'])
    test.assertTrue(result['body'].endswith(case['record']['body']))
    test.assertIn('Summary: ', result['body'])


class HandoffTests(unittest.TestCase):
    def test_twenty_cases_with_model(self):
        for case in CASES:
            with self.subTest(office=case['record']['office'], urgency=case['urgency']):
                with patch.object(handoff.ollama, 'generate', return_value={'response': '{"summary":"The student requests staff assistance."}'}):
                    check_case(self, case, handoff.make_handoff(case['record'], case['urgency']))

    def test_twenty_cases_when_model_fails(self):
        with patch.object(handoff.ollama, 'generate', side_effect=ConnectionError('offline')):
            for case in CASES:
                with self.subTest(subject=case['record']['subject']):
                    result = handoff.make_handoff(case['record'], case['urgency'])
                    check_case(self, case, result)
                    self.assertIn('Summary: '+case['record']['subject']+'\n', result['body'])

    def test_invalid_model_outputs_fall_back(self):
        outputs = ['', 'not json', '[]', '{}', '{"summary":null}', '{"summary":7}',
                   '{"summary":""}', '{"summary":"First sentence. Second sentence."}',
                   json.dumps({'summary':'x'*601}),
                   '{"summary":"Contact another.student@example.com."}']
        for output in outputs:
            with self.subTest(output=output), patch.object(handoff.ollama, 'generate', return_value={'response':output}):
                result=handoff.make_handoff(CASES[0]['record'],'normal')
                self.assertIn('Summary: Late drop\n',result['body'])

    def test_object_response_and_multiline(self):
        from types import SimpleNamespace
        with patch.object(handoff.ollama,'generate',return_value=SimpleNamespace(response='{"summary":"The student requests\\nhelp."}')):
            self.assertIn('Summary: The student requests help.\n',handoff.make_handoff(CASES[0]['record'],'high')['body'])

    def test_only_current_email_in_prompt_and_no_mutation(self):
        record=copy.deepcopy(CASES[0]['record'])
        before=copy.deepcopy(record)
        record['unrelated_private_data']='PRIVATE_SENTINEL'
        with patch.object(handoff.ollama,'generate',return_value={'response':'{"summary":"The student requests a late drop."}'}) as generate:
            result=handoff.make_handoff(record,'normal')
            call=generate.call_args.kwargs
            self.assertEqual(json.loads(call['prompt']),{'subject':record['subject'],'body':record['body']})
            self.assertNotIn('PRIVATE_SENTINEL',str(call)+str(result))
        record.pop('unrelated_private_data')
        self.assertEqual(record,before)

    def test_sequential_students_are_isolated(self):
        with patch.object(handoff.ollama,'generate',side_effect=RuntimeError('offline')):
            handoff.make_handoff(CASES[0]['record'],'high')
            result=handoff.make_handoff(CASES[1]['record'],'low')
            self.assertNotIn(CASES[0]['record']['email_id'],str(result))
            self.assertNotIn(CASES[0]['record']['body'],str(result))

    def test_sorter_controls_urgency_and_header_is_single_line(self):
        record=dict(CASES[0]['record'],subject='[URGENT] Help\r\nBcc: fake@example.com',office='it\nExtra')
        with patch.object(handoff.ollama,'generate',side_effect=RuntimeError):
            for level in ('normal','low','invalid',None):
                result=handoff.make_handoff(record,level)
                self.assertFalse(result['subject'].startswith('[URGENT]'))
                self.assertNotIn('\n',result['subject'])
                self.assertNotIn('\r',result['subject'])
                self.assertEqual(result['priority'],'normal')

    def test_missing_input_is_safe(self):
        for record in (None,{}, {'body':None,'subject':12,'staff_note':[]}):
            result=handoff.make_handoff(record,None)
            self.assertIn('Summary: No subject provided',result['body'])
            self.assertEqual(result['priority'],'normal')

    def test_no_client_is_safe(self):
        with patch.object(handoff,'ollama',None):
            self.assertIn('Summary: Late drop',handoff.make_handoff(CASES[0]['record'],'high')['body'])


if __name__=='__main__':
    if '--live' in sys.argv:
        checker=unittest.TestCase()
        generated=0
        for index,case in enumerate(CASES,1):
            result=handoff.make_handoff(case['record'],case['urgency'])
            check_case(checker,case,result)
            summary=result['body'].split('Summary: ',1)[1].split('\n',1)[0]
            generated += summary != case['record']['subject']
            print(f'{index:02d} PASS {case["record"]["office"]}/{case["urgency"]}: {summary}',flush=True)
        print(f'Contract checks: {len(CASES)}/{len(CASES)}; generated summaries: {generated}/{len(CASES)}; fallbacks: {len(CASES)-generated}/{len(CASES)}')
        if generated != len(CASES):
            sys.exit(1)
    else:
        unittest.main()

from io import BytesIO
import json
import os
import unittest
from unittest.mock import patch
from urllib.error import HTTPError

from services.gemini_classifier import GeminiClassifier, GeminiError


@patch.dict(os.environ, {'GEMINI_API_KEY': 'test-only', 'GEMINI_MODEL': 'gemini-test'})
class AnalysisTests(unittest.TestCase):
    def response(self, **fields):
        result = {
            'symptoms': [],
            'explanation': 'Kaca hanya berembun pada pagi hari.',
            'possible_causes': 'Ada kemungkinan kelembapan kabin meningkat.',
            'next_steps': 'Apakah embun juga muncul saat hujan?',
            **fields,
        }
        payload = {'candidates': [{
            'finishReason': 'STOP',
            'content': {'parts': [{'text': json.dumps(result)}]},
        }]}
        return BytesIO(json.dumps(payload).encode())

    def test_feedback_survives_empty_catalog_match(self):
        with patch('services.gemini_classifier.urlopen', return_value=self.response()):
            analysis = GeminiClassifier().analyze('Kaca berembun tiap pagi', 'mobil', ['ban aus tidak merata'])
        self.assertEqual(analysis.symptoms, ())
        self.assertIn('kelembapan', analysis.possible_causes)

    def test_invalid_results_do_not_become_order_suggestions(self):
        for fields in ({'symptoms': ['tidak terdaftar']}, {'possible_causes': ' '},
                       {'explanation': None}, {'next_steps': ['cek']}, {'next_steps': 'x' * 1201}):
            with self.subTest(fields=fields):
                with patch('services.gemini_classifier.urlopen', return_value=self.response(**fields)):
                    with self.assertRaises(GeminiError):
                        GeminiClassifier().analyze('Sulit starter', 'motor', ['sulit starter'])

    def test_failure_does_not_show_secrets_or_prompt_for_credentials(self):
        failure = HTTPError('https://example.invalid', 403, 'test-only', {}, BytesIO(b'test-only'))
        with patch('services.gemini_classifier.urlopen', side_effect=failure):
            with self.assertRaises(GeminiError) as caught:
                GeminiClassifier().analyze('Lampu redup', 'mobil', ['lampu redup'])
        self.assertNotIn('test-only', str(caught.exception))
        self.assertNotIn('kunci', str(caught.exception).lower())

    def test_busy_service_retries_once_with_lighter_model(self):
        busy = HTTPError('https://example.invalid', 503, 'busy', {}, BytesIO())
        with patch.dict(os.environ, {'GEMINI_MODEL': ''}), patch('services.gemini_classifier.sleep'):
            with patch('services.gemini_classifier.urlopen', side_effect=[busy, self.response()]) as request:
                result = GeminiClassifier().analyze('Kaca berembun', 'mobil', ['lampu redup'])
        self.assertTrue(result.explanation)
        first, second = [call.args[0] for call in request.call_args_list]
        self.assertNotEqual(first.full_url, second.full_url)
        self.assertEqual(first.data, second.data)

    def test_quota_or_invalid_key_does_not_retry(self):
        for status in (400, 403, 429):
            error = HTTPError('https://example.invalid', status, 'invalid', {}, BytesIO())
            with patch.dict(os.environ, {'GEMINI_MODEL': ''}):
                with patch('services.gemini_classifier.urlopen', side_effect=error) as request:
                    with self.assertRaises(GeminiError):
                        GeminiClassifier().analyze('Kaca berembun', 'mobil', ['lampu redup'])
                    request.assert_called_once()

    def test_empty_and_oversized_input_are_not_sent(self):
        with patch('services.gemini_classifier.urlopen') as request:
            for complaint in ('  ', 'a' * (GeminiClassifier.MAX_COMPLAINT + 1)):
                with self.assertRaises(GeminiError):
                    GeminiClassifier().analyze(complaint, 'mobil', ['lampu redup'])
            request.assert_not_called()

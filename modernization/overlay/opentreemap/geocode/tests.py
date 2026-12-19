



import json
import requests
from unittest.mock import Mock, patch
from unittest import skipIf

from django.http import HttpResponse
from django.test.client import RequestFactory

from treemap.tests.base import OTMTestCase

from geocode.views import geocode, CREDENTIALS, suggest


class MockGeocodeRequest():
    def __init__(self, address, key):
        self.GET = {
            'address': address,
            'key': key
        }


class GeocodeTest(OTMTestCase):

    def setUp(self):
        self.factory = RequestFactory()

    @skipIf(not CREDENTIALS.is_file(), "Staging Esri credential file is absent")
    def test_azavea_office_geocodes_correctly(self):
        extent = {
            'xmin': -8475485,
            'xmax': -8280250,
            'ymin': 4643135,
            'ymax': 4954810,
        }

        extent["spatialReference"] = {"wkid": 102100}
        result = {"suggestions": suggest("340 n 12th st philadelphia", json.dumps(extent))}
        self.assertIn('suggestions', result,
                      'The reponse should have a "suggestions" property')
        self.assertTrue(len(result['suggestions']) > 0,
                        'There should be one or more suggestions')
        suggestion = result['suggestions'][0]
        self.assertTrue(suggestion['text'].startswith('340 N 12th St, Philadelphia, PA, 19107'))
        self.assertIn('text', suggestion,
                      'The suggestion should have a "text" property')
        self.assertIn('magicKey', suggestion,
                      'The suggestion should have a "magicKey" property')

        # Geocode first suggestion
        res = geocode(MockGeocodeRequest(
            suggestion['text'], suggestion['magicKey']))

        self.assertIsInstance(res, dict)
        self.assertNotIn('error', res,
                         'The response should not have an error property')
        self.assertIn('lat', res, 'The reponse should have a "lat" property')
        self.assertIn('lng', res, 'The reponse should have a "lng" property')
        # ArcGIS PointAddress, 100 match score, 2026-12-19. Keep the
        # original tolerance. The legacy coordinate remains in the unit test.
        self.assertTrue(abs(res['lat'] - 39.958866084907) < .00001,
                        'Latitude not as expected')
        self.assertTrue(abs(res['lng'] - (-75.158459132145)) < .00001,
                        'Longitude not as expected')

    def test_no_token_endpoint(self):
        self.assertEqual(self.client.get('/get-geocode-token').status_code, 404)

    @patch('geocode.views._cached', None)
    @patch('geocode.views.CREDENTIALS')
    @patch('geocode.views.requests.request')
    def test_geocode_candidate_coordinates(self, send, credentials):
        credentials.read_text.return_value = json.dumps(dict(client_id='example', client_secret='dummy'))
        def reply(body):
            response = Mock(status_code=200)
            response.json.return_value = body
            return response
        send.side_effect = [
            reply(dict(access_token='test-only', expires_in=3600)),
            reply(dict(suggestions=[dict(text='Main', magicKey='sample', token='test-only')])),
            reply(dict(candidates=[dict(location=dict(x=-75.158416, y=39.95875))])),
            requests.Timeout('test-only')]
        response = self.client.get('/geocode-suggest', {'text':'Main'})
        self.assertEqual(response.json(), {'suggestions':[dict(text='Main', magicKey='sample', isCollection=False)]})
        params = {'address':'Main','key':'sample'}
        result = self.client.get('/geocode', params)
        self.assertEqual(result.json(), dict(lat=39.95875, lng=-75.158416))
        self.assertIn('no-store', result['Cache-Control'])
        self.assertEqual(self.client.get('/geocode', dict(params, forStorage='true')).status_code, 403)
        error = self.client.get('/geocode', params)
        self.assertEqual(error.status_code, 503)
        self.assertNotIn(b'test-only', error.content)
        self.assertEqual(send.call_count, 4)
        self.assertEqual(send.call_args_list[0].args[0], 'POST')
        for call in send.call_args_list[1:]:
            self.assertFalse(call.kwargs['allow_redirects'])
            self.assertEqual(call.kwargs['headers']['X-Esri-Authorization'], 'Bearer test-only')
            self.assertNotIn('token', call.kwargs['params'])

    def test_geocoding_without_magic_key_returns_404(self):
        res = geocode(MockGeocodeRequest('', ''))

        self.assertTrue(isinstance(res, HttpResponse),
                        'View should return HttpResponse on 404')
        self.assertEqual(404, res.status_code,
                         'Status code should be 404 Not Found')

        response_json = json.loads(res.content)
        self.assertIn('error', response_json,
                      'The response body should have an "error" property')


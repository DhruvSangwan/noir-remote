import os
import tempfile
import threading
import unittest
import http.client
from types import SimpleNamespace
from unittest.mock import patch

_temp = tempfile.TemporaryDirectory()
os.environ['LOCALAPPDATA'] = _temp.name
from noir import server

class ServerTests(unittest.TestCase):
    def setUp(self):
        self.http = server.ThreadingHTTPServer(('127.0.0.1', 0), server.Handler)
        self.thread = threading.Thread(target=self.http.serve_forever, daemon=True)
        self.thread.start()
    def tearDown(self):
        self.http.shutdown()
        self.http.server_close()
        self.thread.join()
    def request(self, method, path, headers=None, body=None):
        with_connection = http.client.HTTPConnection(*self.http.server_address, timeout=3)
        try:
            with_connection.request(method, path, body=body, headers=headers or {})
            response = with_connection.getresponse()
            response.read()
            return response.status
        finally:
            with_connection.close()
    def test_page_and_token(self):
        self.assertEqual(self.request('GET', '/wrong/'), 404)
        self.assertEqual(self.request('GET', f'/{server.TOKEN}/'), 200)
    def test_wrong_host(self):
        self.assertEqual(self.request('GET', f'/{server.TOKEN}/', {'Host':'example.org'}),403)
    def test_mutation_header(self):
        with patch.object(server,'pc_volume') as volume:
            path=f'/{server.TOKEN}/pcvolume'
            self.assertEqual(self.request('POST',path,body='{"value":0.4}'),403)
            self.assertEqual(self.request('POST',path,{'X-Noir-Request':'1','Origin':'https://example.org'},'{"value":0.4}'),403)
            volume.assert_not_called()
            self.assertEqual(self.request('POST',path,{'X-Noir-Request':'1'},'{"value":0.4}'),204)
            volume.assert_called_once_with(.4)
    def test_grouping(self):
        def session(name, level, state=1):
            return SimpleNamespace(State=state, Process=SimpleNamespace(name=lambda:name), SimpleAudioVolume=SimpleNamespace(GetMasterVolume=lambda:level))
        groups=server._session_groups([session('Player.exe',.3),session('player.exe',.7),session('expired.exe',.5,2)])
        self.assertEqual(len(groups),1)
        self.assertEqual(groups['app:player.exe']['levels'],[.3,.7])

    def test_display_power_actions(self):
        with patch.object(server, 'monitor_power') as power:
            server.schedule_action('display_off')
            server.schedule_action('display_on')
            self.assertEqual([c.args for c in power.call_args_list], [(False,), (True,)])
    def test_bedtime_uses_hardware_standby(self):
        with patch.object(server, 'monitor_power') as power, patch.object(server, 'native'):
            server.schedule_action('bedtime')
            power.assert_called_once_with(False)

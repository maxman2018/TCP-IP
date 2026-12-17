"""Source CI exercises the real HTTP/TLS smoke flow without claiming frozen status."""
import unittest

from client.demo_launcher import serving
from client.preview_smoke import check_ui_and_wire
from client.sim_demo import simulation_environment


class PreviewSmokeIntegration(unittest.TestCase):
    def test_real_http_assets_and_tls_login_query_logout(self):
        with simulation_environment(0) as (http, directory):
            with serving(http):
                check_ui_and_wire(http.server_port)
            self.assertTrue(directory.exists())
        self.assertFalse(directory.exists())

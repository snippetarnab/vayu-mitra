import io
import json
import unittest

from api.index import application


class VercelWsgiTests(unittest.TestCase):
    def test_health_route_returns_json_with_cors_headers(self):
        response = {}
        environ = {
            "PATH_INFO": "/api/health",
            "REQUEST_METHOD": "GET",
            "wsgi.input": io.BytesIO(),
            "HTTP_X_MATCHED_PATH": "/api/health",
        }

        body = b"".join(
            application(
                environ,
                lambda status, headers: response.update(
                    status=status, headers=dict(headers)
                ),
            )
        )

        self.assertEqual(response["status"], "200 OK")
        self.assertEqual(json.loads(body)["status"], "online")
        self.assertEqual(response["headers"]["Access-Control-Allow-Origin"], "*")


if __name__ == "__main__":
    unittest.main()

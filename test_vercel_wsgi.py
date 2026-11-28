import io
import json
import os
import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch

import api.index as api_handler


class VercelWsgiTests(unittest.TestCase):
    def test_health_route_returns_json_with_cors_headers(self):
        response = {}
        environ = {
            "PATH_INFO": "/api/index.py",
            "QUERY_STRING": "_endpoint=health",
            "REQUEST_METHOD": "GET",
            "wsgi.input": io.BytesIO(),
        }

        with patch.object(api_handler, "_load_backend", side_effect=AssertionError):
            body = b"".join(
                api_handler.application(
                    environ,
                    lambda status, headers: response.update(
                        status=status, headers=dict(headers)
                    ),
                )
            )

        self.assertEqual(response["status"], "200 OK")
        self.assertEqual(json.loads(body)["status"], "online")
        self.assertEqual(response["headers"]["Access-Control-Allow-Origin"], "*")

    def test_rewritten_air_quality_route_preserves_location_query(self):
        response = {}
        payload = {
            "status": "success",
            "aqi": {"aqi": 55},
            "weather": {"temperature": "28°C"},
        }
        backend = SimpleNamespace(
            clean_city_name=Mock(return_value="Anand VihHladia"),
            parse_coordinates=Mock(return_value=(28.65, 77.3)),
            get_live_or_fallback_air_data=Mock(return_value=payload),
        )
        environ = {
            "PATH_INFO": "/api/index.py",
            "QUERY_STRING": "_endpoint=air-quality&radius=12000&city=Anand%20VihHladia",
            "REQUEST_METHOD": "GET",
            "wsgi.input": io.BytesIO(),
        }

        with patch.object(api_handler, "_load_backend", return_value=backend):
            body = b"".join(
                api_handler.application(
                    environ,
                    lambda status, headers: response.update(
                        status=status, headers=dict(headers)
                    ),
                )
            )

        self.assertEqual(response["status"], "200 OK")
        self.assertEqual(json.loads(body), payload)
        backend.get_live_or_fallback_air_data.assert_called_once_with(
            28.65,
            77.3,
            radius=12000,
            preferred_station=None,
            custom_city="Anand VihHladia",
        )

    def test_weather_is_fetched_when_aqi_comes_from_waqi(self):
        backend = api_handler._load_backend()
        waqi_response = {
            "data": {
                "iaqi": {"pm25": {"v": 20}, "pm10": {"v": 35}},
                "city": {"name": "Kolkata"},
                "time": {"s": "test"},
            }
        }
        weather_response = {
            "current": {
                "temperature_2m": 27,
                "relative_humidity_2m": 68,
                "wind_speed_10m": 9,
            }
        }
        env = {
            "WAQI_TOKEN": "test-token",
            "WAQI_API_KEY": "",
            "AQICN_TOKEN": "",
            "DATA_GOV_IN_API_KEY": "",
            "DATAGOV_API_KEY": "",
            "OPENAQ_API_KEY": "",
        }

        with patch.dict(os.environ, env), \
             patch.object(backend.WaqiClient, "fetch_city_feed", return_value=waqi_response), \
             patch.object(backend.OpenMeteoClient, "fetch_live_weather", return_value=weather_response) as fetch_weather, \
             patch.object(backend.OpenMeteoClient, "fetch_live_air_quality") as fetch_air, \
             patch.object(backend.OpenMeteoClient, "geocode") as geocode:
            data = backend.get_live_or_fallback_air_data(22.5726, 88.3639, custom_city="Kolkata")

        self.assertEqual(data["weather"]["temperature"], "27°C")
        self.assertEqual(data["weather"]["humidity"], "68%")
        self.assertEqual(data["weather"]["wind"], "9 km/h")
        fetch_weather.assert_called_once()
        fetch_air.assert_not_called()
        geocode.assert_not_called()

    def test_backend_import_failure_is_returned_as_json(self):
        response = {}
        environ = {
            "PATH_INFO": "/api/index.py",
            "QUERY_STRING": "_endpoint=air-quality&city=Kolkata",
            "REQUEST_METHOD": "GET",
            "wsgi.input": io.BytesIO(),
        }

        with patch.object(
            api_handler, "_load_backend", side_effect=ImportError("backend unavailable")
        ):
            body = b"".join(
                api_handler.application(
                    environ,
                    lambda status, headers: response.update(
                        status=status, headers=dict(headers)
                    ),
                )
            )

        self.assertEqual(response["status"], "500 Internal Server Error")
        self.assertEqual(json.loads(body)["error"], "backend unavailable")


if __name__ == "__main__":
    unittest.main()

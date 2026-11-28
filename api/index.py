import os
import sys
import json
import io
import importlib.util
import urllib.parse
import traceback
from email.message import Message
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler

CURRENT_DIR = os.path.dirname(os.path.abspath(__file__))

_BACKEND = None


def _load_backend():
    global _BACKEND
    if _BACKEND is None:
        module_name = "_vayumitra_api_backend"
        module_path = os.path.join(CURRENT_DIR, "server.py")
        spec = importlib.util.spec_from_file_location(module_name, module_path)
        if spec is None or spec.loader is None:
            raise ImportError(f"Unable to load API backend from {module_path}")

        backend = importlib.util.module_from_spec(spec)
        sys.modules[module_name] = backend
        try:
            spec.loader.exec_module(backend)
        except Exception:
            sys.modules.pop(module_name, None)
            raise
        _BACKEND = backend
    return _BACKEND

class handler(BaseHTTPRequestHandler):
    """
    Vercel Serverless Function Handler for VayuMitra REST API.
    Operates statelessly in Vercel's serverless environment with full CORS.
    """

    def end_headers(self):
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type, api-key, Authorization")
        super().end_headers()

    def do_OPTIONS(self):
        self.send_response(204)
        self.end_headers()

    def _resolve_route(self, query):
        """
        Determines the requested API route across Vercel URL rewrites and proxies.
        """
        # 1. From rewrite destination query (?_endpoint=...) if present
        if "_endpoint" in query:
            return query["_endpoint"][0].strip("/")
        
        # 2. From Vercel matched path header
        matched_header = self.headers.get("x-matched-path", "")
        if matched_header:
            parsed_m = urllib.parse.urlparse(matched_header).path.strip("/")
            if parsed_m.startswith("api/"):
                return parsed_m[4:]
            return parsed_m

        # 3. From Vercel forwarded URI header
        forwarded_header = self.headers.get("x-forwarded-uri", "")
        if forwarded_header:
            parsed_f = urllib.parse.urlparse(forwarded_header).path.strip("/")
            if parsed_f.startswith("api/"):
                return parsed_f[4:]
            return parsed_f

        # 4. From standard request path
        parsed_p = urllib.parse.urlparse(self.path).path.strip("/")
        if parsed_p.startswith("api/"):
            return parsed_p[4:]
        return parsed_p

    def do_GET(self):
        try:
            parsed = urllib.parse.urlparse(self.path)
            query = urllib.parse.parse_qs(parsed.query)
            
            # Fallback for query extraction from x-forwarded-uri
            if not query and "x-forwarded-uri" in self.headers:
                f_uri = self.headers.get("x-forwarded-uri", "")
                if "?" in f_uri:
                    query = urllib.parse.parse_qs(f_uri.split("?", 1)[1])

            route = self._resolve_route(query)

            # Route: air-quality
            if "air-quality" in route or "air_quality" in route:
                self.handle_air_quality(query)
                return

            # Route: stations
            if "stations" in route:
                self.handle_stations(query)
                return

            # Route: config
            if "config" in route:
                self.handle_get_config()
                return

            # Route: health
            if "health" in route:
                self.handle_health()
                return

            # If no API route matched
            self.send_json_response(404, {
                "error": "API route not found",
                "route": route,
                "path": self.path
            })

        except Exception as e:
            self.send_json_response(500, {
                "error": str(e),
                "traceback": traceback.format_exc()
            })

    def do_POST(self):
        try:
            parsed = urllib.parse.urlparse(self.path)
            query = urllib.parse.parse_qs(parsed.query)
            route = self._resolve_route(query)

            content_length = int(self.headers.get("Content-Length", 0))
            post_data = self.rfile.read(content_length) if content_length > 0 else b"{}"

            try:
                body = json.loads(post_data.decode("utf-8")) if post_data else {}
            except Exception:
                body = {}

            # Route: gemini/advisory
            if "gemini" in route or "advisory" in route:
                self.handle_gemini_advisory(body)
                return

            # Route: config
            if "config" in route:
                self.handle_post_config(body)
                return

            self.send_json_response(404, {
                "error": "Endpoint not found",
                "route": route
            })

        except Exception as e:
            self.send_json_response(500, {
                "error": str(e),
                "traceback": traceback.format_exc()
            })

    def handle_air_quality(self, query):
        backend = _load_backend()
        lat_str = query.get("lat", [None])[0]
        lon_str = query.get("lon", [None])[0]
        city_param = query.get("city", [None])[0]
        query_loc = query.get("location", [None])[0] or query.get("q", [None])[0]
        coord_str = query.get("coordinates", [None])[0] or query_loc or city_param
        station_id = query.get("station", [None])[0]
        
        radius_raw = query.get("radius", [12000])[0]
        try:
            radius = int(radius_raw)
        except Exception:
            radius = 12000

        custom_city = None
        if city_param:
            custom_city = backend.clean_city_name(city_param)
        elif query_loc and not any(char.isdigit() for char in query_loc):
            custom_city = backend.clean_city_name(query_loc)
        elif coord_str and not any(char.isdigit() for char in coord_str):
            custom_city = backend.clean_city_name(coord_str)

        lat, lon = backend.parse_coordinates(coord_str, lat_str, lon_str)
        data = backend.get_live_or_fallback_air_data(lat, lon, radius=radius, preferred_station=station_id, custom_city=custom_city)
        self.send_json_response(200, data)

    def handle_stations(self, query):
        backend = _load_backend()
        lat_str = query.get("lat", [None])[0]
        lon_str = query.get("lon", [None])[0]
        coord_str = query.get("coordinates", [None])[0] or query.get("city", [None])[0] or query.get("location", [None])[0]
        
        radius_raw = query.get("radius", [12000])[0]
        try:
            radius = int(radius_raw)
        except Exception:
            radius = 12000

        lat, lon = backend.parse_coordinates(coord_str, lat_str, lon_str)
        data = backend.get_live_or_fallback_air_data(lat, lon, radius=radius)
        self.send_json_response(200, {
            "status": "success",
            "stations": data.get("nearby_stations", []),
            "strategic_presets": list(backend.STRATEGIC_STATIONS.values())
        })

    def handle_gemini_advisory(self, body):
        backend = _load_backend()
        prompt = body.get("prompt", "What precautions should we take today?")
        air_context = body.get("air_context", {})
        if not air_context:
            lat = body.get("lat", 28.6508)
            lon = body.get("lon", 77.3152)
            air_context = backend.get_live_or_fallback_air_data(lat, lon)

        advisory_result = backend.call_gemini_advisory(prompt, air_context)
        self.send_json_response(200, advisory_result)

    def handle_health(self):
        datagov_key = os.environ.get("DATA_GOV_IN_API_KEY", "").strip()
        waqi_key = os.environ.get("WAQI_TOKEN", "").strip() or os.environ.get("WAQI_API_KEY", "").strip()
        self.send_json_response(200, {
            "status": "online",
            "environment": "Vercel Serverless Function",
            "service": "VayuMitra Atmospheric Protection Suite",
            "version": "2.6.0",
            "providers": {
                "open_meteo": "Active (Zero-Key Live Stream)",
                "waqi": "Configured" if waqi_key else "Available with free token",
                "data_gov_in": "Configured" if datagov_key else "Available with API key"
            },
            "gemini_key_configured": bool(os.environ.get("GEMINI_API_KEY"))
        })

    def handle_get_config(self):
        backend = _load_backend()
        datagov_key = os.environ.get("DATA_GOV_IN_API_KEY", "").strip()
        waqi_key = os.environ.get("WAQI_TOKEN", "").strip() or os.environ.get("WAQI_API_KEY", "").strip()
        gemini_key = os.environ.get("GEMINI_API_KEY", "").strip()

        def mask_key(k):
            if not k:
                return ""
            if len(k) <= 8:
                return k[:2] + "****"
            return k[:4] + "****" + k[-4:]

        self.send_json_response(200, {
            "open_meteo_live": True,
            "open_meteo_description": "Active by default (Zero API key needed, global live PM2.5/PM10)",
            "waqi_token_configured": bool(waqi_key),
            "waqi_token_masked": mask_key(waqi_key),
            "datagovin_key_configured": bool(datagov_key),
            "datagovin_key_masked": mask_key(datagov_key),
            "gemini_key_configured": bool(gemini_key),
            "gemini_key_masked": mask_key(gemini_key),
            "port": backend.DEFAULT_PORT
        })

    def handle_post_config(self, body):
        backend = _load_backend()
        datagov_key = body.get("data_gov_in_api_key")
        waqi_token = body.get("waqi_token")
        gemini_key = body.get("gemini_api_key")

        if datagov_key is not None:
            os.environ["DATA_GOV_IN_API_KEY"] = datagov_key.strip()
        if waqi_token is not None:
            os.environ["WAQI_TOKEN"] = waqi_token.strip()
        if gemini_key is not None:
            os.environ["GEMINI_API_KEY"] = gemini_key.strip()

        backend.CACHE.clear()

        self.send_json_response(200, {
            "status": "success",
            "message": "Configuration updated in memory",
            "open_meteo_live": True,
            "waqi_configured": bool(os.environ.get("WAQI_TOKEN")),
            "datagovin_configured": bool(os.environ.get("DATA_GOV_IN_API_KEY")),
            "gemini_configured": bool(os.environ.get("GEMINI_API_KEY"))
        })

    def send_json_response(self, status_code, data):
        self.send_response(status_code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.end_headers()
        self.wfile.write(json.dumps(data, indent=2, ensure_ascii=False).encode("utf-8"))


def application(environ, start_response):
    """WSGI entrypoint used by Vercel's Python runtime."""
    request = handler.__new__(handler)
    request.headers = Message()
    for key, value in environ.items():
        if key.startswith("HTTP_"):
            request.headers[key[5:].replace("_", "-")] = value
    if environ.get("CONTENT_TYPE"):
        request.headers["Content-Type"] = environ["CONTENT_TYPE"]
    content_length = int(environ.get("CONTENT_LENGTH") or "0")
    if content_length:
        request.headers["Content-Length"] = str(content_length)
    request.path = environ.get("PATH_INFO", "/")
    query_string = environ.get("QUERY_STRING", "")
    if query_string:
        request.path += "?" + query_string
    request.command = environ.get("REQUEST_METHOD", "GET").upper()
    request.rfile = io.BytesIO(
        environ.get("wsgi.input", io.BytesIO()).read(content_length)
    )
    request.wfile = io.BytesIO()

    response_status = [200]
    response_headers = []

    def send_response(status):
        response_status[0] = status

    def send_header(name, value):
        response_headers.append((name, value))

    request.send_response = send_response
    request.send_header = send_header
    request.end_headers = lambda: None

    if request.command == "GET":
        request.do_GET()
    elif request.command == "POST":
        request.do_POST()
    elif request.command == "OPTIONS":
        request.do_OPTIONS()
    else:
        response_status[0] = 405
        request.wfile.write(b'{"error":"Method not allowed"}')

    body = request.wfile.getvalue()
    response_headers.extend([
        ("Access-Control-Allow-Origin", "*"),
        ("Access-Control-Allow-Methods", "GET, POST, OPTIONS"),
        ("Access-Control-Allow-Headers", "Content-Type, api-key, Authorization"),
        ("Content-Length", str(len(body))),
    ])
    status_code = response_status[0]
    start_response(
        f"{status_code} {HTTPStatus(status_code).phrase}",
        response_headers,
    )
    return [body]

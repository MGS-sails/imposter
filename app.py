#!/usr/bin/env python3
import argparse
import json
import logging
import os
import sys
import time
from typing import Any, Dict, List, Optional

from flask import Flask, request, make_response, jsonify


SUPPORTED_METHODS = [
    "GET",
    "POST",
    "PUT",
    "PATCH",
    "DELETE",
    "OPTIONS",
    "HEAD",
]


def load_config(path: str) -> Dict[str, Any]:
    if not os.path.exists(path):
        raise FileNotFoundError(f"Config file not found: {path}")
    with open(path, "r", encoding="utf-8") as f:
        try:
            data = json.load(f)
        except json.JSONDecodeError as e:
            raise ValueError(f"Invalid JSON in config file {path}: {e}") from e
    # Normalize config
    stubs = data.get("stubs", [])
    if not isinstance(stubs, list):
        raise ValueError("'stubs' must be a list")
    normalized: List[Dict[str, Any]] = []
    for idx, stub in enumerate(stubs):
        if not isinstance(stub, dict):
            raise ValueError(f"Stub at index {idx} must be an object")
        method = stub.get("method")
        methods = stub.get("methods")
        if method and methods:
            raise ValueError(f"Stub {idx}: use either 'method' or 'methods', not both")
        if methods is None:
            if method is None:
                raise ValueError(f"Stub {idx}: missing 'method' or 'methods'")
            methods = [method]
        if not isinstance(methods, list) or not all(isinstance(m, str) for m in methods):
            raise ValueError(f"Stub {idx}: 'methods' must be a list of strings")
        methods = [m.upper() for m in methods]
        for m in methods:
            if m not in SUPPORTED_METHODS:
                raise ValueError(f"Stub {idx}: unsupported method '{m}'")
        path_val = stub.get("path")
        if not isinstance(path_val, str) or not path_val.startswith("/"):
            raise ValueError(f"Stub {idx}: 'path' must be a string starting with '/'")
        status = int(stub.get("status", 200))
        headers = stub.get("headers") or {}
        if not isinstance(headers, dict):
            raise ValueError(f"Stub {idx}: 'headers' must be an object")
        body = stub.get("body")
        delay_ms = int(stub.get("delay_ms", 0))
        normalized.append(
            {
                "methods": methods,
                "path": path_val,
                "status": status,
                "headers": headers,
                "body": body,
                "delay_ms": delay_ms,
            }
        )
    data["stubs"] = normalized
    default = data.get("default", {"status": 404, "body": "Not found"})
    if not isinstance(default, dict):
        raise ValueError("'default' must be an object if provided")
    data["default"] = {
        "status": int(default.get("status", 404)),
        "headers": default.get("headers") or {},
        "body": default.get("body", "Not found"),
    }
    return data


def build_app(config: Dict[str, Any]) -> Flask:
    app = Flask(__name__)
    stubs: List[Dict[str, Any]] = config.get("stubs", [])
    default_resp: Dict[str, Any] = config.get("default", {"status": 404, "body": "Not found"})

    def match_stub(method: str, path: str) -> Optional[Dict[str, Any]]:
        for stub in stubs:
            if path == stub["path"] and method in stub["methods"]:
                return stub
        return None

    def make_stub_response(stub: Dict[str, Any]):
        delay_ms = int(stub.get("delay_ms", 0) or 0)
        if delay_ms > 0:
            time.sleep(delay_ms / 1000.0)
        status = int(stub.get("status", 200))
        headers = dict(stub.get("headers") or {})
        body = stub.get("body")
        # If body is dict or list, jsonify it unless a Content-Type is already set
        content_type = None
        for hk, hv in headers.items():
            if hk.lower() == "content-type":
                content_type = str(hv)
                break
        if isinstance(body, (dict, list)) and not content_type:
            resp = make_response(jsonify(body), status)
        else:
            resp = make_response(body if body is not None else "", status)
            if isinstance(body, (dict, list)) and content_type is None:
                # set default JSON content-type if not provided
                headers.setdefault("Content-Type", "application/json")
                resp.set_data(json.dumps(body))
        for k, v in headers.items():
            resp.headers[k] = v
        return resp

    @app.before_request
    def log_request():
        logging.info(
            "%s %s - headers=%s body=%s",
            request.method,
            request.path,
            dict(request.headers),
            request.get_data(as_text=True)[:5000],
        )

    @app.route("/", defaults={"path": ""}, methods=SUPPORTED_METHODS)
    @app.route("/<path:path>", methods=SUPPORTED_METHODS)
    def imposter(path: str):
        method = request.method.upper()
        full_path = "/" + path
        stub = match_stub(method, full_path)
        if stub is None:
            logging.info("No stub matched for %s %s", method, full_path)
            return make_stub_response(default_resp)
        return make_stub_response(stub)

    @app.route("/__imposter__/endpoints", methods=["GET"])
    def list_endpoints():
        # Small helper endpoint to introspect loaded stubs
        payload = [
            {"methods": s["methods"], "path": s["path"], "status": s["status"]}
            for s in stubs
        ]
        return jsonify({"stubs": payload, "count": len(payload)})
#This is a small helper endpoint to introspect loaded stubs
#It returns a JSON object with the following fields:
# - stubs: a list of objects with the following fields:
#   - methods: a list of strings with the HTTP methods supported by the stub
#   - path: the path of the stub
#   - status: the status code of the stub
# - count: the number of stubs loaded
#
# Example:
# {
#   "stubs": [
#     {
#       "methods": ["GET", "POST"],
#       "path": "/hello",
#       "status": 200
#     }
#   ],
#   "count": 1
# }
    return app


def parse_args(argv: List[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Basic Imposter (stub) HTTP server")
    parser.add_argument(
        "--config",
        "-c",
        default=os.environ.get("IMPOSTER_CONFIG", "stubs.json"),
        help="Path to JSON config file (default: stubs.json)",
    )
    parser.add_argument("--host", default=os.environ.get("IMPOSTER_HOST", "0.0.0.0"))
    parser.add_argument("--port", type=int, default=int(os.environ.get("IMPOSTER_PORT", 5000)))
    parser.add_argument(
        "--log-level",
        default=os.environ.get("IMPOSTER_LOG_LEVEL", "INFO"),
        choices=["DEBUG", "INFO", "WARNING", "ERROR"],
    )
    return parser.parse_args(argv)


def main(argv: Optional[List[str]] = None) -> int:
    args = parse_args(sys.argv[1:] if argv is None else argv)
    logging.basicConfig(level=getattr(logging, args.log_level.upper(), logging.INFO), format="%(asctime)s %(levelname)s: %(message)s")
    try:
        config = load_config(args.config)
    except Exception as e:
        logging.error("Failed to load config: %s", e)
        return 2
    app = build_app(config)
    app.run(host=args.host, port=args.port)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

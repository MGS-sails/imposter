Basic Imposter (Stub) HTTP Server

This is a small Python app that acts as a basic "imposter" (mock/stub) HTTP server. You define endpoints in a JSON file and the server returns the configured responses.

Features
- Define stubs by path and HTTP methods (GET, POST, PUT, PATCH, DELETE, OPTIONS, HEAD)
- Configure status, headers, body, and optional response delay (ms)
- Default fallback response for unmatched routes
- Introspection endpoint to list loaded stubs: GET /__imposter__/endpoints

Requirements
- Python 3.9+
- Flask (installed via requirements.txt)

Install
1. Create a virtual environment (recommended):
   python3 -m venv .venv
   source .venv/bin/activate  # Windows: .venv\\Scripts\\activate
2. Install dependencies:
   pip install -r requirements.txt

Run
- Quick start using the provided example config:
  python app.py --config stubs.json --port 5000

- Options and environment variables:
  --config, -c       Path to JSON config file (default: stubs.json)  [env: IMPOSTER_CONFIG]
  --host             Host to bind (default: 0.0.0.0)                 [env: IMPOSTER_HOST]
  --port             Port to listen on (default: 5000)               [env: IMPOSTER_PORT]
  --log-level        DEBUG|INFO|WARNING|ERROR (default: INFO)        [env: IMPOSTER_LOG_LEVEL]

Config format (JSON)
{
  "stubs": [
    {
      "methods": ["GET"],           // or use "method": "GET"
      "path": "/hello",            // must start with '/'
      "status": 200,                // optional; default 200
      "headers": {"Content-Type": "text/plain"},
      "body": "Hello" ,             // can be string, object, array, or null
      "delay_ms": 250               // optional; add response delay in ms
    }
  ],
  "default": {                       // optional; fallback when no stub matches
    "status": 404,
    "headers": {"Content-Type": "application/json"},
    "body": {"message": "Route not stubbed"}
  }
}

Notes
- When body is an object/array and Content-Type isn't specified, the server will default to application/json.
- Method and path matching are exact (no templating). Add multiple stubs for different methods or paths as needed.

Examples
- After starting the server with the provided stubs.json:
  curl -i http://localhost:5000/hello
  curl -i -X POST http://localhost:5000/echo
  curl -i http://localhost:5000/slow
  curl -s http://localhost:5000/__imposter__/endpoints | jq

License
- MIT (feel free to adapt to your needs)

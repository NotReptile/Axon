"""Axon loopback app. Only the built client and read-only model views are served."""

import argparse
import json
import logging
import mimetypes
import re
import threading
import webbrowser
from urllib.request import urlopen
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit

from behavior_data import valid_goal
from weights import ROOT, Weights

PUBLIC = ROOT / "dist"
probe_lock = threading.Lock()
TARGET_NAMES = ("emoji", "exclamation", "custom")
reports = {}


def report_for(name):
    if name in reports:
        return reports[name]
    saved = ROOT / "docs" / f"{name}.report.json"
    if saved.is_file():
        return json.loads(saved.read_bytes())
    return None


class Handler(BaseHTTPRequestHandler):
    def send(self, body, content_type="application/json", status=200):
        if not isinstance(body, bytes):
            body = json.dumps(body, allow_nan=False).encode()
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Cache-Control", "no-store")
        self.send_header(
            "Content-Security-Policy",
            "default-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; frame-ancestors 'none'",
        )
        self.end_headers()
        self.wfile.write(body)

    def local(self):
        port = self.server.server_port
        hosts = {f"{host}:{port}" for host in ("127.0.0.1", "localhost")}
        origin = self.headers.get("Origin")
        return self.headers.get("Host") in hosts and (
            origin is None or origin in {f"http://{h}" for h in hosts}
        )

    def do_GET(self):
        if not self.local():
            return self.send({}, status=403)
        path = urlsplit(self.path).path
        model = self.server.weights
        if path == "/api/model":
            return self.send(model.info())
        if path == "/api/reports":
            return self.send({name: report_for(name) for name in TARGET_NAMES})
        if path == "/api/atlas":
            return self.send(model.atlas, "application/octet-stream")
        match = re.fullmatch(r"/api/channel/([0-9]{1,2})/([0-9]{1,4})", path)
        if match:
            layer, neuron = map(int, match.groups())
            if layer < model.layers and neuron < model.width:
                data = model.matrix(layer, neuron)
                return self.send(dict(values=data.tolist()))
        if path == "/" or re.fullmatch(r"/assets/[\w.-]+", path):
            file = PUBLIC / ("index.html" if path == "/" else path[1:])
            if file.is_file():
                mime = (
                    "text/javascript"
                    if file.suffix == ".js"
                    else mimetypes.guess_type(file)[0]
                )
                return self.send(file.read_bytes(), mime or "application/octet-stream")
        self.send({}, status=404)

    def do_POST(self):
        if not self.local() or self.headers.get_content_type() != "application/json":
            return self.send({}, status=403)
        if self.path not in ("/api/probe", "/api/search", "/api/compare"):
            return self.send({}, status=404)
        model = self.server.weights
        try:
            length = int(self.headers.get("Content-Length", "0"))
            # Up to four JSON-encoded FP32 vectors plus the comparison prompt.
            limit = 160 * 1024 if self.path == "/api/compare" else 8192
            if not 0 < length <= limit:
                raise ValueError()
            data = json.loads(self.rfile.read(length))
            if self.path != "/api/probe":
                if not isinstance(data, dict) or data.get("target") not in TARGET_NAMES:
                    raise ValueError()
                if self.path == "/api/search":
                    if data["target"] == "custom":
                        if not valid_goal(data.get("goal")):
                            raise ValueError()
                        data["goal"] = data["goal"].strip()
                    elif "goal" in data:
                        raise ValueError()
                return self.behavior_request(data)
            text, layer, neuron, gain = (
                data[key] for key in ("text", "layer", "neuron", "gain")
            )
            if not (
                isinstance(text, str)
                and text.strip()
                and len(text) <= 512
                and type(layer) is int
                and 0 <= layer < model.layers
                and type(neuron) is int
                and 0 <= neuron < model.width
                and type(gain) in (float, int)
                and 0 <= gain <= 4
            ):
                raise ValueError()
        except (KeyError, TypeError, ValueError, RecursionError):
            return self.send({}, status=400)
        if not probe_lock.acquire(blocking=False):
            return self.send({}, status=409)
        try:
            from probe import probe

            base = probe(text, layer)
            changed = probe(text, layer, neuron, float(gain)) if gain != 1 else base
            self.send(
                dict(**base, edited=changed["tokens"], after=changed["values"][neuron])
            )
        except ValueError:
            self.send({}, status=422)
        except Exception:
            logging.exception("Activation probe failed")
            self.send({}, status=500)
        finally:
            probe_lock.release()

    def behavior_request(self, data):
        name = data["target"]
        if not probe_lock.acquire(blocking=False):
            return self.send({}, status=409)
        try:
            if self.path == "/api/compare":
                text = data.get("prompt")
                if (
                    not isinstance(text, str)
                    or not text.strip()
                    or len(text) > 512
                    or "<|" in text
                ):
                    return self.send({}, status=400)
                report = report_for(name)
                if not report or data.get("patch") != report["patch"]:
                    return self.send({}, status=412)
                from behavior import compare
                from materialize import validate_patch

                try:
                    validate_patch(report["patch"])
                    return self.send(
                        compare(name, report["patch"], text, goal=report.get("goal"))
                    )
                except ValueError:
                    return self.send({}, status=422)
                except Exception:
                    logging.exception("Comparison failed")
                    return self.send({}, status=500)
            self.send_response(200)
            self.send_header("Content-Type", "application/x-ndjson")
            self.send_header("Cache-Control", "no-store")
            self.send_header("Connection", "close")
            self.end_headers()
            self.close_connection = True

            def emit(row):
                self.wfile.write((json.dumps(row, allow_nan=False) + "\n").encode())
                self.wfile.flush()

            def progress(step, n, total):
                emit(dict(step=step, n=n, total=total))

            try:
                progress("load", 0, 1)
                from behavior import discover, NoEffect

                try:
                    report = discover(name, progress, goal=data.get("goal"))
                except NoEffect:
                    return emit({"error": "no-effect"})
                report["live"] = True
                reports[name] = report
                emit({"report": report})
            except (BrokenPipeError, ConnectionResetError):
                return
            except Exception:
                logging.exception("Behavior search failed")
                emit({"error": "failed"})
        finally:
            probe_lock.release()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--open", action="store_true")
    args = parser.parse_args()
    if not (PUBLIC / "index.html").is_file():
        parser.error("Build the UI with npm run build first.")
    if args.open:
        address = f"http://127.0.0.1:{args.port}/"
        try:
            with urlopen(address + "api/model", timeout=0.6) as response:
                running = json.loads(response.read(4096))
            if (
                isinstance(running, dict)
                and running.get("name") == "Qwen3.5-0.8B"
                and "revision" in running
            ):
                webbrowser.open(address)
                return
        except (OSError, ValueError):
            pass
    weights = Weights()
    _ = weights.atlas
    with ThreadingHTTPServer(("127.0.0.1", args.port), Handler) as server:
        server.weights = weights
        url = f"http://127.0.0.1:{server.server_port}/"
        print(f"Axon listening on {url}", flush=True)
        if args.open:
            webbrowser.open(url)
        server.serve_forever()


if __name__ == "__main__":
    main()

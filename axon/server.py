"""Axon loopback app. Only the built client and read-only model views are served."""

import argparse
import json
import logging
import mimetypes
from pathlib import Path
import re
import threading
import webbrowser
from urllib.request import urlopen
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit

from axon.behavior_data import valid_goal
from axon.compose import Conflict, combine, patch_id, read_patch
from axon.materialize import validate_patch
from axon.weights import ROOT, Weights, active, configure

PUBLIC = ROOT / "web" / "dist"
probe_lock = threading.Lock()
TARGET_NAMES = ("emoji", "exclamation", "custom", "style")
reports = {}


def report_for(name):
    if name in reports:
        return reports[name]
    if active():
        return None
    saved = ROOT / "examples" / "reports" / f"{name}.report.json"
    if saved.is_file():
        return json.loads(saved.read_bytes())
    return None


class Catalog:
    """Only bundled, explicitly loaded and locally discovered patches can run."""

    def __init__(self, source, paths=()):
        self.source = source
        self.entries = {}
        self.lock = threading.Lock()
        if source.bundled:
            for name in (*TARGET_NAMES, "casual", "howdy"):
                path = ROOT / "examples" / "reports" / f"{name}.report.json"
                if path.is_file():
                    report = json.loads(path.read_bytes())
                    self.add(report["patch"], report["target"], report.get("goal"))
        for path in paths:
            self.add(read_patch(path), "file", path.name)

    def add(self, patch, target, goal=None):
        validate_patch(patch, self.source)
        key = patch_id(patch)
        info = dict(id=key, target=target, goal=goal, count=len(patch["edits"]))
        with self.lock:
            self.entries.setdefault(key, (info, patch))

    def options(self):
        with self.lock:
            return [info for info, _ in self.entries.values()]

    def compose(self, ids):
        if (
            not isinstance(ids, list)
            or not all(isinstance(k, str) for k in ids)
            or len(set(ids)) != len(ids)
        ):
            raise ValueError("Invalid patch selection")
        with self.lock:
            patches = [self.entries[k][1] for k in ids]
        return combine(patches, self.source)


def valid_prompt(text):
    return (
        isinstance(text, str)
        and bool(text.strip())
        and len(text) <= 512
        and "<|" not in text
    )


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
        if path == "/api/patches":
            return self.send(self.server.catalog.options())
        if path == "/api/reports":
            return self.send({name: report_for(name) for name in TARGET_NAMES})
        if path == "/api/atlas":
            return self.send(model.atlas, "application/octet-stream")
        match = re.fullmatch(r"/api/channel/([0-9]{1,4})/([0-9]{1,7})", path)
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
        if self.path not in (
            "/api/probe",
            "/api/search",
            "/api/compare",
            "/api/combine",
        ):
            return self.send({}, status=404)
        model = self.server.weights
        try:
            length = int(self.headers.get("Content-Length", "0"))
            # Only a patch already generated by this server can be compared.
            limit = (
                (8192 + max(model.hidden, 1024) * 32 * 10)
                if self.path == "/api/compare"
                else 8192
            )
            if not 0 < length <= limit:
                raise ValueError()
            data = json.loads(self.rfile.read(length))
            if self.path == "/api/combine":
                if not isinstance(data, dict) or set(data) not in (
                    {"ids"},
                    {"ids", "prompt"},
                    {"ids", "evaluate"},
                ):
                    raise ValueError()
                if "prompt" in data and not valid_prompt(data["prompt"]):
                    raise ValueError()
                if "evaluate" in data and data["evaluate"] is not True:
                    raise ValueError()
                try:
                    patch = self.server.catalog.compose(data["ids"])
                except Conflict as exc:
                    return self.send(
                        dict(
                            layer=exc.layer,
                            channel=exc.channel,
                            conflicts=exc.conflicts,
                        ),
                        status=422,
                    )
                except KeyError:
                    return self.send({}, status=412)
                if len(data) == 1:
                    return self.send(patch)
                return self.combined_request(patch, data.get("prompt"))
            if self.path != "/api/probe":
                if not isinstance(data, dict) or data.get("target") not in TARGET_NAMES:
                    raise ValueError()
                if active() and data["target"] != "style":
                    raise ValueError()
                if self.path == "/api/search":
                    if data["target"] in ("custom", "style"):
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
            from axon.probe import probe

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

    def combined_request(self, patch, prompt):
        if not probe_lock.acquire(blocking=False):
            return self.send({}, status=409)
        try:
            from axon.behavior import compare, evaluate_combined

            if prompt is not None:
                return self.send(compare("combined", patch, prompt))
            return self.stream(lambda progress: evaluate_combined(patch, progress))
        except ValueError:
            return self.send({}, status=422)
        except Exception:
            logging.exception("Combined comparison failed")
            return self.send({}, status=500)
        finally:
            probe_lock.release()

    def behavior_request(self, data):
        name = data["target"]
        if not probe_lock.acquire(blocking=False):
            return self.send({}, status=409)
        try:
            if self.path == "/api/compare":
                text = data.get("prompt")
                if not valid_prompt(text):
                    return self.send({}, status=400)
                report = report_for(name)
                if not report or data.get("patch") != report["patch"]:
                    return self.send({}, status=412)
                from axon.behavior import compare

                try:
                    validate_patch(report["patch"], active())
                    return self.send(
                        compare(name, report["patch"], text, goal=report.get("goal"))
                    )
                except ValueError:
                    return self.send({}, status=422)
                except Exception:
                    logging.exception("Comparison failed")
                    return self.send({}, status=500)

            def run(progress):
                from axon.behavior import discover

                report = discover(name, progress, goal=data.get("goal"))
                self.server.catalog.add(report["patch"], name, report.get("goal"))
                report["live"] = True
                reports[name] = report
                return report

            return self.stream(run)
        finally:
            probe_lock.release()

    def stream(self, run):
        from axon.behavior_data import NoEffect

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
            emit({"report": run(progress)})
        except NoEffect:
            emit({"error": "no-effect"})
        except (BrokenPipeError, ConnectionResetError):
            return
        except Exception:
            logging.exception("Behavior search failed")
            emit({"error": "failed"})


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--open", action="store_true")
    parser.add_argument("--model", help="Local dense checkpoint directory")

    parser.add_argument(
        "--patch",
        action="append",
        type=Path,
        default=[],
        help="Add a local patch to the mixer (repeatable)",
    )
    args = parser.parse_args()
    try:
        configure(args.model)
    except (ValueError, KeyError, OSError) as exc:
        parser.error(str(exc))
    if not (PUBLIC / "index.html").is_file():
        parser.error("Build the UI with npm --prefix web run build first.")
    if args.open and not active() and not args.patch:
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
    weights = active() or Weights()
    try:
        catalog = Catalog(weights, args.patch)
    except (ValueError, KeyError, OSError) as exc:
        parser.error(str(exc))
    _ = weights.atlas
    with ThreadingHTTPServer(("127.0.0.1", args.port), Handler) as server:
        server.weights = weights
        server.catalog = catalog
        url = f"http://127.0.0.1:{server.server_port}/"
        print(f"Axon listening on {url}", flush=True)
        if args.open:
            webbrowser.open(url)
        server.serve_forever()


if __name__ == "__main__":
    main()

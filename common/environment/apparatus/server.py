import json
import os
from pathlib import Path
import socketserver

import bench

settings = json.loads(Path("/app/config.json").read_text())
case = bench.family(settings["family"])
os.makedirs("/record", exist_ok=True)
with open("/record/experiments.jsonl", "x") as journal:
    with socketserver.UnixStreamServer("/instrument/lab.sock", bench.Handler) as server:
        server.lab = bench.Laboratory(case, settings["world"], settings["seed"], journal, settings.get("budget"))
        if "fixed_requests" in settings:
            for request in settings["fixed_requests"]:
                server.lab.query(request)
            server.lab.remaining = 0
        os.chmod("/instrument/lab.sock", 0o666)
        server.serve_forever()

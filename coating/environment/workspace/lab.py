import json
from pathlib import Path
import socket
import sys


def run(request):
    with socket.socket(socket.AF_UNIX) as connection:
        connection.connect(str(Path(__file__).resolve().with_name("lab.sock")))
        connection.sendall(json.dumps(request, allow_nan=False).encode() + b"\n")
        with connection.makefile("rb") as response:
            reply = json.load(response)
    if "error" in reply:
        raise ValueError(reply["error"])
    return reply


if __name__ == "__main__":
    print(json.dumps(run(json.loads(sys.argv[1]) if len(sys.argv) == 2 else json.load(sys.stdin))))

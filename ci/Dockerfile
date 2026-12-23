FROM catthehacker/ubuntu:act-latest

COPY pyproject.toml /tmp/st-ci/pyproject.toml

# Системный Python 3.12 в образе выбирает колёса для той же версии, что и CI.
RUN python3.12 - <<'PY'
import subprocess
import sys
import tomllib
from pathlib import Path

config = tomllib.loads(Path("/tmp/st-ci/pyproject.toml").read_text())
project = config["project"]
requirements = [
    "pip",
    *config["build-system"]["requires"],
    *project["dependencies"],
    *project["optional-dependencies"]["dev"],
]
subprocess.run(
    [sys.executable, "-m", "pip", "download", "--only-binary=:all:",
     "--dest", "/opt/st-ci/wheels", *requirements],
    check=True,
)
PY

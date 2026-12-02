"""Check Linux definitions with the Compose CLI without a daemon or production inputs."""
from itertools import product
import json
import os
from pathlib import Path
import subprocess
import tempfile

from render import bundle, ENVIRONMENTS, HOSTS

if __name__ == "__main__":
    env = {**os.environ, "PUBLIC_HOST": "offline.invalid", "DOCKER_HOST": "tcp://127.0.0.1:1"}
    for name in (*HOSTS, "frontend"):
        env[f"{name.upper()}_SHA256"] = "0" * 64
    with tempfile.TemporaryDirectory(dir=Path(__file__).resolve().parent) as directory:
        fixture = Path(directory) / "runtime.env"
        fixture.touch()
        for ref, role, split in product(ENVIRONMENTS, HOSTS, (False, True)):
            compose = bundle(ref, role, split)["compose"]
            # Windows cannot materialize the absolute Linux env_file on an offline controller.
            # The independent placement assertions check its original location.
            compose["services"][role]["env_file"] = [str(fixture)]
            subprocess.run(["docker", "compose", "-f", "-", "config", "--quiet",
                            "--no-env-resolution", "--no-path-resolution"],
                           input=json.dumps(compose), text=True, env=env, check=True)
    print("12 offline Compose configurations passed with an empty runtime fixture.")

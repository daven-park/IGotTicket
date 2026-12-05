"""Check Linux definitions with the Compose CLI without a daemon or production inputs."""
import json
import os
from pathlib import Path
import subprocess
import tempfile

from render import bundle, ENVIRONMENTS, HOSTS

if __name__ == "__main__":
    env = {**os.environ, "PUBLIC_HOST": "offline.invalid", "DOCKER_HOST": "tcp://127.0.0.1:1"}
    for name in (*HOSTS, "frontend", "postgres", "redis"):
        env[f"{name.upper()}_SHA256"] = "0" * 64
    with tempfile.TemporaryDirectory(dir=Path(__file__).resolve().parent) as directory:
        fixture = Path(directory) / "runtime.env"
        fixture.touch()
        count = 0
        for ref in ENVIRONMENTS:
            roles = ('core',) if ref == 'refs/heads/develop' else HOSTS
            for role in roles:
                for split in (False, True):
                    for automatic in ((False, True) if ref == 'refs/heads/develop' else (False,)):
                        compose = bundle(ref, role, split, automatic_https=automatic)["compose"]
                        # The placement tests check the original Linux runtime file locations.
                        for service in compose['services'].values():
                            if 'env_file' in service:
                                service['env_file'] = [str(fixture)]
                        subprocess.run(["docker", "compose", "-f", "-", "config", "--quiet",
                                        "--no-env-resolution", "--no-path-resolution"],
                                       input=json.dumps(compose), text=True, env=env, check=True)
                        count += 1
    print(f"{count} offline Compose configurations passed with an empty runtime fixture.")

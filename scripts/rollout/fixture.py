"""Ephemeral GitHub runner topology. Command arguments, secrets and raw output stay private."""
import http.client
import json
import os
from pathlib import Path
import runpy
import secrets
import ssl
import subprocess
import time

DBS = {"core_writer": "ticketing", "game_writer": "practice", "catalog_writer": "external_concert_catalog"}
CORE = "ticketing-backend"
GAME = "practice-game"
CAT = "external-concert-catalog"
TABLES = ("practice_result", "practice_best")


def command(*args, stdin=None, env=None, check=True):
    try:
        result = subprocess.run(args, input=stdin, capture_output=True, text=True,
                                env={**os.environ, **(env or {})}, timeout=900)
    except subprocess.TimeoutExpired:
        raise RuntimeError(f"{args[0]} {args[1]} timed out") from None
    if check and result.returncode:
        raise RuntimeError(f"{args[0]} {args[1]} failed ({result.returncode})")
    return result


def docker(*args, **kw):
    return command("docker", *args, **kw).stdout.strip()


def sql(role, statement):
    db = DBS.get(role, "postgres")
    return docker("exec", "-i", "rollout-db", "psql", "-XAtq", "-v", "ON_ERROR_STOP=1",
                  "-U", role, "-d", db, stdin=statement)


def until(probe):
    for _ in range(120):
        try:
            if probe():
                return
        except (OSError, RuntimeError):
            pass
        time.sleep(1)
    raise RuntimeError("fixture readiness timeout")


class Fixture:
    def __init__(self, directory):
        self.dir = Path(directory)
        self.passwords = {k: secrets.token_hex(32) for k in DBS}
        self.storepass = secrets.token_hex(24)
        self.secret = secrets.token_hex(32)
        self.network = "rollout-private"
        self.catalog_network = "rollout-catalog"
        self.containers = []

    def start(self, name, image, env=None, args=(), extra=(), network=None):
        env = env or {}
        flags = [item for key in env for item in ("-e", key)]
        docker("run", "-d", "--log-driver=none", "--name", name, "--network", network or self.network,
               *flags, *extra, image, *args, env=env)
        self.containers.append(name)

    def setup(self):
        for name, file, ctx in [(CORE, "backend/Dockerfile", "backend"),
                                (CAT, "backend/external-concert-catalog/Dockerfile", "backend"),
                                (GAME, "practice-game/Dockerfile", ".")]:
            print("Building", name, flush=True)
            docker("build", "--platform", "linux/amd64", "-q", "-t", name + ":offline", "-f", file, ctx)
        pin = json.loads(Path("deploy/aws-demo/image.json").read_text())["caddy_image"]
        docker("pull", pin)
        self.caddy = docker("inspect", "--format", "{{index .RepoDigests 0}}", pin)
        docker("network", "create", "--internal", self.network)
        docker("network", "create", "--internal", self.catalog_network)
        self.start("rollout-db", "postgres:16", {"POSTGRES_PASSWORD": secrets.token_hex(32)})
        docker("network", "connect", self.catalog_network, "rollout-db")
        # The entrypoint temporarily serves a Unix socket while initializing; TCP opens at final startup.
        until(lambda: command("docker", "exec", "rollout-db", "pg_isready", "-h", "127.0.0.1",
                              "-U", "postgres", check=False).returncode == 0)
        for role, db in DBS.items():
            sql("postgres", f"create role {role} login password '{self.passwords[role]}';\n"
                f"create database {db} owner {role};\nrevoke connect on database {db} from public;")
        for db in ("postgres", "template1"):
            sql("postgres", f"revoke connect on database {db} from public;")
        self.start("rollout-redis", "redis:7")
        key, cert, store, trust = [str(self.dir / n) for n in ("key", "cert", "store.p12", "trust.p12")]
        command("openssl", "req", "-x509", "-nodes", "-newkey", "rsa:2048", "-days", "1",
                "-subj", "/CN=ticketing-backend", "-addext", "subjectAltName=DNS:localhost,DNS:ticketing-backend",
                "-keyout", key, "-out", cert)
        command("openssl", "pkcs12", "-export", "-in", cert, "-inkey", key, "-out", store,
                "-passout", "env:STOREPASS", env={"STOREPASS": self.storepass})
        # Public certificate only. An integrity-password-free JVM trust store avoids JVM option logging of secrets.
        command("keytool", "-importcert", "-noprompt", "-alias", "core", "-file", cert, "-keystore", trust,
                "-storetype", "JKS", "-storepass", self.storepass)
        os.chmod(trust, 0o444)
        self.context = ssl.create_default_context(cafile=cert)
        self.start(CORE, CORE + ":offline", {"DB_HOST": "rollout-db", "DB_USERNAME": "core_writer",
                   "DB_PASSWORD": self.passwords["core_writer"], "REDIS_HOST": "rollout-redis",
                   "REDIS_PASSWORD": "", "JWT_SECRET": secrets.token_hex(32), "PRACTICE_BRIDGE_ENABLED": "true",
                   "PRACTICE_BRIDGE_SECRET": self.secret, "SERVER_SSL_ENABLED": "true",
                   "SERVER_SSL_KEY_STORE": "file:/tls/store.p12", "SERVER_SSL_KEY_STORE_PASSWORD": self.storepass},
                   extra=("-v", store + ":/tls/store.p12:ro"))
        self.start(GAME, GAME + ":offline", {"PRACTICE_DB_URL": "jdbc:postgresql://rollout-db/practice",
                   "PRACTICE_DB_USER": "game_writer", "PRACTICE_DB_PASSWORD": self.passwords["game_writer"],
                   "PRACTICE_CORE_ORIGIN": "https://ticketing-backend:8080", "PRACTICE_BRIDGE_SECRET": self.secret,
                   "JAVA_TOOL_OPTIONS": "-Djavax.net.ssl.trustStore=/tls/trust.jks -Djavax.net.ssl.trustStoreType=JKS"},
                   extra=("-v", trust + ":/tls/trust.jks:ro"))
        self.start(CAT, CAT + ":offline", {"CATALOG_DB_HOST": "rollout-db", "CATALOG_DB_USERNAME": "catalog_writer",
                   "CATALOG_DB_PASSWORD": self.passwords["catalog_writer"]}, network=self.catalog_network)
        self.edge(False)

    def edge(self, split):
        if "rollout-edge" in self.containers:
            docker("rm", "-f", "rollout-edge")
            self.containers.remove("rollout-edge")
        render = runpy.run_path("scripts/aws/demo/edge-config.py")["configuration"]
        config = render("offline.test", self.caddy, split_services=split)["caddyfile"]
        # Bind only loopback with an offline leaf, and keep direct core TLS throughout both writer phases.
        config = config.replace("offline.test {", "https://localhost:8443 {\n    tls /tls/cert /tls/key")
        config = config.replace("reverse_proxy ticketing-backend:", "reverse_proxy https://ticketing-backend:")
        path = self.dir / "Caddyfile"
        path.write_text(config)
        mounts = [flag for name, dest in (("Caddyfile", "/etc/caddy/Caddyfile"), ("cert", "/tls/cert"),
                                           ("key", "/tls/key")) for flag in ("-v", f"{self.dir / name}:{dest}:ro")]
        self.start("rollout-edge", self.caddy, {"SSL_CERT_FILE": "/tls/cert"},
                   extra=("-p", "127.0.0.1:18443:8443", *mounts), network="bridge")
        docker("network", "connect", self.network, "rollout-edge")
        docker("network", "connect", self.catalog_network, "rollout-edge")
        until(lambda: self.request("GET", "/api/external-concerts")[0] == 200)

    def request(self, method, path, data=None, token=None, headers=None):
        conn = http.client.HTTPSConnection("localhost", 18443, context=self.context, timeout=6)
        h = {"Content-Type": "application/json", **(headers or {})}
        if token:
            h["Authorization"] = "Bearer " + token
        try:
            conn.request(method, path, json.dumps(data) if data is not None else None, h)
            response = conn.getresponse()
            raw = response.read()
            body = json.loads(raw) if raw and "json" in response.getheader("Content-Type", "") else {}
            return response.status, body, dict((k.lower(), v) for k, v in response.getheaders())
        finally:
            conn.close()

    def close(self):
        if self.containers:
            docker("rm", "-f", "-v", *reversed(self.containers), check=False)
        docker("network", "rm", self.network, self.catalog_network, check=False)

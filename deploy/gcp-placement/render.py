"""Print one offline placement bundle. No credentials, subprocesses or network."""
import argparse
import json
from pathlib import Path
import runpy

ROOT = Path(__file__).resolve().parents[2]
ENVIRONMENTS = {"refs/heads/develop": ("test", 20), "refs/heads/main": ("production", 30)}
HOSTS = {"core": 10, "catalog": 11, "game": 12}


def bundle(ref, role, split):
    env, subnet = ENVIRONMENTS[ref]
    host = f"vr-{env}-{role}"
    base = f"/etc/virtual-room/{env}/{role}"
    domain = f"{env}.vr.internal"
    ip = f"10.{subnet}.0.{HOSTS[role]}"
    registry = f"asia-northeast3-docker.pkg.dev/igotticket-516502/vr-{env}"

    def image(name):
        return f"{registry}/{name}@sha256:${{{name.upper()}_SHA256:?release digest required}}"

    settings = {
        "SERVER_SSL_ENABLED": "true", "SERVER_SSL_KEY_STORE": "file:/tls/store.p12",
        "SERVER_SSL_KEY_STORE_TYPE": "PKCS12", "SERVER_PORT": "8080",
        "CORS_ALLOWED_ORIGINS": "https://${PUBLIC_HOST:?approved origin required}",
    }
    mounts = [base + "/store.p12:/tls/store.p12:ro"]
    if role == "game":
        settings.update(PRACTICE_CORE_ORIGIN=f"https://core.{domain}:8080",
                        JAVA_TOOL_OPTIONS="-Djavax.net.ssl.trustStore=/tls/trust.jks -Djavax.net.ssl.trustStoreType=JKS")
        mounts.append(base + "/trust.jks:/tls/trust.jks:ro")
    if role == "core":
        settings.update(PRACTICE_BRIDGE_ENABLED="true", CONCERT_AGGREGATOR_ENABLED="false",
                        SPRING_PROFILES_ACTIVE="production", SPRING_SQL_INIT_MODE="never",
                        SPRING_JPA_HIBERNATE_DDL_AUTO="validate", SPRING_FLYWAY_BASELINE_ON_MIGRATE="false")
    services = {role: {
        "image": image(role), "restart": "unless-stopped", "env_file": [base + "/runtime.env"],
        "environment": settings, "volumes": mounts, "ports": [f"{ip}:8080:8080"],
    }}
    result = {"host": host, "root": f"infra/gcp-placement/{env}",
              "runtime_identity": f"{host}@igotticket-516502.iam.gserviceaccount.com",
              "secret_resource": f"projects/igotticket-516502/secrets/{host}-runtime",
              "compose": {"name": host, "services": services}}
    if role == "core":
        pin = json.loads((ROOT / "deploy/aws-demo/image.json").read_text())["caddy_image"]
        render_edge = runpy.run_path(str(ROOT / "scripts/aws/demo/edge-config.py"))["configuration"]
        edge = render_edge("placeholder.invalid", pin, split_services=split)["caddyfile"]
        edge = edge.replace("placeholder.invalid {", "{$PUBLIC_HOST} {\n    tls /tls/public.crt /tls/public.key")
        if not split:
            edge = edge.replace("@private path ", "@private path /internal/practice /internal/practice/* ")
            edge = edge.replace("reverse_proxy ticketing-backend:", "reverse_proxy https://ticketing-backend:")
        edge = edge.replace("ticketing-backend:", f"core.{domain}:")
        edge = edge.replace("reverse_proxy external-concert-catalog:", f"reverse_proxy https://catalog.{domain}:")
        edge = edge.replace("reverse_proxy practice-game:", f"reverse_proxy https://game.{domain}:")
        result["caddyfile"] = edge.replace("ticketing-frontend:80", "frontend:80")
        services["core"]["networks"] = {"default": {"aliases": [f"core.{domain}"]}}
        services["frontend"] = {"image": image("frontend"), "restart": "unless-stopped"}
        services["edge"] = {
            "image": f"{registry}/{pin}", "restart": "unless-stopped", "ports": [f"{ip}:443:443"],
            "environment": {"PUBLIC_HOST": "${PUBLIC_HOST:?approved origin required}", "SSL_CERT_FILE": "/tls/ca.pem"},
            "volumes": [base + "/Caddyfile:/etc/caddy/Caddyfile:ro", base + "/edge-tls:/tls:ro"],
        }
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("ref", choices=ENVIRONMENTS)
    parser.add_argument("role", choices=HOSTS)
    parser.add_argument("--split", action="store_true", help="Select the fenced standalone writer routes")
    args = parser.parse_args()
    print(json.dumps(bundle(args.ref, args.role, args.split), indent=2))

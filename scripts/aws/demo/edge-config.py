"""Render the existing EC2 HTTPS edge without creating DNS, cloud resources or certificates."""
import argparse
import json
import os
from pathlib import Path
import re


def configuration(hostname, image, *, split_services=False):
    label = r'[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?'
    if len(hostname) > 253 or not re.fullmatch(label + r'(?:\.' + label + r')*\.[a-z]{2,63}', hostname):
        raise ValueError('public_dns_hostname_required')
    if not re.fullmatch(r'(?:docker.io/library/)?caddy@sha256:[a-f0-9]{64}', image):
        raise ValueError('official_caddy_digest_required')
    caddyfile = '''{
    admin off
    log {
        output discard
    }
}
HOSTNAME {
    @private path /actuator /actuator/* /metrics /metrics/*
    handle @private {
        respond 404
    }
    @api path /api /api/*
    handle @api {
        reverse_proxy ticketing-backend:8080 {
            flush_interval -1
        }
    }
    handle {
        reverse_proxy ticketing-frontend:80
    }
    header {
        -Server
        X-Content-Type-Options nosniff
        Referrer-Policy strict-origin-when-cross-origin
    }
    log {
        output discard
    }
}
'''.replace('HOSTNAME', hostname)
    if split_services:
        caddyfile = caddyfile.replace("@private path ", "@private path /internal/practice /internal/practice/* ")
        caddyfile = caddyfile.replace("reverse_proxy ticketing-backend:", "reverse_proxy https://ticketing-backend:")
        caddyfile = caddyfile.replace("    @api path", """    @catalog path /api/external-concerts
    handle @catalog {
        reverse_proxy external-concert-catalog:8080
    }
    @game path /api/practice/results /api/practice/records/me /api/practice/ranking
    handle @game {
        reverse_proxy practice-game:8080
    }
    @api path""")
    directory = '/opt/virtual_room/edge'
    compose = {'name': 'virtual_room_edge', 'services': {'edge': {
        'image': image, 'container_name': 'ticketing-edge', 'restart': 'unless-stopped',
        'ports': ['80:80', '443:443'], 'networks': ['app'], 'mem_limit': '128m', 'cpus': 0.5,
        'volumes': [directory + '/Caddyfile:/etc/caddy/Caddyfile:ro', directory + '/data:/data', directory + '/config:/config'],
        'logging': {'driver': 'none'}}},
        'networks': {'app': {'external': True, 'name': 'virtual_room_default'}}}
    return {'caddyfile': caddyfile, 'compose': compose}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--hostname', required=True)
    parser.add_argument('--image', required=True)
    parser.add_argument('--directory', type=Path, required=True)
    parser.add_argument('--split-services', action='store_true')
    args = parser.parse_args()
    rendered = configuration(args.hostname, args.image, split_services=args.split_services)
    os.umask(0o077)
    args.directory.mkdir(mode=0o700, parents=True, exist_ok=True)
    for name, value in [('Caddyfile', rendered['caddyfile']), ('compose.json', json.dumps(rendered['compose'], indent=2))]:
        fd = os.open(args.directory / name, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(fd, 'w') as output:
            output.write(value + '\n')
    print(json.dumps({'rendered': True, 'deployed': False, 'certificate_requested': False}))


if __name__ == '__main__':
    try:
        main()
    except Exception as error:
        print(json.dumps({'rendered': False, 'classification': str(error) if type(error) is ValueError else type(error).__name__}))
        raise SystemExit(1)

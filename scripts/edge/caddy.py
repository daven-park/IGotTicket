"""Render one validated Caddyfile from explicit deployment inputs, using only the stdlib."""
from pathlib import Path
import re
from string import Template

HERE = Path(__file__).resolve().parent
MAIN = Template((HERE / 'Caddyfile.template').read_text(encoding='utf-8'))
ROUTE = Template((HERE / 'route.template').read_text(encoding='utf-8'))
LABEL = r'[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?'
DNS_NAME = LABEL + r'(?:\.' + LABEL + r')*\.[a-z]{2,63}'
TLS_MODES = {
    'automatic': ('', ''),
    'manual': ('', '    tls /tls/public.crt /tls/public.key\n'),
    'tls-alpn': ('    auto_https disable_redirects\n',
                 '    tls {\n        issuer acme {\n            disable_http_challenge\n        }\n    }\n'),
}


def validate_upstreams(upstreams):
    if not isinstance(upstreams, dict) or set(upstreams) != {'core', 'catalog', 'game', 'frontend'}:
        raise ValueError('four_explicit_upstreams_required')
    for target in upstreams.values():
        match = re.fullmatch(r'(?:https?://)?([a-z0-9.-]+):([0-9]{1,5})', target) if isinstance(target, str) else None
        if (not match or len(match[1]) > 253 or not 1 <= int(match[2]) <= 65535
                or not all(re.fullmatch(LABEL, label) for label in match[1].split('.'))):
            raise ValueError('invalid_proxy_upstream')


def render_caddy(site_address, *, upstreams, split_services=False, tls_mode='automatic',
                 block_private_bridge=False):
    if (not isinstance(site_address, str) or len(site_address) > 253
            or site_address != '{$PUBLIC_HOST}' and not re.fullmatch(DNS_NAME, site_address)):
        raise ValueError('public_dns_hostname_required')
    validate_upstreams(upstreams)
    if not isinstance(tls_mode, str) or tls_mode not in TLS_MODES:
        raise ValueError('unknown_tls_mode')
    if not isinstance(split_services, bool) or not isinstance(block_private_bridge, bool):
        raise ValueError('boolean_route_switch_required')

    private = ['/actuator', '/actuator/*', '/metrics', '/metrics/*']
    if block_private_bridge or split_services:
        private = ['/internal/practice', '/internal/practice/*', *private]
    routes = ''
    if split_services:
        routes = ROUTE.substitute(NAME='catalog', PATHS='/api/external-concerts',
                                  UPSTREAM=upstreams['catalog'])
        routes += ROUTE.substitute(NAME='game',
            PATHS='/api/practice/results /api/practice/records/me /api/practice/ranking',
            UPSTREAM=upstreams['game'])
    auto_https, tls = TLS_MODES[tls_mode]
    return MAIN.substitute(SITE_ADDRESS=site_address, AUTO_HTTPS=auto_https, TLS=tls,
                           PRIVATE_PATHS=' '.join(private), SPLIT_ROUTES=routes,
                           CORE_UPSTREAM=upstreams['core'], FRONTEND_UPSTREAM=upstreams['frontend'])

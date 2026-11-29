"""Prepare the Terraform-owned test disk and start only data services and the edge."""
import argparse
import json
import os
from pathlib import Path
import re
import stat
import subprocess
import tempfile
import time


SOURCE = Path('/usr/local/lib/virtual-room-test')
APP = Path('/opt/virtual_room')
SECRET_KEYS = ('POSTGRES_PASSWORD', 'REDIS_PASSWORD', 'JWT_SECRET')


def command(args, *, timeout=30, check=True):
    return subprocess.run(args, check=check, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=timeout)


def prepare_disk(device):
    for _ in range(75):
        if device.is_block_device():
            break
        time.sleep(2)
    else:
        raise RuntimeError('test_volume_unavailable')
    if not re.fullmatch(r'nvme-Amazon_Elastic_Block_Store_vol[0-9a-f]{17}', device.name):
        raise RuntimeError('unexpected_test_device')
    target = str(device.resolve(strict=True))
    serial = device.name.rsplit('_', 1)[-1]
    identity = command(['lsblk', '-nr', '-o', 'SERIAL,TYPE', target]).stdout.decode().split()
    if identity != [serial, 'disk']:
        raise RuntimeError('unexpected_test_device_layout')
    probe = command(['blkid', '-p', '-s', 'TYPE', '-o', 'value', target], check=False)
    if probe.returncode == 0 and probe.stdout.strip() == b'ext4':
        return
    if (probe.returncode != 2 or probe.stderr
            or command(['wipefs', '--no-act', '--noheadings', '--output', 'TYPE', target]).stdout.strip()):
        raise RuntimeError('test_volume_format_unreviewed')
    command(['mkfs.ext4', '-q', '-L', 'vr-test-data', target], timeout=35)


def require_mount(path, device=None):
    if not path.is_mount() or path.is_symlink():
        raise RuntimeError('test_disk_not_mounted')
    if device is not None:
        source = command(['findmnt', '-nro', 'SOURCE', '--mountpoint', str(path)]).stdout.decode().strip()
        if Path(source).resolve(strict=True) != device.resolve(strict=True):
            raise RuntimeError('unexpected_mounted_test_device')


def validate_runtime(values):
    if (not isinstance(values, dict) or set(values) != set(SECRET_KEYS)
            or any(not isinstance(value, str) or not re.fullmatch(r'[A-Za-z0-9_-]{43,128}', value)
                   for value in values.values())
            or len(set(values.values())) != len(SECRET_KEYS)):
        raise ValueError('invalid_test_runtime_parameter')
    return values


def parameter(path):
    result = command(['aws', 'ssm', 'get-parameter', '--region', 'ap-northeast-2',
                      '--name', path, '--with-decryption', '--output', 'json', '--no-cli-pager'])
    value = json.loads(result.stdout)['Parameter']
    if value['Name'] != path or value['Type'] != 'SecureString':
        raise ValueError('unexpected_parameter_identity')
    return value['Value']


def private_file(path):
    status = path.lstat()
    if not stat.S_ISREG(status.st_mode) or status.st_uid != 0 or status.st_mode & 0o077:
        raise RuntimeError('unexpected_test_file_permissions')
    return path


def write_file(path, content):
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as stream:
        temporary = Path(stream.name)
        try:
            stream.write(content)
            stream.flush()
            os.fsync(stream.fileno())
            os.link(temporary, path)
        finally:
            temporary.unlink()


def configure_tls(chain_path, key_path, hostname):
    tls = APP / 'tls'
    if tls.is_symlink():
        raise RuntimeError('unexpected_test_tls_path')
    if not tls.exists():
        chain = parameter(chain_path).encode()
        key = parameter(key_path).encode()
        with tempfile.TemporaryDirectory(dir=APP) as temporary:
            stage = Path(temporary)
            candidate = stage / 'tls'
            candidate.mkdir(mode=0o700)
            (candidate / 'fullchain.pem').write_bytes(chain)
            (candidate / 'key.pem').write_bytes(key)
            validate_tls(candidate, hostname)
            candidate.rename(tls)
    validate_tls(tls, hostname)


def validate_tls(directory, hostname):
    cert = str(private_file(directory / 'fullchain.pem'))
    key = str(private_file(directory / 'key.pem'))
    # x509 processes inspection options in order and checkend can suppress checkhost output.
    command(['openssl', 'x509', '-in', cert, '-noout', '-checkend', '86400'])
    check = command(['openssl', 'x509', '-in', cert, '-noout', '-checkhost', hostname])
    if b' does match certificate' not in check.stdout:
        raise ValueError('test_certificate_hostname_mismatch')
    public = command(['openssl', 'x509', '-in', cert, '-noout', '-pubkey']).stdout
    if public != command(['openssl', 'pkey', '-in', key, '-passin', 'pass:', '-pubout']).stdout:
        raise ValueError('test_certificate_key_mismatch')


def configure_app(config):
    for folder in (APP / 'data', APP / 'data/postgres', APP / 'data/redis'):
        folder.mkdir(mode=0o700, exist_ok=True)
        if folder.is_symlink() or not folder.is_dir():
            raise RuntimeError('unexpected_test_data_path')
    for name in ('compose.test.yml', 'compose.edge.yml', 'Caddyfile'):
        content = (SOURCE / name).read_bytes()
        path = APP / name
        if not path.exists():
            write_file(path, content)
        if private_file(path).read_bytes() != content:
            raise RuntimeError('test_bootstrap_config_changed')
    env = APP / '.env'
    metadata = dict(config['image_values'], TEST_HOSTNAME=config['hostname'])
    config_lines = [f'{key}={value}' for key, value in metadata.items()]
    if not env.exists():
        values = validate_runtime(json.loads(parameter(config['parameters'][0])))
        lines = config_lines + [f'{key}={value}' for key, value in values.items()]
        write_file(env, ('\n'.join(lines) + '\n').encode())
    lines = private_file(env).read_text().splitlines()
    if lines[:len(config_lines)] != config_lines:
        raise RuntimeError('test_bootstrap_config_changed')
    validate_runtime(dict(line.split('=', 1) for line in lines[len(config_lines):]))


def bootstrap(config):
    require_mount(APP, Path(config['device']))
    configure_app(config)
    configure_tls(*config['parameters'][1:], config['hostname'])
    network = 'virtual_room_default'
    inspected = command(['docker', 'network', 'inspect', network], check=False)
    if inspected.returncode != 0:
        command(['docker', 'network', 'create', '--driver', 'bridge',
                 '--label', 'virtual-room.environment=ec2-test', network])
        inspected = command(['docker', 'network', 'inspect', network])
    definition, = json.loads(inspected.stdout)
    labels = definition.get('Labels') or {}
    if definition['Driver'] != 'bridge' or labels.get('virtual-room.environment') != 'ec2-test':
        raise RuntimeError('unexpected_test_bridge')
    compose = ['docker', 'compose', '--project-directory', str(APP), '--env-file', str(APP / '.env')]
    command(compose + ['-p', 'virtual_room', '-f', str(APP / 'compose.test.yml'),
                       'up', '-d', '--wait', '--wait-timeout', '90', 'postgres', 'redis'], timeout=180)
    command(compose + ['-p', 'virtual_room_test_edge', '-f', str(APP / 'compose.edge.yml'),
                       'up', '-d', '--wait', '--wait-timeout', '30'], timeout=90)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('operation', choices=('prepare-disk', 'bootstrap'))
    args = parser.parse_args()
    os.umask(0o077)
    config = json.loads((SOURCE / 'host.json').read_text())
    if args.operation == 'prepare-disk':
        prepare_disk(Path(config['device']))
    else:
        bootstrap(config)


if __name__ == '__main__':
    try:
        main()
    except Exception:
        # AWS CLI/Docker failure output can contain credential-bearing values.
        raise SystemExit('Virtual Room test host setup failed')

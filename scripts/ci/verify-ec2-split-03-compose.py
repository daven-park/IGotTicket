"""Check the rendered Compose model on the EC2-SPLIT-03 CI runner."""

import json
import sys


def validate(model):
    services = model['services']
    expected_images = {
        'backend': 'release-ci-backend:local',
        'frontend': 'release-ci-frontend:local',
        'postgres': 'postgres:16',
        'redis': 'redis:7',
    }
    if set(services) != set(expected_images):
        raise ValueError('unexpected compose services')
    for service, image in expected_images.items():
        if services[service].get('image') != image:
            raise ValueError(f'unexpected image for {service}')

    expected_backend_environment = {
        'SPRING_PROFILES_ACTIVE': 'production',
        'SPRING_JPA_HIBERNATE_DDL_AUTO': 'validate',
        'SPRING_SQL_INIT_MODE': 'never',
        'SPRING_FLYWAY_ENABLED': 'true',
        'SPRING_FLYWAY_BASELINE_ON_MIGRATE': 'false',
        'CONCERT_AGGREGATOR_ENABLED': 'false',
        'CORS_ALLOWED_ORIGINS': 'https://release-ci.invalid',
        'DB_HOST': 'postgres',
        'REDIS_HOST': 'redis',
    }
    environment = services['backend'].get('environment', {})
    for key, expected in expected_backend_environment.items():
        if environment.get(key) != expected:
            raise ValueError(f'unexpected backend setting {key}')

    for service, port in (('postgres', 5432), ('redis', 6379)):
        bindings = services[service].get('ports', [])
        if len(bindings) != 1 or any(
            bindings[0].get(key) != expected for key, expected in (
                ('host_ip', '127.0.0.1'), ('target', port), ('published', str(port)),
            )
        ):
            raise ValueError(f'unexpected port binding for {service}')


if __name__ == '__main__':
    try:
        validate(json.load(sys.stdin))
    except (json.JSONDecodeError, KeyError, TypeError):
        raise SystemExit('invalid rendered Compose model') from None
    except ValueError as error:
        raise SystemExit(str(error)) from None
    print('Synthetic Compose production profile, migration guards, collection OFF, CORS and private data ports passed')

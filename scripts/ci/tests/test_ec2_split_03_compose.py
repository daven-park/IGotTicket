import copy
from pathlib import Path
import runpy
import unittest


CHECKER = Path(__file__).resolve().parents[1] / 'verify-ec2-split-03-compose.py'
ORIGIN = 'https://release-ci.invalid'
ENVIRONMENT = {
    'SPRING_PROFILES_ACTIVE': 'production',
    'SPRING_JPA_HIBERNATE_DDL_AUTO': 'validate',
    'SPRING_SQL_INIT_MODE': 'never',
    'SPRING_FLYWAY_ENABLED': 'true',
    'SPRING_FLYWAY_BASELINE_ON_MIGRATE': 'false',
    'CONCERT_AGGREGATOR_ENABLED': 'false',
    'CORS_ALLOWED_ORIGINS': ORIGIN,
    'DB_HOST': 'postgres',
    'REDIS_HOST': 'redis',
}
COMPOSE = {'services': {
    'backend': {'image': 'release-ci-backend:local', 'environment': ENVIRONMENT},
    'frontend': {'image': 'release-ci-frontend:local'},
    'postgres': {'image': 'postgres:16', 'ports': [{'host_ip': '127.0.0.1', 'target': 5432, 'published': '5432'}]},
    'redis': {'image': 'redis:7', 'ports': [{'host_ip': '127.0.0.1', 'target': 6379, 'published': '6379'}]},
}}


class ReleaseComposeContract(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.validate = staticmethod(runpy.run_path(str(CHECKER))['validate'])

    def test_ec2_split_03_ci_02_accepts_synthetic_production_render(self):
        self.validate(COMPOSE)

    def test_ec2_split_03_ci_02_rejects_changed_or_missing_runtime_settings(self):
        for key in ENVIRONMENT:
            with self.subTest(key=key):
                mutated = copy.deepcopy(COMPOSE)
                mutated['services']['backend']['environment'].pop(key)
                with self.assertRaises(ValueError):
                    self.validate(mutated)
                mutated['services']['backend']['environment'][key] = 'wrong'
                with self.assertRaises(ValueError):
                    self.validate(mutated)

    def test_ec2_split_03_ci_02_rejects_unexpected_images_or_data_ports(self):
        for service, key, value in (
            ('backend', 'image', 'remote.invalid/backend:latest'),
            ('frontend', 'image', 'remote.invalid/frontend:latest'),
            ('postgres', 'image', 'remote.invalid/postgres:latest'),
            ('redis', 'ports', [{'host_ip': '0.0.0.0', 'target': 6379, 'published': '6379'}]),
            ('postgres', 'ports', []),
        ):
            with self.subTest(service=service, key=key):
                mutated = copy.deepcopy(COMPOSE)
                mutated['services'][service][key] = value
                with self.assertRaises(ValueError):
                    self.validate(mutated)

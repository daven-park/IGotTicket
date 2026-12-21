"""Offline controller checks for the approved promotion workflow."""
import json
from pathlib import Path
import tempfile
import types
import unittest
from unittest.mock import Mock, patch

import cicd
import deploy
from test_cicd import release, state


class Promotion(unittest.TestCase):
    def test_DEV_03_controller_requires_approval(self):
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory) / 'release.json'
            source.write_text(json.dumps(release()))
            args = types.SimpleNamespace(release=source, verify_now=True)
            with patch.object(cicd, 'controller_context'), patch.object(deploy, 'Backend') as factory, \
                    patch.object(deploy, 'get', return_value={'object': {'sha': release()['source_sha']}}), \
                    patch.object(cicd, 'deploy', return_value='VERIFIED') as rollout:
                backend = factory.return_value
                backend.load_state.return_value = state()
                backend.current_images.return_value = state()['verified']['images']
                backend.worker_count.return_value = 1
                for approved in [None, {}, dict(release(), run_id='99')]:
                    backend.promotion.return_value = approved
                    self.assertEqual(deploy.main(args), 'PROMOTION_REQUIRED')
                rollout.assert_not_called()
                backend.promotion.return_value = release()
                with patch.object(cicd, 'in_window', return_value=False):
                    self.assertEqual(deploy.main(args), 'VERIFIED')
                rollout.assert_called_once()
                self.assertFalse(rollout.call_args.kwargs['verify_now'])
                with patch.object(cicd, 'in_window', return_value=True):
                    deploy.main(args)
                self.assertTrue(rollout.call_args.kwargs['verify_now'])

    def test_DEV_03_read_only_approval(self):
        rules = cicd.rbac_manifest()['items'][0]['rules']
        self.assertEqual([rule['verbs'] for rule in rules if 'gke-promotion' in rule['resourceNames']], [['get']])
        backend = deploy.Backend()
        for record in (None, {}, {'data': {'approved': 'broken'}}, {'data': {'approved': '{}'}}):
            backend.call = Mock(return_value=record)
            self.assertIsNone(backend.promotion())
        backend.call = Mock(return_value={'data': {'approved': json.dumps(release())}})
        self.assertEqual(backend.promotion(), release())
        backend.call.assert_called_once_with('get', 'configmap', 'gke-promotion', '--ignore-not-found',
                                             '-o', 'json', allow_missing=True)

    def test_DEV_04_revoke_before_patch(self):
        backend = deploy.Backend()
        backend.expected_release = release()
        backend.promotion = Mock(return_value=None)
        backend.call = Mock()
        with self.assertRaisesRegex(ValueError, 'promotion_revoked'):
            backend.patch_images(release()['images'], release()['source_sha'])
        backend.call.assert_not_called()

    def test_DEV_04_cancel_before_migration(self):
        from test_cicd import Backend, db_approval, db_release, datetime, timezone
        backend = Backend(approval=db_approval())
        backend.patch_images = Mock(side_effect=cicd.PromotionRevoked('promotion_revoked'))
        now = datetime(2026, 12, 7, 1, tzinfo=timezone.utc)
        self.assertEqual(cicd.deploy(db_release(), state(), now, 1, backend), 'PROMOTION_REQUIRED')
        self.assertEqual(backend.writes[-1], state())
        backend.patch_images.assert_called_once()

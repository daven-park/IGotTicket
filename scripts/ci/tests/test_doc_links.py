import importlib.util
from pathlib import Path
import unittest

spec = importlib.util.spec_from_file_location('links', Path(__file__).parents[1] / 'check-doc-links.py')
links = importlib.util.module_from_spec(spec)
spec.loader.exec_module(links)


class DocumentLinks(unittest.TestCase):
    def test_relative_and_anchor(self):
        self.assertEqual(links.check({'docs/a.md': '[b](../b.md#section)', 'b.md': ''}), (1, []))

    def test_untracked_target_fails(self):
        self.assertEqual(len(links.check({'a.md': '[missing](local-only.md)'})[1]), 1)

    def test_external_and_example_ignored(self):
        self.assertEqual(links.check({'a.md': '[web](https://example.com)\n```md\n[x](missing)\n```'}), (0, []))

    def test_tracked_directory(self):
        self.assertEqual(links.check({'a.md': '[d](docs/)', 'docs/b.md': ''}), (1, []))

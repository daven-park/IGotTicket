import importlib.util
from pathlib import Path
import unittest

s=importlib.util.spec_from_file_location('jfr_probe',Path(__file__).parents[1]/'check-phase7-jfr-repository.py')
p=importlib.util.module_from_spec(s);s.loader.exec_module(p)


class ConfigurationFormatTests(unittest.TestCase):
    def test_jdk21_abbreviated_label_and_bounded_units_without_raw_text(self):
        for text in ('Max. chunk size: 1.0 MB','Max chunk size: 1.0 MB','maxchunksize=1.0 MB'):
            self.assertEqual(p.chunk_configuration('123:\n'+text+'\n'),'1.0 MB')
        self.assertEqual(p.chunk_configuration('Max. chunk size: 12.0 MB\n'),'12.0 MB')
        for text in ('PRIVATE-CANARY','Max. chunk size: PRIVATE-CANARY',
                     'Max. chunk size: 1.0 MB PRIVATE-CANARY','Max. chunk size: -1 MB'):
            self.assertIsNone(p.chunk_configuration(text))

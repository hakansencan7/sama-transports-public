from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
import unittest


spec = spec_from_file_location('public_tree', Path(__file__).resolve().parents[1] / 'tools/check_public_tree.py')
guard = module_from_spec(spec)
spec.loader.exec_module(guard)


class PublicTreeTests(unittest.TestCase):
    def test_real_website_assets_and_public_datasets_are_allowed(self):
        for name in ('index.html', '.nojekyll', 'assets/photo.webp',
                     'services/rail-freight.html', 'knowledge/equipment/catalog.json',
                     'knowledge/atlas/data/roads.json.gz', 'knowledge/downloads/atlas.pdf'):
            with self.subTest(name=name):
                self.assertIsNone(guard.path_error(name))

    def test_server_files_cannot_return_under_root_or_public_folders(self):
        for name in ('sevkiyat.db', 'client_secret.json', 'sama_auth.conf', 'sama_backup.log',
                     'public_html/sevkiyat.db', 'sama-track-hetzner/data/auth.db',
                     'sama_backups/backup.zip', 'assets/backup.db', 'knowledge/.env',
                     'assets/client_secret.json', 'knowledge/backups/file.json',
                     'assets/runtime.py', 'knowledge/backup.tar.gz', '../index.html'):
            with self.subTest(name=name):
                self.assertIsNotNone(guard.path_error(name))

    def test_mislabeled_database_or_credentials_fail_without_exposing_values(self):
        self.assertEqual(guard.content_error(b'SQLite format 3\x00private'), 'database content')
        secret = b'{"client_' + b'secret":"' + b'not-a-real-value' + b'"}'
        self.assertEqual(guard.content_error(secret), 'credential marker')
        self.assertIsNone(guard.content_error(b'{"name":"Public equipment catalogue"}'))


if __name__ == '__main__':
    unittest.main()

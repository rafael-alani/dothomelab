import importlib.util
import json
from pathlib import Path
import subprocess
import tarfile
import tempfile
import unittest

SPEC = importlib.util.spec_from_file_location('export_inputs', Path(__file__).with_name('export-inputs.py'))
EXPORT = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(EXPORT)


class ExportInputsTest(unittest.TestCase):
    def test_reads_commit_not_dirty_or_ignored_configuration(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp)
            subprocess.run(['git', 'init', '-q', tmp], check=True)
            for name in EXPORT.FILES | {'src/main/java/Main.java', 'src/main/resources/application.yml'}:
                path = repo / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text('committed ' + name)
            subprocess.run(['git', '-C', tmp, 'add', '.'], check=True)
            subprocess.run(['git', '-C', tmp, '-c', 'user.name=Fixture', '-c', 'user.email=fixture@example.invalid',
                            'commit', '-qm', 'fixture'], check=True)
            commit = EXPORT.git(repo, 'rev-parse', 'HEAD').decode().strip()
            build = EXPORT.sha((repo / 'build.gradle.kts').read_bytes())
            (repo / 'src/main/java/Main.java').write_text('dirty source')
            (repo / '.env').write_text('ignored credential fixture')
            files = EXPORT.source_files(repo, commit, build)
            self.assertEqual(files['core-source/src/main/java/Main.java'][0], b'committed src/main/java/Main.java')
            self.assertNotIn('core-source/src/main/resources/application.yml', files)
            self.assertNotIn('core-source/.env', files)
            with self.assertRaisesRegex(ValueError, 'contract changed'):
                EXPORT.source_files(repo, commit, '0' * 64)

    def test_private_input_checksum_and_duplicate_protection(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            folder = root / 'nl.tudelft.labrador/library/1/hash'
            folder.mkdir(parents=True)
            path = folder / 'library-1-plain.jar'
            path.write_bytes(b'jar fixture')
            spec = {('library', '1'): {'plain.jar': EXPORT.sha(path.read_bytes())}}
            self.assertEqual(len(EXPORT.private_files(root, spec)), 1)
            path.write_bytes(b'changed')
            with self.assertRaisesRegex(ValueError, 'checksum mismatch'):
                EXPORT.private_files(root, spec)
            path.write_bytes(b'jar fixture')
            duplicate = folder.parent / 'other'
            duplicate.mkdir()
            (duplicate / path.name).write_bytes(path.read_bytes())
            with self.assertRaisesRegex(ValueError, 'one regular'):
                EXPORT.private_files(root, spec)

    def test_archive_has_hashed_regular_files_and_refuses_replacement(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'inputs.tar'
            files = {'core-source/build.gradle.kts': (b'build fixture', 0o644)}
            EXPORT.write_bundle(path, files)
            before = path.read_bytes()
            with tarfile.open(path) as archive:
                self.assertTrue(all(m.isfile() and m.uid == 0 for m in archive.getmembers()))
                manifest = json.load(archive.extractfile('input-manifest.json'))
                self.assertEqual(manifest['coreSource']['build.gradle.kts'], EXPORT.sha(b'build fixture'))
            with self.assertRaises(FileExistsError):
                EXPORT.write_bundle(path, files)
            self.assertEqual(path.read_bytes(), before)
            with self.assertRaisesRegex(ValueError, 'Unsafe'):
                EXPORT.write_bundle(Path(tmp) / 'bad.tar', {**files, '../outside': (b'x', 0o644)})


if __name__ == '__main__':
    unittest.main()

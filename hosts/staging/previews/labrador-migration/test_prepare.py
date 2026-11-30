import hashlib
import importlib.util
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

spec = importlib.util.spec_from_file_location('migration_prepare', Path(__file__).with_name('prepare.py'))
prepare = importlib.util.module_from_spec(spec)
spec.loader.exec_module(prepare)


class MigrationRecipeTests(unittest.TestCase):
    def fixture(self, root):
        root = root.resolve()
        artifacts, source, preview = root / 'artifacts', root / 'preview/source', root / 'preview'
        (artifacts / 'skills-source').mkdir(parents=True)
        (artifacts / 'skills-source/build.gradle.kts').write_text('skills build')
        (source / 'src/main/java').mkdir(parents=True)
        (source / 'build.gradle.kts').write_text('core build')
        (source / 'src/main/java/Current.java').write_text('class Current {}')
        digest = lambda text: hashlib.sha256(text.encode()).hexdigest()
        manifest = {'dependencies': {'core': [], 'skills': []}, 'coreSource': {}, 'skillsSha': 'b' * 40,
                    'skillsSource': {'build.gradle.kts': digest('skills build')},
                    'coreBuildContracts': [digest('core build')], 'skillsBuildContracts': [digest('skills build')],
                    'sourceShas': {'labracore': 'c' * 40, 'skills': 'b' * 40, 'librador': 'd' * 40},
                    'libraryArtifacts': {'librador': {'version': 'migration-SNAPSHOT', 'sha256': 'e' * 64}}}
        (artifacts / 'manifest.json').write_text(json.dumps(manifest))
        env = {'BRANCHLINE_SOURCE': str(source), 'BRANCHLINE_PREVIEW_DIR': str(preview),
               'BRANCHLINE_SHA': 'a' * 40, 'LABRADOR_ARTIFACTS': str(artifacts),
               'BRANCHLINE_PORT': '12900', 'LABRADOR_NODE_IMAGE': 'node@sha256:' + 'f' * 64}
        return artifacts, source, preview, manifest, env

    def test_selected_core_and_pinned_skills_are_distinct_verified_inputs(self):
        with tempfile.TemporaryDirectory() as tmp:
            artifacts, source, preview, manifest, env = self.fixture(Path(tmp))
            def build(received, *, core_source, manifest):
                self.assertEqual(core_source, source)
                self.assertEqual(Path(received['BRANCHLINE_SOURCE']), preview / 'skills-source')
                self.assertEqual((preview / 'skills-source/build.gradle.kts').read_text(), 'skills build')
                self.assertIn('src/main/java/Current.java', manifest['coreSource'])
                (preview / 'build-provenance.json').write_text('{}')
                (preview / 'compose.override.yaml').write_text('services: {}\n')
            with patch.object(prepare.labrador, 'prepare', side_effect=build):
                prepare.prepare(env)
            saved = json.loads((preview / 'build-provenance.json').read_text())
            self.assertEqual(saved['coreSha'], 'a' * 40)
            self.assertEqual(saved['skillsSha'], 'b' * 40)
            self.assertEqual(saved['sourceShas'], {**manifest['sourceShas'], 'labracore': 'a' * 40})
            self.assertEqual(saved['libraryArtifacts'], manifest['libraryArtifacts'])
            overlay = (preview / 'compose.ingress.yaml').read_text()
            self.assertIn('internal: true', overlay)
            self.assertIn('skills:\n    ports: !override []\n    networks: [default]', overlay)
            self.assertIn('networks: [default, ingress]', overlay)
            self.assertIn('127.0.0.1:12900:8080', overlay)
            self.assertEqual((preview / 'ingress/ingress.mjs').read_bytes(), prepare.HERE.joinpath('ingress.mjs').read_bytes())
            self.assertEqual(json.loads((artifacts / 'manifest.json').read_text()), manifest)

    def test_changed_dependencies_fail_before_building(self):
        with tempfile.TemporaryDirectory() as tmp:
            _, source, _, _, env = self.fixture(Path(tmp))
            (source / 'build.gradle.kts').write_text('unreviewed dependency')
            with patch.object(prepare.labrador, 'prepare') as build:
                with self.assertRaisesRegex(ValueError, 'matching reviewed'):
                    prepare.prepare(env)
                build.assert_not_called()

    def test_readonly_fixture_source_is_readable_by_mysql_under_private_umask(self):
        with tempfile.TemporaryDirectory() as tmp:
            artifacts, _, preview, manifest, env = self.fixture(Path(tmp))
            name = 'end_to_end/src/test/resources/mysql/0_before_start/init.sql'
            fixture = artifacts / 'skills-source' / name
            fixture.parent.mkdir(parents=True)
            fixture.write_text('CREATE DATABASE fixture;')
            manifest['skillsSource'][name] = prepare.labrador.digest(fixture)
            (artifacts / 'manifest.json').write_text(json.dumps(manifest))
            (preview / 'mysql').mkdir(mode=0o700)
            private_env = preview / 'runtime.env'
            private_env.write_text('scoped runtime configuration')
            private_env.chmod(0o600)
            def build(*_args, **_kwargs):
                (preview / 'build-provenance.json').write_text('{}')
                (preview / 'compose.override.yaml').write_text('services: {}\n')
            previous_umask = os.umask(0o077)
            try:
                with patch.object(prepare.labrador, 'prepare', side_effect=build):
                    prepare.prepare(env)
            finally:
                os.umask(previous_umask)
            source = preview / 'skills-source'
            self.assertEqual(source.stat().st_mode & 0o777, 0o755)
            for copied in source.rglob('*'):
                self.assertEqual(copied.stat().st_mode & 0o777, 0o755 if copied.is_dir() else 0o644)
            self.assertEqual((preview / 'mysql').stat().st_mode & 0o777, 0o700)
            self.assertEqual(private_env.stat().st_mode & 0o777, 0o600)
            self.assertEqual((preview / 'ingress').stat().st_mode & 0o777, 0o755)
            self.assertEqual((preview / 'ingress/ingress.mjs').stat().st_mode & 0o777, 0o644)

    def test_pinned_source_tampering_and_path_escape_are_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            artifacts, _, _, manifest, env = self.fixture(Path(tmp))
            (artifacts / 'skills-source/build.gradle.kts').write_text('changed')
            with self.assertRaisesRegex(ValueError, 'checksum mismatch'):
                prepare.prepare(env)
            manifest['skillsSource'] = {'../secret': 'hash'}
            (artifacts / 'manifest.json').write_text(json.dumps(manifest))
            with self.assertRaisesRegex(ValueError, 'Unsafe'):
                prepare.prepare(env)


if __name__ == '__main__':
    unittest.main()

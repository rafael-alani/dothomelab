import importlib.util
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import zipfile

spec = importlib.util.spec_from_file_location('prepare', Path(__file__).with_name('prepare.py'))
prepare = importlib.util.module_from_spec(spec)
spec.loader.exec_module(prepare)


class RecipeTests(unittest.TestCase):
    def test_manifest_preserves_long_dependency_classpath(self):
        names = ['a' * 64 + '-spring-core.jar', 'b' * 64 + '-spring-context.jar']
        data = prepare.manifest_bytes('example.Main', names)
        self.assertTrue(all(len(line) <= 70 for line in data.split(b'\r\n')))
        unfolded = data.replace(b'\r\n ', b'').decode()
        self.assertIn('Class-Path: ' + ' '.join('lib/' + name for name in names), unfolded)
        self.assertTrue(data.endswith(b'\r\n\r\n'))

    def test_package_contains_current_classes_without_old_manifest(self):
        with tempfile.TemporaryDirectory() as temporary:
            output = Path(temporary)
            (output / 'classes/META-INF').mkdir(parents=True)
            (output / 'classes/META-INF/MANIFEST.MF').write_text('old')
            (output / 'classes/Current.class').write_bytes(b'current')
            (output / 'classes/example/security').mkdir(parents=True)
            (output / 'classes/example/security/Config.class').write_bytes(b'config')
            prepare.package_app(output, 'example.Main', ['one.jar'])
            with zipfile.ZipFile(output / 'context/build/libs/application.jar') as archive:
                self.assertEqual(archive.read('Current.class'), b'current')
                self.assertEqual(archive.namelist().count('META-INF/MANIFEST.MF'), 1)
                self.assertIn('example/', archive.namelist())
                self.assertIn('example/security/', archive.namelist())
                self.assertIn(b'Main-Class: example.Main', archive.read('META-INF/MANIFEST.MF'))

    def test_recipe_refuses_unrecognized_upstream_startup(self):
        with self.assertRaises(ValueError):
            prepare.change('CMD another-launcher', r'^RUN git clone .*$', 'COPY artifact')

    def test_frontend_preserves_application_static_resources(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            (root / 'source/frontend').mkdir(parents=True)
            (root / 'source/frontend/package-lock.json').write_text('{"packages":{}}')
            output = root / 'output'
            (output / 'classes/static/font').mkdir(parents=True)
            (output / 'classes/static/font/roboto.ttf').write_bytes(b'font')
            def build(_image, mounts, command, **_):
                if command[0] == 'sh':
                    (output / 'frontend-assets/app.js').write_text('compiled')
            with patch.object(prepare, 'builder', side_effect=build):
                prepare.frontend(root / 'source', output, 'node')
            self.assertEqual((output / 'classes/static/font/roboto.ttf').read_bytes(), b'font')
            self.assertEqual((output / 'classes/static/app.js').read_text(), 'compiled')

    def test_core_build_uses_only_manifest_sources(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            source = root / 'source'
            java = source / 'src/main/java'
            java.mkdir(parents=True)
            (java / 'Main.java').write_text('class Main {}')
            (java / '._Main.java').write_bytes(b'archive metadata')
            (source / 'build.gradle.kts').write_text('version = "1"')
            artifact_manifest = {'coreSource': {'src/main/java/Main.java': 'hash'},
                                 'dependencies': {'core': []}}
            with patch.object(prepare, 'builder'):
                prepare.compile_app(source, root / 'output', root, 'core', artifact_manifest, 'jdk')
            args = (root / 'output/sources.txt').read_text()
            self.assertIn('/source/src/main/java/Main.java', args)
            self.assertNotIn('._Main.java', args)

    def test_override_replaces_published_ports_and_preserves_data(self):
        text = prepare.overlay(Path('/previews/one'), Path('/previews/one/source'),
                               19000, '192.168.0.114', 'branchline-skills:one', '2g', 2)
        self.assertEqual(text.count('ports: !override'), 3)
        self.assertIn('192.168.0.114:19000:8084', text)
        self.assertIn('/previews/one/mysql:/var/lib/mysql', text)
        self.assertIn('/preview-state', text)
        self.assertIn('/previews/one/core-seed:/initdb.d:ro', text)
        self.assertIn('--lower-case-table-names=1', text)
        self.assertNotIn('SPRING_JPA_HIBERNATE_DDL_AUTO', text)
        self.assertEqual(text.count('cap_drop: [ALL]'), 3)
        self.assertIn('/home/gradle/.gradle:size=16m', text)

    def test_resolved_runtime_excludes_compile_only_dependencies(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            (root / 'src/main/java').mkdir(parents=True)
            (root / 'src/main/java/Main.java').write_text('class Main {}')
            (root / 'build.gradle.kts').write_text('version = "1"')
            (root / 'dependencies/core').mkdir(parents=True)
            dependencies = [
                {'name': 'processor.jar', 'configurations': ['annotationProcessor', 'compileClasspath']},
                {'name': 'runtime.jar', 'configurations': ['runtimeClasspath']},
                {'name': 'legacy.jar'},
            ]
            for entry in dependencies:
                (root / 'dependencies/core' / entry['name']).write_bytes(b'jar')
            manifest = {'coreSource': {'src/main/java/Main.java': 'hash'},
                        'dependencies': {'core': dependencies}}
            with patch.object(prepare, 'builder') as builder:
                runtime = prepare.compile_app(root, root / 'output', root, 'core', manifest, 'jdk',
                                              builder_options={'cpus': 1, 'memory': '1280m'}, javac_heap='768m')
            self.assertEqual(runtime, ['runtime.jar', 'legacy.jar'])
            self.assertIn('processor.jar', builder.call_args.args[2][-4])
            self.assertIn('-J-Xmx768m', builder.call_args.args[2])
            self.assertEqual(builder.call_args.kwargs, {'cpus': 1, 'memory': '1280m'})

    def test_builders_are_owned_and_removed_even_when_compilation_fails(self):
        with patch.dict(prepare.os.environ, {'BRANCHLINE_PREVIEW_ID': '123456789a-12345678'}), \
             patch.object(prepare, 'run', side_effect=RuntimeError('compile failed')) as run, \
             patch.object(prepare.subprocess, 'run') as stop:
            with self.assertRaisesRegex(RuntimeError, 'compile failed'):
                prepare.builder('fixture-image', [], ['false'])
            args = run.call_args.args
            self.assertIn('io.branchline.preview=123456789a-12345678', args)
            self.assertIn('--rm', args)
            self.assertEqual(stop.call_args.args[0][:4], ['docker', 'stop', '--time', '1'])
            self.assertFalse(prepare.BUILDERS)

    def test_explicit_builder_bounds_reach_docker(self):
        with patch.object(prepare, 'run') as run, patch.object(prepare.subprocess, 'run'):
            prepare.builder('jdk', [], ['javac'], identity='vm116-fixture', cpus=1,
                            memory='1280m', memory_swap='1280m',
                            environment={'JAVA_TOOL_OPTIONS': '-XX:ActiveProcessorCount=1'})
        command = run.call_args.args
        for value in ('--cpus=1', '--memory=1280m', '--memory-swap=1280m',
                      'JAVA_TOOL_OPTIONS=-XX:ActiveProcessorCount=1'):
            self.assertIn(value, command)

    def test_schema_validation_preservation_is_opt_in(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            source = root / 'source'
            (source / 'docker/labracore').mkdir(parents=True)
            (source / 'end_to_end').mkdir()
            (source / 'end_to_end/compose.yml').write_text('services: {}\n')
            (source / 'build.gradle.kts').write_text('version = "1"\n')
            (source / 'docker/labracore/Dockerfile').write_text('FROM old\nRUN git clone remote\nRUN apt update && apt install mysql-client -y\n')
            (source / 'docker/labracore/application.yaml').write_text('core-validation: unchanged\n')
            (source / 'docker/Dockerfile').write_text('FROM old\nCOPY build/libs/*.jar /var/www/skills/skills.jar\nCMD for sqlfile in /initdb.d/*; do mysql -h database -u root < "$sqlfile"; done\n')
            original = 'spring:\n  jpa:\n    hibernate:\n      ddl-auto: validate\n'
            (source / 'docker/application.yaml').write_text(original)
            manifest = {'coreSha': 'fixture', 'skillsBuildContracts': [prepare.digest(source / 'build.gradle.kts')]}
            (root / 'manifest.json').write_text(json.dumps(manifest))
            def package(output, *_):
                (output / 'context').mkdir(parents=True, exist_ok=True)
            for preserve in (False, True):
                directory = root / str(preserve)
                env = {'BRANCHLINE_SOURCE': str(source), 'BRANCHLINE_PREVIEW_DIR': str(directory),
                       'LABRADOR_ARTIFACTS': str(root), 'BRANCHLINE_PREVIEW_ID': 'fixture',
                       'BRANCHLINE_SHA': 'source', 'BRANCHLINE_PORT': '18084'}
                with patch.object(prepare, 'run'), patch.object(prepare, 'compile_app', return_value=[]), \
                     patch.object(prepare, 'package_app', side_effect=package), patch.object(prepare, 'frontend'), \
                     patch.object(prepare.subprocess, 'check_output', return_value='image-id'):
                    prepare.prepare(env, manifest=manifest, prepare_runtime=False,
                                    preserve_schema_validation=preserve)
                expected = original if preserve else original.replace('validate', 'none')
                self.assertEqual((directory / 'build-skills/context/docker/application.yaml').read_text(), expected)
                self.assertEqual((source / 'docker/application.yaml').read_text(), original)

    def test_preview_seed_preserves_upstream_fixtures_and_source(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            source = root / 'source'
            upstream = source / 'end_to_end/src/test/resources/mysql/1_after_labracore'
            upstream.mkdir(parents=True)
            fixtures = {'00_users.sql': b'users\n', '01_courses.sql': b'courses\n'}
            for name, data in fixtures.items():
                (upstream / name).write_bytes(data)
            prepare.preview_seed(source, root / 'preview')
            seed = root / 'preview/core-seed'
            self.assertEqual({p.name: p.read_bytes() for p in upstream.iterdir()}, fixtures)
            for name, data in fixtures.items():
                self.assertEqual((seed / name).read_bytes(), data)
            self.assertEqual(sorted(p.name for p in seed.iterdir()),
                             ['00_users.sql', '01_courses.sql', '99_preview_admin.sql'])
            self.assertEqual((seed / '99_preview_admin.sql').read_text(), prepare.ADMIN_FIXTURE)


if __name__ == '__main__':
    unittest.main()

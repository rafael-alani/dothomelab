import copy
import gzip
import hashlib
import importlib.util
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tarfile
import tempfile
import time
import unittest
from unittest.mock import patch
import zlib


spec = importlib.util.spec_from_file_location('image_cleanup', Path(__file__).with_name('archive-unused-images.py'))
cleanup = importlib.util.module_from_spec(spec)
spec.loader.exec_module(cleanup)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def tar_bytes(members):
    target = io.BytesIO()
    with tarfile.open(fileobj=target, mode='w') as archive:
        for name, data in members:
            member = tarfile.TarInfo(name)
            if isinstance(data, tarfile.TarInfo):
                archive.addfile(data)
            else:
                member.size = len(data)
                archive.addfile(member, io.BytesIO(data))
    return target.getvalue()


def fixture(oci=False, replacement=None, truncate=False, trailing=False, large=False):
    layer = tar_bytes([('payload', b'a' * (3 * 2**20 + 17) if large else b'original data')])
    layers = ['sha256:' + sha(layer)]
    config = json.dumps({'architecture': 'amd64', 'os': 'linux', 'rootfs': {'type': 'layers', 'diff_ids': layers}}, sort_keys=True).encode()
    identifier = sha(config)
    expected = {'id': 'sha256:' + identifier, 'tags': ['example/review:old'], 'digests': [], 'layers': layers}
    stored_layer = layer if replacement is None else replacement
    if oci:
        stored_layer = gzip.compress(stored_layer, mtime=0)
        if truncate:
            stored_layer = stored_layer[:-5]
        if trailing:
            stored_layer += b'extra data'
        config_name = 'blobs/sha256/' + identifier
        layer_name = 'blobs/sha256/' + sha(stored_layer)
    else:
        config_name = identifier + '.json'
        layer_name = 'layers/0/layer.tar'
    members = [(config_name, config), (layer_name, stored_layer)]
    if oci:
        # A self-consistent OCI manifest is insufficient unless the expanded
        # blob also matches the trusted image config's diff_id.
        manifest = json.dumps({'schemaVersion': 2, 'config': {'digest': 'sha256:' + identifier},
                               'layers': [{'digest': 'sha256:' + sha(stored_layer)}]}).encode()
        members.append(('blobs/sha256/' + sha(manifest), manifest))
    members.append(('manifest.json', json.dumps([{'Config': config_name, 'RepoTags': expected['tags'], 'Layers': [layer_name]}]).encode()))
    return expected, members


def index_fixture(*, nested=False, shared=False, fault=None):
    image, original = fixture(oci=True, replacement=b'forged' if fault == 'layer' else None)
    members = original[:2]

    def blob(value, media):
        raw = json.dumps(value, separators=(',', ':')).encode()
        members.append(('blobs/sha256/' + sha(raw), raw))
        return {'mediaType': media, 'digest': 'sha256:' + sha(raw), 'size': len(raw)}

    config = {'mediaType': cleanup.OCI_CONFIG, 'digest': image['id'], 'size': len(original[0][1])}
    layer = {'mediaType': 'application/vnd.oci.image.layer.v1.tar+gzip',
             'digest': 'sha256:' + sha(original[1][1]), 'size': len(original[1][1])}
    if fault == 'config-size':
        config['size'] += 1
    if fault == 'layer-size':
        layer['size'] += 1
    runtime = blob({'schemaVersion': 2, 'mediaType': cleanup.OCI_MANIFEST,
                    'config': config, 'layers': [layer]}, cleanup.OCI_MANIFEST)
    runtime['platform'] = {'architecture': 'amd64', 'os': 'linux'}
    empty = blob({}, cleanup.OCI_EMPTY)
    empty['data'] = 'e30=' if fault != 'inline-data' else 'e10='
    statement = blob({'_type': 'fixture'}, 'application/vnd.in-toto+json')
    subject = {key: value for key, value in runtime.items() if key != 'platform'}
    if fault == 'subject':
        subject = blob({'schemaVersion': 2, 'mediaType': cleanup.OCI_MANIFEST,
                        'config': config, 'layers': [], 'annotations': {'fixture': 'unrelated'}}, cleanup.OCI_MANIFEST)
    roots = []
    for number in range(2 if shared else 1):
        artifact = {'schemaVersion': 2, 'mediaType': cleanup.OCI_MANIFEST,
                    'artifactType': cleanup.OCI_ATTESTATION, 'config': empty,
                    'layers': [statement], 'subject': subject, 'annotations': {'fixture': str(number)}}
        attestation = blob(artifact, cleanup.OCI_MANIFEST)
        attestation['platform'] = {'architecture': 'unknown', 'os': 'unknown'}
        attestation['annotations'] = {'vnd.docker.reference.type': 'attestation-manifest',
                                     'vnd.docker.reference.digest': subject['digest']}
        children = [runtime, attestation]
        if fault == 'attestation-only':
            children = [attestation]
        if fault == 'ambiguous':
            another = json.loads(original[0][1])
            another['created'] = 'different config, same filesystem'
            other_config = blob(another, cleanup.OCI_CONFIG)
            children.append(blob({'schemaVersion': 2, 'mediaType': cleanup.OCI_MANIFEST,
                                  'config': other_config, 'layers': [layer]}, cleanup.OCI_MANIFEST))
        root = blob({'schemaVersion': 2, 'mediaType': cleanup.OCI_INDEX, 'manifests': children}, cleanup.OCI_INDEX)
        if nested:
            root = blob({'schemaVersion': 2, 'mediaType': cleanup.OCI_INDEX, 'manifests': [root]}, cleanup.OCI_INDEX)
        roots.append(root)
    selected = [{**image, 'id': root['digest']} for root in roots]
    top = {'schemaVersion': 2, 'mediaType': cleanup.OCI_INDEX, 'manifests': roots}
    if fault == 'top-missing':
        top['manifests'] = []
    if fault == 'top-unexpected':
        top['manifests'] = roots + [attestation]
    members.append(('index.json', json.dumps(top).encode()))
    members.append(original[-1])
    if fault in ('missing-attestation', 'missing-config', 'missing-layer'):
        missing = {'missing-attestation': statement['digest'], 'missing-config': empty['digest'],
                   'missing-layer': layer['digest']}[fault]
        members = [(name, raw) for name, raw in members if name != 'blobs/sha256/' + missing[7:]]
    # Different selected indexes may legitimately share their runtime/config.
    return selected, list(dict(members).items())


class ImageIndexTests(unittest.TestCase):
    def verify(self, **options):
        images, members = index_fixture(**options)
        return cleanup.verify_tar(io.BytesIO(tar_bytes(members)), images)

    def test_selected_index_and_full_attestation_graph_are_verified(self):
        self.assertEqual(self.verify()['images'], 1)

    def test_nested_index_is_followed_and_shared_configs_keep_selected_id_count(self):
        self.assertEqual(self.verify(nested=True, shared=True)['images'], 2)

    def test_direct_manifest_identity_remains_exact(self):
        images, members = index_fixture()
        blobs = dict(members)
        index = json.loads(blobs['blobs/sha256/' + images[0]['id'][7:]])
        runtime = index['manifests'][0]
        images[0]['id'] = runtime['digest']
        members = [(name, json.dumps({'schemaVersion': 2, 'mediaType': cleanup.OCI_INDEX,
                    'manifests': [runtime]}).encode() if name == 'index.json' else raw) for name, raw in members]
        self.assertEqual(cleanup.verify_tar(io.BytesIO(tar_bytes(members)), images)['images'], 1)

    def test_raw_selected_index_content_is_hash_checked(self):
        images, members = index_fixture()
        root = 'blobs/sha256/' + images[0]['id'][7:]
        changed = [(name, raw + b' ' if name == root else raw) for name, raw in members]
        with self.assertRaisesRegex(ValueError, 'OCI blob checksum'):
            cleanup.verify_tar(io.BytesIO(tar_bytes(changed)), images)

    def test_missing_reachable_artifact_config_or_layer_fails_closed(self):
        for fault in ('missing-attestation', 'missing-config', 'missing-layer'):
            with self.subTest(fault=fault), self.assertRaisesRegex(ValueError, 'descriptor blob missing'):
                self.verify(fault=fault)

    def test_every_descriptor_size_and_inline_value_are_verified(self):
        for fault in ('config-size', 'layer-size', 'inline-data'):
            with self.subTest(fault=fault), self.assertRaisesRegex(ValueError, 'descriptor'):
                self.verify(fault=fault)

    def test_index_cannot_hide_forged_layer_behind_valid_compressed_digest(self):
        with self.assertRaisesRegex(ValueError, 'layer checksum'):
            self.verify(fault='layer')

    def test_attestation_must_reference_the_single_runnable_manifest(self):
        for fault in ('subject', 'attestation-only', 'ambiguous'):
            with self.subTest(fault=fault), self.assertRaisesRegex(ValueError, 'Ambiguous runtime or unrelated'):
                self.verify(fault=fault)

    def test_top_level_index_has_exact_selected_root_coverage(self):
        for fault in ('top-missing', 'top-unexpected'):
            with self.subTest(fault=fault), self.assertRaisesRegex(ValueError, 'selected images|Unexpected archived OCI root'):
                self.verify(fault=fault)

    def test_compatibility_manifest_cannot_omit_or_substitute_runtime(self):
        images, members = index_fixture(shared=True)
        for manifest in ([], [{'Config': members[2][0], 'Layers': []}]):
            changed = [(name, json.dumps(manifest).encode() if name == 'manifest.json' else raw) for name, raw in members]
            with self.subTest(manifest=manifest), self.assertRaisesRegex(ValueError, 'omits selected|Unexpected archived image'):
                cleanup.verify_tar(io.BytesIO(tar_bytes(changed)), images)

    def test_oci_graph_cycle_is_rejected_before_recursion(self):
        # A real cycle cannot have valid content hashes; also bound traversal
        # independently so malformed metadata cannot recurse indefinitely.
        identifier = 'a' * 64
        name = 'blobs/sha256/' + identifier
        desc = {'mediaType': cleanup.OCI_INDEX, 'digest': 'sha256:' + identifier, 'size': 1}
        documents = {name: {'schemaVersion': 2, 'mediaType': cleanup.OCI_INDEX, 'manifests': [desc]}}
        with self.assertRaisesRegex(ValueError, 'Cyclic'):
            cleanup.verify_oci_roots({name: identifier}, {name: 1}, {}, documents, {},
                                     {identifier: {'layers': []}})


class ImageArchiveTests(unittest.TestCase):
    def verify(self, expected, members):
        return cleanup.verify_tar(io.BytesIO(tar_bytes(members)), [expected])

    def test_legacy_save_preserves_exact_config_and_layer_identity(self):
        image, members = fixture()
        self.assertEqual(self.verify(image, members), {'images': 1, 'verifiedFiles': 3})

    def test_gzip_oci_archive_verifies_expanded_layer_in_bounded_chunks(self):
        image, members = fixture(oci=True, large=True)
        self.assertEqual(self.verify(image, members), {'images': 1, 'verifiedFiles': 4})

    def test_forged_self_consistent_oci_manifest_cannot_replace_layer(self):
        image, members = fixture(oci=True, replacement=tar_bytes([('payload', b'other data')]))
        with self.assertRaisesRegex(ValueError, 'layer checksum'):
            self.verify(image, members)

    def test_legacy_layer_corruption_is_detected(self):
        image, members = fixture(replacement=tar_bytes([('payload', b'other data')]))
        with self.assertRaisesRegex(ValueError, 'layer checksum'):
            self.verify(image, members)

    def test_truncated_or_trailing_gzip_is_rejected(self):
        for options in ({'truncate': True}, {'trailing': True}):
            with self.subTest(options=options):
                image, members = fixture(oci=True, **options)
                with self.assertRaisesRegex(ValueError, 'Incomplete or trailing'):
                    self.verify(image, members)

    def test_gzip_crc_failure_is_rejected(self):
        image, members = fixture(oci=True)
        content = bytearray(members[1][1])
        content[-8] ^= 1
        content = bytes(content)
        members[1] = ('blobs/sha256/' + sha(content), content)
        with self.assertRaises((ValueError, zlib.error)):
            self.verify(image, members)

    def test_oci_blob_address_must_match_content(self):
        image, members = fixture(oci=True)
        members[1] = ('blobs/sha256/' + '0' * 64, members[1][1])
        with self.assertRaisesRegex(ValueError, 'OCI blob checksum'):
            self.verify(image, members)

    def test_unsupported_zstd_layer_fails_closed(self):
        image, members = fixture(oci=True)
        content = b'\x28\xb5\x2f\xfdunsupported layer'
        members[1] = ('blobs/sha256/' + sha(content), content)
        with self.assertRaisesRegex(ValueError, 'Unsupported zstd'):
            self.verify(image, members)

    def test_config_identity_and_trusted_diff_ids_are_both_required(self):
        image, members = fixture()
        changed = copy.deepcopy(image)
        changed['layers'] = ['sha256:' + 'f' * 64]
        with self.assertRaisesRegex(ValueError, 'filesystem identity'):
            self.verify(changed, members)
        members[0] = (members[0][0], members[0][1] + b' ')
        with self.assertRaisesRegex(ValueError, 'omits selected image configs'):
            self.verify(image, members)

    def test_missing_manifest_or_layer_is_rejected(self):
        image, members = fixture()
        with self.assertRaisesRegex(ValueError, 'omits selected image configs'):
            self.verify(image, members[:-1])
        with self.assertRaisesRegex(ValueError, 'omits image layers'):
            self.verify(image, [members[0], members[-1]])

    def test_manifest_cannot_introduce_an_unselected_image(self):
        image, members = fixture()
        members.append(('unknown.json', b'{}'))
        manifest = json.loads(members[2][1])
        manifest.append({'Config': 'unknown.json', 'Layers': []})
        members[2] = ('manifest.json', json.dumps(manifest).encode())
        with self.assertRaisesRegex(ValueError, 'Unexpected archived image'):
            self.verify(image, members)

    def test_unsafe_duplicate_and_link_members_are_rejected_without_extraction(self):
        image, members = fixture()
        for name in ('/absolute', '../escape', 'nested/../escape'):
            with self.subTest(name=name), self.assertRaisesRegex(ValueError, 'Unsafe'):
                self.verify(image, members + [(name, b'data')])
        with self.assertRaisesRegex(ValueError, 'duplicate'):
            self.verify(image, members + [members[0]])
        for kind in (tarfile.SYMTYPE, tarfile.LNKTYPE):
            member = tarfile.TarInfo('link')
            member.type = kind
            member.linkname = '../outside'
            with self.subTest(kind=kind), self.assertRaisesRegex(ValueError, 'member type'):
                self.verify(image, members + [('link', member)])


class ImagePlanTests(unittest.TestCase):
    def setUp(self):
        self.image, _ = fixture()
        self.plan = {'guest': 102, 'images': [self.image], 'protected': [], 'stateFiles': []}

    def test_valid_plan_requires_explicit_attributed_managed_images(self):
        cleanup.validate_plan(self.plan)
        for guest, images in ((101, [self.image]), (102, [])):
            with self.subTest(guest=guest, images=bool(images)), self.assertRaises(ValueError):
                cleanup.validate_plan({**self.plan, 'guest': guest, 'images': images})
        image = {**self.image, 'tags': [], 'digests': []}
        with self.assertRaisesRegex(ValueError, 'Unattributed'):
            cleanup.validate_plan({**self.plan, 'images': [image]})

    def test_protected_duplicate_and_invalid_ids_are_rejected(self):
        cases = [
            {**self.plan, 'protected': [{'id': self.image['id'], 'reason': 'previous release'}]},
            {**self.plan, 'images': [self.image, self.image]},
            {**self.plan, 'images': [{**self.image, 'id': 'sha256:short'}]},
        ]
        for plan in cases:
            with self.subTest(plan=plan), self.assertRaisesRegex(ValueError, 'Invalid, duplicate or protected'):
                cleanup.validate_plan(plan)

    def test_immich_and_custom_recovery_are_forbidden_even_when_only_digest_named(self):
        for name in ('ghcr.io/immich-app/server', 'local/PG14-VCHORD', 'contentflow', 'droppedneedle/droppedneedle'):
            for field in ('tags', 'digests'):
                image = {**self.image, 'tags': [], 'digests': []}
                image[field] = [name + (':old' if field == 'tags' else '@sha256:' + 'a' * 64)]
                with self.subTest(name=name, field=field), self.assertRaisesRegex(ValueError, 'verification-only'):
                    cleanup.validate_plan({**self.plan, 'images': [image]})

    def test_state_paths_must_be_absolute_without_traversal_and_hash_valid(self):
        for path, digest in [('relative', 'a' * 64), ('/state/../other', 'a' * 64), ('/state/current.json', 'bad')]:
            with self.subTest(path=path, digest=digest), self.assertRaisesRegex(ValueError, 'fingerprint'):
                cleanup.validate_plan({**self.plan, 'stateFiles': [{'path': path, 'sha256': digest}]})

    def test_current_or_stopped_container_reference_blocks_selected_image(self):
        for status in ('running', 'exited'):
            baseline = [{'id': 'container', 'image': self.image['id'], 'status': status, 'started': 'time'}]
            with patch.object(cleanup, 'containers', return_value=baseline), patch.object(cleanup, 'guest', return_value=json.dumps(self.image)):
                with self.subTest(status=status), self.assertRaisesRegex(ValueError, 'referenced by a container'):
                    cleanup.check(self.plan)

    def test_container_restart_or_image_metadata_change_refuses_deletion(self):
        with patch.object(cleanup, 'containers', return_value=[{'id': 'new'}]), patch.object(cleanup, 'guest') as guest:
            with self.assertRaisesRegex(ValueError, 'inventory changed'):
                cleanup.check(self.plan, baseline=[])
            guest.assert_not_called()
        changed = {**self.image, 'tags': ['example/review:moved']}
        with patch.object(cleanup, 'containers', return_value=[]), patch.object(cleanup, 'guest', return_value=json.dumps(changed)):
            with self.assertRaisesRegex(ValueError, 'references or identity changed'):
                cleanup.check(self.plan)

    def test_state_hash_change_blocks_operation(self):
        self.plan['stateFiles'] = [{'path': '/state/current.json', 'sha256': 'a' * 64}]
        with patch.object(cleanup, 'containers', return_value=[]), patch.object(cleanup, 'guest', side_effect=[json.dumps(self.image), 'b' * 64 + '  /state/current.json']):
            with self.assertRaisesRegex(ValueError, 'Deployment state changed'):
                cleanup.check(self.plan)

    def test_tag_moving_after_archive_check_never_runs_image_rm(self):
        calls = []
        def guest(_guest, *args, **kwargs):
            calls.append(args)
            if args[:3] == ('docker', 'image', 'ls'):
                return self.image['id']
            if args[:3] == ('docker', 'image', 'inspect'):
                return json.dumps(self.image) if args[-1] == self.image['id'] else 'sha256:' + 'f' * 64
            self.fail('Unexpected mutation: ' + repr(args))
        with patch.object(cleanup, 'check', return_value=[]), patch.object(cleanup, 'guest', side_effect=guest):
            with self.assertRaisesRegex(ValueError, 'Tag moved'):
                cleanup.remove_images(self.plan, [])
        self.assertFalse(any(args[:3] == ('docker', 'image', 'rm') for args in calls))

    def test_digest_only_image_hidden_from_default_listing_is_actually_removed(self):
        image = {**self.image, 'tags': [], 'digests': ['example/review@sha256:' + 'd' * 64]}
        plan = {**self.plan, 'images': [image]}
        remaining = {image['id']}
        removed = []
        def guest(_guest, *args, **kwargs):
            if args[:3] == ('docker', 'image', 'ls'):
                # Docker's default listing can omit retained intermediate or
                # digest-only images which --all and image inspect still find.
                return '\n'.join(remaining) if '--all' in args or '-a' in args else ''
            if args[:3] == ('docker', 'image', 'inspect'):
                return json.dumps(image) if args[-1] == image['id'] else image['id']
            if args[:3] == ('docker', 'image', 'rm'):
                self.assertIn('--no-prune', args)
                self.assertNotIn('--force', args)
                removed.append(args[-1])
                remaining.clear()
                return ''
            self.fail('Unexpected command: ' + repr(args))
        with patch.object(cleanup, 'check', return_value=[]), patch.object(cleanup, 'guest', side_effect=guest), patch('builtins.print'):
            cleanup.remove_images(plan, [])
        self.assertEqual(remaining, set())
        self.assertEqual(removed, image['digests'])


class ExportLeaseTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)

    def launch(self, seconds='30'):
        marker = self.root / 'owned-pid'
        child = 'import os,pathlib,sys,time; pathlib.Path(sys.argv[1]).write_text(str(os.getpid())); time.sleep(60)'
        process = subprocess.Popen([sys.executable, '-c', cleanup.EXPORT_LEASE, seconds,
                                    sys.executable, '-c', child, str(marker)],
                                   stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
        def finish():
            if not process.stdin.closed:
                process.stdin.close()
            if process.poll() is None:
                process.terminate()
            process.wait(timeout=10)
            process.stderr.close()
        self.addCleanup(finish)
        deadline = time.monotonic() + 5
        while not marker.exists() and time.monotonic() < deadline and process.poll() is None:
            time.sleep(0.01)
        self.assertTrue(marker.exists(), 'Fixture child failed to start')
        pid = int(marker.read_text())
        self.assertEqual(os.getpgid(pid), pid, 'Export must own a separate process group')
        return process, pid

    def assert_exited(self, pid):
        with self.assertRaises(ProcessLookupError):
            os.kill(pid, 0)

    def test_transport_eof_cancels_only_its_owned_export_child(self):
        unrelated = subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(60)'], start_new_session=True)
        def finish_unrelated():
            if unrelated.poll() is None:
                unrelated.terminate()
            unrelated.wait(timeout=5)
        self.addCleanup(finish_unrelated)
        process, pid = self.launch()
        process.stdin.close()
        self.assertEqual(process.wait(timeout=10), 125)
        self.assert_exited(pid)
        self.assertIsNone(unrelated.poll(), 'Another process must not be signalled')

    def test_guest_deadline_cancels_export_even_when_lease_stays_open(self):
        process, pid = self.launch('1')
        self.assertEqual(process.wait(timeout=10), 124)
        self.assert_exited(pid)
        self.assertFalse(process.stdin.closed)

    def test_wrapper_sigterm_reaps_its_owned_child(self):
        process, pid = self.launch()
        process.terminate()
        self.assertEqual(process.wait(timeout=10), 128 + 15)
        self.assert_exited(pid)

    def test_successful_export_stream_remains_clean_and_does_not_wait_for_eof(self):
        process = subprocess.Popen([sys.executable, '-c', cleanup.EXPORT_LEASE, '30',
                                    sys.executable, '-c', 'import sys; sys.stdout.buffer.write(b"archive bytes")'],
                                   stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        try:
            self.assertEqual(process.wait(timeout=5), 0)
            self.assertEqual(process.stdout.read(), b'archive bytes')
            self.assertEqual(process.stderr.read(), b'')
            self.assertFalse(process.stdin.closed)
        finally:
            process.stdin.close()
            if process.poll() is None:
                process.kill()
                process.wait()
            process.stdout.close()
            process.stderr.close()


if __name__ == '__main__':
    unittest.main()

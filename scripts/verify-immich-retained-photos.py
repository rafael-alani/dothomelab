#!/usr/bin/env python3
"""Read-only, resumable content comparison; receipts contain no photo filenames.

Run with low CPU/I/O priority. Only the private receipt directory is written.
A successful comparison is not backup verification or permission to delete data.
"""

import argparse
import hashlib
import json
import os
from pathlib import Path
import sqlite3
import stat
import time


def path_id(relative):
    return hashlib.sha256(os.fsencode(relative)).hexdigest()


def identity(info):
    return (info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns, info.st_ctime_ns)


def validate_root(root):
    root = Path(root).absolute()
    for part in (root, *root.parents):
        if part.is_symlink():
            raise ValueError('symlink root component')
    if not root.is_dir():
        raise ValueError('root is not a directory')
    return root


def inventory(root, deadline):
    device = root.stat().st_dev
    entries, counts = {}, {'files': 0, 'bytes': 0, 'directories': 0,
                           'symlinks_excluded': 0, 'mounts_excluded': 0,
                           'special_files_excluded': 0}
    pending = [root]
    while pending:
        deadline()
        with os.scandir(pending.pop()) as children:
            for entry in children:
                info = entry.stat(follow_symlinks=False)
                if stat.S_ISLNK(info.st_mode):
                    counts['symlinks_excluded'] += 1
                elif info.st_dev != device:
                    counts['mounts_excluded'] += 1
                elif stat.S_ISDIR(info.st_mode):
                    pending.append(Path(entry.path))
                    counts['directories'] += 1
                elif stat.S_ISREG(info.st_mode):
                    relative = str(Path(entry.path).relative_to(root))
                    entries[relative] = identity(info)
                    counts['files'] += 1
                    counts['bytes'] += info.st_size
                else:
                    counts['special_files_excluded'] += 1
    return entries, counts


def open_regular(root, relative):
    """Reject symlinks in every component, including replacements after inventory."""
    descriptor = os.open(root, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        parts = Path(relative).parts
        if not parts or any(part in ('..', '.') for part in parts):
            raise ValueError('invalid relative path')
        for component in parts[:-1]:
            next_fd = os.open(component, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW,
                              dir_fd=descriptor)
            os.close(descriptor)
            descriptor = next_fd
        return os.open(parts[-1], os.O_RDONLY | os.O_NOFOLLOW, dir_fd=descriptor)
    finally:
        os.close(descriptor)


class Verifier:
    def __init__(self, retained, targets, receipt, seconds=3600, progress_seconds=15):
        self.roots = {'retained': validate_root(retained)}
        self.roots.update({name: validate_root(path) for name, path in targets.items()})
        if len(self.roots) != len(targets) + 1 or not targets:
            raise ValueError('invalid target names')
        if len(set(self.roots.values())) != len(self.roots):
            raise ValueError('duplicate roots')
        for name, root in self.roots.items():
            for other_name, other in self.roots.items():
                if name != other_name and root.is_relative_to(other):
                    raise ValueError('overlapping roots')
        self.receipt = Path(receipt).absolute()
        for root in self.roots.values():
            if self.receipt.is_relative_to(root) or root.is_relative_to(self.receipt):
                raise ValueError('receipt overlaps source')
        if not self.receipt.exists():
            self.receipt.mkdir(mode=0o700)
        validate_root(self.receipt)
        if self.receipt.stat().st_mode & 0o077 or self.receipt.stat().st_uid != os.geteuid():
            raise ValueError('receipt must be private')
        self.start = time.monotonic()
        self.ends = self.start + seconds
        self.progress_seconds = progress_seconds
        self.last_progress = self.start
        database = self.receipt / 'hashes.sqlite3'
        if database.is_symlink() or (database.exists() and not database.is_file()):
            raise ValueError('invalid receipt database')
        self.db = sqlite3.connect(database)
        os.chmod(self.receipt / 'hashes.sqlite3', 0o600)
        self.db.execute('CREATE TABLE IF NOT EXISTS hashes '
                        '(root TEXT, path_id TEXT, identity TEXT, sha256 TEXT, '
                        'PRIMARY KEY (root,path_id))')
        self.db.execute('CREATE TABLE IF NOT EXISTS comparisons '
                        '(source_id TEXT PRIMARY KEY, bytes INTEGER, sha256 TEXT, '
                        'target TEXT, target_id TEXT)')
        self.db.execute('DELETE FROM comparisons')
        self.result = {'status': 'running', 'algorithm': 'sha256',
                       'roots': {k: str(v) for k, v in self.roots.items()},
                       'files_hashed_this_run': 0, 'bytes_read_this_run': 0,
                       'cached_hashes_reused': 0, 'compared': 0, 'matched': 0,
                       'unmatched': 0, 'unmatched_bytes': 0, 'matches_by_target': {}}

    def deadline(self):
        if time.monotonic() >= self.ends:
            raise TimeoutError('verification time budget')

    def save(self, force=False):
        now = time.monotonic()
        if not force and now - self.last_progress < self.progress_seconds:
            return
        self.db.commit()
        self.result['elapsed_seconds'] = round(now - self.start, 3)
        temporary = self.receipt / 'result.next'
        with open(temporary, 'w', opener=lambda p, f: os.open(p, f | os.O_NOFOLLOW, 0o600)) as stream:
            json.dump(self.result, stream, indent=2)
            stream.write('\n')
        temporary.replace(self.receipt / 'result.json')
        print(json.dumps(self.result), flush=True)
        self.last_progress = now

    def digest(self, category, relative, expected):
        self.deadline()
        root = self.roots[category]
        descriptor = open_regular(root, relative)
        try:
            before = os.fstat(descriptor)
            if not stat.S_ISREG(before.st_mode) or identity(before) != expected:
                raise RuntimeError('file changed before hashing')
            root_id = str(root)
            key, stamp = path_id(relative), json.dumps(expected)
            cached = self.db.execute('SELECT sha256 FROM hashes WHERE '
                                     'root=? AND path_id=? AND identity=?',
                                     (root_id, key, stamp)).fetchone()
            if cached:
                self.result['cached_hashes_reused'] += 1
                return cached[0]
            digest = hashlib.sha256()
            while True:
                self.deadline()
                block = os.read(descriptor, 4 * 1024 * 1024)
                if not block:
                    break
                digest.update(block)
                self.result['bytes_read_this_run'] += len(block)
                self.save()
            if identity(os.fstat(descriptor)) != expected:
                raise RuntimeError('file changed while hashing')
            value = digest.hexdigest()
            self.db.execute('INSERT OR REPLACE INTO hashes VALUES (?,?,?,?)',
                            (root_id, key, stamp, value))
            self.result['files_hashed_this_run'] += 1
            return value
        finally:
            os.close(descriptor)

    def run(self):
        try:
            inventories, counts = {}, {}
            for category, root in self.roots.items():
                inventories[category], counts[category] = inventory(root, self.deadline)
            self.result['inventories'] = counts
            candidates = {}
            for category, files in inventories.items():
                if category != 'retained':
                    for relative, info in files.items():
                        candidates.setdefault(info[2], []).append((category, relative, info))
            matched_targets = []
            self.save(force=True)
            for relative, info in sorted(inventories['retained'].items()):
                content_hash = self.digest('retained', relative, info)
                choices = sorted(candidates.get(info[2], []), key=lambda x:
                                 (x[1] != relative, Path(x[1]).name != Path(relative).name))
                match = None
                for category, target_relative, target_info in choices:
                    if self.digest(category, target_relative, target_info) == content_hash:
                        match = (category, target_relative, target_info)
                        break
                if match:
                    category, target_relative, _ = match
                    matched_targets.append(match)
                    self.result['matched'] += 1
                    totals = self.result['matches_by_target']
                    totals[category] = totals.get(category, 0) + 1
                else:
                    category, target_relative = None, None
                    self.result['unmatched'] += 1
                    self.result['unmatched_bytes'] += info[2]
                self.db.execute('INSERT INTO comparisons VALUES (?,?,?,?,?)',
                                (path_id(relative), info[2], content_hash, category,
                                 path_id(target_relative) if target_relative else None))
                self.result['compared'] += 1
                self.save()
            current, _ = inventory(self.roots['retained'], self.deadline)
            if current != inventories['retained']:
                raise RuntimeError('retained inventory changed')
            final_targets = {}
            for category, relative, expected in matched_targets:
                if category not in final_targets:
                    final_targets[category], _ = inventory(self.roots[category], self.deadline)
                if final_targets[category].get(relative) != expected:
                    raise RuntimeError('matched target changed')
            self.result['status'] = 'complete'
            self.result['all_regular_files_duplicated'] = self.result['unmatched'] == 0
        except TimeoutError:
            self.result['status'] = 'bounded-timeout'
        except Exception as error:
            # Exception messages may contain private photo filenames.
            self.result.update(status='failed', error_type=type(error).__name__)
        finally:
            self.save(force=True)
            self.db.close()
        return self.result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--retained', required=True, type=Path)
    parser.add_argument('--target', required=True, action='append', metavar='NAME=PATH')
    parser.add_argument('--receipt-directory', required=True, type=Path)
    parser.add_argument('--max-seconds', type=int, default=3600)
    args = parser.parse_args()
    try:
        targets = dict(value.split('=', 1) for value in args.target)
        if len(targets) != len(args.target) or args.max_seconds <= 0:
            raise ValueError('invalid arguments')
        result = Verifier(args.retained, targets, args.receipt_directory,
                          args.max_seconds).run()
    except Exception as error:
        print(json.dumps({'status': 'failed', 'error_type': type(error).__name__}))
        return 2
    return 0 if result['status'] == 'complete' and result['all_regular_files_duplicated'] else 1


if __name__ == '__main__':
    raise SystemExit(main())

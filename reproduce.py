"""Verify and run a compact research artifact in a new workspace."""
import argparse
import bz2
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import platform
import shutil
import subprocess
import sys
import time
import zipfile

CONFIG = {'project': 'R31', 'edition': 'web-upload', 'payload_sha256': {'source.zip': '1c64584d509633d54b7a1fdaca3d4a0ffd125ce40cd0374a8afb927e6419dfd9', 'data.zip': '2d6bbc6f637fdf5ececc5ac85e9af24b7cf2a01c713365366888637a814d3e54'}, 'actions': ['check', 'replay', 'tables'], 'compressed': []}
ROOT = Path(__file__).resolve().parent


def digest(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def safe_path(root, name):
    parts = PurePosixPath(name)
    if not name or '\\' in name or ':' in name or parts.is_absolute() or '..' in parts.parts:
        raise ValueError('Unsafe archive path: ' + name)
    target = (root/parts).resolve()
    if target == root.resolve() or not target.is_relative_to(root.resolve()):
        raise ValueError('Archive path escapes workspace: ' + name)
    return target


def verify(root):
    seen = set()
    for name, expected in CONFIG['payload_sha256'].items():
        path = root/name
        if not path.is_file() or digest(path) != expected:
            raise ValueError('Missing or modified payload: ' + name)
        with zipfile.ZipFile(path) as archive:
            if archive.testzip() is not None:
                raise ValueError('Payload CRC check failed: ' + name)
            for item in archive.infolist():
                safe_path(root, item.filename)
                if item.filename in seen or item.is_dir() or ((item.external_attr >> 16) & 0o170000) == 0o120000:
                    raise ValueError('Duplicate, directory, or symlink archive entry')
                seen.add(item.filename)
    return seen


def restore(work):
    for item in CONFIG.get('compressed', []):
        target = safe_path(work, item['target'])
        if target.exists():
            if digest(target) != item['sha256'] or target.stat().st_size != item['bytes']:
                raise ValueError('Refusing to overwrite changed log: ' + item['target'])
            continue
        temporary = target.with_name(target.name + '.restoring')
        count = 0
        try:
            with bz2.open(safe_path(work, item['stored']), 'rb') as source, temporary.open('xb') as output:
                while block := source.read(1024*1024):
                    count += len(block)
                    if count > item['bytes']:
                        raise ValueError('Decompressed log exceeds recorded size')
                    output.write(block)
            if count != item['bytes'] or digest(temporary) != item['sha256']:
                raise ValueError('Restored log checksum mismatch: ' + item['target'])
            temporary.rename(target)
        except Exception:
            temporary.unlink(missing_ok=True)
            raise


def unpack(root, work):
    verify(root)
    work.mkdir(parents=True, exist_ok=False)
    for name in CONFIG['payload_sha256']:
        with zipfile.ZipFile(root/name) as archive:
            for item in archive.infolist():
                target = safe_path(work, item.filename)
                target.parent.mkdir(parents=True, exist_ok=True)
                with archive.open(item) as source, target.open('xb') as output:
                    shutil.copyfileobj(source, output)
    restore(work)
    if CONFIG['project'] in ('R29', 'R31'):
        (work/'artifact.json').write_text(json.dumps(dict(project=CONFIG['project'])), encoding='utf-8')
        manifest = {p.relative_to(work).as_posix():digest(p) for p in sorted(work.rglob('*')) if p.is_file()}
        (work/'manifest_sha256.json').write_text(json.dumps(manifest, indent=2), encoding='utf-8')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=['verify', 'unpack'] + CONFIG['actions'])
    parser.add_argument('--data-dir', type=Path, help='Directory containing the three original RCAEval ZIPs (PAS full).')
    parser.add_argument('--download', action='store_true', help='Allow PAS full to download publisher archives.')
    args = parser.parse_args()
    if sys.flags.optimize:
        parser.error('Do not use -O: scientific assertions must stay enabled')
    if (args.data_dir or args.download) and not (CONFIG['project']=='PAS' and args.action=='full'):
        parser.error('Data options apply only to PAS full')
    if args.data_dir and args.download:
        parser.error('Choose --data-dir or --download, not both')
    if CONFIG['project']=='PAS' and args.action=='full' and not (args.data_dir or args.download):
        parser.error('PAS full requires --data-dir PATH or explicit --download')
    verify(ROOT)
    print('Payload hashes and ZIP entries verified.', flush=True)
    if args.action=='verify':
        return
    work = ROOT/'runs'/(datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S_%fZ')+'_'+args.action)
    unpack(ROOT, work)
    report = dict(project=CONFIG['project'], action=args.action, python=platform.python_version(),
                  platform=platform.platform(), status='running', commands=[])
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE='1', PYTHONUTF8='1',
               OPENBLAS_NUM_THREADS='1', OMP_NUM_THREADS='1', PYTHONHASHSEED='0')
    start = time.perf_counter()
    try:
        if args.data_dir:
            folder = args.data_dir.resolve(strict=True)
            if not folder.is_dir():
                raise ValueError('--data-dir must be a directory')
            destination = work/'data/downloads'
            destination.mkdir(parents=True, exist_ok=True)
            for name in ('RE1-OB.zip','RE1-SS.zip','RE1-TT.zip'):
                shutil.copy2(folder/name, destination/name)
        if args.action=='unpack':
            commands = []
        elif CONFIG['project']=='PAS':
            if args.action=='check':
                commands = [['-m','unittest','discover','-s','tests','-v'],
                            ['code/test_revision.py'], ['code/test_r06.py']]
            else:
                commands = [['reproduce.py','--suite','full' if args.action=='full' else 'smoke']]
                if not args.download:
                    commands[0].append('--offline')
        elif CONFIG['project']=='R12':
            commands = [['run_artifact.py', args.action]]
        else:
            commands = [['reproduce.py', args.action]]
        for index, arguments in enumerate(commands, 1):
            log = work/f'command_{index:02d}.log'
            print('RUN python ' + ' '.join(arguments), flush=True)
            before = time.perf_counter()
            with log.open('w', encoding='utf-8') as stream:
                result = subprocess.run([sys.executable, '-B', *arguments], cwd=work, env=env,
                                        stdout=stream, stderr=subprocess.STDOUT, check=False)
            report['commands'].append(dict(arguments=arguments, returncode=result.returncode,
                                           seconds=round(time.perf_counter()-before, 3), log=log.name))
            if result.returncode:
                print(log.read_text(encoding='utf-8', errors='replace')[-5000:])
                raise RuntimeError('Command failed: '+str(log))
        report['status'] = 'passed'
    except Exception as exc:
        report['status'] = 'failed'
        report['error'] = str(exc)
        raise
    finally:
        report['seconds'] = round(time.perf_counter()-start, 3)
        (work/'run_report.json').write_text(json.dumps(report, indent=2), encoding='utf-8')
        verify(ROOT)
        print('Report: ' + str(work/'run_report.json'), flush=True)
        print('Source code and data: ' + str(work), flush=True)


if __name__=='__main__':
    main()

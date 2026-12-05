"""Root-managed socket activation; only the unprivileged system proxy runs at boot."""
import datetime
import ipaddress
import json
import os
from pathlib import Path
import re
import secrets
import socket
import stat
import subprocess
import tempfile

DOCKER = ('docker', '--host', 'unix:///var/run/docker.sock')
UNIT_DIR = Path('/etc/systemd/system')
STATE_DIR = Path('/var/lib/dothomelab/skill-circuits-proxy')
PROXY_BINARY = Path('/usr/lib/systemd/systemd-socket-proxyd')
OWNER_UID = 0


def command(*args):
    return subprocess.check_output(args, text=True).strip()


def checked_address(value):
    address = ipaddress.IPv4Address(value)
    if not address.is_private or address.is_loopback or address.is_link_local or address.is_unspecified or address.is_multicast:
        raise ValueError('Expected the private container IPv4 address')
    return str(address)


def unit_names(project):
    if not re.fullmatch(r'vm116-skills-[a-z0-9][a-z0-9-]{0,40}', project):
        raise ValueError('Unexpected proxy project identity')
    stem = 'codex-' + project + '-loopback'
    return stem + '.socket', stem + '.service'


def unit_contents(project, address):
    address = checked_address(address)
    socket_name, service_name = unit_names(project)
    return {
        socket_name: f'''# Managed by dothomelab: {project}
[Unit]
Description=Private Skill Circuits loopback socket
[Socket]
ListenStream=127.0.0.1:18084
Service={service_name}
[Install]
WantedBy=sockets.target
''',
        service_name: f'''# Managed by dothomelab: {project}
[Unit]
Description=Private Skill Circuits loopback proxy
Requires={socket_name}
After={socket_name}
[Service]
ExecStart={PROXY_BINARY} {address}:8084
DynamicUser=yes
NoNewPrivileges=yes
ProtectSystem=strict
ProtectHome=yes
PrivateTmp=yes
MemoryMax=32M
MemorySwapMax=0
TasksMax=16
RestrictAddressFamilies=AF_INET AF_UNIX
''',
    }


def inspect_target(project, expected_image):
    unit_names(project)
    if not re.fullmatch(re.escape('branchline-skills:' + project) + r'-[0-9a-f]{8}', expected_image):
        raise ValueError('Unexpected owned application image')
    ids = command(*DOCKER, 'ps', '-q', '--filter', 'label=com.docker.compose.project=' + project,
                  '--filter', 'label=com.docker.compose.service=skills').splitlines()
    if len(ids) != 1:
        raise ValueError('Expected exactly one running Skills container')
    fields = ['.Config.Image', '.Image', '.State.Running', '.State.Health.Status',
              '.NetworkSettings.Networks', '.HostConfig.PortBindings', '.NetworkSettings.Ports',
              '(index .Config.Labels "com.docker.compose.project")',
              '(index .Config.Labels "com.docker.compose.service")',
              '(index .Config.Labels "io.vm116.skill-circuits.role")']
    template = '[' + ','.join('{{json ' + field + '}}' for field in fields) + ']'
    image, image_id, running, health, networks, requested_ports, effective_ports, owner, service, role = json.loads(
        command(*DOCKER, 'inspect', '--format', template, ids[0]))
    if (image != expected_image or image_id != command(*DOCKER, 'image', 'inspect', '--format', '{{.Id}}', expected_image)
            or not running or health != 'healthy' or (owner, service, role) != (project, 'skills', 'app')):
        raise ValueError('Container image, ownership or health does not match the prepared app')
    if requested_ports != {'8084/tcp': [{'HostIp': '127.0.0.1', 'HostPort': '18084'}]}:
        raise ValueError('Expected only the reviewed loopback port request')
    if any((effective_ports or {}).values()):
        raise ValueError('Docker already published a port; refuse a conflicting host proxy')
    network_name = project + '_default'
    if set(networks) != {network_name} or networks[network_name].get('GlobalIPv6Address'):
        raise ValueError('Expected one internal IPv4 network')
    address = checked_address(networks[network_name]['IPAddress'])
    internal, driver, subnets = json.loads(command(*DOCKER, 'network', 'inspect', '--format',
        '[{{json .Internal}},{{json .Driver}},{{json .IPAM.Config}}]', network_name))
    ranges = [ipaddress.ip_network(entry['Subnet']) for entry in subnets]
    ranges = [entry for entry in ranges if entry.version == 4]
    if not internal or driver != 'bridge' or len(ranges) != 1 or ipaddress.ip_address(address) not in ranges[0]:
        raise ValueError('Container is not on its owned internal bridge subnet')
    return {'container': ids[0], 'image': image, 'imageId': image_id, 'address': address, 'network': network_name}


def atomic_write(path, text, mode):
    descriptor, temporary = tempfile.mkstemp(prefix='.' + path.name + '-', dir=path.parent)
    try:
        with os.fdopen(descriptor, 'w') as stream:
            stream.write(text)
            stream.flush()
            os.fsync(stream.fileno())
        os.chmod(temporary, mode)
        os.replace(temporary, path)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)


def owned_file(path):
    info = path.lstat()
    if not stat.S_ISREG(info.st_mode) or info.st_uid != OWNER_UID or info.st_mode & 0o022:
        raise ValueError('Refuse foreign or writable proxy state/unit: ' + str(path))


def unit_metadata(name):
    result = subprocess.run(['systemctl', 'show', name, '--property=LoadState,FragmentPath,DropInPaths'],
                            capture_output=True, text=True)
    fields = dict(line.split('=', 1) for line in result.stdout.splitlines())
    if fields.get('LoadState') not in ('loaded', 'not-found'):
        raise ValueError('Cannot establish proxy unit ownership: ' + name)
    return fields


def owned_state(project):
    names = unit_names(project)
    path = STATE_DIR / (project + '.json')
    state = None
    if path.exists() or path.is_symlink():
        owned_file(path)
        state = json.loads(path.read_text())
        if state['project'] != project or state['units'] != unit_contents(project, state['target']['address']):
            raise ValueError('Unexpected proxy ownership record')
    for name in names:
        unit = UNIT_DIR / name
        metadata = unit_metadata(name)
        if metadata.get('DropInPaths') or metadata.get('FragmentPath') not in ('', str(unit)):
            raise ValueError('Refuse foreign proxy unit/drop-in: ' + name)
        if state is None:
            if unit.exists() or unit.is_symlink() or metadata['LoadState'] != 'not-found':
                raise ValueError('Refuse foreign proxy unit: ' + name)
        else:
            owned_file(unit)
            if unit.read_text() != state['units'][name]:
                raise ValueError('Managed proxy unit changed; restore or review it first')
    return state


def require_root():
    if os.geteuid() != OWNER_UID:
        raise ValueError('Proxy unit management requires the operator; no Docker access is granted')
    if STATE_DIR != STATE_DIR.resolve():
        raise ValueError('Refuse symlink proxy state directory')
    STATE_DIR.mkdir(parents=True, mode=0o700, exist_ok=True)
    info = STATE_DIR.stat()
    if info.st_uid != OWNER_UID or info.st_mode & 0o077:
        raise ValueError('Proxy state directory must be private and operator-owned')


def port_available():
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as probe:
            probe.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            probe.bind(('127.0.0.1', 18084))
    except OSError as error:
        raise ValueError('Refuse an existing listener on 127.0.0.1:18084') from error


def start(directory, project, expected_image):
    require_root()
    if not PROXY_BINARY.is_file() or not os.access(PROXY_BINARY, os.X_OK):
        raise ValueError('The standard systemd-socket-proxyd binary is required')
    target = inspect_target(project, expected_image)
    previous = owned_state(project)
    names = unit_names(project)
    active = subprocess.run(['systemctl', 'is-active', '--quiet', names[0]]).returncode == 0
    if not previous or not active:
        port_available()
    if previous:
        backup = STATE_DIR / (project + '.before-' + secrets.token_hex(8) + '.json')
        with backup.open('x') as stream:
            json.dump(previous, stream, indent=2)
        backup.chmod(0o600)
        subprocess.run(['systemctl', 'stop', *names], check=True)
    units = unit_contents(project, target['address'])
    state = {'project': project, 'environment': str(directory), 'target': target, 'units': units,
             'updatedAt': datetime.datetime.now(datetime.timezone.utc).isoformat()}
    for name, text in units.items():
        atomic_write(UNIT_DIR / name, text, 0o644)
    atomic_write(STATE_DIR / (project + '.json'), json.dumps(state, indent=2) + '\n', 0o600)
    subprocess.run(['systemctl', 'daemon-reload'], check=True)
    subprocess.run(['systemctl', 'enable', '--now', names[0]], check=True)
    return state


def stop(project):
    require_root()
    state = owned_state(project)
    if state is None:
        return
    socket_name, service_name = unit_names(project)
    subprocess.run(['systemctl', 'disable', '--now', socket_name], check=True)
    subprocess.run(['systemctl', 'stop', service_name], check=True)
    state['stoppedAt'] = datetime.datetime.now(datetime.timezone.utc).isoformat()
    atomic_write(STATE_DIR / (project + '.json'), json.dumps(state, indent=2) + '\n', 0o600)

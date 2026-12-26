"""Install a committed Hermes release on afa. No shared guest archive replacement."""
import argparse
import io
import json
import os
from pathlib import Path
import re
import secrets
import subprocess as sp
import sys
import tarfile

HERE = Path(__file__).resolve().parent
BASE = Path("/opt/dothomelab-hermes")
PRIVATE = Path("/root/.config/hermes116")
VM = "/opt/hermes-116"
NPM = Path("/srv/appdata/docker/infra-nginx-proxy-manager/data/nginx/custom")
CLIENT = NPM / "hermes116"
PCT = ["pct", "exec", "110", "--"]
NGINX = PCT + ["docker", "exec", "nginx-proxy-manager", "nginx"]
REV = ""


def guest(cmd, data=None, timeout=60):
    args = ["qm", "guest", "exec", "116", "--timeout", str(timeout)]
    if data is not None:
        args += ["--pass-stdin", "1"]
    output = sp.check_output(args + ["--", "/bin/bash", "-euc", cmd], input=data)
    answer = json.loads(output)
    if answer.get("exitcode") != 0 or answer.get("out-truncated") or answer.get("err-truncated"):
        # QGA may carry sensitive upstream diagnostics. Keep them out of terminal logs.
        raise SystemExit("VM116 step failed. Inspect only the relevant nonsecret status.")
    return answer.get("out-data", "")


def verify_infra():
    # No CT110 Compose deployment here. Check the existing stack's syntax
    # without transferring its dotenv. The actual change is gated by nginx -t.
    sp.run(PCT + ["env", "HOMARR_SECRET_ENCRYPTION_KEY=syntax-check",
                  "CLOUDFLARE_API_TOKEN=syntax-check", "DOMAINS=invalid.test",
                  "PROXIED=false", "IP6_PROVIDER=none", "docker", "compose", "--env-file",
                  "/dev/null", "-f", "/opt/dothomelab/hosts/infra/services/compose.yaml",
                  "config", "--quiet"], check=True, stderr=sp.DEVNULL)


def bundle():
    payload = io.BytesIO()
    with tarfile.open(fileobj=payload, mode="w:gz") as tar:
        for name in ("compose.yaml", "config.yaml", "burn.py", "quota.py", "guest.sh", "ingress.conf", "accounts.sh",
                     "gemini.md", "research", "DEPLOYED_COMMIT"):
            tar.add(HERE / name, arcname=name)
    return payload.getvalue()


def setup(prepare):
    PRIVATE.mkdir(mode=0o700, parents=True, exist_ok=True)
    password = PRIVATE / "app-password"
    if not password.exists():
        if Path("/srv/appdata/docker/codex-dev/workspace/hermes116/config.yaml").exists():
            sys.exit("Existing account detected without its operator password. Restore the operator secret.")
        with password.open("x") as f:
            f.write(secrets.token_urlsafe(32))
    if not (PRIVATE / "client.key").exists():
        sp.run(["openssl", "req", "-new", "-x509", "-nodes", "-newkey", "rsa:3072",
                "-subj", "/CN=infra-hermes116", "-days", "730", "-addext", "extendedKeyUsage=clientAuth",
                "-keyout", PRIVATE / "client.key", "-out", PRIVATE / "client.pem"],
               check=True, stderr=sp.DEVNULL)
    sp.run(["openssl", "x509", "-in", PRIVATE / "client.pem", "-checkend", "604800", "-noout"], check=True)
    release = f"{VM}/releases/{REV}"
    guest(f"install -d -m755 {release}; tar -xzf - -C {release}", bundle())
    guest(f"install -d -m700 {VM}/tls; install -m644 /dev/stdin {VM}/tls/client-ca.pem",
          (PRIVATE / "client.pem").read_bytes())
    print(guest(f"cd {release}; bash guest.sh " + ("prepare" if prepare else "up"),
                None if prepare else password.read_bytes()+b"\n", timeout=380))
    if not prepare:
        guest(f"ln -sfn {release} {VM}/current")


def proxy_file(dest, data):
    # Read the inherited descriptor directly. An unprivileged LXC cannot
    # reopen a pipe owned by the host through /dev/stdin.
    program = """import os, sys
os.umask(0o077)
with open(sys.argv[1], 'xb') as f:
    f.write(sys.stdin.buffer.read())
"""
    sp.run(PCT + ["python3", "-c", program, str(dest)], input=data, check=True)
    if dest.read_bytes() != data:
        sys.exit("Proxy file verification failed")


def route():
    verify_infra()
    conf = NPM / "http.conf"
    include = b"include /data/nginx/custom/hermes116/route.conf;\n"
    if conf.exists() and conf.read_bytes() != include:
        sys.exit("Foreign NPM custom HTTP include. Refusing to replace it.")
    if CLIENT.is_symlink() or NPM.is_symlink() or conf.is_symlink():
        sys.exit("Unexpected proxy path.")
    sp.run(NGINX + ["-t"], check=True)
    home = "/srv/appdata/docker/infra-nginx-proxy-manager/data/nginx/custom"
    sp.run(PCT + ["install", "-d", "-m", "700", home, home + "/hermes116"], check=True)
    pem = guest(f"cat {VM}/tls/server.pem").encode()
    if not pem.startswith(b"-----BEGIN CERTIFICATE-----"):
        sys.exit("Missing upstream certificate")
    values = {"server.pem": pem, "client.pem": (PRIVATE / "client.pem").read_bytes(),
              "client.key": (PRIVATE / "client.key").read_bytes(), "route.conf": (HERE / "private.conf").read_bytes()}
    for name, value in values.items():
        dest = CLIENT / name
        if dest.exists() and dest.read_bytes() != value:
            sys.exit("Existing proxy material differs, review before changing " + name)
    for name, value in values.items():
        if not (CLIENT / name).exists():
            proxy_file(CLIENT / name, value)
    created = not conf.exists()
    if created:
        proxy_file(conf, include)
    try:
        sp.run(NGINX + ["-t"], check=True)
        sp.run(NGINX + ["-s", "reload"], check=True)
    except Exception:
        if created and conf.read_bytes() == include:
            conf.rename(CLIENT / "failed-include.txt")
        raise
    print("CT110 private HTTPS route loaded")


def timer():
    (BASE / "current.next").symlink_to(HERE)
    os.replace(BASE / "current.next", BASE / "current")
    for item in ("service", "timer"):
        path = HERE / ("hermes116-burn." + item)
        sp.run(["install", "-m644", path, "/etc/systemd/system/"], check=True)
    sp.run(["systemctl", "daemon-reload"], check=True)
    sp.run(["systemctl", "enable", "--now", "hermes116-burn.timer"], check=True)
    sp.run(["systemctl", "start", "hermes116-burn.service"], check=True)


def main():
    global REV
    os.umask(0o077)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("step", choices=["prepare", "up", "route", "timer", "tile", "check-tile"])
    step = parser.parse_args().step
    REV = (HERE / "DEPLOYED_COMMIT").read_text().strip()
    if not re.fullmatch("[0-9a-f]{40}", REV) or HERE != BASE / "releases" / REV:
        sys.exit("Run the committed scoped archive on afa")
    if os.uname().nodename.split(".")[0] != "afa" or "name: codex-dev" not in Path("/etc/pve/qemu-server/116.conf").read_text().splitlines():
        sys.exit("Unexpected host or VM identity")
    if step in ("prepare", "up"):
        setup(step == "prepare")
    elif step == "route":
        route()
    elif step == "timer":
        timer()
    else:
        verify_infra()
        opts = ["--check"] if step == "check-tile" else []
        sp.run(PCT + ["python3", "-"] + opts, input=(HERE / "tile.py").read_bytes(), check=True)


if __name__ == "__main__":
    main()

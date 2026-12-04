"""Configure the dedicated lab Nexus through its supported REST API."""
import base64
import json
import os
from pathlib import Path
import secrets
import urllib.error
import urllib.request

BASE = "http://127.0.0.1:8081/service/rest/v1"
admin_password = os.environ["NEXUS_ADMIN_PASSWORD"].strip()
auth = base64.b64encode(("admin:" + admin_password).encode()).decode()


def api(method, path, body=None, allow_404=False):
    data = None if body is None else json.dumps(body).encode()
    req = urllib.request.Request(BASE + path, data=data, method=method,
                                 headers={"Authorization": "Basic " + auth,
                                          "Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=60) as response:
            content = response.read()
            return json.loads(content) if content else None
    except urllib.error.HTTPError as error:
        if allow_404 and error.code == 404:
            return None
        raise SystemExit("Nexus API HTTP %d: %s %s. Complete initial setup in the Nexus UI if required."
                         % (error.code, method, path)) from None


repo = api("GET", "/repositories/apt/hosted/syspulse", allow_404=True)
if repo is None:
    api("POST", "/repositories/apt/hosted", {
        "name": "syspulse", "online": True,
        "storage": {"blobStoreName": "default", "strictContentTypeValidation": True,
                    "writePolicy": "ALLOW"},
        "apt": {"distribution": "stable"},
        "aptSigning": {"keypair": Path(".state/nexus-private.asc").read_text(),
                       "passphrase": ""}})
else:
    if repo["apt"]["distribution"] != "stable" or repo["storage"]["writePolicy"] != "ALLOW":
        raise SystemExit("Existing syspulse repository must use stable and writePolicy ALLOW")

role_id = "syspulse-deployer"
if api("GET", "/security/roles/" + role_id, allow_404=True) is None:
    api("POST", "/security/roles", {
        "id": role_id, "name": "SysPulse deployer", "description": "Publish and read syspulse APT",
        "privileges": ["nx-repository-view-apt-syspulse-" + action
                       for action in ["browse", "read", "add", "edit"]], "roles": []})

env_path = Path(".state/nexus.env")
users = api("GET", "/security/users?userId=deployer")
exists = any(user["userId"] == "deployer" for user in users)
if not env_path.exists():
    if exists:
        raise SystemExit("User deployer already exists but .state/nexus.env is missing; restore its credentials")
    password = secrets.token_urlsafe(30)
    env_path.write_text("NEXUS_HOST=127.0.0.1\nNEXUS_USER=deployer\nNEXUS_PASSWORD=" + password
                        + "\nVERIFY_NEXUS_HOST=nexus\nVERIFY_NETWORK=devops5\n")
    env_path.chmod(0o600)
else:
    values = dict(line.split("=", 1) for line in env_path.read_text().splitlines() if "=" in line)
    password = values["NEXUS_PASSWORD"]
if not exists:
    api("POST", "/security/users", {
        "userId": "deployer", "firstName": "SysPulse", "lastName": "CI",
        "emailAddress": "devops@example.com", "password": password,
        "status": "active", "roles": [role_id]})
print("Repository syspulse: apt/hosted, distribution stable, writePolicy ALLOW")
print("Deployer role: browse/read/add/edit for syspulse only")

"""Prints the Kubernetes files for one deploy to AWS. GitHub Actions runs it.

The image and the settings that are yours come from the environment, so they aren't in
the repository. The other settings are in deploy/kustomization.yaml.
"""

import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

DEPLOY = Path(__file__).parent.parent
SETTINGS = ("GOOGLE_CLIENT_IDS", "CONTACT_EMAIL")


def needed(name: str) -> str:
    value = os.getenv(name, "").strip()
    if not value or "\n" in value:
        sys.exit(f"{name} is not set. Add it in GitHub, under Settings > Secrets and "
                 "variables > Actions > Variables.")
    return value


domain = needed("DOMAIN")
if not re.fullmatch(r"([a-z0-9-]+\.)+[a-z]{2,}", domain):
    sys.exit(f"DOMAIN must look like api.example.com, not '{domain}'")
image, tag = needed("IMAGE").rsplit(":", 1)
overlay = {
    "apiVersion": "kustomize.config.k8s.io/v1beta1",
    "kind": "Kustomization",
    "namespace": "apex",
    "resources": ["../deploy", "address.yaml"],
    "images": [{"name": "apex-server", "newName": image, "newTag": tag}],
    "configMapGenerator": [
        {
            "name": "apex-settings",
            "behavior": "merge",
            "literals": [f"{name}={needed(name)}" for name in SETTINGS],
        }
    ],
}

with tempfile.TemporaryDirectory() as folder:
    shutil.copytree(DEPLOY, Path(folder, "deploy"))
    ours = Path(folder, "ours")
    ours.mkdir()
    address = (DEPLOY / "aws" / "address.yaml").read_text()
    (ours / "address.yaml").write_text(address.replace("host: DOMAIN", f"host: {domain}"))
    (ours / "kustomization.yaml").write_text(json.dumps(overlay))  # JSON is valid YAML
    sys.exit(subprocess.run(["kubectl", "kustomize", str(ours)]).returncode)

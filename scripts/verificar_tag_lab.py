"""Fail closed before publishing a fresh version of the public MLOP lab."""
import argparse
import json
import re
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import HTTPRedirectHandler, Request, build_opener

REGISTRY = "https://ghcr.io"
PACKAGE = "nicolas-ayala-collazos/mlop-lab"
BASELINE = "0.1.0"
ACCEPT = ", ".join((
    "application/vnd.oci.image.index.v1+json",
    "application/vnd.oci.image.manifest.v1+json",
    "application/vnd.docker.distribution.manifest.list.v2+json",
    "application/vnd.docker.distribution.manifest.v2+json",
))


class RegistryError(RuntimeError):
    """An existing tag or inconclusive lookup prevents publication."""


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def request(url, headers=None):
    """Only query the public registry; never use publication credentials."""
    try:
        with build_opener(NoRedirect()).open(
            Request(url, headers=headers or {}), timeout=15
        ) as response:
            return response.status, response.read(2_000_000)
    except HTTPError as error:
        return error.code, error.read(2_000_000)
    except (URLError, TimeoutError, OSError) as error:
        raise RegistryError("Registry transport failed; cannot establish tag absence") from error


def validate_version(version):
    if len(version) > 128 or not re.fullmatch(r"(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)", version):
        raise RegistryError("Use a new numeric MAJOR.MINOR.PATCH version")
    if version == BASELINE:
        raise RegistryError("The historical 0.1.0 tag is reserved")


def manifest_status(status, body):
    """A documented MANIFEST_UNKNOWN 404 is the only absent result."""
    if status == 200:
        return "exists"
    if status == 404:
        try:
            errors = json.loads(body)["errors"]
            if isinstance(errors, list) and errors and all(
                isinstance(e, dict) and e.get("code") == "MANIFEST_UNKNOWN"
                for e in errors
            ):
                return "absent"
        except (ValueError, KeyError, TypeError):
            pass
    raise RegistryError(f"Inconclusive registry response (HTTP {status})")


def require_new_tag(version, request_fn=request):
    """Require known public package visibility and explicit target absence."""
    validate_version(version)
    query = urlencode({"service": "ghcr.io", "scope": f"repository:{PACKAGE}:pull"})
    status, body = request_fn(f"{REGISTRY}/token?{query}")
    if status != 200:
        raise RegistryError(f"Registry token unavailable (HTTP {status})")
    try:
        token = json.loads(body)["token"]
        if not isinstance(token, str) or not token or any(c.isspace() for c in token):
            raise ValueError("invalid token")
    except (ValueError, KeyError, TypeError) as error:
        raise RegistryError("Registry returned an invalid token") from error
    headers = {"Authorization": f"Bearer {token}", "Accept": ACCEPT}

    def probe(tag):
        return manifest_status(*request_fn(f"{REGISTRY}/v2/{PACKAGE}/manifests/{tag}", headers))

    if probe(BASELINE) != "exists":
        raise RegistryError("Known public baseline is not visible; stop")
    if probe(version) != "absent":
        raise RegistryError(f"Tag {version} already exists; stop")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("version")
    args = parser.parse_args()
    try:
        require_new_tag(args.version)
    except RegistryError as exc:
        parser.exit(1, f"{exc}\n")
    print(f"Public registry confirms {args.version} is absent at check time")

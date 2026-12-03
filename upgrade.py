#!/usr/bin/env python3
"""Check the versions of the site dependencies and upgrade the outdated ones.

    ./upgrade.py          upgrade everything that is outdated
    ./upgrade.py --check  only report, do not change any file

Covers hugo (hugo/install.sh), package.json and the GitHub Actions workflows.
Exit status: 0 done, 1 something failed, 2 upgrades available (--check only).
"""

import argparse
import json
import re
import subprocess
import sys
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent
HUGO_INSTALL = ROOT / "hugo" / "install.sh"
PACKAGE = ROOT / "package.json"
PACKAGE_LOCK = ROOT / "package-lock.json"
WORKFLOWS = ROOT / ".github" / "workflows"

HUGO_RE = re.compile(r"^(HUGO_VERSION=)(\d+\.\d+\.\d+)$", re.M)
HUGO_URL_RE = re.compile(r"https://\S+?\.deb")
HUGO_ARCHS = ("amd64", "arm64")
# owner/repo[/path]@v1[.2[.3]], anything else (SHA, branch) is not matched
ACTION_RE = re.compile(
    r"(uses:\s*[\"']?)([\w.-]+/[\w.-]+)((?:/[\w./-]+)?@)v(\d+(?:\.\d+){0,2})(?=[\"'\s]|$)"
)
USES_RE = re.compile(r"uses:\s*[\"']?([^\"'\s#]+)")
NPM_RE = re.compile(r"([\^~]?)(\d+\.\d+\.\d+)")
NPM_SECTIONS = ("dependencies", "devDependencies", "optionalDependencies")


def parse(version):
    """Return a version like 1.2.3 as a tuple of numbers."""
    if not re.fullmatch(r"\d+(\.\d+)*", version):
        raise ValueError(f"unsupported version: {version!r}")
    return tuple(int(n) for n in version.split("."))


def request(url, method="GET"):
    req = urllib.request.Request(
        url, method=method, headers={"User-Agent": "upgrade.py"}
    )
    return urllib.request.urlopen(req, timeout=30)


def github_latest(repo):
    """Return the latest stable release of a GitHub repo, without the v."""
    # the redirect to the release page avoids the API rate limit
    with request(f"https://github.com/{repo}/releases/latest", "HEAD") as resp:
        url = resp.geturl()
    _, found, tag = url.partition("/releases/tag/")
    if not found:
        raise ValueError(f"no releases found for {repo}")
    tag = tag.removeprefix("v")
    parse(tag)
    return tag


def npm_latest(name):
    """Return the version the npm registry tags as latest."""
    quoted = urllib.parse.quote(name, safe="@")
    with request(f"https://registry.npmjs.org/{quoted}/latest") as resp:
        version = json.load(resp)["version"]
    parse(version)
    return version


class Upgrader:
    def __init__(self, check):
        self.check = check
        self.outdated = 0
        self.failed = 0

    def error(self, name, err):
        self.failed += 1
        sys.stdout.flush()
        print(f"{name}: ERROR: {err}", file=sys.stderr)

    def compare(self, name, current, latest):
        """Report the status and return True if there is a newer version."""
        if parse(latest) <= parse(current):
            print(f"{name}: {current} is up to date")
            return False
        self.outdated += 1
        print(f"{name}: {current} -> {latest}")
        return True

    def hugo(self):
        text = HUGO_INSTALL.read_text()
        match = HUGO_RE.search(text)
        if not match:
            raise ValueError(f"HUGO_VERSION not found in {HUGO_INSTALL}")
        url = HUGO_URL_RE.search(text)
        if not url:
            raise ValueError(f"download URL not found in {HUGO_INSTALL}")
        latest = github_latest("gohugoio/hugo")
        if not self.compare("hugo", match[2], latest):
            return
        # make sure install.sh will be able to download it
        for arch in HUGO_ARCHS:
            link = url[0].replace("${HUGO_VERSION}", latest).replace("${ARCH}", arch)
            try:
                request(link, "HEAD").close()
            except urllib.error.HTTPError as err:
                raise ValueError(
                    f"not upgraded, cannot download {link} ({err.code})"
                ) from err
        if not self.check:
            HUGO_INSTALL.write_text(HUGO_RE.sub(rf"\g<1>{latest}", text))

    def npm(self):
        package = json.loads(PACKAGE.read_text())
        changed = False
        for section in NPM_SECTIONS:
            for name, spec in package.get(section, {}).items():
                match = NPM_RE.fullmatch(spec)
                if not match:
                    print(f"{name}: {spec} skipped, not a plain version")
                    continue
                try:
                    latest = npm_latest(name)
                    outdated = self.compare(name, match[2], latest)
                except (OSError, ValueError, KeyError) as err:
                    self.error(name, err)
                    continue
                if outdated:
                    package[section][name] = match[1] + latest
                    changed = True
        if changed and not self.check:
            self.npm_install(package)

    def npm_install(self, package):
        backup = {
            path: path.read_bytes() if path.exists() else None
            for path in (PACKAGE, PACKAGE_LOCK)
        }
        try:
            PACKAGE.write_text(
                json.dumps(package, indent=2, ensure_ascii=False) + "\n"
            )
            subprocess.run(
                ["npm", "install", "--no-audit", "--no-fund"], cwd=ROOT, check=True
            )
        except BaseException:
            # do not leave package.json and the lock file out of sync
            for path, data in backup.items():
                if data is None:
                    path.unlink(missing_ok=True)
                else:
                    path.write_bytes(data)
            raise

    def actions(self):
        cache = {}

        def replace(match):
            prefix, repo, path, current = match.groups()
            name = repo + path.removesuffix("@")
            try:
                if repo not in cache:
                    cache[repo] = github_latest(repo)
                # keep the same precision: v4 -> v5, v4.1.0 -> v5.0.0
                size = len(current.split("."))
                latest = ".".join(cache[repo].split(".")[:size])
                if not self.compare(name, current, latest):
                    return match[0]
                # not every action publishes the short (v5) tags
                request(f"https://github.com/{repo}/tree/v{latest}", "HEAD").close()
            except (OSError, ValueError) as err:
                self.error(name, err)
                return match[0]
            return f"{prefix}{repo}{path}v{latest}"

        for workflow in sorted(WORKFLOWS.glob("*.y*ml")):
            text = workflow.read_text()
            for match in USES_RE.finditer(text):
                if not ACTION_RE.match(text, match.start()):
                    print(f"{match[1]}: skipped, not a version tag")
            new = ACTION_RE.sub(replace, text)
            if new != text and not self.check:
                workflow.write_text(new)

    def run(self):
        for step in (self.hugo, self.npm, self.actions):
            try:
                step()
            except (
                OSError, ValueError, KeyError, subprocess.CalledProcessError
            ) as err:
                self.error(step.__name__, err)
        if self.failed:
            return 1
        return 2 if self.check and self.outdated else 0


def main():
    parser = argparse.ArgumentParser(
        description="Check and upgrade the site dependencies."
    )
    parser.add_argument(
        "-c", "--check", action="store_true",
        help="only report, do not change any file",
    )
    return Upgrader(parser.parse_args().check).run()


if __name__ == "__main__":
    sys.exit(main())

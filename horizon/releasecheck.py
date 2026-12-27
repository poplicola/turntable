"""Verify copied release files and declared resources in every HTML page."""

from hashlib import sha256
from html.parser import HTMLParser
from pathlib import Path, PurePosixPath
import json
import re
from urllib.parse import unquote, urlsplit


def srcset_targets(value):
    """Read URL tokens and optional width/density descriptors without splitting URLs."""
    remaining = value or ""
    while remaining.strip(" ,\t\r\n\f"):
        remaining = remaining.lstrip(" ,\t\r\n\f")
        match = re.match(r"([^\t\r\n\f ]+)(.*)", remaining, re.S)
        url, remaining = match.groups()
        if url.endswith(","):
            yield url.rstrip(",")
            continue
        descriptor, comma, remaining = remaining.partition(",")
        descriptor = descriptor.strip()
        if descriptor and not re.fullmatch(r"(?:[1-9][0-9]*w|(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)x)", descriptor):
            raise ValueError(f"Unsupported srcset descriptor: {descriptor}")
        yield url
        if not comma:
            break


class Links(HTMLParser):
    def __init__(self):
        super().__init__()
        self.targets = []
        self.base_href = False

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == "base" and "href" in attrs:
            self.base_href = True
        for name in ("href", "src", "poster"):
            if name in attrs:
                self.targets.append(attrs[name] or "")
        if "srcset" in attrs:
            self.targets.extend(srcset_targets(attrs["srcset"]))


def local(root, name):
    path = PurePosixPath(name)
    if not name or path.is_absolute() or ".." in path.parts or "\\" in name:
        raise ValueError(f"Invalid release path: {name}")
    result = root / path
    for parent in (result, *result.parents):
        if parent == root:
            break
        if parent.is_symlink():
            raise ValueError(f"Symlinks are not portable release entries: {name}")
    if not result.resolve().is_relative_to(root) or not result.is_file():
        raise ValueError(f"Missing or outside release: {name}")
    return result


def inventory(root):
    files = set()
    for path in root.rglob("*"):
        if path.is_symlink():
            raise ValueError(f"Symlinks are not portable release entries: {path.relative_to(root)}")
        if path.is_file():
            files.add(path.relative_to(root).as_posix())
    return files


def verify(folder):
    """Check a full SHA256SUMS inventory and local resources in all HTML pages.

    This is file verification, not browser execution, cartridge replay or hardware QA.
    It never changes the receiving folder.
    """
    if Path(folder).is_symlink():
        raise ValueError("Choose the copied release folder, not a symlink")
    root = Path(folder).resolve()
    manifest = local(root, "SHA256SUMS.txt")
    original = manifest.read_bytes()
    expected = {}
    for line in original.decode("utf-8").splitlines():
        match = re.fullmatch(r"([0-9a-f]{64})  (.+)", line)
        if not match:
            raise ValueError("Malformed SHA256SUMS.txt entry")
        digest, name = match.groups()
        if name in expected or name == "SHA256SUMS.txt":
            raise ValueError(f"Duplicate or self-referencing release entry: {name}")
        local(root, name)
        expected[name] = digest
    if not expected or "Start Here.html" not in expected:
        raise ValueError("Release inventory must include Start Here.html")
    files = inventory(root)
    if files != set(expected) | {"SHA256SUMS.txt"}:
        raise ValueError("Release file inventory differs: " + ", ".join(sorted(files ^ (set(expected) | {"SHA256SUMS.txt"}))))
    for name, digest in expected.items():
        if sha256(local(root, name).read_bytes()).hexdigest() != digest:
            raise ValueError(f"Release checksum differs: {name}")
    # Every shipped HTML page is part of the offline experience, including
    # pages that are reached from a game rather than directly from the landing.
    pages = sorted(name for name in files if name.lower().endswith((".html", ".htm")))
    resources = {}
    for page in pages:
        parser = Links()
        parser.feed(local(root, page).read_text(encoding="utf-8"))
        if parser.base_href:
            raise ValueError(f"HTML base href is not supported in offline release checks: {page}")
        checked = set()
        for target in parser.targets:
            uri = urlsplit(target)
            # Embedded data and generated blob downloads carry no disk resource.
            if uri.scheme.lower() in ("data", "blob"):
                continue
            if uri.scheme or uri.netloc:
                raise ValueError(f"Offline page {page} needs a nonlocal resource: {target}")
            if not uri.path:
                continue
            decoded = unquote(uri.path)
            if "\\" in decoded or PurePosixPath(decoded).is_absolute():
                raise ValueError(f"Invalid resource in {page}: {target}")
            candidate = root / PurePosixPath(page).parent / decoded
            # Check lexical ancestors before resolve so an in-root symlink is
            # rejected even if it points to another file in the same release.
            for parent in (candidate, *candidate.parents):
                if parent == root:
                    break
                if parent.is_symlink():
                    raise ValueError(f"Symlinks are not portable resources: {page}: {target}")
            resolved = candidate.resolve()
            if not resolved.is_relative_to(root):
                raise ValueError(f"Outside release resource in {page}: {target}")
            name = resolved.relative_to(root).as_posix()
            local(root, name)
            if name not in files:
                raise ValueError(f"Unlisted resource in {page}: {target}")
            checked.add(name)
        resources[page] = sorted(checked)
    if manifest.read_bytes() != original:
        raise ValueError("Release manifest changed during verification")
    for name, digest in expected.items():
        if sha256(local(root, name).read_bytes()).hexdigest() != digest:
            raise ValueError(f"Release changed during verification: {name}")
    after = inventory(root)
    if after != files:
        raise ValueError("Release inventory changed during verification")
    return dict(format="Turntable Release Check 1", folder=str(root),
                files_verified=len(files), landing_resources_verified=len(resources["Start Here.html"]),
                html_pages_verified=len(pages),
                page_resources_verified=sum(map(len, resources.values())),
                page_resources=resources,
                manifest_sha256=sha256(original).hexdigest(),
                checked_page="Start Here.html",
                checked_attributes=["href", "src", "poster", "srcset"],
                css_resources="not checked", script_resources="not checked",
                fragment_targets="not checked", nested_page_links="verified declared href/src/poster/srcset",
                embedded_data_and_blob_urls="not checked",
                html_base_href="rejected",
                browser_runtime="not checked", native_replay="not run",
                hardware_verified=False)


def run(args):
    if args.out is not None and args.out.exists():
        raise FileExistsError(f"Keep the existing receipt and choose a new filename: {args.out}")
    if args.out is not None and args.out.resolve().is_relative_to(args.folder.resolve()):
        raise ValueError("Save the receipt outside the verified release folder")
    report = verify(args.folder)
    if args.out is not None:
        with args.out.open("x", encoding="utf-8") as f:
            json.dump(report, f, indent=2)
            f.write("\n")
    print(json.dumps(report, indent=2))
    return report


def main():
    """Run file verification without importing or installing game dependencies."""
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("-o", "--out", type=Path,
                        help="Write a fresh receipt outside the release folder")
    args = parser.parse_args()
    try:
        run(args)
    except (OSError, ValueError) as exc:
        parser.exit(2, f"{exc}\n")


if __name__ == "__main__":
    main()

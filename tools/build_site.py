"""Assemble the same static site locally and on GitHub Pages (standard library only)."""

import base64
import hashlib
from io import BytesIO
from pathlib import Path
import re
import shutil
import tarfile
from urllib.request import urlopen

ROOT = Path(__file__).resolve().parents[1]
PYODIDE_VERSION = "0.27.7"
PYODIDE_ARCHIVE = f"https://registry.npmjs.org/pyodide/-/pyodide-{PYODIDE_VERSION}.tgz"
PYODIDE_INTEGRITY = "RUSVJlhQdfWfgO9hVHCiXoG+nVZQRS5D9FzgpLJ/VcgGBLSAKoPL8kTiOikxbHQm1kRISeWUBdulEgO26qpSRA=="
PYODIDE_ASSETS = {
    "pyodide.js": "b4cb23a53aba19c221659b9fb40a2f18281d685691dc06647fb0afd0681baf98",
    "pyodide.asm.js": "6b4c90de5b7172873f04f21884d0e9d2274e305fe32116558fe3e4fbe3618d51",
    "pyodide.asm.wasm": "a50dd1843f805a0b7c45b61037ee0d7b26dfe85efe0e18ef95a34ad24e401f5f",
    "python_stdlib.zip": "16611534726e5d8ac2bd8f926410b2dcb8d6f49aa24913463533b457a2115c16",
    "pyodide-lock.json": "9c45b916001a750f4102fc287494f3eab215909c7535c626a20db80fd6333e2c",
}


def install_pyodide(destination):
    runtime = destination / "pyodide" / PYODIDE_VERSION
    if all((runtime / name).is_file() and hashlib.sha256((runtime / name).read_bytes()).hexdigest() == digest
           for name, digest in PYODIDE_ASSETS.items()):
        return

    with urlopen(PYODIDE_ARCHIVE, timeout=30) as response:
        archive = response.read(32 * 1024 * 1024)
    if base64.b64encode(hashlib.sha512(archive).digest()).decode() != PYODIDE_INTEGRITY:
        raise ValueError("A integridade do pacote Pyodide não confere.")

    runtime.mkdir(parents=True, exist_ok=True)
    with tarfile.open(fileobj=BytesIO(archive), mode="r:gz") as package:
        for name, digest in PYODIDE_ASSETS.items():
            with package.extractfile(f"package/{name}") as source:
                data = source.read()
            if hashlib.sha256(data).hexdigest() != digest:
                raise ValueError(f"A integridade de {name} não confere.")
            (runtime / name).write_bytes(data)


def build(*, with_pyodide=False):
    destination = ROOT / "_site"
    destination.mkdir(exist_ok=True)
    if with_pyodide:
        install_pyodide(destination)
    sources = sorted(source for source in (ROOT / "web").iterdir()
                     if source.is_file() and source.suffix in {".html", ".css", ".js", ".py", ".svg", ".png", ".webp"})
    modules = sorted((ROOT / "battle_simulator").glob("*.py"))
    project = (ROOT / "pyproject.toml").read_text(encoding="utf-8")
    version = re.search(r'^version = "([^"]+)"', project, re.MULTILINE).group(1)
    digest = hashlib.sha256(version.encode())
    for source in sources + modules:
        digest.update(source.relative_to(ROOT).as_posix().encode())
        digest.update(source.read_bytes())
    asset_version = digest.hexdigest()[:16]
    for source in sources:
        if source.suffix == ".html":
            content = source.read_text(encoding="utf-8")
            content = content.replace("__PYODIDE_VERSION__", PYODIDE_VERSION)
            content = re.sub(r'((?:src|href)="[\w.-]+\.(?:js|css))(?:\?v=[^"]*)?"',
                             rf'\1?v={asset_version}"', content)
            content = re.sub(r'(<span data-app-version>).*?(</span>)',
                             rf'\g<1>v{version}\2', content)
            (destination / source.name).write_text(content, encoding="utf-8")
        elif source.suffix == ".css":
            content = source.read_text(encoding="utf-8")
            content = re.sub(r'url\("([\w.-]+\.(?:svg|png|webp))"\)',
                             rf'url("\1?v={asset_version}")', content)
            (destination / source.name).write_text(content, encoding="utf-8")
        else:
            shutil.copy2(source, destination / source.name)
    package = destination / "battle_simulator"
    package.mkdir(exist_ok=True)
    for source in modules:
        shutil.copy2(source, package / source.name)
    (destination / ".nojekyll").touch()
    print(f"Site ready: {destination}")


if __name__ == "__main__":
    build(with_pyodide=True)

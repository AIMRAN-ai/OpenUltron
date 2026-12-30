"""Build from the repository root after npm run build in frontend/."""

import hashlib
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

UV_SHA256 = "bf2aa77b0798ddc74520593c4a89f37deca603761eec08a792587a934f42ecb3"


def build(wheel: Path, output: Path) -> None:
    if hashlib.sha256(wheel.read_bytes()).hexdigest() != UV_SHA256:
        raise ValueError("Expected official uv 0.14.0 win_amd64 wheel")
    static = Path("src/ultron/server/static")
    if "<title>Ultron</title>" not in (static / "index.html").read_text("utf-8"):
        raise ValueError("Build the frontend first")
    tracked = subprocess.check_output(
        [
            "git",
            "ls-files",
            "-z",
            "--",
            "src/ultron",
            "scripts/install",
            "configs/ultron/examples",
            "Start Ultron.cmd",
            "pyproject.toml",
            "uv.lock",
            "README.md",
            "docs/workspaces.md",
            "assets/ultron-workspaces.gif",
            "docs/windows-native.md",
            "docs/pilot-controls.md",
            "LICENSE",
            "NOTICE",
        ]
    )
    files = {Path(name) for name in tracked.decode().split("\0") if name}
    files.update(p for p in static.rglob("*") if p.is_file())
    go = Path(subprocess.check_output(["go", "env", "GOROOT"], text=True).strip())
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp)
        shutil.copy(Path(__file__).with_name("main.go"), work)
        with (
            ZipFile(work / "payload.zip", "w", ZIP_DEFLATED) as z,
            ZipFile(wheel) as uv,
        ):
            for path in sorted(files):
                if path.is_symlink() or path.suffix in {".env", ".key", ".pem"}:
                    raise ValueError(path)
                z.write(path)
            z.writestr(".bundled-hud", "1")
            z.write(go / "LICENSE", "licenses/Go.txt")
            z.writestr("uv.exe", uv.read("uv-0.14.0.data/scripts/uv.exe"))
            for name in uv.namelist():
                if "/licenses/" in name:
                    z.writestr("licenses/uv/" + Path(name).name, uv.read(name))
        env = dict(os.environ, GOOS="windows", GOARCH="amd64", CGO_ENABLED="0")
        subprocess.run(
            [
                "go",
                "build",
                "-trimpath",
                "-ldflags=-s -w",
                "-o",
                str(output.resolve()),
                "main.go",
            ],
            cwd=work,
            env=env,
            check=True,
        )
        if os.environ.get("CHECK_EXTRACTION") == "1":
            subprocess.run(
                [
                    "go",
                    "run",
                    "main.go",
                    "--extract",
                    str(output.resolve().with_suffix(".files")),
                ],
                cwd=work,
                check=True,
            )


if __name__ == "__main__":
    build(Path(sys.argv[1]), Path(sys.argv[2]))

import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tarfile
from urllib.request import urlretrieve
import zipfile

HERE = Path(__file__).resolve().parent
FIRMWARE = HERE.parent
WINDOWS = os.name == "nt"
NAME = "AntennaDrive"
PLATFORM = "Windows-x64" if WINDOWS else "Linux-x64"
AVR_URL = ("https://downloads.arduino.cc/tools/"
           "avr-gcc-7.3.0-atmel3.6.1-arduino7-x86_64-pc-linux-gnu.tar.bz2")
AVR_SHA256 = "bd8c37f6952a2130ac9ee32c53f6a660feb79bee8353c8e289eb60fdcefed91e"
WASM_RELEASE = ("https://github.com/pcbkit-io/toolchain/releases/download/"
                "avr-gcc-15.2.0-pcbkit-4/")
WASM_FILES = {
    "cc1.js": "7056343b513a08383036f24343421dba164b9c3f276c6c756ab4e724793dffd0",
    "cc1.wasm": "99bb2d58f7144e8e4db403dd61a242b42c04f3f651dfaa2fc489a9d33903a1e9",
    "avr-as.js": "f2a8cb8a2fdc154218e409c6fa1f479ea13da22a23c1eeab91a983e7bdb3bc78",
    "avr-ld.js": "a30ba2b9f21076732b3adbe961b7afd53359c4a0e094fd1081b5929b4b3b4db3",
    "objcopy.js": "18cff8f62f630b7fcb2714521c26d9070754957a108f0e85b04a61e6d373a97d",
    "sdk.bin": "457ad6f18818f873810233611f0b8209786276d9c09340227bff794e31fb6c45",
    "licenses.tar.gz": "8afae9cb76c5b4ac7063bcec2d235fb27cd034e42f8d62c7f3d1a09ba1f559bc",
    "NOTICE.json": "48fa583b3b925d04ba1a091498d28fbb8768dae84bddc985fd441a0c93010b6f"
}
NODE_URL = "https://nodejs.org/dist/v22.23.1/node-v22.23.1-win-x64.zip"
NODE_SHA256 = "7df0bc9375723f4a86b3aa1b7cc73342423d9677a8df4538aca31a049e309c29"
NODE_EXE_SHA256 = "f8d162c0641dcee512132f3bcf8a68169c7ecb852efd8e1a46c9fec5a0f469ed"


def verified_download(url, checksum, directory):
    archive = directory / url.rsplit("/", 1)[-1]
    urlretrieve(url, archive)
    with archive.open("rb") as binary:
        if hashlib.file_digest(binary, "sha256").hexdigest() != checksum:
            raise ValueError(f"Empreinte SHA-256 incorrecte pour {archive.name}")
    return archive


def run(*args):
    subprocess.run(args, check=True)


def windows_metadata(output, version):
    numbers = tuple(map(int, version.split(".")))
    resource = output / "version.txt"
    resource.write_text(
        f"""VSVersionInfo(
    ffi=FixedFileInfo(filevers={(*numbers, 0)}, prodvers={(*numbers, 0)},
                      mask=63, flags=0, OS=4, fileType=1, subtype=0, date=(0, 0)),
    kids=[
        StringFileInfo([StringTable('040904b0', [
            StringStruct('FileDescription', 'AntennaDrive firmware generator'),
            StringStruct('FileVersion', {version!r}),
            StringStruct('OriginalFilename', 'AntennaDrive.exe'),
            StringStruct('ProductName', 'AntennaDrive 12V'),
            StringStruct('ProductVersion', {version!r}),
        ])]),
        VarFileInfo([VarStruct('Translation', [1033, 1200])]),
    ],
)""", encoding="utf-8"
    )
    return ["--version-file", resource]


def slim_sdk(sdk, destination):
    blob = sdk.read_bytes()
    if blob[:8] != b"PCBSDK01":
        raise ValueError("Format du SDK AVR inattendu")
    start = 12 + int.from_bytes(blob[8:12], "little")
    index = json.loads(blob[12:start])
    contents = bytearray()
    entries = []
    for entry in index:
        name = entry["path"]
        if not (name.startswith(("/sysroot/avr/include/", "/sysroot/gcc-include/"))
                or name in ("/sysroot/avr/lib/ldscripts/avr25.x",
                            "/sysroot/libgcc/avr25/libgcc.a",
                            "/sysroot/avr/lib/avr25/crtattiny85.o",
                            "/sysroot/avr/lib/avr25/libattiny85.a",
                            "/sysroot/avr/lib/avr25/libc.a")):
            continue
        begin = start + entry["offset"]
        length = entry["length"]
        entries.append({"path": name, "offset": len(contents), "length": length})
        contents.extend(blob[begin:begin + length])
    encoded = json.dumps(entries, separators=(",", ":")).encode()
    destination.write_bytes(b"PCBSDK01" + len(encoded).to_bytes(4, "little") + encoded + contents)


def windows_resources(output, app):
    build = output / "Compilateur WebAssembly"
    build.mkdir()
    downloads = output / "dependencies"
    downloads.mkdir()
    notices = app / "Licences"
    notices.mkdir()
    for name in ("Python-3.12.10.txt", "tcl-8.6.txt", "tk-8.6.txt"):
        shutil.copyfile(HERE / "Licences" / name, notices / name)
    for name, checksum in WASM_FILES.items():
        artifact = verified_download(WASM_RELEASE + name, checksum, downloads)
        if name == "sdk.bin":
            slim_sdk(artifact, build / name)
        elif name == "licenses.tar.gz":
            with tarfile.open(artifact, "r:gz") as archive:
                archive.extractall(notices / "PCBKit", filter="data")
        elif name == "NOTICE.json":
            shutil.copyfile(artifact, notices / name)
        else:
            shutil.copyfile(artifact, build / name)
    node = verified_download(NODE_URL, NODE_SHA256, downloads)
    with zipfile.ZipFile(node) as archive:
        prefix = "node-v22.23.1-win-x64/"
        exe = archive.read(prefix + "node.exe")
        if hashlib.sha256(exe).hexdigest() != NODE_EXE_SHA256:
            raise ValueError("Empreinte de node.exe invalide")
        (build / "node.exe").write_bytes(exe)
        (notices / "Node.js.txt").write_bytes(archive.read(prefix + "LICENSE"))
    shutil.copyfile(HERE / "compiler_avr.cjs", build / "compiler_avr.cjs")
    shutil.copyfile(HERE / "SOURCES-WINDOWS.txt", app / "SOURCES-WINDOWS.txt")
    return [
        "--onefile", "--noupx",
        "--add-data", f"{build}:compilateur",
        "--add-data", f"{FIRMWARE / 'antenne_banc_5A.c'}:.",
    ]


def package(output, version):
    output.mkdir()
    app = output / "Application portable" / NAME
    if WINDOWS:
        app.mkdir(parents=True)
        packaging = windows_resources(output, app)
        metadata = windows_metadata(output, version)
        dist = app
    else:
        packaging = ["--onedir"]
        metadata = []
        dist = app.parent
    run(sys.executable, "-m", "PyInstaller", "--noconfirm", "--windowed",
        "--name", NAME, "--specpath", output, "--workpath", output / "build",
        "--distpath", dist, *packaging, *metadata, HERE / "generateur.py")
    if not WINDOWS:
        archive = verified_download(AVR_URL, AVR_SHA256, output)
        extracted = output / "avr"
        with tarfile.open(archive, "r:bz2") as source:
            source.extractall(extracted, filter="data")
        compiler = next(extracted.glob("*/bin/avr-gcc"))
        compiler.parent.parent.rename(app / "avr-tools")
        shutil.copyfile(HERE / "SOURCES-AVR.txt", app / "SOURCES-AVR.txt")
        shutil.copyfile(FIRMWARE / "antenne_banc_5A.c", app / "antenne_banc_5A.c")
        shutil.copytree(HERE / "Licences", app / "Licences")
    shutil.copyfile(HERE / "LISEZ-MOI.txt", app / "LISEZ-MOI.txt")

    verify_package(app, output / "Essai avec espaces")

    # Keep Linux file permissions and symlinks in a tarball.
    extension = "zip" if WINDOWS else "gztar"
    filename = shutil.make_archive(str(output / f"{NAME}-{PLATFORM}"), extension,
                                   app.parent, app.name)
    print(filename)


def verify_package(app, results):
    results.mkdir()
    executable = app / (NAME + ".exe" if WINDOWS else NAME)
    if WINDOWS:
        isolated = results / "Application Windows isolée"
        isolated.mkdir()
        executable = Path(shutil.copy2(executable, isolated))
    command = [executable, "--verify-bundle", results]
    if not WINDOWS:
        command = ["xvfb-run", "-a", *command]
    check = subprocess.run(command, cwd=executable.parent, timeout=120)
    error = results / "erreur.txt"
    if error.exists():
        print(error.read_text(encoding="utf-8"), file=sys.stderr)
    check.check_returncode()
    if WINDOWS and (results / "node-sha256.txt").read_text() != NODE_EXE_SHA256:
        raise ValueError("Empreinte du moteur Node.js embarqué invalide")
    baseline = (FIRMWARE / "antenne_banc_5A.hex").read_bytes().splitlines()
    default = (results / "defaut.hex").read_bytes().splitlines()
    references = (results / "reperes.hex").read_bytes().splitlines()
    custom = (results / "personnalise.hex").read_bytes().splitlines()
    if (not WINDOWS and default != baseline) or default != references or custom == default:
        raise ValueError("Le firmware généré ne correspond pas au résultat attendu")
    print("Fenêtre ouverte et HEX par défaut, repères et réglages personnalisés vérifiés.")


if __name__ == "__main__":
    if len(sys.argv) == 4 and sys.argv[1] == "--verify":
        verify_package(Path(sys.argv[2]).resolve(), Path(sys.argv[3]).resolve())
    else:
        version = sys.argv[2] if len(sys.argv) > 2 else "0.0.0"
        if not re.fullmatch(r"(?:0|[1-9][0-9]{0,4})(?:\.(?:0|[1-9][0-9]{0,4})){2}", version):
            raise ValueError("Version attendue au format MAJEUR.MINEUR.CORRECTIF")
        if any(int(part) > 65535 for part in version.split(".")):
            raise ValueError("Composant de version Windows supérieur à 65535")
        package(Path(sys.argv[1]).resolve(), version)

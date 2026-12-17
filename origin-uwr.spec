from PyInstaller.utils.hooks import collect_submodules


def is_needed(name):
    return ".tests" not in name


analysis = Analysis(
    ["launcher.py"],
    pathex=["src"],
    datas=[("src/origin_uwr/resources", "origin_uwr/resources")],
    hiddenimports=[
        *collect_submodules("scipy", filter=is_needed),
        "matplotlib.backends.backend_pdf",
        "matplotlib.backends.backend_svg",
        "matplotlib.pyplot",
    ],
    excludes=["tkinter", "pytest", "IPython"],
)
archive = PYZ(analysis.pure)
program = EXE(
    archive,
    analysis.scripts,
    exclude_binaries=True,
    name="Origin UWr",
    console=False,
)
COLLECT(program, analysis.binaries, analysis.datas, name="Origin UWr")

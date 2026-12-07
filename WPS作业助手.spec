# -*- mode: python ; coding: utf-8 -*-
import os

# SPECPATH 由 PyInstaller 注入，指向本 spec 所在目录，保证换机/换路径可构建。
BASE_DIR = os.path.abspath(SPECPATH)

# 只声明真正需要的隐藏模块；不再使用 collect_all，避免把测试、示例、
# 可选依赖与不使用的插件一并打包（此前 numpy 就因此多出约 26 MB）。
hiddenimports = [
    'wps_core',
    'wps_core.cli',
    'wps_core.config',
    'wps_core.copier',
    'wps_core.hashing',
    'wps_core.models',
    'wps_core.opencheck',
    'wps_core.originals',
    'wps_core.runner',
    'wps_core.scanner',
    'PIL.ImageTk',
    'docx',
    'openpyxl',
    'pptx',
    'lxml.etree',
    # 排除 _hashlib（它会带入约 7 MB OpenSSL）后，hashlib 需要这些内置实现。
    '_md5',
    '_sha1',
    '_sha256',
    '_sha512',
]

# 明确排除：数值计算/绘图、网络、文档未使用的重型可选依赖与插件。
excludes = [
    'numpy',
    'pandas',
    'scipy',
    'matplotlib',
    'yaml',
    'charset_normalizer',
    'asyncio',
    'ssl',
    '_ssl',
    '_hashlib',
    'PIL.AvifImagePlugin',
    'PIL.ImageQt',
    'PIL.SpiderImagePlugin',
    'lxml.html',
    'lxml.objectify',
    'lxml.isoschematron',
    'lxml.doctestcompare',
    'lxml.cssselect',
    'lxml.sax',
    'lxml.ElementInclude',
    'tkinter.test',
    'unittest',
    'doctest',
    'pydoc',
    'pdb',
]

a = Analysis(
    [os.path.join(BASE_DIR, '启动WPS作业助手.pyw')],
    pathex=[BASE_DIR],
    binaries=[],
    datas=[],
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=excludes,
    noarchive=False,
    optimize=0,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    [],
    name='WPS作业助手',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
)

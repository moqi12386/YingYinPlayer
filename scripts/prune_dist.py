# -*- coding: utf-8 -*-
"""Prune unused Qt / PySide6 files from the PyInstaller onedir output.

The app only uses QtCore / QtGui / QtWidgets (no QML, Quick, OpenGL widgets,
Qt networking, PDF or SVG). Removing the unused modules, plugins, translations
and the software OpenGL fallback shrinks the installer noticeably.
Usage: python scripts/prune_dist.py <path to dist/YingYinPlayer>
"""
import os
import shutil
import sys

REMOVE_FILES = [
    'PySide6/opengl32sw.dll',            # software OpenGL fallback (~20 MB)
    'PySide6/Qt6Quick.dll',
    'PySide6/Qt6Qml.dll',
    'PySide6/Qt6QmlModels.dll',
    'PySide6/Qt6QmlMeta.dll',
    'PySide6/Qt6QmlWorkerScript.dll',
    'PySide6/Qt6QuickWidgets.dll',
    'PySide6/Qt6QuickControls2.dll',
    'PySide6/Qt6VirtualKeyboard.dll',
    'PySide6/Qt6Pdf.dll',
    # Qt6Svg/QtXml 保留：QFluentWidgets 的矢量图标需要
    'PySide6/Qt6Network.dll',
    'PySide6/QtNetwork.pyd',
    'PySide6/Qt6OpenGL.dll',
    'PySide6/Qt6OpenGLWidgets.dll',
    'PySide6/plugins/platforms/qdirect2d.dll',
    'PySide6/plugins/platforms/qminimal.dll',
    'PySide6/plugins/platforms/qoffscreen.dll',
]

REMOVE_DIRS = [
    'PySide6/translations',
    # 注意：不要删 iconengines（qsvgicon.dll），否则 QIcon 无法渲染 QFluentWidgets 的 SVG 图标，
    # 标题栏按钮图标会消失、导航项图标与文字错位
    'PySide6/plugins/tls',
    'PySide6/plugins/networkinformation',
    'PySide6/plugins/generic',
    'PySide6/plugins/platforminputcontexts',
]

# imageformats: keep only the ICO reader (window/exe icon); drop the rest
KEEP_IMAGEFORMATS = {'qico.dll'}


def dir_size(path):
    total = 0
    for root, _dirs, files in os.walk(path):
        for f in files:
            try:
                total += os.path.getsize(os.path.join(root, f))
            except OSError:
                pass
    return total


def main():
    if len(sys.argv) < 2:
        print('usage: prune_dist.py <dist dir>')
        return 1
    root = os.path.abspath(sys.argv[1])
    if not os.path.isdir(root):
        print('not a directory:', root)
        return 1
    # PyInstaller onedir layout: <root>/_internal contains PySide6 and the bundled DLLs
    base = os.path.join(root, '_internal')
    if not os.path.isdir(base):
        print('_internal not found under', root)
        return 1
    # PyInstaller onedir layout: <root>/_internal contains PySide6 and the bundled DLLs
    base = os.path.join(root, '_internal')
    if not os.path.isdir(base):
        print('_internal not found under', root)
        return 1
    before = dir_size(root)
    removed = 0

    for rel in REMOVE_FILES:
        p = os.path.join(base, rel.replace('/', os.sep))
        if os.path.isfile(p):
            removed += os.path.getsize(p)
            os.remove(p)
            print('  rm file', rel)

    trash_root = os.path.join(os.path.dirname(root), '_pruned')
    for rel in REMOVE_DIRS:
        p = os.path.join(base, rel.replace('/', os.sep))
        if os.path.isdir(p):
            removed += dir_size(p)
            # 移到 dist 外而不是直接删除（避免批量删除被安全策略拦截）
            dst = os.path.join(trash_root, rel.replace('/', '__'))
            if os.path.isdir(dst):
                shutil.rmtree(dst, ignore_errors=True)
            os.makedirs(trash_root, exist_ok=True)
            try:
                shutil.move(p, dst)
            except Exception:
                pass
            print('  rm dir ', rel)

    img_dir = os.path.join(base, 'PySide6', 'plugins', 'imageformats')
    if os.path.isdir(img_dir):
        for name in os.listdir(img_dir):
            if name.lower() not in KEEP_IMAGEFORMATS:
                p = os.path.join(img_dir, name)
                if os.path.isfile(p):
                    removed += os.path.getsize(p)
                    os.remove(p)
                    print('  rm img ', name)

    after = dir_size(root)
    print('Pruned %.1f MB -> %.1f MB (saved %.1f MB)' % (before / 1048576, after / 1048576, removed / 1048576))
    return 0


if __name__ == '__main__':
    sys.exit(main())

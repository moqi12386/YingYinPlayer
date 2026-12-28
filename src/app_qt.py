# -*- coding: utf-8 -*-
"""影音播放器 —— 基于 mpv 内核（--wid 嵌入 + IPC 控制）的 Windows 单窗口 GUI 播放器。

界面：PySide6 自绘无边框深色窗口、矢量图标、中文界面、无级调速面板、
      播放列表（长文件名自动滚动、右键菜单）、均衡器、转码器、在线字幕搜索。
功能：本地/文件夹/URL 播放、最近播放、M3U 导入导出、循环/随机/A-B、逐帧/章节/跳转、
      音视频轨与字幕轨选择、双字幕、滤镜、GLSL 着色器、均衡器、录制、转码、
      截图、全屏/置顶、续播、视频区鼠标手势、设置持久化。
许可证：GPL-3.0-or-later（详见项目根目录 LICENSE 与 THIRD_PARTY_NOTICES.md）。
"""
import os
import sys
import json
import random
import shutil
import subprocess
import threading
import time
import hashlib
import zipfile
import io
import urllib.request
import urllib.parse
from datetime import datetime
from string import Template

from PySide6.QtCore import (Qt, QTimer, Signal, QRectF, QPointF, QPoint, QSize, QByteArray, QEvent, QUrl, QObject)
from PySide6.QtGui import (QPainter, QColor, QBrush, QLinearGradient, QPen, QPainterPath,
                           QShortcut, QKeySequence, QFont, QFontMetrics, QIcon, QPixmap, QDesktopServices,
                           QCursor)
from PySide6.QtWidgets import (QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
                               QLabel, QPushButton, QListWidget, QFileDialog, QSlider,
                               QSizePolicy, QFrame, QMessageBox, QMenu, QStyledItemDelegate,
                               QStyle, QAbstractItemView, QInputDialog, QDoubleSpinBox,
                               QAbstractSpinBox, QDialog, QComboBox, QLineEdit, QProgressBar,
                               QCheckBox, QListWidgetItem)

from mpvipc import MPV

from qfluentwidgets import (FluentWindow, FluentIcon, TransparentToolButton, TransparentPushButton,
                            PrimaryToolButton, RoundMenu, Action, Slider as FluentSlider,
                            Theme as FluentTheme, setTheme as set_fluent_theme,
                            isDarkTheme, qconfig as fluent_config,
                            SettingCardGroup, ComboBoxSettingCard, SwitchSettingCard,
                            PushSettingCard, OptionsConfigItem, OptionsValidator,
                            ScrollArea, setThemeColor, themeColor, NavigationItemPosition,
                            TitleLabel)

BASE = os.path.dirname(os.path.abspath(__file__))
APP_NAME = '影音播放器'
CFG_DIR = os.path.join(os.environ.get('APPDATA', BASE), 'YingYinPlayer')
CFG_FILE = os.path.join(CFG_DIR, 'state.json')


def _pictures_dir():
    p = os.path.join(os.path.expanduser('~'), 'Pictures')
    return p if os.path.isdir(p) else os.path.expanduser('~')


def _videos_dir():
    p = os.path.join(os.path.expanduser('~'), 'Videos')
    return p if os.path.isdir(p) else os.path.expanduser('~')


SHOT_DIR = os.path.join(_pictures_dir(), '影音播放器截图')
REC_DIR = os.path.join(_videos_dir(), '影音播放器录制')
WL_DIR = os.path.join(CFG_DIR, 'watch_later')
MENU_ARROW = os.path.join(CFG_DIR, 'menu_arrow.png')
SHADER_DIR = os.path.join(CFG_DIR, 'shaders')
THUMB_DIR = os.path.join(CFG_DIR, 'thumbs')
SUB_DIR = os.path.join(CFG_DIR, 'subtitles')

# ============================================================ 主题 / 外观风格
THEMES = {
    'dark': {
        'label': '深色（默认）',
        'bg': '#0f1115', 'panel': '#12151b', 'card': '#171b24', 'card2': '#1c212b',
        'input': '#0f1115', 'border': '#232833', 'border2': '#2b303b', 'border3': '#3d4759',
        'text': '#e8eaed', 'text2': '#c9d1e0', 'text_dim': '#8b919e', 'text_muted': '#6f7787',
        'text_faint': '#565d6c', 'text_disabled': '#5b6270',
        'accent': '#4f8cff', 'accent_hover': '#6aa4ff', 'accent_pressed': '#3b74e0',
        'accent2': '#8b5cf6', 'on_accent': '#ffffff',
        'accent_text': '#6aa4ff', 'accent_soft': '#1e3050',
        'hover_bg': '#1e2430', 'pressed_bg': '#273042', 'menu_sel': '#243049',
        'selected': '#1d2a44', 'hover_row': '#1a1f2a',
        'row_text': '#9aa3b2', 'row_text_hover': '#e8eaed', 'row_text_sel': '#ffffff',
        'track': '#2b303b', 'knob': '#ffffff', 'scroll': '#2f3542', 'scroll_hover': '#414a5c',
        'menu_bg': '#171b24', 'tooltip_bg': '#1c212b', 'tooltip_border': '#2f3644',
        'dot': '#3a4150', 'danger': '#e5484d', 'danger_pressed': '#c93b40', 'ok': '#6fbf73',
        'win_border': '#232833',
    },
    'win11_light': {
        'label': 'Windows 11 浅色',
        'bg': '#f3f3f3', 'panel': '#f3f3f3', 'card': '#ffffff', 'card2': '#f9f9f9',
        'input': '#ffffff', 'border': '#e5e5e5', 'border2': '#d6d6d6', 'border3': '#b8b8b8',
        'text': '#1a1a1a', 'text2': '#1a1a1a', 'text_dim': '#5d5d5d', 'text_muted': '#767676',
        'text_faint': '#8a8a8a', 'text_disabled': '#a0a0a0',
        'accent': '#0067c0', 'accent_hover': '#1975c5', 'accent_pressed': '#005a9e',
        'accent2': '#0078d4', 'on_accent': '#ffffff',
        'accent_text': '#0067c0', 'accent_soft': '#cce4f7',
        'hover_bg': '#eaeaea', 'pressed_bg': '#dcdcdc', 'menu_sel': '#e6f0fa',
        'selected': '#cce4f7', 'hover_row': '#ededed',
        'row_text': '#4a4a4a', 'row_text_hover': '#1a1a1a', 'row_text_sel': '#1a1a1a',
        'track': '#d6d6d6', 'knob': '#0067c0', 'scroll': '#c2c2c2', 'scroll_hover': '#a6a6a6',
        'menu_bg': '#ffffff', 'tooltip_bg': '#ffffff', 'tooltip_border': '#d6d6d6',
        'dot': '#b0b0b0', 'danger': '#c42b1c', 'danger_pressed': '#a52619', 'ok': '#0f7b0f',
        'win_border': '#d6d6d6',
    },
    'win11_dark': {
        'label': 'Windows 11 深色',
        'bg': '#202020', 'panel': '#272727', 'card': '#2c2c2c', 'card2': '#323232',
        'input': '#2d2d2d', 'border': '#3d3d3d', 'border2': '#454545', 'border3': '#5a5a5a',
        'text': '#ffffff', 'text2': '#f0f0f0', 'text_dim': '#c8c8c8', 'text_muted': '#a0a0a0',
        'text_faint': '#8a8a8a', 'text_disabled': '#7a7a7a',
        'accent': '#60cdff', 'accent_hover': '#7ad5ff', 'accent_pressed': '#4cc2f1',
        'accent2': '#60cdff', 'on_accent': '#000000',
        'accent_text': '#60cdff', 'accent_soft': '#1f3a4a',
        'hover_bg': '#333333', 'pressed_bg': '#3f3f3f', 'menu_sel': '#3a3a3a',
        'selected': '#2d4456', 'hover_row': '#2f2f2f',
        'row_text': '#c4c4c4', 'row_text_hover': '#ffffff', 'row_text_sel': '#ffffff',
        'track': '#494949', 'knob': '#60cdff', 'scroll': '#5a5a5a', 'scroll_hover': '#7a7a7a',
        'menu_bg': '#2c2c2c', 'tooltip_bg': '#2c2c2c', 'tooltip_border': '#454545',
        'dot': '#6a6a6a', 'danger': '#ff99a4', 'danger_pressed': '#c42b1c', 'ok': '#6ccb5f',
        'win_border': '#3d3d3d',
    },
    'oled': {
        'label': '纯黑（OLED）',
        'bg': '#000000', 'panel': '#070707', 'card': '#101010', 'card2': '#151515',
        'input': '#0a0a0a', 'border': '#1c1c1c', 'border2': '#262626', 'border3': '#3a3a3a',
        'text': '#f2f2f2', 'text2': '#d8d8d8', 'text_dim': '#9a9a9a', 'text_muted': '#7a7a7a',
        'text_faint': '#555555', 'text_disabled': '#555555',
        'accent': '#4f8cff', 'accent_hover': '#6aa4ff', 'accent_pressed': '#3b74e0',
        'accent2': '#8b5cf6', 'on_accent': '#ffffff',
        'accent_text': '#6aa4ff', 'accent_soft': '#16233d',
        'hover_bg': '#141414', 'pressed_bg': '#1f1f1f', 'menu_sel': '#1b1b1b',
        'selected': '#16213a', 'hover_row': '#121212',
        'row_text': '#9a9a9a', 'row_text_hover': '#f2f2f2', 'row_text_sel': '#ffffff',
        'track': '#262626', 'knob': '#ffffff', 'scroll': '#303030', 'scroll_hover': '#4a4a4a',
        'menu_bg': '#101010', 'tooltip_bg': '#141414', 'tooltip_border': '#2a2a2a',
        'dot': '#333333', 'danger': '#e5484d', 'danger_pressed': '#c93b40', 'ok': '#6fbf73',
        'win_border': '#1c1c1c',
    },
    'warm': {
        'label': '护眼米色',
        'bg': '#f3ecdf', 'panel': '#f7f1e6', 'card': '#fbf7ef', 'card2': '#fdfaf4',
        'input': '#fffdf8', 'border': '#e0d5c0', 'border2': '#d3c6ad', 'border3': '#b9a988',
        'text': '#33291d', 'text2': '#3d3223', 'text_dim': '#6b5d49', 'text_muted': '#857660',
        'text_faint': '#9a8c75', 'text_disabled': '#b0a28b',
        'accent': '#b25f1e', 'accent_hover': '#c97430', 'accent_pressed': '#96501a',
        'accent2': '#d98a3c', 'on_accent': '#ffffff',
        'accent_text': '#b25f1e', 'accent_soft': '#f0dcc0',
        'hover_bg': '#ebe1cf', 'pressed_bg': '#e0d3bc', 'menu_sel': '#eee2cd',
        'selected': '#f0dcc0', 'hover_row': '#f1e8d8',
        'row_text': '#6b5d49', 'row_text_hover': '#33291d', 'row_text_sel': '#33291d',
        'track': '#d9ccb3', 'knob': '#b25f1e', 'scroll': '#c8b89a', 'scroll_hover': '#ae9c7c',
        'menu_bg': '#fbf7ef', 'tooltip_bg': '#fbf7ef', 'tooltip_border': '#d3c6ad',
        'dot': '#b9a988', 'danger': '#b7312b', 'danger_pressed': '#952521', 'ok': '#3f7a2e',
        'win_border': '#d3c6ad',
    },
}

# 菜单里可选的外观风格；system = 跟随 Windows 浅色/深色设置
THEME_CHOICES = [
    ('system', '跟随 Windows 系统'),
    ('win11_light', 'Windows 11 浅色'),
    ('win11_dark', 'Windows 11 深色'),
    ('dark', '深色（默认）'),
    ('oled', '纯黑（OLED）'),
    ('warm', '护眼米色'),
]

DEFAULT_THEME = 'dark'
THEME = THEMES['dark']
THEME_ACTIVE = 'dark'


def _system_prefers_light():
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER,
                            r'Software\Microsoft\Windows\CurrentVersion\Themes\Personalize') as k:
            return int(winreg.QueryValueEx(k, 'AppsUseLightTheme')[0]) != 0
    except Exception:
        return True


def resolve_theme(key):
    if key == 'system':
        return 'win11_light' if _system_prefers_light() else 'win11_dark'
    return key if key in THEMES else DEFAULT_THEME


def set_theme(key):
    """切换全局主题；返回实际生效的主题 key。"""
    global THEME, THEME_ACTIVE
    THEME_ACTIVE = resolve_theme(key)
    THEME = THEMES[THEME_ACTIVE]
    return THEME_ACTIVE


def _fluent_theme_dict():
    """自绘控件使用的配色：跟随 QFluentWidgets 浅/深色主题与当前强调色。"""
    base = dict(THEMES['win11_dark' if isDarkTheme() else 'win11_light'])
    try:
        ac = themeColor()
        if ac is not None and ac.isValid():
            base['accent'] = ac.name()
            base['accent_text'] = ac.name()
            base['accent_hover'] = ac.lighter(112).name()
            base['accent_pressed'] = ac.darker(114).name()
    except Exception:
        pass
    return base


def th(key):
    base = _fluent_theme_dict()
    if key == 'accent_text':
        return base['accent']
    return base.get(key, '#ff00ff')


def theme_tokens():
    return {k: v for k, v in _fluent_theme_dict().items() if isinstance(v, str)}


FLUENT_THEME_CHOICES = [('auto', '跟随 Windows 系统'), ('light', '浅色'), ('dark', '深色')]

# 背景图片遮罩档位：0 无 / 1 浅 / 2 中 / 3 深
BG_SCRIM_CHOICES = [(0, '无遮罩'), (1, '浅'), (2, '中'), (3, '深')]

# 强调色：auto = 跟随 Windows 系统强调色
ACCENT_CHOICES = [
    ('auto', '跟随系统', ''),
    ('orange', '橙色', '#f7630c'),
    ('blue', '蓝色', '#0078d4'),
    ('purple', '紫色', '#8764b8'),
    ('green', '绿色', '#107c10'),
    ('pink', '粉色', '#e3008c'),
]
APP_VERSION = '2.1.5'
GITHUB_URL = 'https://github.com/moqi12386/YingYinPlayer'


def system_accent_hex():
    """读取 Windows 系统强调色（DWM AccentColor，COLORREF 0xAABBGGRR）。"""
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r'Software\Microsoft\Windows\DWM') as k:
            v = int(winreg.QueryValueEx(k, 'AccentColor')[0])
        r, g, b = v & 0xFF, (v >> 8) & 0xFF, (v >> 16) & 0xFF
        return '#%02x%02x%02x' % (r, g, b)
    except Exception:
        return '#0078d4'


def accent_hex(key):
    for k, _label, h in ACCENT_CHOICES:
        if k == key:
            return h if h else system_accent_hex()
    return system_accent_hex()


def make_app_icon():
    """应用图标（渐变圆角方块 + 播放三角），供窗口 / 任务栏使用。"""
    pm = QPixmap(128, 128)
    pm.fill(Qt.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.Antialiasing)
    path = QPainterPath()
    path.addRoundedRect(QRectF(4, 4, 120, 120), 32, 32)
    grad = QLinearGradient(4, 4, 124, 124)
    grad.setColorAt(0.0, QColor('#4f8cff'))
    grad.setColorAt(1.0, QColor('#8b5cf6'))
    p.setPen(Qt.NoPen)
    p.setBrush(QBrush(grad))
    p.drawPath(path)
    tri = QPainterPath()
    tri.moveTo(51, 38)
    tri.lineTo(97, 64)
    tri.lineTo(51, 90)
    tri.closeSubpath()
    p.setPen(QPen(QColor('#ffffff'), 3, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
    p.setBrush(QColor('#ffffff'))
    p.drawPath(tri)
    p.end()
    return QIcon(pm)



def ensure_menu_arrow():
    """生成菜单子项右侧箭头 PNG（供 QSS 引用）。"""
    try:
        os.makedirs(CFG_DIR, exist_ok=True)
        pm = QPixmap(24, 24)
        pm.fill(Qt.transparent)
        p = QPainter(pm)
        p.setRenderHint(QPainter.Antialiasing)
        p.setPen(QPen(QColor(th('text_dim')), 2.6, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
        path = QPainterPath(); path.moveTo(9, 5); path.lineTo(16, 12); path.lineTo(9, 19)
        p.drawPath(path)
        p.end()
        pm.save(MENU_ARROW, 'PNG')
    except Exception:
        pass
    return MENU_ARROW.replace('\\', '/')

VIDEO_EXTS = {'.mp4', '.mkv', '.avi', '.mov', '.wmv', '.flv', '.webm', '.mpg', '.mpeg',
              '.m4v', '.ts', '.m2ts', '.3gp', '.rmvb', '.ogv', '.vob'}
AUDIO_EXTS = {'.mp3', '.flac', '.wav', '.m4a', '.aac', '.ogg', '.opus', '.ape', '.wma'}
ALL_EXTS = VIDEO_EXTS | AUDIO_EXTS
SUB_EXTS = {'.srt', '.ass', '.ssa', '.vtt', '.sub', '.idx', '.sup', '.lrc'}


def is_url(s):
    return isinstance(s, str) and '://' in s


def entry_ok(s):
    """播放列表条目是否有效：本地文件存在，或为网络地址。"""
    return bool(s) and (is_url(s) or os.path.isfile(s))


def entry_title(s):
    """条目显示名：本地取文件名，网络地址取路径末段/域名。"""
    if not s:
        return ''
    if is_url(s):
        try:
            from urllib.parse import urlparse, unquote
            p = urlparse(s)
            name = os.path.basename(unquote(p.path))
            return name or p.netloc or s
        except Exception:
            return s
    return os.path.basename(s)

LOOP_NAMES = ['顺序播放', '列表循环', '单曲循环', '随机播放']
LOOP_ICONS = ['arrow_right', 'repeat', 'repeat_one', 'shuffle']

# 无级调速参数
SPEED_MIN = 0.10
SPEED_MAX = 8.00
SPEED_FINE = 0.05
SPEED_STEP = 0.10
SPEED_CHIPS = [0.5, 0.75, 1.0, 1.25, 1.5, 2.0, 3.0, 4.0]
SPEED_PRESETS = [0.25, 0.5, 0.75, 1.0, 1.25, 1.5, 1.75, 2.0, 2.5, 3.0, 4.0]

# 全屏：鼠标静止多少秒后自动隐藏底部控制栏
FS_AUTOHIDE_DELAY = 2.5

# 滤镜预设（label, 显示名, mpv 滤镜表达式）
VIDEO_FILTER_PRESETS = [
    ('vflip_h', '水平翻转', 'hflip'),
    ('vflip_v', '垂直翻转', 'vflip'),
    ('vgray', '黑白', 'lavfi=[hue=s=0]'),
    ('vneg', '负片', 'lavfi=[negate]'),
    ('vsharp', '锐化', 'lavfi=[unsharp=5:5:0.8:5:5:0.0]'),
]
AUDIO_FILTER_PRESETS = [
    ('anorm', '动态音量平衡', 'lavfi=[dynaudnorm]'),
    ('abass', '低音增强', 'equalizer=f=80:t=q:w=1:g=4'),
    ('atreble', '高音增强', 'equalizer=f=8000:t=q:w=1:g=3'),
]

# 均衡器
EQ_FREQS = [31, 62, 125, 250, 500, 1000, 2000, 4000, 8000, 16000]
EQ_PRESETS = [
    ('平直', [0, 0, 0, 0, 0, 0, 0, 0, 0, 0]),
    ('流行', [-1, 2, 4, 3, 0, -1, -1, 1, 2, 3]),
    ('摇滚', [5, 4, 2, 0, -1, -1, 0, 2, 4, 5]),
    ('古典', [4, 3, 1, -1, -2, -2, -1, 2, 4, 5]),
    ('人声', [-2, -1, 0, 2, 4, 4, 3, 1, 0, -1]),
    ('低音增强', [6, 5, 4, 2, 0, 0, 0, 0, 0, 0]),
    ('高音增强', [0, 0, 0, 0, 0, 0, 2, 4, 5, 6]),
]

# 着色器预设（显示名, 文件名, 内容）
SHADER_PRESETS = [
    ('锐化', 'sharpen.glsl', """//!DESC Sharpen
//!HOOK MAIN
//!BIND HOOKED
vec4 hook() {
    vec2 pt = HOOKED_pt;
    vec4 c = HOOKED_tex(HOOKED_pos);
    vec3 s = c.rgb * 5.0
        - HOOKED_tex(HOOKED_pos + vec2(pt.x, 0.0)).rgb
        - HOOKED_tex(HOOKED_pos + vec2(-pt.x, 0.0)).rgb
        - HOOKED_tex(HOOKED_pos + vec2(0.0, pt.y)).rgb
        - HOOKED_tex(HOOKED_pos + vec2(0.0, -pt.y)).rgb;
    s = clamp(s, 0.0, 1.0);
    return vec4(mix(c.rgb, s, 0.6), c.a);
}
"""),
    ('黑白', 'grayscale.glsl', """//!DESC Grayscale
//!HOOK MAIN
//!BIND HOOKED
vec4 hook() {
    vec4 c = HOOKED_tex(HOOKED_pos);
    float y = dot(c.rgb, vec3(0.299, 0.587, 0.114));
    return vec4(y, y, y, c.a);
}
"""),
    ('负片', 'invert.glsl', """//!DESC Invert
//!HOOK MAIN
//!BIND HOOKED
vec4 hook() {
    vec4 c = HOOKED_tex(HOOKED_pos);
    return vec4(1.0 - c.rgb, c.a);
}
"""),
    ('棕褐（复古）', 'sepia.glsl', """//!DESC Sepia
//!HOOK MAIN
//!BIND HOOKED
vec4 hook() {
    vec4 c = HOOKED_tex(HOOKED_pos);
    vec3 s = vec3(
        dot(c.rgb, vec3(0.393, 0.769, 0.189)),
        dot(c.rgb, vec3(0.349, 0.686, 0.168)),
        dot(c.rgb, vec3(0.272, 0.534, 0.131)));
    return vec4(clamp(s, 0.0, 1.0), c.a);
}
"""),
]


def ensure_shaders():
    """确保内置着色器文件存在。"""
    try:
        os.makedirs(SHADER_DIR, exist_ok=True)
        for _, fname, code in SHADER_PRESETS:
            p = os.path.join(SHADER_DIR, fname)
            if not os.path.isfile(p):
                with open(p, 'w', encoding='utf-8') as f:
                    f.write(code)
    except Exception:
        pass


# 转码预设
TRANSCODE_FORMATS = [
    ('MP4（H.264 + AAC）', '.mp4', 'video'),
    ('MKV（H.264 + AAC）', '.mkv', 'video'),
    ('仅音频 FLAC（无损）', '.flac', 'audio'),
]
TRANSCODE_QUALITY = [
    ('高画质（CRF 18）', 18),
    ('标准（CRF 23）', 23),
    ('小体积（CRF 28）', 28),
]

SHOOTER_API = 'https://www.shooter.cn/api/subapi.php'


# ============================================================ 基础工具
def find_mpv():
    """按优先级查找 mpv.exe：环境变量 MPV_EXE → 打包目录 → 程序目录/bin → PATH。"""
    cands = []
    env = os.environ.get('MPV_EXE')
    if env:
        cands.append(env)
    if getattr(sys, 'frozen', False):
        meipass = getattr(sys, '_MEIPASS', '')
        exe_dir = os.path.dirname(sys.executable)
        cands += [os.path.join(meipass, 'mpv.exe'), os.path.join(meipass, 'bin', 'mpv.exe'),
                  os.path.join(exe_dir, 'mpv.exe'), os.path.join(exe_dir, 'bin', 'mpv.exe')]
    cands += [os.path.join(BASE, 'mpv.exe'), os.path.join(BASE, 'bin', 'mpv.exe')]
    w = shutil.which('mpv')
    if w:
        cands.append(w)
    for c in cands:
        if c and os.path.isfile(c):
            return c
    return None


def fmt_time(s):
    if s is None:
        return '00:00'
    try:
        s = float(s)
        if s < 0 or s != s:
            return '00:00'
        s = int(s)
        h, m, x = s // 3600, (s % 3600) // 60, s % 60
        return f'{h:d}:{m:02d}:{x:02d}' if h else f'{m:02d}:{x:02d}'
    except Exception:
        return '00:00'


def set_dark_titlebar(hwnd):
    try:
        import ctypes
        val = ctypes.c_int(1)
        for attr in (20, 19):
            ctypes.windll.dwmapi.DwmSetWindowAttribute(
                hwnd, attr, ctypes.byref(val), ctypes.sizeof(val))
    except Exception:
        pass


# ============================================================ 矢量图标
def draw_icon(p, name, rect, color):
    """在 rect 内画 24x24 坐标系的线性/面性图标，风格统一。"""
    p.save()
    p.setRenderHint(QPainter.Antialiasing, True)
    s = rect.width() / 24.0
    p.translate(rect.left(), rect.top())
    p.scale(s, s)
    pen = QPen(color, 2.0)
    pen.setCapStyle(Qt.RoundCap)
    pen.setJoinStyle(Qt.RoundJoin)
    p.setPen(pen)
    p.setBrush(Qt.NoBrush)

    if name == 'play':
        path = QPainterPath()
        path.moveTo(8.6, 5.4); path.lineTo(19.4, 12); path.lineTo(8.6, 18.6); path.closeSubpath()
        p.setPen(QPen(color, 1.4, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
        p.setBrush(color); p.drawPath(path)
    elif name == 'pause':
        p.setPen(Qt.NoPen); p.setBrush(color)
        p.drawRoundedRect(QRectF(7, 5, 3.6, 14), 1.5, 1.5)
        p.drawRoundedRect(QRectF(13.4, 5, 3.6, 14), 1.5, 1.5)
    elif name == 'prev':
        p.setPen(Qt.NoPen); p.setBrush(color)
        p.drawRoundedRect(QRectF(6.2, 5.2, 2.4, 13.6), 1.0, 1.0)
        path = QPainterPath()
        path.moveTo(18.8, 5.4); path.lineTo(10.2, 12); path.lineTo(18.8, 18.6); path.closeSubpath()
        p.drawPath(path)
    elif name == 'next':
        p.setPen(Qt.NoPen); p.setBrush(color)
        p.drawRoundedRect(QRectF(15.4, 5.2, 2.4, 13.6), 1.0, 1.0)
        path = QPainterPath()
        path.moveTo(5.2, 5.4); path.lineTo(13.8, 12); path.lineTo(5.2, 18.6); path.closeSubpath()
        p.drawPath(path)
    elif name == 'stop':
        p.setPen(Qt.NoPen); p.setBrush(color)
        p.drawRoundedRect(QRectF(6.4, 6.4, 11.2, 11.2), 2.2, 2.2)
    elif name in ('volume', 'muted'):
        sp = QPainterPath()
        sp.moveTo(4.0, 9.4); sp.lineTo(7.2, 9.4); sp.lineTo(11.2, 5.8)
        sp.lineTo(11.2, 18.2); sp.lineTo(7.2, 14.6); sp.lineTo(4.0, 14.6); sp.closeSubpath()
        p.setPen(QPen(color, 1.4, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
        p.setBrush(color); p.drawPath(sp)
        p.setBrush(Qt.NoBrush); p.setPen(pen)
        if name == 'volume':
            p.drawArc(QRectF(11.0, 8.6, 6.6, 6.8), -55 * 16, 110 * 16)
            p.drawArc(QRectF(10.4, 5.8, 10.2, 12.4), -55 * 16, 110 * 16)
        else:
            p.drawLine(QPointF(14.6, 9.4), QPointF(20.0, 14.6))
            p.drawLine(QPointF(20.0, 9.4), QPointF(14.6, 14.6))
    elif name == 'folder':
        path = QPainterPath()
        path.moveTo(3.0, 7.6)
        path.cubicTo(3.0, 6.7, 3.6, 6.0, 4.5, 6.0)
        path.lineTo(9.0, 6.0); path.lineTo(11.0, 8.2); path.lineTo(19.5, 8.2)
        path.cubicTo(20.4, 8.2, 21.0, 8.9, 21.0, 9.8)
        path.lineTo(21.0, 17.4)
        path.cubicTo(21.0, 18.3, 20.4, 19.0, 19.5, 19.0)
        path.lineTo(4.5, 19.0)
        path.cubicTo(3.6, 19.0, 3.0, 18.3, 3.0, 17.4)
        path.closeSubpath()
        p.drawPath(path)
    elif name == 'playlist':
        for y in (6.4, 12.0, 17.6):
            p.drawLine(QPointF(9.0, y), QPointF(20.0, y))
            p.setPen(Qt.NoPen); p.setBrush(color)
            p.drawEllipse(QPointF(5.2, y), 1.35, 1.35)
            p.setPen(pen); p.setBrush(Qt.NoBrush)
    elif name == 'fullscreen':
        for a, b, c in (((4, 9), (4, 4), (9, 4)), ((15, 4), (20, 4), (20, 9)),
                        ((20, 15), (20, 20), (15, 20)), ((9, 20), (4, 20), (4, 15))):
            path = QPainterPath(); path.moveTo(*a); path.lineTo(*b); path.lineTo(*c)
            p.drawPath(path)
    elif name == 'fullscreen_exit':
        for a, b, c in (((9, 4), (9, 9), (4, 9)), ((15, 4), (15, 9), (20, 9)),
                        ((20, 15), (15, 15), (15, 20)), ((4, 15), (9, 15), (9, 20))):
            path = QPainterPath(); path.moveTo(*a); path.lineTo(*b); path.lineTo(*c)
            p.drawPath(path)
    elif name == 'camera':
        p.drawRoundedRect(QRectF(3.2, 7.6, 17.6, 12.2), 2.8, 2.8)
        p.drawEllipse(QPointF(12.0, 13.7), 3.4, 3.4)
        bump = QPainterPath(); bump.moveTo(8.2, 7.6); bump.lineTo(9.4, 4.8)
        bump.lineTo(14.6, 4.8); bump.lineTo(15.8, 7.6)
        p.drawPath(bump)
    elif name in ('repeat', 'repeat_one'):
        path = QPainterPath()
        path.moveTo(17.0, 2.6); path.lineTo(20.8, 6.4); path.lineTo(17.0, 10.2)
        path.moveTo(3.4, 11.2); path.lineTo(3.4, 8.0)
        path.cubicTo(3.4, 6.8, 4.4, 5.8, 5.6, 5.8); path.lineTo(20.5, 5.8)
        path.moveTo(7.0, 21.4); path.lineTo(3.2, 17.6); path.lineTo(7.0, 13.8)
        path.moveTo(20.6, 12.8); path.lineTo(20.6, 16.0)
        path.cubicTo(20.6, 17.2, 19.6, 18.2, 18.4, 18.2); path.lineTo(3.5, 18.2)
        p.drawPath(path)
        if name == 'repeat_one':
            p.setPen(QPen(color, 1.9, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
            p.drawLine(QPointF(11.3, 10.4), QPointF(12.6, 9.4))
            p.drawLine(QPointF(12.6, 9.4), QPointF(12.6, 14.7))
            p.drawLine(QPointF(11.2, 14.7), QPointF(14.0, 14.7))
    elif name == 'shuffle':
        p1 = QPainterPath()
        p1.moveTo(3.0, 6.4); p1.lineTo(6.0, 6.4)
        p1.cubicTo(8.0, 6.4, 9.3, 7.4, 10.3, 9.2)
        p1.lineTo(13.7, 14.8)
        p1.cubicTo(14.7, 16.6, 16.0, 17.6, 18.0, 17.6); p1.lineTo(20.8, 17.6)
        p1.moveTo(17.8, 14.6); p1.lineTo(20.8, 17.6); p1.lineTo(17.8, 20.6)
        p2 = QPainterPath()
        p2.moveTo(3.0, 17.6); p2.lineTo(6.0, 17.6)
        p2.cubicTo(8.0, 17.6, 9.3, 16.6, 10.3, 14.8)
        p2.lineTo(13.7, 9.2)
        p2.cubicTo(14.7, 7.4, 16.0, 6.4, 18.0, 6.4); p2.lineTo(20.8, 6.4)
        p2.moveTo(17.8, 3.4); p2.lineTo(20.8, 6.4); p2.lineTo(17.8, 9.4)
        p.drawPath(p1); p.drawPath(p2)
    elif name == 'arrow_right':
        path = QPainterPath()
        path.moveTo(4.0, 12.0); path.lineTo(19.6, 12.0)
        path.moveTo(14.0, 6.4); path.lineTo(19.6, 12.0); path.lineTo(14.0, 17.6)
        p.drawPath(path)
        p.drawLine(QPointF(4.0, 7.2), QPointF(9.0, 7.2))
        p.drawLine(QPointF(4.0, 16.8), QPointF(9.0, 16.8))
    elif name == 'more':
        p.setPen(Qt.NoPen); p.setBrush(color)
        for x in (5.6, 12.0, 18.4):
            p.drawEllipse(QPointF(x, 12.0), 1.65, 1.65)
    elif name == 'trash':
        path = QPainterPath()
        path.moveTo(4.0, 7.0); path.lineTo(20.0, 7.0)
        path.moveTo(9.2, 7.0); path.lineTo(9.2, 5.4)
        path.cubicTo(9.2, 4.9, 9.6, 4.5, 10.1, 4.5)
        path.lineTo(13.9, 4.5)
        path.cubicTo(14.4, 4.5, 14.8, 4.9, 14.8, 5.4)
        path.lineTo(14.8, 7.0)
        path.moveTo(6.4, 7.0); path.lineTo(7.2, 19.0)
        path.cubicTo(7.25, 19.9, 7.95, 20.6, 8.8, 20.6)
        path.lineTo(15.2, 20.6)
        path.cubicTo(16.05, 20.6, 16.75, 19.9, 16.8, 19.0)
        path.lineTo(17.6, 7.0)
        path.moveTo(10.2, 11.0); path.lineTo(10.2, 16.6)
        path.moveTo(13.8, 11.0); path.lineTo(13.8, 16.6)
        p.drawPath(path)
    elif name == 'chevron_left':
        path = QPainterPath(); path.moveTo(14.2, 6.4); path.lineTo(8.4, 12.0); path.lineTo(14.2, 17.6)
        p.drawPath(path)
    elif name == 'chevron_right':
        path = QPainterPath(); path.moveTo(9.8, 6.4); path.lineTo(15.6, 12.0); path.lineTo(9.8, 17.6)
        p.drawPath(path)
    elif name == 'minimize':
        p.drawLine(QPointF(5.5, 12.0), QPointF(18.5, 12.0))
    elif name == 'maximize':
        p.drawRoundedRect(QRectF(5.5, 5.5, 13.0, 13.0), 2.0, 2.0)
    elif name == 'restore':
        p.drawRoundedRect(QRectF(4.2, 8.2, 11.6, 11.6), 2.0, 2.0)
        p.drawRoundedRect(QRectF(8.2, 4.2, 11.6, 11.6), 2.0, 2.0)
    elif name == 'close':
        p.drawLine(QPointF(6.4, 6.4), QPointF(17.6, 17.6))
        p.drawLine(QPointF(17.6, 6.4), QPointF(6.4, 17.6))
    else:
        p.setPen(Qt.NoPen); p.setBrush(color)
        p.drawEllipse(QPointF(12, 12), 3, 3)
    p.restore()


def make_icon_pixmap(name, color='#c9d1e0', size=18):
    pm = QPixmap(size * 2, size * 2)
    pm.fill(Qt.transparent)
    p = QPainter(pm)
    draw_icon(p, name, QRectF(0, 0, size * 2, size * 2), QColor(color))
    p.end()
    pm.setDevicePixelRatio(2.0)
    return pm


def make_qicon(name, color='#c9d1e0', size=18):
    return QIcon(make_icon_pixmap(name, color, size))


# ============================================================ 小部件
class AppMark(QWidget):
    """顶栏应用标记（渐变圆角方块 + 播放三角），纯矢量。"""
    def __init__(self, size=24, parent=None):
        super().__init__(parent)
        self._size = size
        self.setFixedSize(size, size)

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        w = self.width()
        r = QRectF(0.5, 0.5, w - 1.0, w - 1.0)
        path = QPainterPath()
        path.addRoundedRect(r, w * 0.27, w * 0.27)
        grad = QLinearGradient(0, 0, w, w)
        grad.setColorAt(0.0, QColor(th('accent')))
        grad.setColorAt(1.0, QColor(th('accent2')))
        p.setPen(Qt.NoPen)
        p.setBrush(QBrush(grad))
        p.drawPath(path)
        tri = QPainterPath()
        tri.moveTo(w * 0.40, w * 0.30)
        tri.lineTo(w * 0.76, w * 0.50)
        tri.lineTo(w * 0.40, w * 0.70)
        tri.closeSubpath()
        p.setPen(QPen(QColor('#ffffff'), 1.2, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
        p.setBrush(QColor('#ffffff'))
        p.drawPath(tri)
        p.end()


class IconButton(QPushButton):
    """自绘矢量图标按钮，支持普通/强调圆形/激活态。"""
    def __init__(self, icon_name, size=36, icon_px=18, accent=False, tooltip='', parent=None, danger=False):
        super().__init__(parent)
        self._icon = icon_name
        self._icon_px = icon_px
        self._accent = accent
        self._danger = danger
        self._active = False
        self._hover = False
        self.setFixedSize(size, size)
        self.setCursor(Qt.PointingHandCursor)
        self.setToolTip(tooltip)
        self.setFlat(True)
        self.setStyleSheet('QPushButton { background: transparent; border: none; }')
        self.setFocusPolicy(Qt.NoFocus)
        self.setAttribute(Qt.WA_Hover, True)

    def set_icon(self, name):
        if name != self._icon:
            self._icon = name
            self.update()

    def set_active(self, active):
        if bool(active) != self._active:
            self._active = bool(active)
            self.update()

    def enterEvent(self, e):
        self._hover = True
        self.update()
        super().enterEvent(e)

    def leaveEvent(self, e):
        self._hover = False
        self.update()
        super().leaveEvent(e)

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        w, h = self.width(), self.height()
        rect = QRectF(0, 0, w, h)
        if self._accent:
            if self.isDown():
                bg = QColor(th('accent_pressed'))
            elif self._hover:
                bg = QColor(th('accent_hover'))
            else:
                bg = QColor(th('accent'))
            p.setPen(Qt.NoPen)
            p.setBrush(bg)
            p.drawEllipse(rect.adjusted(2, 2, -2, -2))
            color = QColor(th('on_accent'))
        elif self._danger and (self._hover or self.isDown()):
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(th('danger_pressed')) if self.isDown() else QColor(th('danger')))
            p.drawRoundedRect(rect.adjusted(2, 2, -2, -2), 9, 9)
            color = QColor('#ffffff')
        else:
            if self.isDown():
                p.setPen(Qt.NoPen); p.setBrush(QColor(th('pressed_bg')))
                p.drawRoundedRect(rect.adjusted(3, 3, -3, -3), 9, 9)
            elif self._hover:
                p.setPen(Qt.NoPen); p.setBrush(QColor(th('hover_bg')))
                p.drawRoundedRect(rect.adjusted(3, 3, -3, -3), 9, 9)
            color = QColor(th('accent_text')) if self._active else QColor(th('text2'))
        r = QRectF((w - self._icon_px) / 2.0, (h - self._icon_px) / 2.0,
                   self._icon_px, self._icon_px)
        draw_icon(p, self._icon, r, color)
        p.end()


class ElidedLabel(QLabel):
    """中间省略的单行标签。"""
    def __init__(self, text='', color=None, parent=None):
        super().__init__(parent)
        self._text = text
        self._color = color
        self.setMinimumWidth(40)
        self.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)

    def setText(self, t):
        self._text = t or ''
        self.update()

    def text(self):
        return self._text

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setPen(QColor(self._color or th('text_dim')))
        fm = self.fontMetrics()
        txt = fm.elidedText(self._text, Qt.ElideMiddle, max(self.width() - 4, 10))
        p.drawText(self.rect().adjusted(2, 0, -2, 0), Qt.AlignVCenter | Qt.AlignLeft, txt)
        p.end()


class ThumbProvider(QObject):
    """后台缩略图生成：用独立的 mpv 进程按整秒 seek + 缩放截图 PNG（不干扰主播放）。

    支持“紧急请求”（鼠标所在秒）与“预取队列”（相邻秒），紧急请求到达时丢弃预取并打断
    正在处理的预取，保证拖动/悬停时当前秒最快返回。
    """
    ready = Signal(str, int, str)  # (media_path, second, png_path)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._cv = threading.Condition()
        self._urgent = None       # (path, sec)，sec < 0 表示只预加载文件
        self._prefetch = []       # 预取队列 [(path, sec), ...]
        self._queued = set()
        self._current = None      # 正在生成的任务
        self._stop = False
        self._mpv = None
        self._proc = None
        self._loaded = ''
        self._shot_seq = 0
        self._thread = threading.Thread(target=self._run, daemon=True)
        self._thread.start()

    def request(self, path, sec):
        """紧急请求：鼠标当前指向的整秒；清空旧的预取队列。"""
        key = (path, int(sec))
        with self._cv:
            if self._current == key:
                # 正好在生成这一秒（可能来自预取），别打断，等它出图直接命中
                self._urgent = None
                self._prefetch.clear()
                self._queued.clear()
                return
            self._urgent = key
            self._prefetch.clear()
            self._queued.clear()
            self._cv.notify()

    def prefetch(self, path, sec):
        """低优先级预取相邻秒，紧急请求到达时会被丢弃。"""
        key = (path, int(sec))
        with self._cv:
            if self._urgent == key or key in self._queued:
                return
            self._queued.add(key)
            self._prefetch.append(key)
            if len(self._prefetch) > 16:
                old = self._prefetch.pop(0)
                self._queued.discard(old)
            self._cv.notify()

    def preload(self, path):
        """后台先把媒体文件加载到缩略图进程，首次悬停不用再等加载。"""
        if path:
            self.request(path, -1)

    def stop(self):
        with self._cv:
            self._stop = True
            self._urgent = None
            self._prefetch.clear()
            self._cv.notify()

    def _has_urgent(self):
        with self._cv:
            return self._stop or self._urgent is not None

    def _ensure_mpv(self):
        if self._proc is not None and self._proc.poll() is None and self._mpv is not None:
            return self._mpv
        exe = find_mpv()
        if not exe:
            return None
        pipe = r'\\.\pipe\yingyin_thumb_%d' % os.getpid()
        # 截图前先缩放裁切到 352x198（预览框 2 倍分辨率）：PNG 编解码快、4K 源也不卡
        vf = 'lavfi=[scale=352:198:force_original_aspect_ratio=increase,crop=352:198]'
        args = [exe, '--no-config', '--idle=yes', '--pause=yes', '--ao=null', '--vo=null',
                '--no-sub', '--no-osc', '--hwdec=auto-safe', '--force-window=no',
                '--vf=' + vf, '--screenshot-format=png', '--input-ipc-server=' + pipe]
        try:
            flags = getattr(subprocess, 'CREATE_NO_WINDOW', 0)
            self._proc = subprocess.Popen(args, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                                          creationflags=flags)
        except Exception:
            self._proc = None
            return None
        m = MPV(pipe)
        if not m.connect(6):
            self._kill_mpv()
            return None
        self._mpv = m
        self._loaded = ''
        return m

    def _kill_mpv(self):
        try:
            if self._mpv is not None:
                self._mpv.close()
        except Exception:
            pass
        self._mpv = None
        try:
            if self._proc is not None and self._proc.poll() is None:
                self._proc.terminate()
        except Exception:
            pass
        self._proc = None
        self._loaded = ''

    def _run(self):
        while True:
            with self._cv:
                while self._urgent is None and not self._prefetch and not self._stop:
                    self._cv.wait(0.25)
                if self._stop:
                    break
                if self._urgent is not None:
                    req = self._urgent
                    self._urgent = None
                else:
                    req = self._prefetch.pop(0)
                    self._queued.discard(req)
                self._current = req
            try:
                self._make(req[0], req[1])
            except Exception:
                pass
            finally:
                with self._cv:
                    self._current = None
        self._kill_mpv()

    def _make(self, path, sec):
        if not path or not os.path.isfile(path):
            return
        m = self._ensure_mpv()
        if m is None:
            return
        if self._loaded != path:
            self._loaded = ''
            want = os.path.normcase(os.path.normpath(path))
            m.cmd('loadfile', path, 'replace')
            end = time.time() + 10.0
            ok = False
            while time.time() < end:
                if self._has_urgent():
                    return
                try:
                    cur = m.get('path')
                    if cur and os.path.normcase(os.path.normpath(cur)) == want and m.get('duration'):
                        ok = True
                        break
                except Exception:
                    pass
                time.sleep(0.02)
            if not ok:
                return
            self._loaded = path
        if sec < 0 or self._has_urgent():
            return
        m.cmd('set_property', 'pause', 'yes')
        m.cmd('seek', str(sec), 'absolute', 'exact')
        # 关键：mpv 的 time-pos 在 seek 刚开始就会跳到目标值，并不代表解码/渲染完成；
        # 必须等 seeking 属性变回 False（seek 落位），否则 vo=null 下截图拿到的是上一帧
        end = time.time() + 6.0
        while time.time() < end:
            if self._has_urgent():
                return
            try:
                if not m.get('seeking'):
                    break
            except Exception:
                pass
            time.sleep(0.003)
        if self._has_urgent():
            return
        # 再 redraw 强制输出当前帧，等滤镜链把 352x198 画面写出来后再截图
        m.cmd('redraw')
        time.sleep(0.025)
        if self._has_urgent():
            return
        try:
            os.makedirs(THUMB_DIR, exist_ok=True)
        except Exception:
            return
        self._shot_seq += 1
        out = os.path.join(THUMB_DIR, 'thumb_%d.png' % (self._shot_seq % 8))
        try:
            if os.path.isfile(out):
                os.remove(out)
        except Exception:
            pass
        m.cmd('screenshot-to-file', out, 'video')
        if os.path.isfile(out):
            self.ready.emit(path, int(sec), out)


class SeekPreviewPopup(QWidget):
    """进度条上方的时间点缩略图预览：16:9 缩略图 + 底部时间标签。"""
    W = 176
    TH = 99
    BH = 22

    def __init__(self, parent=None):
        super().__init__(None, Qt.ToolTip | Qt.FramelessWindowHint)
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WA_ShowWithoutActivating, True)
        self.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        self.setFixedSize(self.W, self.TH + self.BH)
        self._pix = None
        self._text = '00:00'

    def set_time(self, sec):
        self._text = fmt_time(sec)
        self.update()

    def set_pixmap(self, pm):
        self._pix = pm
        self.update()

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        r = QRectF(0.5, 0.5, self.W - 1.0, self.height() - 1.0)
        path = QPainterPath()
        path.addRoundedRect(r, 8, 8)
        p.setClipPath(path)
        p.fillRect(self.rect(), QColor(22, 22, 22, 242))
        if self._pix is not None and not self._pix.isNull():
            p.drawPixmap(QRectF(0, 0, self.W, self.TH), self._pix, QRectF(self._pix.rect()))
        else:
            p.setPen(QColor(210, 210, 210, 150))
            f = QFont(self.font())
            f.setPixelSize(11)
            p.setFont(f)
            p.drawText(QRectF(0, 0, self.W, self.TH), Qt.AlignCenter, '预览加载中…')
        p.fillRect(QRectF(0, self.TH, self.W, self.BH), QColor(22, 22, 22, 242))
        p.setPen(QColor('#ffffff'))
        f = QFont(self.font())
        f.setPixelSize(12)
        f.setWeight(QFont.Weight.DemiBold)
        p.setFont(f)
        p.drawText(QRectF(0, self.TH, self.W, self.BH), Qt.AlignCenter, self._text)
        p.setClipping(False)
        p.setBrush(Qt.NoBrush)
        p.setPen(QColor(255, 255, 255, 46))
        p.drawRoundedRect(r, 8, 8)
        p.end()


class SeekBar(QWidget):
    seekRequested = Signal(float)  # 0..1
    previewRequested = Signal(float, QPoint)  # 秒, 屏幕坐标锚点
    previewHidden = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMinimumHeight(40)
        self.setMouseTracking(True)
        self.percent = 0.0
        self.duration = 0.0
        self.dragging = False
        self.hover = False
        self.hover_x = None
        self.setCursor(Qt.PointingHandCursor)

    def _emit_preview(self):
        if self.duration <= 0:
            return
        hx = self.hover_x if self.hover_x is not None else 0.0
        frac = self.percent if self.dragging else self._frac(hx)
        sec = int(max(0, min(self.duration, frac * self.duration)))
        g = self.mapToGlobal(QPoint(int(hx), 0))
        self.previewRequested.emit(float(sec), g)

    def set_percent(self, p):
        if self.dragging:
            return
        try:
            self.percent = max(0.0, min(1.0, float(p)))
        except Exception:
            self.percent = 0.0
        self.update()

    def set_duration(self, d):
        try:
            self.duration = max(0.0, float(d or 0))
        except Exception:
            self.duration = 0.0
        self.update()

    def _geom(self):
        x0, x1, cy = 6.0, self.width() - 6.0, self.height() - 13.0
        return x0, x1, cy

    def _frac(self, x):
        x0, x1, _ = self._geom()
        return max(0.0, min(1.0, (x - x0) / max(x1 - x0, 1.0)))

    def mousePressEvent(self, e):
        if e.button() == Qt.LeftButton:
            self.dragging = True
            self.percent = self._frac(e.position().x())
            self.hover_x = e.position().x()
            self.update()
            self._emit_preview()

    def mouseMoveEvent(self, e):
        self.hover = True
        self.hover_x = e.position().x()
        if self.dragging:
            self.percent = self._frac(e.position().x())
        self.update()
        self._emit_preview()

    def mouseReleaseEvent(self, e):
        if e.button() == Qt.LeftButton and self.dragging:
            self.dragging = False
            f = self._frac(e.position().x())
            self.percent = f
            self.seekRequested.emit(f)
            self.update()
            self.previewHidden.emit()
        elif e.button() == Qt.RightButton:
            pass

    def leaveEvent(self, e):
        self.hover = False
        self.hover_x = None
        self.update()
        self.previewHidden.emit()

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        w, h = self.width(), self.height()
        x0, x1, cy = self._geom()
        W = max(x1 - x0, 1.0)
        active = self.hover or self.dragging
        thick = 6.0 if active else 4.0
        r = thick / 2.0
        p.setPen(Qt.NoPen)

        p.setBrush(QColor(th('track')))
        p.drawRoundedRect(QRectF(x0, cy - r, W, thick), r, r)

        fw = W * self.percent
        if fw > 0.3:
            grad = QLinearGradient(x0, 0, x0 + fw, 0)
            grad.setColorAt(0.0, QColor(th('accent')))
            grad.setColorAt(1.0, QColor(th('accent2')))
            p.setBrush(QBrush(grad))
            p.drawRoundedRect(QRectF(x0, cy - r, max(fw, thick), thick), r, r)

        if active:
            kx = x0 + fw
            ripple = QColor(th('accent'))
            ripple.setAlpha(60)
            p.setBrush(ripple)
            p.drawEllipse(QPointF(kx, cy), 9, 9)
            p.setBrush(QColor(th('knob')))
            p.drawEllipse(QPointF(kx, cy), 5.5, 5.5)

        p.end()


class PlaylistWidget(QListWidget):
    hoverChanged = Signal(int)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMouseTracking(True)

    def mouseMoveEvent(self, e):
        idx = self.indexAt(e.position().toPoint())
        self.hoverChanged.emit(idx.row() if idx.isValid() else -1)
        super().mouseMoveEvent(e)

    def leaveEvent(self, e):
        self.hoverChanged.emit(-1)
        super().leaveEvent(e)


class PlaylistDelegate(QStyledItemDelegate):
    """自绘播放列表项：选中/悬停背景 + 超长名字自动水平滚动。"""
    def __init__(self, view):
        super().__init__(view)
        self.view = view
        self.offsets = {}
        self.current_row = -1
        self.hover_row = -1
        self._font = QFont(view.font())
        self._font.setPixelSize(13)
        self._fm = QFontMetrics(self._font)
        self._timer = QTimer(view)
        self._timer.timeout.connect(self._tick)
        self._timer.start(40)
        self._last = time.time()

    def reset(self):
        self.offsets.clear()
        self.hover_row = -1
        self.view.viewport().update()

    def sizeHint(self, option, index):
        return QSize(120, 44)

    def _avail(self):
        return max(30, self.view.viewport().width() - 48)

    def _tick(self):
        now = time.time()
        dt = min(0.2, now - self._last)
        self._last = now
        avail = self._avail()
        changed = False
        for row in range(self.view.count()):
            it = self.view.item(row)
            if it is None:
                continue
            txt = it.text()
            tw = self._fm.horizontalAdvance(txt)
            if tw <= avail:
                self.offsets.pop(row, None)
                continue
            st = self.offsets.setdefault(row, [0.0, 1.2])
            if st[1] > 0:
                st[1] = max(0.0, st[1] - dt)
            else:
                st[0] += 38.0 * dt
                maxoff = tw - avail + 10
                if st[0] >= maxoff:
                    st[0] = 0.0
                    st[1] = 1.2
            changed = True
        if changed:
            self.view.viewport().update()

    def paint(self, painter, option, index):
        painter.save()
        painter.setRenderHint(QPainter.Antialiasing)
        rect = QRectF(option.rect)
        row = index.row()
        inner = rect.adjusted(5, 2, -5, -2)
        selected = (row == self.current_row)
        hovered = (row == self.hover_row)

        if selected or hovered:
            painter.setPen(Qt.NoPen)
            painter.setBrush(QColor(th('selected')) if selected else QColor(th('hover_row')))
            painter.drawRoundedRect(inner, 8, 8)
        if selected:
            painter.setPen(Qt.NoPen)
            painter.setBrush(QColor(th('accent')))
            painter.drawRoundedRect(QRectF(inner.left() + 2, inner.center().y() - 8, 3, 16), 1.5, 1.5)

        txt = index.data(Qt.DisplayRole) or ''
        tw = self._fm.horizontalAdvance(txt)
        avail = max(30.0, inner.width() - 30.0)
        off = 0.0
        if tw > avail:
            off = self.offsets.get(row, [0.0, 0.0])[0]

        color = th('row_text_sel') if selected else (th('row_text_hover') if hovered else th('row_text'))
        painter.setPen(QColor(color))
        painter.setFont(self._font)
        tx = inner.left() + 16.0
        clip = QRectF(tx, inner.top(), avail, inner.height())
        painter.setClipRect(clip)
        painter.drawText(QRectF(tx - off, inner.top(), max(tw, avail) + 6, inner.height()),
                         Qt.AlignVCenter | Qt.AlignLeft, txt)
        painter.restore()


# ============================================================ 无级调速面板
class SpeedSlider(QSlider):
    """播放速度滑块：滚轮 ±0.05×。"""
    def __init__(self, parent=None):
        super().__init__(Qt.Horizontal, parent)
        self.setFocusPolicy(Qt.NoFocus)

    def wheelEvent(self, e):
        dy = e.angleDelta().y()
        if dy:
            step = self.singleStep() or 5
            self.setValue(self.value() + (step if dy > 0 else -step))
            e.accept()
        else:
            super().wheelEvent(e)


class SpeedButton(QPushButton):
    """底栏速度按钮：滚轮微调 ±0.05×。"""
    wheelStep = Signal(int)

    def wheelEvent(self, e):
        dy = e.angleDelta().y()
        if dy:
            self.wheelStep.emit(1 if dy > 0 else -1)
            e.accept()
        else:
            super().wheelEvent(e)


class SpeedPopup(QWidget):
    """无极调速弹出面板：滑块 0.10×–8.00× 连续调节 + 精确输入 + 快速档 + 微调按钮。"""
    def __init__(self, win):
        super().__init__(win, Qt.Popup | Qt.FramelessWindowHint | Qt.NoDropShadowWindowHint)
        self.win = win
        self._sync = False
        self.setObjectName('speedpop')
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setFixedWidth(350)
        self.apply_theme()
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        card = QFrame()
        card.setObjectName('speedcard')
        outer.addWidget(card)
        v = QVBoxLayout(card)
        v.setContentsMargins(16, 13, 16, 14)
        v.setSpacing(9)

        top = QHBoxLayout()
        top.setSpacing(8)
        title = QLabel('播放速度')
        title.setObjectName('spdtitle')
        top.addWidget(title)
        top.addStretch(1)
        self.spin = QDoubleSpinBox()
        self.spin.setObjectName('spdspin')
        self.spin.setRange(SPEED_MIN, SPEED_MAX)
        self.spin.setDecimals(2)
        self.spin.setSingleStep(SPEED_FINE)
        self.spin.setSuffix('×')
        self.spin.setButtonSymbols(QAbstractSpinBox.NoButtons)
        self.spin.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        self.spin.setFixedWidth(92)
        self.spin.setKeyboardTracking(False)
        self.spin.setToolTip('可直接输入 0.10–8.00 之间任意倍速，回车生效')
        self.spin.valueChanged.connect(self._on_spin)
        top.addWidget(self.spin)
        v.addLayout(top)

        self.slider = SpeedSlider()
        self.slider.setObjectName('spdslider')
        self.slider.setRange(int(round(SPEED_MIN * 100)), int(round(SPEED_MAX * 100)))
        self.slider.setSingleStep(int(round(SPEED_FINE * 100)))
        self.slider.setPageStep(25)
        self.slider.setCursor(Qt.PointingHandCursor)
        self.slider.valueChanged.connect(self._on_slider)
        v.addWidget(self.slider)

        chips = QHBoxLayout()
        chips.setSpacing(4)
        self._chips = []
        for sp in SPEED_CHIPS:
            b = QPushButton(self.win._speed_text(sp))
            b.setObjectName('spdchip')
            b.setCheckable(True)
            b.setCursor(Qt.PointingHandCursor)
            b.setFocusPolicy(Qt.NoFocus)
            b.setFixedHeight(24)
            b.clicked.connect(lambda checked=False, sp=sp: self._on_chip(sp))
            chips.addWidget(b, 1)
            self._chips.append((sp, b))
        v.addLayout(chips)

        bot = QHBoxLayout()
        bot.setSpacing(6)
        self.btn_down = QPushButton('− 0.05×')
        self.btn_down.setObjectName('spdbtn')
        self.btn_down.setCursor(Qt.PointingHandCursor)
        self.btn_down.setFocusPolicy(Qt.NoFocus)
        self.btn_down.setToolTip('细微减速 0.05×')
        self.btn_down.clicked.connect(lambda: self.win.adjust_speed(-SPEED_FINE))
        bot.addWidget(self.btn_down, 1)
        self.btn_reset = QPushButton('恢复 1×')
        self.btn_reset.setObjectName('spdbtn')
        self.btn_reset.setCursor(Qt.PointingHandCursor)
        self.btn_reset.setFocusPolicy(Qt.NoFocus)
        self.btn_reset.clicked.connect(lambda: self.win.set_speed_exact(1.0))
        bot.addWidget(self.btn_reset, 1)
        self.btn_up = QPushButton('+ 0.05×')
        self.btn_up.setObjectName('spdbtn')
        self.btn_up.setCursor(Qt.PointingHandCursor)
        self.btn_up.setFocusPolicy(Qt.NoFocus)
        self.btn_up.setToolTip('细微加速 0.05×')
        self.btn_up.clicked.connect(lambda: self.win.adjust_speed(SPEED_FINE))
        bot.addWidget(self.btn_up, 1)
        v.addLayout(bot)

        hint = QLabel('拖动滑块无级调节 · 也可在右上角直接输入精确倍速')
        hint.setObjectName('spdhint')
        v.addWidget(hint)

    SPEED_QSS = '''
        #speedpop { background: transparent; }
        #speedcard { background: $card; border: 1px solid $border2; border-radius: 12px; }
        #spdtitle { color: $text; font-size: 13px; font-weight: 600; }
        #spdspin { background: $input; color: $accent_text; border: 1px solid $border2;
            border-radius: 7px; padding: 3px 7px; font-size: 13px; font-weight: 600; }
        #spdspin:focus { border-color: $accent; }
        #spdspin::up-button, #spdspin::down-button { width: 0px; border: none; }
        #spdslider { height: 20px; }
        #spdslider::groove:horizontal { height: 5px; background: $track; border-radius: 2px; }
        #spdslider::sub-page:horizontal { background: $accent; border-radius: 2px; }
        #spdslider::handle:horizontal { background: $knob; width: 14px; height: 14px;
            margin: -5px 0; border-radius: 7px; }
        #spdchip { background: $card2; color: $row_text; border: 1px solid $border2;
            border-radius: 7px; padding: 2px 0; font-size: 11px; }
        #spdchip:hover { color: $text; border-color: $border3; }
        #spdchip:checked { background: $accent_soft; color: $accent_text; border-color: $accent; }
        #spdbtn { background: $card2; color: $text2; border: 1px solid $border2;
            border-radius: 7px; padding: 4px 0; font-size: 12px; }
        #spdbtn:hover { border-color: $accent; color: $text; }
        #spdbtn:pressed { background: $pressed_bg; }
        #spdhint { color: $text_muted; font-size: 11px; }
        '''

    def apply_theme(self):
        self.setStyleSheet(Template(self.SPEED_QSS).substitute(theme_tokens()))

    def sync_from_window(self):
        self._sync = True
        try:
            sp = self.win._speed
            self.slider.setValue(int(round(sp * 100)))
            self.spin.setValue(sp)
        finally:
            self._sync = False
        for val, b in self._chips:
            b.setChecked(abs(self.win._speed - val) < 0.005)

    def _on_slider(self, val):
        if self._sync:
            return
        self.win.set_speed_exact(val / 100.0)

    def _on_spin(self, val):
        if self._sync:
            return
        self.win.set_speed_exact(val)

    def _on_chip(self, val):
        self.win.set_speed_exact(val)

    def showEvent(self, e):
        super().showEvent(e)
        self.sync_from_window()


# ============================================================ 视频区（鼠标手势）
class VideoSurface(QWidget):
    """视频显示区：接收鼠标点击/双击/右键/滚轮，作为播放器手势入口。"""
    clicked = Signal()
    middleClicked = Signal()
    doubleClicked = Signal()
    rightClicked = Signal(QPoint)
    wheeled = Signal(int)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._ignore_release = False
        self._click_timer = QTimer(self)
        self._click_timer.setSingleShot(True)
        self._click_timer.setInterval(210)
        self._click_timer.timeout.connect(self.clicked.emit)

    def mousePressEvent(self, e):
        if e.button() == Qt.LeftButton:
            self._ignore_release = False
            e.accept()
        elif e.button() == Qt.RightButton:
            e.accept()
        elif e.button() == Qt.MiddleButton:
            self.middleClicked.emit()
            e.accept()
        else:
            super().mousePressEvent(e)

    def mouseReleaseEvent(self, e):
        if e.button() == Qt.LeftButton:
            if self._ignore_release:
                self._ignore_release = False
            else:
                self._click_timer.start()
            e.accept()

    def mouseDoubleClickEvent(self, e):
        if e.button() == Qt.LeftButton:
            self._click_timer.stop()
            self._ignore_release = True
            self.doubleClicked.emit()
            e.accept()

    def contextMenuEvent(self, e):
        self.rightClicked.emit(e.globalPos())
        e.accept()

    def wheelEvent(self, e):
        dy = e.angleDelta().y()
        if dy:
            steps = dy / 120.0
            if abs(steps) < 1:
                steps = 1 if dy > 0 else -1
            self.wheeled.emit(int(round(steps)))
            e.accept()


# ============================================================ 对话框样式
DIALOG_QSS_TEMPLATE = """
QDialog { background: $panel; color: $text; }
QLabel { color: $text; font-size: 13px; }
QPushButton { background: $card2; color: $text; border: 1px solid $border2;
    border-radius: 8px; padding: 6px 14px; font-size: 12px; }
QPushButton:hover { border-color: $accent; color: $text; }
QPushButton:pressed { background: $pressed_bg; }
QPushButton:disabled { color: $text_disabled; border-color: $border; }
QComboBox, QLineEdit { background: $input; color: $text; border: 1px solid $border2;
    border-radius: 7px; padding: 4px 8px; font-size: 12px; }
QComboBox:focus, QLineEdit:focus { border-color: $accent; }
QComboBox QAbstractItemView { background: $menu_bg; color: $text; selection-background-color: $menu_sel;
    border: 1px solid $border2; }
QListWidget { background: $input; border: 1px solid $border2; border-radius: 8px; font-size: 12px;
    color: $text; }
QListWidget::item { padding: 6px 8px; border-radius: 5px; }
QListWidget::item:selected { background: $menu_sel; color: $text; }
QListWidget::item:hover { background: $hover_row; }
QProgressBar { border: 1px solid $border2; border-radius: 6px; background: $input;
    height: 14px; text-align: center; color: $text; font-size: 11px; }
QProgressBar::chunk { background: $accent; border-radius: 5px; }
QCheckBox { color: $text; spacing: 6px; }
QMenu { background: $menu_bg; color: $text; border: 1px solid $border2; }
QMenu::item:selected { background: $menu_sel; }
"""


def dialog_qss(extra=''):
    return Template(DIALOG_QSS_TEMPLATE + extra).substitute(theme_tokens())


# ============================================================ 在线字幕（射手网）
def shooter_file_hash(path):
    """射手网公开协议：4 段 4KiB 采样块 MD5。"""
    try:
        size = os.path.getsize(path)
    except Exception:
        return None
    if size <= 8192:
        return None
    try:
        hs = []
        with open(path, 'rb') as f:
            for off in (4096, int(size * 2 / 3), int(size / 3), size - 8192):
                f.seek(off)
                hs.append(hashlib.md5(f.read(4096)).hexdigest())
        return ';'.join(hs)
    except Exception:
        return None


def extract_subtitle_from_download(raw, ext=''):
    """从下载内容（可能是 zip 包）中取出字幕文件，返回 (文件名, 内容字节)。"""
    if raw[:2] == b'PK':
        with zipfile.ZipFile(io.BytesIO(raw)) as z:
            names = []
            for n in z.namelist():
                if n.startswith('__MACOSX') or n.endswith('/'):
                    continue
                if os.path.splitext(n)[1].lower().lstrip('.') in (
                        'srt', 'ass', 'ssa', 'vtt', 'sub', 'smi', 'lrc'):
                    names.append(n)
            if not names:
                raise RuntimeError('压缩包里没有字幕文件')

            def score(n):
                low = n.lower()
                s = 0
                if any(k in low for k in ('chs', 'chi', 'zh-cn', 'zh_cn', 'zh-hans', '简体', '简中')):
                    s += 5
                elif any(k in low for k in ('cht', 'zh-tw', 'zh_tw', '繁体', '繁中')):
                    s += 3
                if low.endswith('.ass') or low.endswith('.ssa'):
                    s += 1
                return s

            pick = sorted(names, key=score, reverse=True)[0]
            return os.path.basename(pick), z.read(pick)
    name = 'subtitle'
    if ext:
        name += '.' + ext.lstrip('.')
    return name, raw


class SubtitleOnlineDialog(QDialog):
    """在线搜索并下载字幕（射手网公开哈希接口）。"""
    sig_results = Signal(object)
    sig_download = Signal(object)

    def __init__(self, win, video_path):
        super().__init__(win)
        self.win = win
        self.video = video_path
        self._closed = False
        self._auto_started = False
        self.setWindowTitle('在线搜索字幕（射手网）')
        self.setMinimumWidth(580)
        self.setStyleSheet(dialog_qss())

        v = QVBoxLayout(self)
        v.setContentsMargins(16, 14, 16, 14)
        v.setSpacing(10)

        self.lbl_file = QLabel('当前视频：%s' % os.path.basename(video_path))
        self.lbl_file.setWordWrap(True)
        v.addWidget(self.lbl_file)

        row = QHBoxLayout()
        row.setSpacing(8)
        row.addWidget(QLabel('字幕语言：'))
        self.lang = QComboBox()
        self.lang.addItems(['中文', '英文'])
        self.lang.setFixedWidth(96)
        row.addWidget(self.lang)
        self.btn_search = QPushButton('搜索字幕')
        self.btn_search.clicked.connect(self.search)
        row.addWidget(self.btn_search)
        row.addStretch(1)
        v.addLayout(row)

        self.status = QLabel('准备搜索…')
        self.status.setStyleSheet('color:%s; font-size:12px;' % th('text_dim'))
        self.status.setWordWrap(True)
        v.addWidget(self.status)

        self.lst = QListWidget()
        self.lst.setMinimumHeight(200)
        self.lst.itemSelectionChanged.connect(self._update_buttons)
        self.lst.itemDoubleClicked.connect(lambda _: self.download_selected())
        v.addWidget(self.lst, 1)

        bottom = QHBoxLayout()
        self.btn_dl = QPushButton('下载并加载所选')
        self.btn_dl.setEnabled(False)
        self.btn_dl.clicked.connect(self.download_selected)
        bottom.addWidget(self.btn_dl)
        bottom.addStretch(1)
        btn_close = QPushButton('关闭')
        btn_close.clicked.connect(self.close)
        bottom.addWidget(btn_close)
        v.addLayout(bottom)

        self.sig_results.connect(self._on_results)
        self.sig_download.connect(self._on_download)

    def showEvent(self, e):
        super().showEvent(e)
        if not self._auto_started:
            self._auto_started = True
            QTimer.singleShot(50, self.search)

    def closeEvent(self, e):
        self._closed = True
        super().closeEvent(e)

    def _update_buttons(self):
        self.btn_dl.setEnabled(self.lst.currentItem() is not None)

    def search(self):
        lang = 'chn' if self.lang.currentIndex() == 0 else 'eng'
        self.lst.clear()
        self.btn_search.setEnabled(False)
        self.btn_dl.setEnabled(False)
        self.status.setText('正在连接射手网搜索字幕…')
        threading.Thread(target=self._do_search, args=(lang,), daemon=True).start()

    def _do_search(self, lang):
        try:
            h = shooter_file_hash(self.video)
            if not h:
                raise RuntimeError('文件小于 8KB，无法计算字幕特征值')
            data = urllib.parse.urlencode({
                'filehash': h,
                'pathinfo': os.path.basename(self.video),
                'format': 'json',
                'lang': lang,
            }).encode('utf-8')
            req = urllib.request.Request(
                SHOOTER_API, data=data,
                headers={'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64)'})
            with urllib.request.urlopen(req, timeout=18) as r:
                body = r.read(2 * 1024 * 1024)
            res = []
            if body and body[:1] != b'\xff':
                raw = json.loads(body.decode('utf-8', 'replace'))
                for sub in (raw if isinstance(raw, list) else []):
                    desc = str(sub.get('Desc') or '').strip() or '（无描述）'
                    delay = sub.get('Delay') or 0
                    for f in (sub.get('Files') or []):
                        link = f.get('Link') or ''
                        ext = str(f.get('Ext') or '').lower().lstrip('.')
                        if link:
                            res.append({'desc': desc, 'delay': delay,
                                        'url': link, 'ext': ext})
            self.sig_results.emit({'ok': True, 'items': res})
        except Exception as ex:
            self.sig_results.emit({'ok': False, 'error': str(ex)})

    def _on_results(self, payload):
        if self._closed:
            return
        self.btn_search.setEnabled(True)
        if not payload.get('ok'):
            self.status.setText('搜索失败：%s' % payload.get('error'))
            return
        items = payload.get('items') or []
        if not items:
            self.status.setText('未找到匹配字幕（射手网没有这个视频的字幕；可尝试切换语言，或加载本地字幕文件）')
            return
        for it in items:
            label = it['desc']
            delay = it.get('delay') or 0
            if delay:
                label += '  （延迟 %+d ms）' % delay
            label += '  [%s]' % (it.get('ext') or 'sub')
            item = QListWidgetItem(label)
            item.setData(Qt.UserRole, it)
            item.setToolTip(it.get('url', ''))
            self.lst.addItem(item)
        self.status.setText('找到 %d 条字幕，选择后点“下载并加载所选”（或双击）' % len(items))

    def download_selected(self):
        item = self.lst.currentItem()
        if item is None:
            return
        data = item.data(Qt.UserRole)
        if not isinstance(data, dict) or not data.get('url'):
            return
        self.btn_dl.setEnabled(False)
        self.btn_search.setEnabled(False)
        self.status.setText('正在下载字幕…')
        threading.Thread(target=self._do_download, args=(dict(data),), daemon=True).start()

    def _do_download(self, data):
        try:
            req = urllib.request.Request(data['url'], headers={'User-Agent': 'Mozilla/5.0'})
            with urllib.request.urlopen(req, timeout=25) as r:
                raw = r.read(12 * 1024 * 1024)
            if not raw:
                raise RuntimeError('下载内容为空')
            name, content = extract_subtitle_from_download(raw, data.get('ext') or '')
            ext = os.path.splitext(name)[1].lower().lstrip('.') or (data.get('ext') or 'srt')
            if ext not in ('srt', 'ass', 'ssa', 'vtt', 'sub', 'idx', 'sup', 'lrc', 'smi'):
                ext = 'srt'
            lang = 'zh' if self.lang.currentIndex() == 0 else 'en'
            stem = os.path.splitext(self.video)[0]
            out = None
            for i in range(100):
                suf = '' if i == 0 else '.%d' % i
                cand = '%s.%s%s.%s' % (stem, lang, suf, ext)
                if not os.path.exists(cand):
                    out = cand
                    break
            try:
                with open(out, 'wb') as f:
                    f.write(content)
            except Exception:
                os.makedirs(SUB_DIR, exist_ok=True)
                base = os.path.basename(stem)
                out = os.path.join(SUB_DIR, '%s.%s.%s' % (base, lang, ext))
                with open(out, 'wb') as f:
                    f.write(content)
            self.sig_download.emit({'ok': True, 'path': out, 'name': os.path.basename(out)})
        except Exception as ex:
            self.sig_download.emit({'ok': False, 'error': str(ex)})

    def _on_download(self, payload):
        if self._closed:
            return
        self.btn_search.setEnabled(True)
        self.btn_dl.setEnabled(self.lst.currentItem() is not None)
        if not payload.get('ok'):
            self.status.setText('下载失败：%s' % payload.get('error'))
            return
        path = payload.get('path')
        try:
            self.win.apply_subtitle_file(path)
            self.status.setText('已下载并加载：%s' % payload.get('name'))
            self.status.setStyleSheet('color:%s; font-size:12px;' % th('ok'))
        except Exception as ex:
            self.status.setText('字幕已下载但加载失败：%s' % ex)


# ============================================================ 均衡器
class EqualizerDialog(QDialog):
    """10 段均衡器，实时作用于当前音频（mpv equalizer 滤镜）。"""

    def __init__(self, win):
        super().__init__(win)
        self.win = win
        self.setWindowTitle('均衡器')
        self.setStyleSheet(dialog_qss("""
        #eqslider { width: 26px; }
        #eqslider::groove:vertical { width: 5px; background: $track; border-radius: 2px; }
        #eqslider::sub-page:vertical { background: $track; border-radius: 2px; }
        #eqslider::add-page:vertical { background: $accent; border-radius: 2px; }
        #eqslider::handle:vertical { background: $knob; width: 14px; height: 14px;
            margin: 0 -5px; border-radius: 7px; }
        #eqval { color: $text_dim; font-size: 11px; font-family: Consolas, monospace; }
        #eqfreq { color: $text_dim; font-size: 11px; }
        """))
        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.setInterval(140)
        self._timer.timeout.connect(self._apply_now)

        v = QVBoxLayout(self)
        v.setContentsMargins(18, 14, 18, 14)
        v.setSpacing(12)

        top = QHBoxLayout()
        top.setSpacing(10)
        title = QLabel('均衡器')
        title.setStyleSheet('font-size:15px; font-weight:600;')
        top.addWidget(title)
        top.addSpacing(10)
        self.preset = QComboBox()
        for name, _ in EQ_PRESETS:
            self.preset.addItem(name)
        self.preset.addItem('自定义')
        self.preset.setFixedWidth(110)
        self.preset.currentIndexChanged.connect(self._on_preset)
        top.addWidget(self.preset)
        top.addStretch(1)
        self.chk = QCheckBox('启用均衡器')
        self.chk.setChecked(bool(win._eq_enabled))
        self.chk.toggled.connect(self._on_toggle)
        top.addWidget(self.chk)
        v.addLayout(top)

        bands = QHBoxLayout()
        bands.setSpacing(6)
        self.sliders = []
        gains = list(win._eq_gains)
        for i, f in enumerate(EQ_FREQS):
            col = QVBoxLayout()
            col.setSpacing(4)
            val = QLabel('0 dB')
            val.setObjectName('eqval')
            val.setAlignment(Qt.AlignCenter)
            s = QSlider(Qt.Vertical)
            s.setObjectName('eqslider')
            s.setRange(-12, 12)
            s.setValue(int(gains[i]) if i < len(gains) else 0)
            s.setFixedHeight(150)
            s.setCursor(Qt.PointingHandCursor)
            s.valueChanged.connect(lambda v, idx=i: self._on_slider(idx, v))
            freq = QLabel(('%d' % f) if f < 1000 else ('%dk' % (f // 1000)))
            freq.setObjectName('eqfreq')
            freq.setAlignment(Qt.AlignCenter)
            col.addWidget(val, 0, Qt.AlignHCenter)
            col.addWidget(s, 0, Qt.AlignHCenter)
            col.addWidget(freq)
            bands.addLayout(col)
            self.sliders.append((s, val))
        v.addLayout(bands)

        bottom = QHBoxLayout()
        btn_reset = QPushButton('重置为平直')
        btn_reset.clicked.connect(self._reset)
        bottom.addWidget(btn_reset)
        bottom.addStretch(1)
        lbl_hint = QLabel('拖动滑块实时生效，开关关闭即移除滤波')
        lbl_hint.setStyleSheet('color:%s; font-size:11px;' % th('text_muted'))
        bottom.addWidget(lbl_hint)
        btn_close = QPushButton('关闭')
        btn_close.clicked.connect(self.close)
        bottom.addWidget(btn_close)
        v.addLayout(bottom)

        self._sync_labels()
        self._sync_preset_combo()

    def _sync_labels(self):
        for s, val in self.sliders:
            v = s.value()
            val.setText(('%+d' % v) if v else '0')
            val.setStyleSheet(('color:%s;' % th('accent_text')) if v else ('color:%s;' % th('text_dim')))

    def _sync_preset_combo(self):
        gains = [s.value() for s, _ in self.sliders]
        self.preset.blockSignals(True)
        idx = len(EQ_PRESETS)
        for i, (_, g) in enumerate(EQ_PRESETS):
            if g == gains:
                idx = i
                break
        self.preset.setCurrentIndex(idx)
        self.preset.blockSignals(False)

    def _on_preset(self, idx):
        if 0 <= idx < len(EQ_PRESETS):
            for (s, _), val in zip(self.sliders, EQ_PRESETS[idx][1]):
                s.blockSignals(True)
                s.setValue(val)
                s.blockSignals(False)
            self._sync_labels()
            self.win._eq_gains = self._gains()
            self._schedule()

    def _on_slider(self, idx, value):
        self._sync_labels()
        self._sync_preset_combo()
        self.win._eq_gains = self._gains()
        self._schedule()

    def _on_toggle(self, checked):
        self.win.apply_equalizer(self._gains(), bool(checked), persist=True)

    def _gains(self):
        return [s.value() for s, _ in self.sliders]

    def _schedule(self):
        if self.chk.isChecked():
            self._timer.start()

    def _apply_now(self):
        if self.chk.isChecked():
            self.win.apply_equalizer(self._gains(), True, persist=True)

    def _reset(self):
        for s, _ in self.sliders:
            s.blockSignals(True)
            s.setValue(0)
            s.blockSignals(False)
        self._sync_labels()
        self._sync_preset_combo()
        if self.chk.isChecked():
            self._apply_now()


# ============================================================ 转码 / 转换格式
class TranscodeDialog(QDialog):
    """使用 mpv 编码模式把当前文件转码 / 提取音频。"""

    def __init__(self, win, source):
        super().__init__(win)
        self.win = win
        self.source = source
        self.proc = None
        self.out = ''
        self._logf = None
        self._canceled = False
        self.setWindowTitle('转码 / 转换格式')
        self.setMinimumWidth(560)
        self.setStyleSheet(dialog_qss())

        v = QVBoxLayout(self)
        v.setContentsMargins(18, 16, 18, 16)
        v.setSpacing(12)

        src_lbl = QLabel('源文件：%s' % entry_title(source))
        src_lbl.setWordWrap(True)
        v.addWidget(src_lbl)
        src_lbl.setToolTip(source)

        row = QHBoxLayout()
        row.setSpacing(8)
        row.addWidget(QLabel('输出格式：'))
        self.fmt = QComboBox()
        for name, _, _ in TRANSCODE_FORMATS:
            self.fmt.addItem(name)
        self.fmt.currentIndexChanged.connect(self._on_fmt_changed)
        row.addWidget(self.fmt, 1)
        row.addSpacing(8)
        row.addWidget(QLabel('质量：'))
        self.quality = QComboBox()
        for name, _ in TRANSCODE_QUALITY:
            self.quality.addItem(name)
        self.quality.setCurrentIndex(1)
        row.addWidget(self.quality)
        v.addLayout(row)

        out_row = QHBoxLayout()
        out_row.setSpacing(8)
        out_row.addWidget(QLabel('输出文件：'))
        self.out_edit = QLineEdit(self._default_out(0))
        out_row.addWidget(self.out_edit, 1)
        btn_browse = QPushButton('浏览…')
        btn_browse.clicked.connect(self._browse)
        out_row.addWidget(btn_browse)
        v.addLayout(out_row)

        self.bar = QProgressBar()
        self.bar.setRange(0, 0)
        self.bar.setVisible(False)
        v.addWidget(self.bar)

        self.status = QLabel('选择格式后点击“开始转码”')
        self.status.setWordWrap(True)
        self.status.setStyleSheet('color:%s; font-size:12px;' % th('text_dim'))
        v.addWidget(self.status)

        bottom = QHBoxLayout()
        self.btn_start = QPushButton('开始转码')
        self.btn_start.clicked.connect(self.start)
        bottom.addWidget(self.btn_start)
        self.btn_open = QPushButton('打开所在文件夹')
        self.btn_open.setVisible(False)
        self.btn_open.clicked.connect(self._open_out_dir)
        bottom.addWidget(self.btn_open)
        bottom.addStretch(1)
        self.btn_close = QPushButton('关闭')
        self.btn_close.clicked.connect(self.close)
        bottom.addWidget(self.btn_close)
        v.addLayout(bottom)

        self._timer = QTimer(self)
        self._timer.setInterval(200)
        self._timer.timeout.connect(self._poll)

    def _default_out(self, fmt_idx):
        ext = TRANSCODE_FORMATS[fmt_idx][1]
        stem = os.path.splitext(os.path.basename(self.source))[0]
        folder = os.path.dirname(self.source) if os.path.isfile(self.source) else _videos_dir()
        return os.path.join(folder, stem + '_转换' + ext)

    def _on_fmt_changed(self, idx):
        cur = self.out_edit.text().strip()
        base, _ = os.path.splitext(cur)
        ext = TRANSCODE_FORMATS[idx][1]
        self.out_edit.setText((base or os.path.splitext(self._default_out(idx))[0]) + ext)
        is_audio = TRANSCODE_FORMATS[idx][2] == 'audio'
        self.quality.setEnabled(not is_audio)

    def _browse(self):
        idx = self.fmt.currentIndex()
        ext = TRANSCODE_FORMATS[idx][1]
        path, _ = QFileDialog.getSaveFileName(self, '选择输出文件', self.out_edit.text() or self._default_out(idx),
                                              '输出文件 (*%s);;所有文件 (*.*)' % ext)
        if path:
            if not path.lower().endswith(ext):
                path += ext
            self.out_edit.setText(path)

    def start(self):
        if self.proc is not None and self.proc.poll() is None:
            return
        out = self.out_edit.text().strip()
        if not out:
            QMessageBox.information(self, '转码', '请先选择输出文件。')
            return
        if os.path.normcase(os.path.abspath(out)) == os.path.normcase(os.path.abspath(self.source)):
            QMessageBox.information(self, '转码', '输出文件不能和源文件相同。')
            return
        if os.path.exists(out):
            r = QMessageBox.question(self, '转码', '输出文件已存在，要覆盖吗？\n%s' % out)
            if r != QMessageBox.Yes:
                return
        mpv_exe = find_mpv()
        if not mpv_exe:
            QMessageBox.warning(self, '转码', '找不到 mpv 内核，无法转码。')
            return
        idx = self.fmt.currentIndex()
        _, ext, kind = TRANSCODE_FORMATS[idx]
        crf = TRANSCODE_QUALITY[self.quality.currentIndex()][1]
        args = [mpv_exe, self.source, '--no-config', '--no-terminal', '--o=' + out]
        if kind == 'audio':
            args += ['--vid=no', '--oac=flac']
        else:
            args += ['--ovc=libx264', '--oac=aac',
                     '--ovcopts=preset=veryfast,crf=%d' % crf]
        try:
            os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
        except Exception:
            pass
        try:
            log_path = os.path.join(CFG_DIR, 'transcode.log')
            os.makedirs(CFG_DIR, exist_ok=True)
            self._logf = open(log_path, 'wb')
            flags = subprocess.CREATE_NO_WINDOW if hasattr(subprocess, 'CREATE_NO_WINDOW') else 0
            self.proc = subprocess.Popen(args, stdout=self._logf, stderr=self._logf,
                                         creationflags=flags)
        except Exception as ex:
            QMessageBox.warning(self, '转码', '启动转码失败：%s' % ex)
            return
        self.out = out
        self._canceled = False
        self.bar.setVisible(True)
        self.bar.setRange(0, 0)
        self.status.setStyleSheet('color:%s; font-size:12px;' % th('accent_text'))
        self.status.setText('正在转码…（可点“取消转码”中止）')
        self.btn_start.setEnabled(False)
        self.btn_open.setVisible(False)
        self.fmt.setEnabled(False)
        self.quality.setEnabled(False)
        self.out_edit.setEnabled(False)
        self.btn_close.setText('取消转码')
        self.btn_close.clicked.disconnect()
        self.btn_close.clicked.connect(self.cancel)
        self._timer.start()

    def cancel(self):
        if self.proc is not None and self.proc.poll() is None:
            self._canceled = True
            try:
                self.proc.terminate()
            except Exception:
                pass

    def _poll(self):
        if self.proc is None:
            return
        rc = self.proc.poll()
        if rc is None:
            return
        self._timer.stop()
        try:
            if self._logf:
                self._logf.close()
                self._logf = None
        except Exception:
            pass
        self.bar.setVisible(False)
        self.btn_start.setEnabled(True)
        self.fmt.setEnabled(True)
        self.quality.setEnabled(TRANSCODE_FORMATS[self.fmt.currentIndex()][2] != 'audio')
        self.out_edit.setEnabled(True)
        self.btn_close.setText('关闭')
        self.btn_close.clicked.disconnect()
        self.btn_close.clicked.connect(self.close)
        if self._canceled:
            self.status.setStyleSheet('color:%s; font-size:12px;' % th('text_dim'))
            self.status.setText('已取消转码。')
            try:
                if os.path.isfile(self.out):
                    os.remove(self.out)
            except Exception:
                pass
        elif rc == 0 and os.path.isfile(self.out) and os.path.getsize(self.out) > 0:
            mb = os.path.getsize(self.out) / 1048576.0
            self.status.setStyleSheet('color:%s; font-size:12px;' % th('ok'))
            self.status.setText('转换完成：%s（%.2f MB）' % (self.out, mb))
            self.btn_open.setVisible(True)
        else:
            err = ''
            try:
                with open(os.path.join(CFG_DIR, 'transcode.log'), 'rb') as f:
                    err = f.read().decode('utf-8', 'replace').strip().splitlines()[-1] if f else ''
            except Exception:
                pass
            self.status.setStyleSheet('color:%s; font-size:12px;' % th('danger'))
            self.status.setText('转换失败（退出码 %s）%s' % (rc, ('：' + err) if err else ''))
        self.proc = None

    def _open_out_dir(self):
        try:
            folder = os.path.dirname(self.out)
            subprocess.Popen(['explorer', '/select,', os.path.normpath(self.out)])
        except Exception:
            pass

    def closeEvent(self, e):
        if self.proc is not None and self.proc.poll() is None:
            self._canceled = True
            try:
                self.proc.terminate()
            except Exception:
                pass
        super().closeEvent(e)


# ============================================================ 无边框标题栏 / 边缘缩放
class TitleBar(QFrame):
    """应用内标题栏：空白处拖动窗口，双击最大化/还原。"""
    def __init__(self, win, parent=None):
        super().__init__(parent)
        self._win = win
        self._drag_off = None

    def mousePressEvent(self, e):
        if e.button() != Qt.LeftButton:
            return
        win = self._win
        gp = e.globalPosition().toPoint()
        if win.isMaximized():
            ratio = e.globalPosition().x() / max(win.width(), 1)
            win.showNormal()
            nx = int(e.globalPosition().x() - win.width() * ratio)
            ny = int(e.globalPosition().y() - 24)
            win.move(nx, ny)
            self._drag_off = QPoint(int(win.width() * ratio), 24)
        else:
            self._drag_off = gp - win.pos()
        e.accept()

    def mouseMoveEvent(self, e):
        if self._drag_off is not None and (e.buttons() & Qt.LeftButton):
            self._win.move(e.globalPosition().toPoint() - self._drag_off)
            e.accept()

    def mouseReleaseEvent(self, e):
        self._drag_off = None

    def mouseDoubleClickEvent(self, e):
        if e.button() == Qt.LeftButton:
            self._win.toggle_max()


class EdgeGrip(QWidget):
    """窗口边缘透明拖动条，用于无边框窗口调整大小。"""
    def __init__(self, win, edges, cursor):
        super().__init__(win)
        self._win = win
        self._edges = edges
        self.setCursor(cursor)
        self.setAttribute(Qt.WA_NoSystemBackground, True)
        self.setStyleSheet('background: transparent;')

    def mousePressEvent(self, e):
        if e.button() == Qt.LeftButton:
            wh = self._win.windowHandle()
            if wh:
                wh.startSystemResize(self._edges)
            e.accept()


class BackgroundPage(QWidget):
    """主页面容器：可选绘制自定义背景图片（等比铺满裁切 + 主题遮罩），未设置时透明。"""

    def __init__(self, parent=None):
        super().__init__(parent)
        self._path = ''
        self._scrim = 2
        self._src = None
        self._scaled = None
        self._sig = None

    def set_background(self, path, scrim=2):
        self._path = path or ''
        self._scrim = max(0, min(3, int(scrim)))
        self._src = None
        self._scaled = None
        self._sig = None
        self.update()

    def _ensure_scaled(self, w, h, dark, scrim):
        sig = (w, h, dark, scrim)
        if self._scaled is not None and self._sig == sig:
            return self._scaled
        if self._src is None:
            pm = QPixmap(self._path) if (self._path and os.path.isfile(self._path)) else QPixmap()
            self._src = pm if not pm.isNull() else None
        if self._src is None:
            return None
        pw, ph = self._src.width(), self._src.height()
        if pw < 1 or ph < 1:
            return None
        scale = max(w / float(pw), h / float(ph))
        sw, sh = max(1, int(round(pw * scale))), max(1, int(round(ph * scale)))
        scaled = self._src.scaled(sw, sh, Qt.KeepAspectRatio, Qt.SmoothTransformation)
        self._scaled, self._sig = scaled, sig
        return scaled

    def paintEvent(self, e):
        if not self._path:
            return
        w, h = self.width(), self.height()
        if w < 2 or h < 2:
            return
        dark = isDarkTheme()
        pm = self._ensure_scaled(w, h, dark, self._scrim)
        if pm is None:
            return
        p = QPainter(self)
        p.setRenderHint(QPainter.SmoothPixmapTransform)
        ox = (pm.width() - w) // 2
        oy = (pm.height() - h) // 2
        p.drawPixmap(0, 0, pm, ox, oy, w, h)
        # 主题遮罩：深色压暗、浅色提亮，保证文字与图标可读
        a_dark = (0, 60, 105, 160)[self._scrim]
        a_light = (0, 75, 125, 185)[self._scrim]
        p.fillRect(self.rect(), QColor(0, 0, 0, a_dark) if dark else QColor(255, 255, 255, a_light))
        p.end()


# ============================================================ 主窗口
class PlayerWindow(FluentWindow):
    stateChanged = Signal(dict)

    def __init__(self, initial_files=None):
        super().__init__()
        self.setObjectName('mainwin')
        self.setWindowTitle(APP_NAME)
        self.resize(1280, 810)
        self.setMinimumSize(1000, 620)
        self.setAcceptDrops(True)
        self._pl_was_visible = True

        self.playlist = []
        self.index = -1
        self.mpv = None
        self.mpv_proc = None
        self.worker_running = False
        self.ipc_path = r'\\.\pipe\yingyin_mpv_%d' % os.getpid()
        self.speeds = list(SPEED_PRESETS)
        self._speed = 1.0
        self.speed_popup = None
        self.recent = []
        self._eq_gains = [0] * len(EQ_FREQS)
        self._eq_enabled = False
        self._recording = False
        self._rec_file = None
        self._rec_entry = None
        self.subtitle_dialog = None
        self.transcode_dialog = None
        ensure_shaders()
        self.loop_mode = 0
        self._fullscreen = False
        self._pinned = False
        self._rotate = 0
        self._aspect = 'auto'
        self._deinterlace = False
        self._deband = False
        self._hwdec_on = True
        self._last = {}
        self._closing = False
        self._started = False
        self._vol_lock = False
        self._eof_prev = False
        self._pending_files = list(initial_files or [])
        self._theme_key = 'auto'
        self._accent_key = 'auto'
        self._mica_on = True
        self._bg_path = ''
        self._bg_scrim = 2
        self._wbg_src = None
        self._wbg_scaled = None
        self._wbg_sig = None
        self._syncing_settings = False
        self._menu_cache = None
        self._menu_cache_fp = None
        self._seen_path = ''
        set_fluent_theme(FluentTheme.AUTO, save=False)
        try:
            fluent_config.themeChanged.connect(self._on_theme_changed)
        except Exception:
            pass

        # 全屏底栏自动隐藏
        self._fs_last_cursor = None
        self._fs_last_active = 0.0
        self._fs_hide_timer = QTimer(self)
        self._fs_hide_timer.setInterval(100)
        self._fs_hide_timer.timeout.connect(self._fs_autohide_tick)
        app = QApplication.instance()
        if app is not None:
            app.installEventFilter(self)

        self._build_ui()
        # Qt 在无边框 FluentWindow 下不会给原生子窗口定位，定时把承载页面的原生容器对齐到页面区域
        self._native_fix_timer = QTimer(self)
        self._native_fix_timer.setInterval(120)
        self._native_fix_timer.timeout.connect(self._sync_native_view)
        self._native_fix_timer.start()
        self._install_shortcuts()
        self.stateChanged.connect(self._apply_state, Qt.QueuedConnection)

        st = self._load_settings()
        self._restore_state(st)

        QTimer.singleShot(150, self._start_mpv)
        # 空闲时预先构建“更多”菜单，避免点击时卡顿
        QTimer.singleShot(2200, self._prewarm_menu)

    # -------------------------- UI --------------------------
    def _build_ui(self):
        page = BackgroundPage()
        page.setObjectName('playerPage')
        page.setAttribute(Qt.WA_StyledBackground, True)
        self.page = page
        v = QVBoxLayout(page)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(0)

        # ---- 标题栏操作区（FluentTitleBar 提供图标/标题/窗口按钮/Mica） ----
        tb = self.titleBar
        tb.hBoxLayout.insertSpacing(2, 12)
        self.btn_open = TransparentPushButton(FluentIcon.FOLDER, '打开文件', tb)
        self.btn_open.setToolTip('打开文件 (Ctrl+O)')
        self.btn_open.clicked.connect(self.open_dialog)
        tb.hBoxLayout.insertWidget(3, self.btn_open, 0, Qt.AlignVCenter)
        self.btn_pl_toggle = TransparentToolButton(FluentIcon.MENU, tb)
        self.btn_pl_toggle.setToolTip('显示 / 隐藏播放列表 (Ctrl+P)')
        self.btn_pl_toggle.clicked.connect(self.toggle_playlist)
        tb.hBoxLayout.insertWidget(4, self.btn_pl_toggle, 0, Qt.AlignVCenter)
        self.rec_lbl = QLabel('● 录制中', tb)
        self.rec_lbl.setObjectName('reclabel')
        self.rec_lbl.setVisible(False)
        tb.hBoxLayout.insertWidget(5, self.rec_lbl, 0, Qt.AlignVCenter)
        self.btn_theme = TransparentPushButton(FluentIcon.CONSTRACT, '主题', tb)
        self.btn_theme.setToolTip('切换主题：浅色 / 深色 / 跟随系统')
        self.btn_theme.clicked.connect(self.show_theme_menu)
        tb.hBoxLayout.insertWidget(6, self.btn_theme, 0, Qt.AlignVCenter)

        # ---- 主体 ----
        body = QWidget()
        body.setObjectName('playerBody')
        body.setAttribute(Qt.WA_StyledBackground, True)
        bl = QHBoxLayout(body)
        bl.setContentsMargins(0, 0, 0, 0)
        bl.setSpacing(0)

        self.video = VideoSurface()
        self.video.setObjectName('video')
        self.video.setMinimumSize(300, 200)
        self.video.setAttribute(Qt.WidgetAttribute.WA_NativeWindow, True)
        self.video.setAttribute(Qt.WidgetAttribute.WA_OpaquePaintEvent, True)
        self.video.setAttribute(Qt.WidgetAttribute.WA_PaintOnScreen, True)
        self.video.setAttribute(Qt.WidgetAttribute.WA_NoSystemBackground, True)
        self.video.setAutoFillBackground(False)
        self.video.setStyleSheet('background:#000;')
        self.video.clicked.connect(self.toggle_pause)
        self.video.middleClicked.connect(self.toggle_mute)
        self.video.doubleClicked.connect(self.toggle_fullscreen)
        self.video.rightClicked.connect(self.show_context_menu_at)
        self.video.wheeled.connect(self._video_wheel_volume)
        bl.addWidget(self.video, 1)

        # 播放列表面板
        self.pl_panel = QFrame()
        self.pl_panel.setObjectName('plpanel')
        self.pl_panel.setAttribute(Qt.WA_StyledBackground, True)
        self.pl_panel.setFixedWidth(300)
        plv = QVBoxLayout(self.pl_panel)
        plv.setContentsMargins(0, 0, 0, 0)
        plv.setSpacing(0)

        head = QWidget()
        head.setObjectName('plheadwrap')
        hl = QHBoxLayout(head)
        hl.setContentsMargins(16, 10, 8, 6)
        hl.setSpacing(6)
        h_title = QLabel('播放列表')
        h_title.setObjectName('plhead')
        hl.addWidget(h_title)
        self.lbl_count = QLabel('(0)')
        self.lbl_count.setObjectName('plcount')
        hl.addWidget(self.lbl_count)
        hl.addStretch(1)
        self.btn_clear = IconButton('trash', 30, 15, tooltip='清空播放列表')
        self.btn_clear.clicked.connect(self.clear_playlist)
        hl.addWidget(self.btn_clear)
        self.btn_pl_collapse = IconButton('chevron_right', 30, 15, tooltip='收起播放列表')
        self.btn_pl_collapse.clicked.connect(self.toggle_playlist)
        hl.addWidget(self.btn_pl_collapse)
        plv.addWidget(head)

        plv.addSpacing(2)
        self.pl_list = PlaylistWidget()
        self.pl_list.setObjectName('pllist')
        self.pl_list.setMouseTracking(True)
        self.pl_delegate = PlaylistDelegate(self.pl_list)
        self.pl_list.setItemDelegate(self.pl_delegate)
        self.pl_list.setUniformItemSizes(True)
        self.pl_list.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.pl_list.setVerticalScrollMode(QAbstractItemView.ScrollPerPixel)
        self.pl_list.itemClicked.connect(self._on_pl_click)
        self.pl_list.hoverChanged.connect(self._on_pl_hover)
        self.pl_list.setContextMenuPolicy(Qt.CustomContextMenu)
        self.pl_list.customContextMenuRequested.connect(self._pl_context_menu)
        plv.addWidget(self.pl_list, 1)

        self.pl_empty = QLabel('暂无内容\n把文件拖进来即可播放')
        self.pl_empty.setObjectName('plhint')
        self.pl_empty.setAlignment(Qt.AlignCenter)
        self.pl_empty.setWordWrap(True)
        plv.addWidget(self.pl_empty, 1)
        bl.addWidget(self.pl_panel)

        # 设置面板（默认隐藏；打开后占右侧，视频区自动缩小到左侧）
        self.settings_panel = self._build_settings_panel()
        self.settings_panel.setVisible(False)
        bl.addWidget(self.settings_panel)

        v.addWidget(body, 1)

        # ---- 底栏 ----
        bottom = QFrame()
        bottom.setObjectName('bottombar')
        bottom.setAttribute(Qt.WA_StyledBackground, True)
        self.bottombar = bottom
        bv = QVBoxLayout(bottom)
        bv.setContentsMargins(16, 2, 16, 10)
        bv.setSpacing(0)
        self.seek = SeekBar()
        self.seek.seekRequested.connect(self.on_seek)
        self.seek.previewRequested.connect(self._on_seek_preview)
        self.seek.previewHidden.connect(self._hide_seek_preview)
        bv.addWidget(self.seek)
        self._seek_preview = SeekPreviewPopup(self)
        self._thumb_cache = {}
        self._thumb_keys = []
        self._preview_sec = None
        self._preview_path = ''
        self._preview_req_key = None
        self._thumb_provider = ThumbProvider(self)
        self._thumb_provider.ready.connect(self._on_thumb_ready, Qt.QueuedConnection)

        row = QHBoxLayout()
        row.setSpacing(2)
        self.lbl_cur = QLabel('00:00')
        self.lbl_cur.setObjectName('time')
        self.lbl_time_sep = QLabel('/')
        self.lbl_time_sep.setObjectName('timemuted')
        self.lbl_dur = QLabel('00:00')
        self.lbl_dur.setObjectName('timemuted')
        row.addWidget(self.lbl_cur)
        row.addWidget(self.lbl_time_sep)
        row.addWidget(self.lbl_dur)
        row.addSpacing(10)

        self.btn_prev = IconButton('prev', 36, 18, tooltip='上一个')
        self.btn_prev.clicked.connect(self.play_prev)
        row.addWidget(self.btn_prev)
        self.btn_play = IconButton('play', 46, 20, accent=True, tooltip='播放/暂停 (空格)')
        self.btn_play.clicked.connect(self.toggle_pause)
        row.addWidget(self.btn_play)
        self.btn_next = IconButton('next', 36, 18, tooltip='下一个')
        self.btn_next.clicked.connect(self.play_next)
        row.addWidget(self.btn_next)
        self.btn_stop = IconButton('stop', 36, 16, tooltip='停止')
        self.btn_stop.clicked.connect(self.stop_play)
        row.addWidget(self.btn_stop)

        row.addSpacing(12)
        self.btn_mute = IconButton('volume', 36, 18, tooltip='静音 (M)')
        self.btn_mute.clicked.connect(self.toggle_mute)
        row.addWidget(self.btn_mute)
        self.vol = FluentSlider()
        self.vol.setOrientation(Qt.Horizontal)
        self.vol.setObjectName('vol')
        self.vol.setRange(0, 100)
        self.vol.setValue(100)
        self.vol.setFixedWidth(112)
        self.vol.setCursor(Qt.PointingHandCursor)
        self.vol.valueChanged.connect(self.set_volume)
        row.addWidget(self.vol)

        row.addStretch(1)
        self.btn_loop = IconButton('arrow_right', 36, 18, tooltip=LOOP_NAMES[0] + ' (L)')
        self.btn_loop.clicked.connect(self.cycle_loop)
        row.addWidget(self.btn_loop)
        self.btn_speed = SpeedButton('1×')
        self.btn_speed.setObjectName('speedbtn')
        self.btn_speed.setFixedHeight(30)
        self.btn_speed.setMinimumWidth(46)
        self.btn_speed.setCursor(Qt.PointingHandCursor)
        self.btn_speed.setToolTip('播放速度（点击无级调速，滚轮微调 ±%g×）' % SPEED_FINE)
        self.btn_speed.setFocusPolicy(Qt.NoFocus)
        self.btn_speed.clicked.connect(self.open_speed_popup)
        self.btn_speed.wheelStep.connect(lambda d: self.adjust_speed(SPEED_FINE * d))
        row.addWidget(self.btn_speed)
        row.addSpacing(2)
        self.btn_shot = IconButton('camera', 36, 18, tooltip='截图 (S)')
        self.btn_shot.clicked.connect(self.screenshot)
        row.addWidget(self.btn_shot)
        self.btn_full = IconButton('fullscreen', 36, 18, tooltip='全屏 (F)')
        self.btn_full.clicked.connect(self.toggle_fullscreen)
        row.addWidget(self.btn_full)
        self.btn_more = IconButton('more', 36, 18, tooltip='更多')
        self.btn_more.clicked.connect(self.show_more_menu)
        row.addWidget(self.btn_more)

        bv.addLayout(row)
        v.addWidget(bottom)

        # ---- 播放页：左侧 Win11 风格导航 + 内嵌设置面板 ----
        self._apply_accent(self._accent_key, persist=False)
        self.addSubInterface(page, FluentIcon.PLAY, '播放', isTransparent=True)
        self.navigationInterface.addItem(
            'settings', FluentIcon.SETTING, '设置', onClick=self.open_settings,
            selectable=True, position=NavigationItemPosition.BOTTOM, tooltip='设置')
        nav = self.navigationInterface
        nav.setExpandWidth(190)
        nav.setMinimumExpandWidth(820)
        nav.setCollapsible(True)
        nav.setMenuButtonVisible(False)
        nav.setReturnButtonVisible(False)
        nav.expand(useAni=False)
        try:
            # 隐藏菜单按钮后，给导航项让出标题栏高度，避免压到标题栏上
            nav.panel.vBoxLayout.setContentsMargins(0, 52, 0, 10)
        except Exception:
            pass
        self._sync_mica()
        self._apply_style()
        self._apply_loop_ui()

    # -------------------------- 设置面板（叠在播放页右侧，视频自动缩小到左侧） --------------------------
    def _fit_settings_width(self):
        try:
            w = int(max(400, min(560, self.page.width() * 0.44)))
            if self.settings_panel.width() != w:
                self.settings_panel.setFixedWidth(w)
        except Exception:
            pass

    def open_settings(self):
        if self._fullscreen:
            self.exit_fullscreen()
        self._pl_was_visible = self.pl_panel.isVisible()
        self.pl_panel.setVisible(False)
        self._fit_settings_width()
        self.settings_panel.setVisible(True)
        try:
            self.navigationInterface.setCurrentItem('settings')
        except Exception:
            pass
        try:
            self.settings_scroll.verticalScrollBar().setValue(0)
        except Exception:
            pass
        QTimer.singleShot(0, self._sync_native_view)
        QTimer.singleShot(180, self._sync_native_view)

    def close_settings(self):
        if not hasattr(self, 'settings_panel') or not self.settings_panel.isVisible():
            return
        self.settings_panel.setVisible(False)
        self.pl_panel.setVisible(self._pl_was_visible)
        QTimer.singleShot(0, self._sync_native_view)
        QTimer.singleShot(180, self._sync_native_view)

    def switchTo(self, interface, save=True):
        if interface is getattr(self, 'page', None):
            self.close_settings()
        try:
            return super().switchTo(interface, save)
        except TypeError:
            return super().switchTo(interface)

    def resizeEvent(self, e):
        super().resizeEvent(e)
        try:
            if self.settings_panel.isVisible():
                self._fit_settings_width()
        except Exception:
            pass

    # -------------------------- 设置面板构建 --------------------------
    def _opt(self, name, default, options):
        return OptionsConfigItem('yingyin', name, default, OptionsValidator(list(options)))

    def _build_settings_panel(self):
        page = QFrame()
        page.setObjectName('settingsPanel')
        page.setAttribute(Qt.WA_StyledBackground, True)

        outer = QVBoxLayout(page)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)

        scroll = ScrollArea(page)
        self.settings_scroll = scroll
        scroll.setObjectName('settingsScroll')
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        scroll.setStyleSheet('QScrollArea{background: transparent; border: none;}')
        outer.addWidget(scroll)

        content = QWidget()
        content.setObjectName('settingsContent')
        content.setAttribute(Qt.WA_StyledBackground, True)
        content.setStyleSheet('#settingsContent{background: transparent;}')
        scroll.setWidget(content)

        root = QVBoxLayout(content)
        root.setContentsMargins(24, 18, 24, 26)
        root.setSpacing(0)

        title = TitleLabel('设置', content)
        title.setStyleSheet('font-size: 26px; font-weight: 600;')
        root.addWidget(title, 0, Qt.AlignLeft)
        root.addSpacing(12)

        # ---- 外观 ----
        g_appear = SettingCardGroup('外观', content)

        self.opt_theme = self._opt('settings_theme', self._theme_key, [k for k, _ in FLUENT_THEME_CHOICES])
        self.card_theme = ComboBoxSettingCard(
            self.opt_theme, FluentIcon.BRIGHTNESS, '主题',
            '浅色 / 深色 / 跟随系统',
            texts=[t for _, t in FLUENT_THEME_CHOICES], parent=g_appear)
        self.opt_theme.valueChanged.connect(self._on_card_theme)

        self.opt_accent = self._opt('settings_accent', 'auto', [k for k, _, _ in ACCENT_CHOICES])
        self.card_accent = ComboBoxSettingCard(
            self.opt_accent, FluentIcon.PALETTE, '强调色',
            '开关、选中条与按钮的主色',
            texts=[t for _, t, _ in ACCENT_CHOICES], parent=g_appear)
        self.opt_accent.valueChanged.connect(self._on_card_accent)

        self.card_mica = SwitchSettingCard(
            FluentIcon.BACKGROUND_FILL, '云母（Mica）背景',
            '透出桌面壁纸的模糊背景（Win11）', parent=g_appear)
        self.card_mica.checkedChanged.connect(self._on_card_mica)

        self.card_bg = PushSettingCard(
            '选择图片', FluentIcon.PHOTO, '背景图片',
            self._bg_desc(), parent=g_appear)
        self.card_bg.clicked.connect(self.choose_background)

        self.card_bg_clear = PushSettingCard(
            '清除', FluentIcon.BRUSH, '移除背景图片',
            '恢复纯色 / 云母背景', parent=g_appear)
        self.card_bg_clear.clicked.connect(self.clear_background)

        self.opt_scrim = self._opt('settings_scrim', int(self._bg_scrim), [lv for lv, _ in BG_SCRIM_CHOICES])
        self.card_scrim = ComboBoxSettingCard(
            self.opt_scrim, FluentIcon.TILES, '背景遮罩',
            '加深遮罩，文字更清晰',
            texts=[n for _, n in BG_SCRIM_CHOICES], parent=g_appear)
        self.opt_scrim.valueChanged.connect(self._on_card_scrim)

        for c in (self.card_theme, self.card_accent, self.card_mica, self.card_bg,
                  self.card_bg_clear, self.card_scrim):
            g_appear.addSettingCard(c)

        # ---- 播放 ----
        g_play = SettingCardGroup('播放', content)

        self.card_hwdec = SwitchSettingCard(
            FluentIcon.SPEED_HIGH, '硬件解码',
            'GPU 硬解，关闭改用软解', parent=g_play)
        self.card_hwdec.checkedChanged.connect(self._on_card_hwdec)

        self.card_eq = PushSettingCard(
            '打开', FluentIcon.MUSIC, '音频均衡器', '10 段图形均衡器，实时生效', parent=g_play)
        self.card_eq.clicked.connect(self._safe_open_eq)

        self.card_keys = PushSettingCard(
            '查看', FluentIcon.COMMAND_PROMPT, '快捷键说明', '全部键盘快捷键与手势', parent=g_play)
        self.card_keys.clicked.connect(self.show_shortcuts)

        for c in (self.card_hwdec, self.card_eq, self.card_keys):
            g_play.addSettingCard(c)

        # ---- 关于 ----
        g_about = SettingCardGroup('关于', content)
        self.card_about = PushSettingCard(
            'GitHub', FluentIcon.GITHUB, '%s %s' % (APP_NAME, APP_VERSION),
            'mpv 内核 · GPL-3.0 开源许可', parent=g_about)
        self.card_about.clicked.connect(self.open_github)
        g_about.addSettingCard(self.card_about)

        for g in (g_appear, g_play, g_about):
            g.setParent(content)
            root.addWidget(g)
            root.addSpacing(8)
        root.addStretch(1)

        # 卡片内容随当前状态初始化
        self._sync_settings_cards()
        return page

    def _bg_desc(self):
        if self._bg_path:
            return '当前：' + os.path.basename(self._bg_path)
        return '可选本地图片作窗口背景'

    def _sync_settings_cards(self):
        self._syncing_settings = True
        try:
            self.opt_theme.value = self._theme_key
            self.opt_accent.value = self._accent_key
            self.opt_scrim.value = int(self._bg_scrim)
            self.card_mica.setChecked(bool(self._mica_on))
            self.card_mica.switchButton.setText('开启' if self._mica_on else '关闭')
            self.card_hwdec.setChecked(bool(self._hwdec_on))
            self.card_hwdec.switchButton.setText('开启' if self._hwdec_on else '关闭')
            self.card_bg.setContent(self._bg_desc())
        except Exception:
            pass
        finally:
            self._syncing_settings = False

    def _on_card_theme(self, value):
        if self._syncing_settings:
            return
        self.set_theme_choice(value)

    def _on_card_accent(self, value):
        if self._syncing_settings:
            return
        self._apply_accent(value)

    def _on_card_scrim(self, value):
        if self._syncing_settings:
            return
        self.set_bg_scrim(value)

    def _on_card_mica(self, checked):
        if self._syncing_settings:
            return
        self.set_mica(checked)

    def _on_card_hwdec(self, checked):
        if self._syncing_settings:
            return
        self.set_hwdec(checked)

    def _safe_open_eq(self):
        self._safe(self.open_equalizer)

    def open_github(self):
        try:
            QDesktopServices.openUrl(QUrl(GITHUB_URL))
        except Exception:
            pass

    def _apply_accent(self, key, persist=True):
        allowed = [k for k, _, _ in ACCENT_CHOICES]
        self._accent_key = key if key in allowed else 'auto'
        try:
            setThemeColor(QColor(accent_hex(self._accent_key)), save=False)
        except Exception:
            pass
        try:
            self._syncing_settings = True
            self.opt_accent.value = self._accent_key
        except Exception:
            pass
        finally:
            self._syncing_settings = False
        self._on_theme_changed()
        if persist:
            self._save_settings()

    def set_mica(self, on, persist=True):
        self._mica_on = bool(on)
        self._sync_mica()
        try:
            self._syncing_settings = True
            self.card_mica.switchButton.setText('开启' if self._mica_on else '关闭')
        except Exception:
            pass
        finally:
            self._syncing_settings = False
        if persist:
            self._save_settings()

    def set_hwdec(self, on):
        self._hwdec_on = bool(on)
        self._cmd('set_property', 'hwdec', 'auto-safe' if self._hwdec_on else 'no')
        try:
            self._syncing_settings = True
            self.card_hwdec.switchButton.setText('开启' if self._hwdec_on else '关闭')
        except Exception:
            pass
        finally:
            self._syncing_settings = False
        if getattr(self, '_started', False):
            self._save_settings()

    def _sync_native_view(self):
        """把承载页面的原生容器对齐到页面区域。

        QFluentWidgets 的 FluentWindow 是无边框窗口，Qt 6.12 下由 WA_NativeWindow
        触发的原生子窗口链不会被自动定位（会停在屏幕中间固定坐标），导致视频区/mpv
        显示错位。这里把视频窗口所在的原生容器根节点按页面实际矩形摆正。
        """
        try:
            import win32gui
            main = int(self.winId())
            page = self.page
            if not page.isVisible() or page.width() < 10 or page.height() < 10:
                return
            tl = page.mapToGlobal(QPoint(0, 0))
            mx, my = win32gui.ClientToScreen(main, (0, 0))
            want = (tl.x() - mx, tl.y() - my, page.width(), page.height())
            cur = int(self.video.winId())
            guard = 0
            while guard < 12:
                guard += 1
                par = win32gui.GetParent(cur)
                if not par or par == main:
                    break
                cur = par
            if not cur or win32gui.GetParent(cur) != main:
                return
            r = win32gui.GetWindowRect(cur)
            now = (r[0] - mx, r[1] - my, r[2] - r[0], r[3] - r[1])
            if now != want:
                win32gui.SetWindowPos(cur, 0, want[0], want[1], want[2], want[3], 0x0004 | 0x0010)
            # 标题栏本身也是原生窗口，同样对齐
            tb = self.titleBar
            if tb is not None and tb.isVisible():
                tbh = int(tb.winId())
                tl2 = tb.mapToGlobal(QPoint(0, 0))
                want2 = (tl2.x() - mx, tl2.y() - my, tb.width(), tb.height())
                r2 = win32gui.GetWindowRect(tbh)
                now2 = (r2[0] - mx, r2[1] - my, r2[2] - r2[0], r2[3] - r2[1])
                if now2 != want2:
                    win32gui.SetWindowPos(tbh, 0, want2[0], want2[1], want2[2], want2[3], 0x0004 | 0x0010)
        except Exception:
            pass

    def _apply_style(self):
        c = _fluent_theme_dict()
        self.setStyleSheet('''
        #playerPage, #playerBody, #plpanel, #plheadwrap, #bottombar, #pllist { background: transparent; }
        #plpanel { border-left: 1px solid %(border)s; }
        #bottombar { border-top: 1px solid %(border)s; }
        #plhead { color: %(text)s; font-weight: 600; font-size: 13px; }
        #plcount { color: %(text_muted)s; font-size: 12px; }
        #plhint { color: %(text_faint)s; font-size: 12px; padding: 24px 16px; }
        #time { color: %(text)s; font-size: 12px; font-variant-numeric: tabular-nums; }
        #timemuted { color: %(text_dim)s; font-size: 12px; font-variant-numeric: tabular-nums; }
        #reclabel { color: %(danger)s; font-size: 12px; font-weight: 600; padding-left: 4px; }
        #speedbtn { background: transparent; border: 1px solid %(border2)s; color: %(text2)s;
            border-radius: 8px; padding: 0 10px; font-size: 12px; }
        #speedbtn:hover { border-color: %(accent)s; color: %(text)s; }
        #pllist { border: none; outline: none; padding: 0 2px 6px 2px; }
        #settingsPanel { background: transparent; border: none; border-left: 1px solid %(border)s; }
        #settingsContent { background: transparent; }
        #settingsScroll { background: transparent; border: none; }
        ''' % c)
        if self.speed_popup is not None:
            try:
                self.speed_popup.apply_theme()
            except Exception:
                pass
        for w in self.findChildren(QWidget):
            w.update()
        for pg in (getattr(self, 'page', None),):
            if pg is not None:
                try:
                    pg.update()
                except Exception:
                    pass
        self.update()

    def _toggle_light_dark(self):
        self.set_theme_choice('light' if isDarkTheme() else 'dark')

    def show_theme_menu(self):
        """标题栏「主题」按钮：弹出浅色 / 深色 / 跟随系统选择菜单。"""
        m = RoundMenu('', self)
        for tkey, tlabel in FLUENT_THEME_CHOICES:
            mark = '✓  ' if self._theme_key == tkey else '　  '
            m.addAction(Action(mark + tlabel,
                               triggered=lambda checked=False, k=tkey: self._safe(lambda k=k: self.set_theme_choice(k))))
        self._popup_menu_below(m, self.btn_theme)

    # -------------------------- 背景图片 --------------------------
    def choose_background(self):
        start = os.path.dirname(self._bg_path) if self._bg_path else _pictures_dir()
        path, _sel = QFileDialog.getOpenFileName(
            self, '选择背景图片', start,
            '图片文件 (*.png *.jpg *.jpeg *.bmp *.webp *.gif);;所有文件 (*.*)')
        if not path:
            return
        path = os.path.normpath(path)
        pm = QPixmap(path)
        if pm.isNull():
            QMessageBox.information(self, '背景图片', '无法读取该图片文件，请换一张试试。')
            return
        self._bg_path = path
        self._apply_background()
        try:
            self.card_bg.setContent(self._bg_desc())
        except Exception:
            pass
        self._save_settings()

    def clear_background(self):
        if not self._bg_path:
            return
        self._bg_path = ''
        self._apply_background()
        try:
            self.card_bg.setContent(self._bg_desc())
        except Exception:
            pass
        self._save_settings()

    def set_bg_scrim(self, level):
        self._bg_scrim = max(0, min(3, int(level)))
        self._apply_background()
        try:
            self._syncing_settings = True
            self.opt_scrim.value = int(self._bg_scrim)
        except Exception:
            pass
        finally:
            self._syncing_settings = False
        self._save_settings()

    def _apply_background(self):
        # 背景图片统一画在整个窗口上（含标题栏、左侧导航、所有页面）
        self._wbg_src = None
        self._wbg_scaled = None
        self._wbg_sig = None
        for pg in (getattr(self, 'page', None),):
            if pg is not None:
                try:
                    pg.set_background('', 0)
                except Exception:
                    pass
        self.update()

    def _window_bg_pixmap(self, w, h):
        """返回按窗口尺寸等比铺满（居中裁切）的背景图，缓存缩放结果。"""
        sig = (w, h)
        if self._wbg_scaled is not None and self._wbg_sig == sig:
            return self._wbg_scaled
        if self._wbg_src is None:
            pm = QPixmap(self._bg_path) if (self._bg_path and os.path.isfile(self._bg_path)) else QPixmap()
            self._wbg_src = pm if not pm.isNull() else None
        if self._wbg_src is None:
            return None
        pw, ph = self._wbg_src.width(), self._wbg_src.height()
        if pw < 1 or ph < 1:
            return None
        scale = max(w / float(pw), h / float(ph))
        sw, sh = max(1, int(round(pw * scale))), max(1, int(round(ph * scale)))
        self._wbg_scaled = self._wbg_src.scaled(sw, sh, Qt.KeepAspectRatio, Qt.SmoothTransformation)
        self._wbg_sig = sig
        return self._wbg_scaled

    def paintEvent(self, e):
        super().paintEvent(e)
        if not self._bg_path:
            return
        w, h = self.width(), self.height()
        if w < 2 or h < 2:
            return
        pm = self._window_bg_pixmap(w, h)
        if pm is None:
            return
        p = QPainter(self)
        p.setRenderHint(QPainter.SmoothPixmapTransform)
        ox = (int(pm.width()) - w) // 2
        oy = (int(pm.height()) - h) // 2
        p.drawPixmap(0, 0, pm, ox, oy, w, h)
        # 主题遮罩：深色压暗、浅色提亮，保证文字与图标可读
        a_dark = (0, 60, 105, 160)[self._bg_scrim]
        a_light = (0, 75, 125, 185)[self._bg_scrim]
        p.fillRect(self.rect(), QColor(0, 0, 0, a_dark) if isDarkTheme() else QColor(255, 255, 255, a_light))
        p.end()

    def _sync_mica(self):
        """云母背景使用系统宿主色调：仅当应用主题与系统深浅一致（或跟随系统）时启用，否则退回纯色背景。"""
        use = bool(self._mica_on)
        if use and self._theme_key in ('light', 'dark'):
            sys_light = _system_prefers_light()
            if (self._theme_key == 'light') != sys_light:
                use = False
        try:
            self.setMicaEffectEnabled(use)
        except Exception:
            pass

    def _on_theme_changed(self, *args):
        try:
            self._apply_style()
        except Exception:
            pass
        try:
            if hasattr(self, '_mica_on'):
                self._sync_mica()
        except Exception:
            pass

    def apply_theme(self, key, save=True):
        # 切换主题：auto=跟随系统，light=浅色，dark=深色（兼容旧主题键名）
        mapping = {'auto': FluentTheme.AUTO, 'system': FluentTheme.AUTO,
                   'light': FluentTheme.LIGHT, 'dark': FluentTheme.DARK,
                   'win11_light': FluentTheme.LIGHT, 'win11_dark': FluentTheme.DARK,
                   'oled': FluentTheme.DARK, 'warm': FluentTheme.LIGHT}
        theme = mapping.get(key, FluentTheme.AUTO)
        self._theme_key = {FluentTheme.AUTO: 'auto', FluentTheme.LIGHT: 'light', FluentTheme.DARK: 'dark'}[theme]
        set_fluent_theme(theme, save=False)
        try:
            self._syncing_settings = True
            self.opt_theme.value = self._theme_key
        except Exception:
            pass
        finally:
            self._syncing_settings = False
        self._on_theme_changed()
        self._sync_mica()
        if save:
            self._save_settings()

    def set_theme_choice(self, key):
        self.apply_theme(key, save=True)

    # -------------------------- 快捷键 --------------------------
    def _install_shortcuts(self):
        def sc(key, fn, context=Qt.WindowShortcut, parent=None):
            s = QShortcut(QKeySequence(key), parent or self)
            s.setContext(context)
            s.activated.connect(fn)
            return s

        sc('Space', self.toggle_pause)
        sc('Left', lambda: self.seek_delta(-5))
        sc('Right', lambda: self.seek_delta(5))
        sc('Shift+Left', lambda: self.seek_delta(-30))
        sc('Shift+Right', lambda: self.seek_delta(30))
        sc('Up', lambda: self.nudge_volume(5))
        sc('Down', lambda: self.nudge_volume(-5))
        sc('M', self.toggle_mute)
        sc('F', self.toggle_fullscreen)
        sc('S', self.screenshot)
        sc('Escape', self.exit_fullscreen)
        sc('Ctrl+O', self.open_dialog)
        sc('Ctrl+Shift+O', self.open_folder)
        sc('Ctrl+P', self.toggle_playlist)
        sc('L', self.cycle_loop)
        sc('V', lambda: self._cmd('cycle', 'sub-visibility'))
        sc('A', lambda: self._cmd('cycle', 'audio'))
        sc('J', lambda: self._cmd('cycle', 'sub'))
        sc('Z', lambda: self._cmd('add', 'sub-delay', '0.1'))
        sc('X', lambda: self._cmd('add', 'audio-delay', '0.1'))
        sc('Shift+Z', lambda: self._cmd('add', 'sub-delay', '-0.1'))
        sc('Shift+X', lambda: self._cmd('add', 'audio-delay', '-0.1'))
        sc('.', self.frame_forward)
        sc(',', self.frame_back)
        sc('[', lambda: self.adjust_speed(-SPEED_STEP))
        sc(']', lambda: self.adjust_speed(SPEED_STEP))
        sc('Backspace', self.reset_speed)
        sc('PageUp', lambda: self._cmd('add', 'chapter', '-1'))
        sc('PageDown', lambda: self._cmd('add', 'chapter', '1'))
        sc('Ctrl+R', self.rotate_video)
        sc('Ctrl+Shift+R', self.toggle_record)
        sc('Ctrl+G', self.jump_time_dialog)
        sc('Ctrl+T', lambda: self.toggle_pin())
        sc('I', self.show_media_info)
        sc('F1', self.show_shortcuts)
        sc('Delete', self.remove_selected, Qt.WidgetShortcut, self.pl_list)

    # -------------------------- 状态持久化 --------------------------
    def _load_settings(self):
        try:
            with open(CFG_FILE, 'r', encoding='utf-8') as f:
                return json.load(f)
        except Exception:
            return {}

    def _save_settings(self):
        try:
            os.makedirs(CFG_DIR, exist_ok=True)
            data = {
                'geometry': bytes(self.saveGeometry().toBase64()).decode('ascii'),
                'volume': int(self.vol.value()),
                'speed': round(float(self._speed), 2),
                'loop_mode': int(self.loop_mode),
                'playlist': self.playlist,
                'index': self.index,
                'recent': self.recent[:12],
                'eq_gains': [int(x) for x in self._eq_gains],
                'eq_enabled': bool(self._eq_enabled),
                'theme': self._theme_key,
                'accent': self._accent_key,
                'mica': bool(self._mica_on),
                'background': self._bg_path,
                'bg_scrim': int(self._bg_scrim),
                'hwdec': bool(self._hwdec_on),
            }
            with open(CFG_FILE, 'w', encoding='utf-8') as f:
                json.dump(data, f, ensure_ascii=False, indent=1)
        except Exception:
            pass

    def _restore_state(self, st):
        tkey = st.get('theme')
        if isinstance(tkey, str):
            self.apply_theme(tkey, save=False)
        akey = st.get('accent')
        self._apply_accent(akey if isinstance(akey, str) else 'auto', persist=False)
        self._mica_on = bool(st.get('mica', True))
        try:
            self._syncing_settings = True
            self.card_mica.setChecked(self._mica_on)
            self.card_mica.switchButton.setText('开启' if self._mica_on else '关闭')
        except Exception:
            pass
        finally:
            self._syncing_settings = False
        self._sync_mica()
        self._hwdec_on = bool(st.get('hwdec', True))
        try:
            self._bg_scrim = max(0, min(3, int(st.get('bg_scrim', 2))))
        except Exception:
            self._bg_scrim = 2
        bg = st.get('background')
        self._bg_path = bg if isinstance(bg, str) else ''
        try:
            self._syncing_settings = True
            self.opt_theme.value = self._theme_key
            self.opt_scrim.value = int(self._bg_scrim)
            self.card_hwdec.setChecked(self._hwdec_on)
            self.card_hwdec.switchButton.setText('开启' if self._hwdec_on else '关闭')
            self.card_bg.setContent(self._bg_desc())
        except Exception:
            pass
        finally:
            self._syncing_settings = False
        self._apply_background()
        self._vol_lock = True
        self.vol.setValue(int(st.get('volume', 100)))
        self._vol_lock = False
        try:
            if 'speed' in st:
                sp = float(st.get('speed'))
            else:
                idx = int(st.get('speed_idx', 3)) % len(self.speeds)
                sp = self.speeds[idx]
        except Exception:
            sp = 1.0
        self._speed = round(max(SPEED_MIN, min(SPEED_MAX, sp)), 2)
        self.btn_speed.setText(self._speed_text(self._speed))
        try:
            self.loop_mode = int(st.get('loop_mode', 0)) % 4
        except Exception:
            self.loop_mode = 0
        self._apply_loop_ui()
        geo = st.get('geometry')
        if geo:
            try:
                self.restoreGeometry(QByteArray.fromBase64(geo.encode('ascii')))
            except Exception:
                pass
        try:
            self.recent = [p for p in (st.get('recent') or [])
                           if isinstance(p, str) and entry_ok(p)][:12]
        except Exception:
            self.recent = []
        try:
            eg = st.get('eq_gains')
            if isinstance(eg, list) and len(eg) == len(EQ_FREQS):
                self._eq_gains = [max(-12, min(12, int(x))) for x in eg]
            self._eq_enabled = bool(st.get('eq_enabled', False))
        except Exception:
            self._eq_gains = [0] * len(EQ_FREQS)
            self._eq_enabled = False
        if not self._pending_files:
            saved = [p for p in (st.get('playlist') or []) if isinstance(p, str) and entry_ok(p)]
            if saved:
                self.playlist = saved
                self.index = -1
                self.pl_list.setCurrentRow(min(int(st.get('index', 0)), len(saved) - 1))
                self._refresh_playlist()
        self._refresh_playlist()

    # -------------------------- mpv 内核 --------------------------
    def _start_mpv(self):
        if self._started:
            return
        self._started = True
        mpv_exe = find_mpv()
        if not mpv_exe:
            QMessageBox.critical(self, APP_NAME, '未找到 mpv 内核（mpv.exe）。请把 mpv.exe 放到程序同目录。')
            return
        hwnd = int(self.video.winId())
        try:
            os.makedirs(SHOT_DIR, exist_ok=True)
            os.makedirs(WL_DIR, exist_ok=True)
        except Exception:
            pass
        args = [mpv_exe,
                '--wid=%d' % hwnd,
                '--input-ipc-server=' + self.ipc_path,
                '--idle=yes', '--keep-open=yes', '--force-window=yes',
                '--no-config', '--no-terminal',
                '--osc=no', '--osd-level=0',
                '--vo=gpu',
                '--hwdec=auto-safe' if self._hwdec_on else '--hwdec=no',
                '--sub-auto=fuzzy', '--slang=chi,zho,zh,eng',
                '--volume=100', '--volume-max=100', '--mute=no',
                # 截图：固定存到“图片\影音播放器截图”，PNG
                '--screenshot-directory=' + SHOT_DIR, '--screenshot-format=png',
                # 记忆播放进度：只记位置，不覆盖我们自己的音量/速度设置
                '--save-position-on-quit=yes', '--watch-later-directory=' + WL_DIR,
                '--watch-later-options=start',
                '--title=' + APP_NAME]
        try:
            flags = subprocess.CREATE_NO_WINDOW if hasattr(subprocess, 'CREATE_NO_WINDOW') else 0
            self.mpv_proc = subprocess.Popen(args, stdout=subprocess.DEVNULL,
                                             stderr=subprocess.DEVNULL, creationflags=flags)
        except Exception as ex:
            QMessageBox.critical(self, APP_NAME, '启动 mpv 失败：%s' % ex)
            return
        self.mpv = MPV(self.ipc_path)
        self.mpv.pid = self.mpv_proc.pid
        if not self.mpv.connect(15):
            QMessageBox.critical(self, APP_NAME, '无法连接 mpv 控制通道。')
            return
        # 应用已保存的状态
        self._cmd('set_property', 'volume', int(self.vol.value()))
        self._cmd('set_property', 'speed', self._speed)
        self._cmd('set_property', 'loop-file', 'inf' if self.loop_mode == 2 else 'no')
        if self._eq_enabled:
            self.apply_equalizer(self._eq_gains, True, persist=False)
        self.worker_running = True
        threading.Thread(target=self._poll_loop, daemon=True).start()
        if self._pending_files:
            files, self._pending_files = self._pending_files, []
            self.add_files(files, play_first=True)

    def _cmd(self, *args):
        if self.mpv:
            try:
                return self.mpv.cmd(*args)
            except Exception:
                pass
        return None

    def _poll_loop(self):
        while self.worker_running and not self._closing:
            s = {}
            try:
                pos = self.mpv.get('time-pos')
                dur = self.mpv.get('duration')
                per = self.mpv.get('percent-pos')
                pause = self.mpv.get('pause')
                vol = self.mpv.get('volume')
                mute = self.mpv.get('mute')
                path = self.mpv.get('path')
                eof = self.mpv.get('eof-reached')
            except Exception:
                time.sleep(0.15)
                continue
            if pos is not None:
                s['pos'] = pos
            else:
                s['pos'] = None
            if dur is not None:
                s['dur'] = dur
            if per is not None:
                s['per'] = per
            if pause is not None:
                s['pause'] = bool(pause)
            if vol is not None:
                s['vol'] = vol
            if mute is not None:
                s['mute'] = bool(mute)
            s['path'] = path or ''
            s['eof'] = bool(eof) if eof is not None else False
            if s != self._last:
                self._last = s
                self.stateChanged.emit(s)
            time.sleep(0.12)

    def _apply_state(self, s):
        if 'dur' in s:
            self.lbl_dur.setText(fmt_time(s['dur']))
            self.seek.set_duration(s['dur'] or 0.0)
        if s.get('pos') is not None:
            self.lbl_cur.setText(fmt_time(s['pos']))
        else:
            self.lbl_cur.setText('00:00')
        if s.get('per') is not None and not self.seek.dragging:
            self.seek.set_percent(float(s['per']) / 100.0)
        elif not s.get('path'):
            self.seek.set_percent(0.0)
        if 'pause' in s:
            self.btn_play.set_icon('pause' if not s['pause'] else 'play')
        if 'vol' in s:
            self._vol_lock = True
            self.vol.setValue(int(s['vol']))
            self._vol_lock = False
        if 'mute' in s:
            self.btn_mute.set_icon('muted' if s['mute'] else 'volume')
        path = s.get('path') or ''
        if path != self._seen_path:
            self._seen_path = path
            try:
                if path and not is_url(path) and os.path.isfile(path):
                    # 提前把文件加载到缩略图进程；换片时清掉旧片缩略图缓存
                    if self._thumb_cache:
                        self._thumb_cache.clear()
                        self._thumb_keys.clear()
                    self._thumb_provider.preload(path)
                QTimer.singleShot(700, self._invalidate_menu)
            except Exception:
                pass
        if path:
            base = entry_title(path)
            self.setWindowTitle('%s - %s' % (APP_NAME, base))
        else:
            self.setWindowTitle(APP_NAME)
            self.btn_play.set_icon('play')
            self.lbl_cur.setText('00:00')
            self.lbl_dur.setText('00:00')
            self.seek.set_duration(0.0)
            self.seek.set_percent(0.0)
            if self.pl_delegate.current_row != -1:
                self.pl_delegate.current_row = -1
                self.pl_list.viewport().update()
        # 播完自动下一首
        eof = bool(s.get('eof'))
        if eof and not self._eof_prev:
            self._eof_prev = True
            if self.loop_mode != 2:
                QTimer.singleShot(30, self._auto_advance)
        elif not eof:
            self._eof_prev = False

    # -------------------------- 播放控制 --------------------------
    @staticmethod
    def _scan_folder(d, recursive=False):
        out = []
        try:
            if recursive:
                for root, dirs, names in os.walk(d):
                    dirs.sort(key=lambda x: x.lower())
                    for n in sorted(names, key=lambda x: x.lower()):
                        if os.path.splitext(n)[1].lower() in ALL_EXTS:
                            out.append(os.path.join(root, n))
            else:
                for n in sorted(os.listdir(d), key=lambda x: x.lower()):
                    p = os.path.join(d, n)
                    if os.path.splitext(n)[1].lower() in ALL_EXTS and os.path.isfile(p):
                        out.append(p)
        except Exception:
            pass
        return out

    def open_dialog(self):
        files, _ = QFileDialog.getOpenFileNames(
            self, '打开媒体文件', '',
            '媒体文件 (*.mp4 *.mkv *.avi *.mov *.wmv *.flv *.webm *.ts *.m2ts *.mp3 *.flac *.wav *.m4a *.ogg *.aac *.opus);;所有文件 (*.*)')
        if files:
            self.add_files(files, play_first=True)

    def open_folder(self):
        d = QFileDialog.getExistingDirectory(self, '打开文件夹', '')
        if not d:
            return
        files = self._scan_folder(d, recursive=False)
        if files:
            self.add_files(files, play_first=True)
        else:
            QMessageBox.information(self, APP_NAME, '这个文件夹里没有支持的音视频文件。')

    def open_url_dialog(self):
        text, ok = QInputDialog.getText(
            self, '打开网络地址', '输入视频 / 音频 / 直播流地址（http / https / rtsp / rtmp 等）：')
        if not ok:
            return
        u = (text or '').strip()
        if not u:
            return
        if '://' not in u:
            QMessageBox.information(self, APP_NAME, '地址需要带协议前缀，例如 https://... 或 rtsp://...')
            return
        self.play_url(u)

    def play_url(self, url):
        url = (url or '').strip()
        if not url:
            return
        if url not in self.playlist:
            self.playlist.append(url)
            self._refresh_playlist()
            self.pl_panel.setVisible(True)
        self.play_index(self.playlist.index(url))

    def add_files(self, files, play_first=False):
        added = []
        for f in files:
            if f and entry_ok(f) and f not in self.playlist:
                self.playlist.append(f)
                added.append(f)
        self._refresh_playlist()
        if added:
            self.pl_panel.setVisible(True)
        if play_first and files:
            if added:
                self.play_index(self.playlist.index(added[0]))
            elif files[0] in self.playlist:
                self.play_index(self.playlist.index(files[0]))

    def _refresh_playlist(self):
        self.pl_list.clear()
        for f in self.playlist:
            self.pl_list.addItem(entry_title(f))
            it = self.pl_list.item(self.pl_list.count() - 1)
            if it is not None:
                it.setToolTip(f)
        self.lbl_count.setText('(%d)' % len(self.playlist))
        has = len(self.playlist) > 0
        self.pl_list.setVisible(has)
        self.pl_empty.setVisible(not has)
        self.pl_delegate.reset()
        self.pl_delegate.current_row = self.index if 0 <= self.index < self.pl_list.count() else -1
        if 0 <= self.index < self.pl_list.count():
            self.pl_list.setCurrentRow(self.index)
        self.pl_list.viewport().update()

    def _on_pl_click(self, item):
        self.play_index(self.pl_list.row(item))

    def _on_pl_hover(self, row):
        self.pl_delegate.hover_row = row
        self.pl_list.viewport().update()

    def _touch_recent(self, entry):
        if not entry:
            return
        self.recent = [entry] + [x for x in self.recent if x != entry]
        self.recent = self.recent[:12]

    def play_index(self, i):
        if not self.mpv or not (0 <= i < len(self.playlist)):
            return
        if self._recording:
            self.stop_recording(announce=False)
        self.index = i
        entry = self.playlist[i]
        self._cmd('loadfile', entry, 'replace')
        try:
            if entry and not is_url(entry) and os.path.isfile(entry):
                self._thumb_provider.preload(entry)
        except Exception:
            pass
        self._eof_prev = False
        self._touch_recent(entry)
        self.pl_delegate.current_row = i
        if 0 <= i < self.pl_list.count():
            self.pl_list.setCurrentRow(i)
        self.pl_list.viewport().update()
        base = entry_title(entry)
        self.setWindowTitle('%s - %s' % (APP_NAME, base))

    def _random_other(self):
        n = len(self.playlist)
        if n <= 1:
            return self.index if 0 <= self.index < n else 0
        cand = [x for x in range(n) if x != self.index]
        return random.choice(cand)

    def play_next(self):
        if not self.playlist:
            return
        if self.loop_mode == 3 and len(self.playlist) > 1:
            self.play_index(self._random_other())
            return
        n = (self.index + 1) if self.index >= 0 else 0
        if n < len(self.playlist):
            self.play_index(n)
        elif self.loop_mode == 1 and self.playlist:
            self.play_index(0)

    def play_prev(self):
        if not self.playlist:
            return
        if self.loop_mode == 3 and len(self.playlist) > 1:
            self.play_index(self._random_other())
            return
        n = (self.index - 1) if self.index >= 0 else 0
        if n >= 0 and self.index > 0:
            self.play_index(n)
        elif self.loop_mode == 1 and self.playlist:
            self.play_index(len(self.playlist) - 1)

    def _auto_advance(self):
        if not self.playlist:
            return
        if self.loop_mode == 2:
            self.play_index(self.index)
            return
        if self.loop_mode == 3:
            if len(self.playlist) == 1:
                self.play_index(0)
            else:
                self.play_index(self._random_other())
            return
        n = self.index + 1
        if n < len(self.playlist):
            self.play_index(n)
        elif self.loop_mode == 1:
            self.play_index(0)

    def toggle_pause(self):
        if self._last.get('eof'):
            self.replay_current()
            return
        if not self._last.get('path'):
            if self.playlist:
                i = self.index if 0 <= self.index < len(self.playlist) else 0
                self.play_index(i)
            return
        self._cmd('cycle', 'pause')

    def replay_current(self):
        if self._last.get('path'):
            self._cmd('seek', 0, 'absolute')
            self._cmd('set_property', 'pause', 'no')

    def stop_play(self):
        if self._recording:
            self.stop_recording(announce=False)
        self._cmd('stop')

    def on_seek(self, frac):
        dur = self._last.get('dur')
        if self.mpv and dur:
            self._cmd('seek', dur * frac, 'absolute')

    # -------------------------- 进度条逐秒缩略图预览 --------------------------
    def _seek_media_path(self):
        p = self._last.get('path') or self._prop('path', '') or ''
        if p and not is_url(p) and os.path.isfile(p):
            return p
        return ''

    def _cover_pixmap(self, pm, w, h):
        scaled = pm.scaled(w, h, Qt.KeepAspectRatioByExpanding, Qt.SmoothTransformation)
        x = max(0, (scaled.width() - w) // 2)
        y = max(0, (scaled.height() - h) // 2)
        return scaled.copy(x, y, w, h)

    def _on_seek_preview(self, sec, gpos):
        try:
            pop = self._seek_preview
            dur = self.seek.duration or self._last.get('dur') or 0
            if dur <= 0:
                self._hide_seek_preview()
                return
            sec = int(max(0, min(dur, sec)))
            path = self._seek_media_path()
            pop.set_time(sec)
            key = (path, sec)
            pm = self._thumb_cache.get(key)
            if pm is not None:
                pop.set_pixmap(pm)
            else:
                pop.set_pixmap(None)
                if path:
                    if self._preview_req_key != key:
                        self._preview_req_key = key
                        self._thumb_provider.request(path, sec)
                    # 预取相邻几秒：小幅拖动/微调时直接命中缓存
                    for d in (1, -1, 2, -2, 3, -3):
                        s2 = sec + d
                        if 0 <= s2 <= int(dur) and (path, s2) not in self._thumb_cache:
                            self._thumb_provider.prefetch(path, s2)
            self._preview_sec = sec
            self._preview_path = path
            scr = QApplication.screenAt(gpos) or QApplication.primaryScreen()
            g = scr.availableGeometry()
            w, h = pop.width(), pop.height()
            x = gpos.x() - w // 2
            x = max(g.left() + 4, min(x, g.right() - w - 4))
            bar_top = self.seek.mapToGlobal(QPoint(0, 0)).y()
            y = bar_top - h - 8
            if y < g.top() + 4:
                y = bar_top + 8
            pop.move(int(x), int(y))
            if not pop.isVisible():
                pop.show()
            pop.raise_()
        except Exception:
            pass

    def _hide_seek_preview(self):
        self._preview_sec = None
        self._preview_req_key = None
        try:
            self._seek_preview.hide()
        except Exception:
            pass

    def _on_thumb_ready(self, path, sec, file):
        try:
            pm = QPixmap(file)
            if pm.isNull():
                return
            pm = self._cover_pixmap(pm, self._seek_preview.W, self._seek_preview.TH)
            key = (path, int(sec))
            self._thumb_cache[key] = pm
            self._thumb_keys.append(key)
            while len(self._thumb_keys) > 80:
                old = self._thumb_keys.pop(0)
                self._thumb_cache.pop(old, None)
            if (self._preview_sec == int(sec) and self._preview_path == path
                    and self._seek_preview.isVisible()):
                self._seek_preview.set_pixmap(pm)
        except Exception:
            pass

    def seek_delta(self, d):
        self._cmd('seek', d, 'relative')

    def set_volume(self, v):
        if self.mpv and not self._vol_lock:
            self._cmd('set_property', 'volume', int(v))

    def nudge_volume(self, d):
        self.vol.setValue(max(0, min(100, self.vol.value() + d)))

    def toggle_mute(self):
        self._cmd('cycle', 'mute')

    @staticmethod
    def _speed_text(sp):
        return ('%.2f' % sp).rstrip('0').rstrip('.') + '×'

    def set_speed_exact(self, v):
        """无级调速：接受 0.10–8.00 之间任意值（保留两位小数），实时写入 mpv。"""
        try:
            v = float(v)
        except Exception:
            return
        v = round(max(SPEED_MIN, min(SPEED_MAX, v)), 2)
        self._speed = v
        self.btn_speed.setText(self._speed_text(v))
        self._cmd('set_property', 'speed', v)
        if self.speed_popup is not None and self.speed_popup.isVisible():
            self.speed_popup.sync_from_window()

    def adjust_speed(self, delta):
        self.set_speed_exact(self._speed + delta)

    def reset_speed(self):
        self.set_speed_exact(1.0)

    def open_speed_popup(self):
        if self.speed_popup is None:
            self.speed_popup = SpeedPopup(self)
        pop = self.speed_popup
        pop.adjustSize()
        hint = pop.sizeHint()
        anchor = self.btn_speed
        ax = anchor.mapToGlobal(QPoint(0, 0))
        scr = QApplication.screenAt(ax) or QApplication.primaryScreen()
        g = scr.availableGeometry()
        w, h = max(hint.width(), pop.width()), hint.height()
        x = ax.x() + anchor.width() - w
        x = max(g.left() + 4, min(x, g.right() - w - 4))
        y = ax.y() - h - 8
        if y < g.top() + 4:
            y = ax.y() + anchor.height() + 8
            y = min(y, g.bottom() - h - 4)
        pop.move(int(x), int(y))
        pop.show()
        pop.raise_()
        pop.activateWindow()

    def screenshot(self):
        self._cmd('screenshot', 'subtitles')

    def screenshot_video_only(self):
        self._cmd('screenshot', 'video')

    def open_screenshot_dir(self):
        try:
            os.makedirs(SHOT_DIR, exist_ok=True)
            os.startfile(SHOT_DIR)
        except Exception as ex:
            QMessageBox.information(self, APP_NAME, '无法打开截图目录：%s' % ex)

    # -------------------------- 扩展功能（mpv 能力） --------------------------
    def _safe(self, fn):
        try:
            fn()
        except Exception:
            pass
        # 动作可能改变菜单里的勾选/状态，稍后重建缓存
        try:
            QTimer.singleShot(250, self._invalidate_menu)
        except Exception:
            pass

    def frame_forward(self):
        self._cmd('frame-step')

    def frame_back(self):
        self._cmd('frame-back-step')

    def jump_time_dialog(self):
        cur = self._last.get('pos') or 0
        text, ok = QInputDialog.getText(
            self, '跳转到时间', '输入时间（秒 或 分:秒 或 时:分:秒）：',
            text=fmt_time(cur))
        if not ok or not text.strip():
            return
        t = text.strip().replace('：', ':')
        try:
            if ':' in t:
                parts = [float(x) for x in t.split(':')]
                sec = 0.0
                for x in parts:
                    sec = sec * 60 + x
            else:
                sec = float(t)
            dur = self._last.get('dur') or 0
            if sec < 0:
                sec = 0
            if dur and sec > dur:
                sec = dur
            self._cmd('seek', sec, 'absolute')
        except Exception:
            self._cmd('show-text', '时间格式不对，示例：1:30 或 90', '1500')

    def toggle_pin(self, checked=None):
        self._pinned = (not self._pinned) if not isinstance(checked, bool) else bool(checked)
        self.setWindowFlag(Qt.WindowStaysOnTopHint, self._pinned)
        self.show()

    def toggle_deinterlace(self):
        self._deinterlace = not self._deinterlace
        self._cmd('set_property', 'deinterlace', 'yes' if self._deinterlace else 'no')

    def toggle_deband(self):
        self._deband = not self._deband
        self._cmd('set_property', 'deband', 'yes' if self._deband else 'no')

    def toggle_hwdec(self):
        self.set_hwdec(not self._hwdec_on)

    def rotate_video(self):
        self._rotate = (self._rotate + 90) % 360
        self._cmd('set_property', 'video-rotate', str(self._rotate))

    def set_aspect(self, value):
        self._aspect = value
        self._cmd('set_property', 'video-aspect-override', 'no' if value == 'auto' else value)

    def adjust_picture(self, prop, delta):
        self._cmd('add', prop, str(delta))

    def reset_picture(self):
        for pr in ('brightness', 'contrast', 'saturation', 'gamma'):
            self._cmd('set_property', pr, '0')
        self._cmd('set_property', 'video-zoom', '0')
        self._cmd('set_property', 'video-pan-x', '0')
        self._cmd('set_property', 'video-pan-y', '0')
        self._cmd('set_property', 'video-rotate', '0')
        self._rotate = 0
        self._aspect = 'auto'
        self._cmd('set_property', 'video-aspect-override', 'no')

    def adjust_zoom(self, delta):
        self._cmd('add', 'video-zoom', str(delta))

    def reset_zoom(self):
        self._cmd('set_property', 'video-zoom', '0')
        self._cmd('set_property', 'video-pan-x', '0')
        self._cmd('set_property', 'video-pan-y', '0')

    def set_channels(self, mode):
        self._cmd('set_property', 'audio-channels', mode)

    def reset_audio_delay(self):
        self._cmd('set_property', 'audio-delay', '0')

    def reset_sub_delay(self):
        self._cmd('set_property', 'sub-delay', '0')

    def reset_sub_scale(self):
        self._cmd('set_property', 'sub-scale', '1.0')

    def reset_sub_pos(self):
        self._cmd('set_property', 'sub-pos', '100')

    @staticmethod
    def _track_label(t):
        parts = []
        title = t.get('title')
        lang = t.get('lang')
        codec = t.get('codec') or t.get('codec-desc') or ''
        if title:
            parts.append(str(title))
        if lang:
            parts.append('[%s]' % lang)
        if codec:
            c = str(codec)
            parts.append(c.upper() if len(c) <= 4 else c)
        if t.get('external'):
            parts.append('外挂')
        if not parts:
            parts.append('轨道 %s' % t.get('id'))
        return ' '.join(parts)

    def append_files_dialog(self):
        files, _ = QFileDialog.getOpenFileNames(
            self, '添加文件到播放列表', '',
            '媒体文件 (*.mp4 *.mkv *.avi *.mov *.wmv *.flv *.webm *.ts *.m2ts *.mp3 *.flac *.wav *.m4a *.ogg *.aac *.opus);;所有文件 (*.*)')
        if files:
            was_empty = not self.playlist
            self.add_files(files, play_first=False)
            if was_empty and self.playlist:
                self.play_index(0)

    def apply_subtitle_file(self, path):
        if path:
            self._cmd('sub-add', path, 'select')

    def load_subtitle_dialog(self):
        files, _ = QFileDialog.getOpenFileNames(
            self, '加载字幕文件', '',
            '字幕文件 (*.srt *.ass *.ssa *.vtt *.sub *.idx *.sup *.lrc);;所有文件 (*.*)')
        for f in files:
            self.apply_subtitle_file(f)

    # -------------------------- 在线字幕 / 均衡器 / 滤镜 / 着色器 --------------------------
    def online_subtitle_search(self):
        entry = self._current_entry()
        if not entry or is_url(entry) or not os.path.isfile(entry):
            QMessageBox.information(
                self, APP_NAME,
                '在线字幕匹配需要当前播放的是本地视频文件（射手网按文件特征值匹配）。')
            return
        if self.subtitle_dialog is not None:
            try:
                if self.subtitle_dialog.isVisible():
                    self.subtitle_dialog.raise_()
                    self.subtitle_dialog.activateWindow()
                    return
            except Exception:
                pass
        self.subtitle_dialog = SubtitleOnlineDialog(self, entry)
        self.subtitle_dialog.show()

    def open_equalizer(self):
        dlg = EqualizerDialog(self)
        dlg.exec()

    def apply_equalizer(self, gains=None, enabled=None, persist=True):
        if gains is not None:
            gs = [max(-12, min(12, int(g))) for g in list(gains)[:len(EQ_FREQS)]]
            gs += [0] * (len(EQ_FREQS) - len(gs))
            self._eq_gains = gs
        if enabled is not None:
            self._eq_enabled = bool(enabled)
        for i in range(len(EQ_FREQS)):
            self._cmd('af', 'remove', '@eq%d' % i)
        if self._eq_enabled:
            for i, (f, g) in enumerate(zip(EQ_FREQS, self._eq_gains)):
                if g:
                    self._cmd('af', 'add', '@eq%d:equalizer=f=%d:t=q:w=1:g=%d' % (i, f, g))

    def filter_active(self, kind, label):
        items = self._prop(kind, []) or []
        return any(isinstance(x, dict) and x.get('label') == label for x in items)

    def toggle_named_filter(self, kind, label, spec):
        if self.filter_active(kind, label):
            self._cmd(kind, 'remove', '@' + label)
        else:
            self._cmd(kind, 'add', '@' + label + ':' + spec)

    def add_custom_filter(self, kind):
        if kind == 'vf':
            title = '自定义视频滤镜'
            hint = '输入 mpv 视频滤镜表达式，例如：\nhflip\nlavfi=[crop=1280:720:0:0]'
            example = 'hflip'
        else:
            title = '自定义音频滤镜'
            hint = '输入 mpv 音频滤镜表达式，例如：\nequalizer=f=100:t=q:w=1:g=3\nlavfi=[dynaudnorm]'
            example = 'equalizer=f=100:t=q:w=1:g=3'
        text, ok = QInputDialog.getText(self, title, hint)
        if not ok:
            return
        expr = (text or '').strip() or example
        self._cmd(kind, 'remove', '@custom')
        self._cmd(kind, 'add', '@custom:' + expr)
        if not self.filter_active(kind, 'custom'):
            QMessageBox.information(self, APP_NAME, '滤镜表达式无效或不被 mpv 支持：\n%s' % expr)

    def clear_filters(self, kind):
        for it in (self._prop(kind, []) or []):
            if isinstance(it, dict):
                lab = it.get('label')
                if lab:
                    self._cmd(kind, 'remove', '@' + lab)
        self._cmd('set_property', kind, '')
        if kind == 'af' and self._eq_enabled:
            self._eq_enabled = False

    def current_shaders(self):
        cur = self._prop('glsl-shaders', []) or []
        return [p for p in cur if isinstance(p, str) and p]

    def shader_active(self, path):
        n = os.path.normcase(os.path.normpath(path))
        return any(os.path.normcase(os.path.normpath(p)) == n for p in self.current_shaders())

    def _set_shaders(self, paths):
        self._cmd('set_property', 'glsl-shaders', '')
        for p in paths:
            self._cmd('change-list', 'glsl-shaders', 'append', p)

    def toggle_shader(self, path):
        n = os.path.normcase(os.path.normpath(path))
        cur = self.current_shaders()
        if any(os.path.normcase(os.path.normpath(p)) == n for p in cur):
            self._set_shaders([p for p in cur if os.path.normcase(os.path.normpath(p)) != n])
        else:
            self._cmd('change-list', 'glsl-shaders', 'append', path)

    def load_shader_dialog(self):
        files, _ = QFileDialog.getOpenFileNames(
            self, '加载 mpv 着色器', SHADER_DIR,
            'mpv 着色器 (*.glsl *.hook);;所有文件 (*.*)')
        for f in files:
            if f and not self.shader_active(f):
                self._cmd('change-list', 'glsl-shaders', 'append', f)

    def clear_shaders(self):
        self._cmd('set_property', 'glsl-shaders', '')

    def open_shader_dir(self):
        try:
            os.makedirs(SHADER_DIR, exist_ok=True)
            os.startfile(SHADER_DIR)
        except Exception as ex:
            QMessageBox.information(self, APP_NAME, '无法打开着色器目录：%s' % ex)

    # -------------------------- 流录制 / 转码 / 视频区手势 --------------------------
    def _record_ext(self, entry):
        if is_url(entry):
            return '.ts'
        ext = os.path.splitext(entry)[1]
        return ext if ext else '.ts'

    def toggle_record(self):
        if self._recording:
            self.stop_recording(announce=True)
        else:
            self.start_recording()

    def start_recording(self):
        entry = self._current_entry()
        if not entry or not self._last.get('path'):
            QMessageBox.information(self, APP_NAME, '当前没有正在播放的内容，无法录制。')
            return
        try:
            os.makedirs(REC_DIR, exist_ok=True)
        except Exception as ex:
            QMessageBox.warning(self, APP_NAME, '无法创建录制目录：%s' % ex)
            return
        ts = datetime.now().strftime('%Y%m%d_%H%M%S')
        if is_url(entry):
            name = 'record_%s.ts' % ts
        else:
            stem = os.path.splitext(os.path.basename(entry))[0]
            name = '%s_%s%s' % (stem[:40], ts, self._record_ext(entry))
        out = os.path.join(REC_DIR, name)
        self._cmd('set_property', 'stream-record', out)
        cur = self._prop('stream-record', '')
        ok = False
        if isinstance(cur, str) and cur:
            ok = os.path.normcase(os.path.normpath(cur)) == os.path.normcase(os.path.normpath(out))
        if not ok:
            QMessageBox.warning(self, APP_NAME, '开始录制失败（mpv 拒绝了录制请求）。')
            return
        self._recording = True
        self._rec_file = out
        self._rec_entry = entry
        self.rec_lbl.setVisible(True)
        self.rec_lbl.setToolTip('正在录制到：' + out)

    def stop_recording(self, announce=True):
        if not self._recording:
            return
        self._cmd('set_property', 'stream-record', '')
        path = self._rec_file
        self._recording = False
        self._rec_file = None
        self._rec_entry = None
        if getattr(self, 'rec_lbl', None) is not None:
            self.rec_lbl.setVisible(False)
        if announce:
            if path and os.path.isfile(path) and os.path.getsize(path) > 0:
                QMessageBox.information(self, APP_NAME, '录制已保存：\n%s' % path)
            else:
                QMessageBox.information(self, APP_NAME, '录制已停止（未录到数据）。')

    def open_record_dir(self):
        try:
            os.makedirs(REC_DIR, exist_ok=True)
            os.startfile(REC_DIR)
        except Exception as ex:
            QMessageBox.information(self, APP_NAME, '无法打开录制目录：%s' % ex)

    def transcode_dialog(self):
        entry = self._current_entry()
        if not entry:
            QMessageBox.information(self, APP_NAME, '请先打开一个本地文件。')
            return
        if is_url(entry) or not os.path.isfile(entry):
            QMessageBox.information(self, APP_NAME, '转码目前只支持本地文件。')
            return
        if self.transcode_dialog is not None:
            try:
                if self.transcode_dialog.isVisible():
                    self.transcode_dialog.raise_()
                    self.transcode_dialog.activateWindow()
                    return
            except Exception:
                pass
        self.transcode_dialog = TranscodeDialog(self, entry)
        self.transcode_dialog.show()

    def _video_wheel_volume(self, steps):
        self.nudge_volume(5 * steps)

    def _exec_menu_clamped(self, m, gp):
        m.adjustSize()
        w = max(m.width(), 220)
        h = m.height()
        scr = QApplication.screenAt(gp) or QApplication.primaryScreen()
        g = scr.availableGeometry()
        x = max(g.left() + 4, min(gp.x(), g.right() - w - 4))
        y = max(g.top() + 4, min(gp.y(), g.bottom() - h - 4))
        m.exec(QPoint(int(x), int(y)))

    def show_context_menu_at(self, gp):
        m = self._build_main_menu()
        self._exec_menu_clamped(m, gp)

    def open_folder_deep(self):
        d = QFileDialog.getExistingDirectory(self, '打开文件夹（含子文件夹）', '')
        if not d:
            return
        files = self._scan_folder(d, recursive=True)
        if files:
            self.add_files(files, play_first=True)
        else:
            QMessageBox.information(self, APP_NAME, '这个文件夹里没有支持的音视频文件。')

    # -------------------------- 最近播放 / 列表管理 / 位置 --------------------------
    def open_recent(self, entry):
        if not entry_ok(entry):
            self.recent = [x for x in self.recent if x != entry]
            QMessageBox.information(self, APP_NAME, '这个文件已经不存在了，已从最近播放移除。')
            return
        if entry not in self.playlist:
            self.playlist.append(entry)
            self._refresh_playlist()
            self.pl_panel.setVisible(True)
        self.play_index(self.playlist.index(entry))

    def clear_recent(self):
        self.recent = []

    def export_playlist_dialog(self):
        if not self.playlist:
            QMessageBox.information(self, APP_NAME, '播放列表是空的，没有可导出的内容。')
            return
        path, _ = QFileDialog.getSaveFileName(self, '导出播放列表', '播放列表.m3u',
                                              'M3U 播放列表 (*.m3u)')
        if not path:
            return
        if not path.lower().endswith(('.m3u', '.m3u8')):
            path += '.m3u'
        try:
            with open(path, 'w', encoding='utf-8') as f:
                f.write('#EXTM3U\n')
                for it in self.playlist:
                    f.write(it + '\n')
        except Exception as ex:
            QMessageBox.warning(self, APP_NAME, '导出失败：%s' % ex)

    def import_playlist_dialog(self):
        path, _ = QFileDialog.getOpenFileName(
            self, '导入播放列表', '', '播放列表 (*.m3u *.m3u8 *.pls);;所有文件 (*.*)')
        if not path:
            return
        items = self._parse_playlist_file(path)
        if not items:
            QMessageBox.information(self, APP_NAME, '这个文件里没有可用的媒体条目。')
            return
        was_empty = not self.playlist
        self.add_files(items, play_first=False)
        if was_empty and self.playlist:
            self.play_index(0)

    @staticmethod
    def _parse_playlist_file(path):
        base = os.path.dirname(path)
        out = []
        try:
            with open(path, 'r', encoding='utf-8-sig', errors='replace') as f:
                lines = f.read().splitlines()
        except Exception:
            return out
        for line in lines:
            s = line.strip()
            if not s or s.startswith('#'):
                continue
            low = s.lower()
            if low.startswith('file='):
                s = s[5:].strip()
            if not s:
                continue
            if is_url(s):
                out.append(s)
                continue
            cand = s
            if not os.path.isabs(cand):
                cand = os.path.normpath(os.path.join(base, cand))
            if not os.path.isfile(cand):
                alt = os.path.normpath(s.replace('/', '\\'))
                if os.path.isfile(alt):
                    cand = alt
            if os.path.isfile(cand):
                out.append(cand)
        return out

    def sort_playlist_by_name(self, reverse=False):
        if len(self.playlist) < 2:
            return
        cur = self.playlist[self.index] if 0 <= self.index < len(self.playlist) else None
        self.playlist.sort(key=lambda x: entry_title(x).lower(), reverse=reverse)
        if cur is not None:
            try:
                self.index = self.playlist.index(cur)
            except ValueError:
                pass
        self._refresh_playlist()

    def reverse_playlist(self):
        if len(self.playlist) < 2:
            return
        cur = self.playlist[self.index] if 0 <= self.index < len(self.playlist) else None
        self.playlist.reverse()
        if cur is not None:
            try:
                self.index = self.playlist.index(cur)
            except ValueError:
                pass
        self._refresh_playlist()

    def move_playlist_item(self, row, delta):
        if not (0 <= row < len(self.playlist)):
            return
        j = row + delta
        if not (0 <= j < len(self.playlist)):
            return
        cur = self.playlist[self.index] if 0 <= self.index < len(self.playlist) else None
        self.playlist[row], self.playlist[j] = self.playlist[j], self.playlist[row]
        if cur is not None:
            try:
                self.index = self.playlist.index(cur)
            except ValueError:
                pass
        self._refresh_playlist()
        self.pl_list.setCurrentRow(j)

    def _current_entry(self):
        if 0 <= self.index < len(self.playlist):
            return self.playlist[self.index]
        return self._last.get('path') or ''

    def reveal_entry(self, entry):
        if not entry:
            return
        if is_url(entry):
            QMessageBox.information(self, APP_NAME, '网络地址没有本地文件位置。')
            return
        try:
            subprocess.Popen(['explorer', '/select,', os.path.normpath(entry)])
        except Exception as ex:
            QMessageBox.information(self, APP_NAME, '无法打开资源管理器：%s' % ex)

    def reveal_current(self):
        self.reveal_entry(self._current_entry())

    def copy_entry(self, entry):
        if entry:
            QApplication.clipboard().setText(entry)

    def copy_current_path(self):
        self.copy_entry(self._current_entry())

    def _pl_context_menu(self, pos):
        idx = self.pl_list.indexAt(pos)
        if not idx.isValid():
            return
        row = idx.row()
        self.pl_list.setCurrentRow(row)
        m = RoundMenu('', self)

        def add(txt, fn):
            a = Action(txt, triggered=lambda checked=False, f=fn: self._safe(f))
            m.addAction(a)
            return a

        entry = self.playlist[row] if 0 <= row < len(self.playlist) else ''
        add('播放', lambda: self.play_index(row))
        add('从列表移除', self.remove_selected)
        m.addSeparator()
        add('在资源管理器中显示', lambda: self.reveal_entry(entry))
        add('复制文件路径', lambda: self.copy_entry(entry))
        m.addSeparator()
        add('上移', lambda: self.move_playlist_item(row, -1))
        add('下移', lambda: self.move_playlist_item(row, 1))
        m.exec(self.pl_list.viewport().mapToGlobal(pos))

    def shuffle_playlist(self):
        if len(self.playlist) < 2:
            return
        cur = self.playlist[self.index] if 0 <= self.index < len(self.playlist) else None
        random.shuffle(self.playlist)
        if cur is not None:
            try:
                self.index = self.playlist.index(cur)
            except ValueError:
                self.index = -1
        self._refresh_playlist()

    # A-B 循环
    def ab_set_a(self):
        pos = self._last.get('pos')
        if pos is None:
            return
        self._cmd('set_property', 'ab-loop-a', str(pos))

    def ab_set_b(self):
        pos = self._last.get('pos')
        if pos is None:
            return
        self._cmd('set_property', 'ab-loop-b', str(pos))

    def ab_clear(self):
        self._cmd('set_property', 'ab-loop-a', 'no')
        self._cmd('set_property', 'ab-loop-b', 'no')

    def _prop(self, name, default=None):
        try:
            if self.mpv:
                v = self.mpv.get(name)
                return default if v is None else v
        except Exception:
            pass
        return default

    def show_media_info(self):
        g = self._prop
        path = g('path', '') or '未打开文件'
        dur = g('duration') or 0
        w, h = g('width'), g('height')
        vcodec = g('video-codec') or g('current-tracks/video/codec') or '-'
        acodec = g('audio-codec') or g('current-tracks/audio/codec') or '-'
        fps = g('container-fps') or g('estimated-vf-fps') or 0
        ch = g('audio-params/channel-count') or g('current-tracks/audio/channels') or '-'
        tracks = g('track-list/count') or '-'
        try:
            size = os.path.getsize(path) if path and os.path.isfile(path) else 0
        except Exception:
            size = 0
        size_txt = ('%.2f MB' % (size / 1048576.0)) if size else '-'
        lines = [
            '文件：%s' % path,
            '大小：%s' % size_txt,
            '时长：%s' % fmt_time(dur),
            '分辨率：%s' % (('%d × %d' % (int(w), int(h))) if w and h else '-'),
            '帧率：%s' % ('%.3f fps' % float(fps) if fps else '-'),
            '视频编码：%s' % vcodec,
            '音频编码：%s' % acodec,
            '声道数：%s' % ch,
            '轨道数：%s' % tracks,
            '播放速度：%s' % self._speed_text(self._speed),
        ]
        QMessageBox.information(self, '媒体信息', '\n'.join(lines))

    def _apply_loop_ui(self):
        name = LOOP_NAMES[self.loop_mode]
        icon = LOOP_ICONS[self.loop_mode]
        self.btn_loop.set_icon(icon)
        self.btn_loop.set_active(self.loop_mode != 0)
        self.btn_loop.setToolTip(name + ' (L)')

    def set_loop_mode(self, i):
        self.loop_mode = int(i) % 4
        self._apply_loop_ui()
        self._cmd('set_property', 'loop-file', 'inf' if self.loop_mode == 2 else 'no')
        self._cmd('set_property', 'loop-playlist', 'no')

    def cycle_loop(self):
        self.set_loop_mode(self.loop_mode + 1)

    def toggle_fullscreen(self):
        if self._fullscreen:
            self.exit_fullscreen()
        else:
            # 设置面板开着时先收起，全屏只留视频
            try:
                self.close_settings()
            except Exception:
                pass
            self._pl_was_visible = self.pl_panel.isVisible()
            self._fullscreen = True
            self.pl_panel.setVisible(False)
            self.titleBar.hide()
            self.navigationInterface.hide()
            self.widgetLayout.setContentsMargins(0, 0, 0, 0)
            self.showFullScreen()
            self.btn_full.set_icon('fullscreen_exit')
            self.btn_full.setToolTip('退出全屏 (F)')
            self._update_grips()
            # 进入全屏：先显示底栏，鼠标静止一段时间后自动隐藏
            self.bottombar.setVisible(True)
            self._fs_last_cursor = QCursor.pos()
            self._fs_last_active = time.monotonic()
            self._fs_hide_timer.start()

    def exit_fullscreen(self):
        if self._fullscreen:
            self._fullscreen = False
            self._fs_hide_timer.stop()
            self.bottombar.setVisible(True)
            self.widgetLayout.setContentsMargins(0, 48, 0, 0)
            self.titleBar.show()
            self.titleBar.raise_()
            self.navigationInterface.show()
            self.pl_panel.setVisible(self._pl_was_visible)
            self.showNormal()
            self.btn_full.set_icon('fullscreen')
            self.btn_full.setToolTip('全屏 (F)')
            self._update_grips()

    # -------------------------- 全屏底栏自动隐藏 --------------------------
    def _fs_show_controls(self):
        """全屏时记录鼠标活动：底栏若已隐藏则重新显示，并重置隐藏倒计时。"""
        if not self._fullscreen:
            return
        self._fs_last_active = time.monotonic()
        if not self.bottombar.isVisible():
            self.bottombar.setVisible(True)

    def _fs_autohide_tick(self):
        if not self._fullscreen:
            self._fs_hide_timer.stop()
            return
        # 视频区是 mpv 子窗口，Qt 收不到它上面的鼠标移动，用全局光标位置判断活动
        pos = QCursor.pos()
        if self._fs_last_cursor is None or pos != self._fs_last_cursor:
            self._fs_last_cursor = QPoint(pos)
            self._fs_show_controls()
        if not self.bottombar.isVisible():
            return
        # 菜单/对话框打开期间不隐藏
        if QApplication.activePopupWidget() is not None or QApplication.activeModalWidget() is not None:
            self._fs_last_active = time.monotonic()
            return
        if time.monotonic() - self._fs_last_active >= FS_AUTOHIDE_DELAY:
            self.bottombar.setVisible(False)

    def eventFilter(self, obj, event):
        # 全屏时任何鼠标操作（移动/点击/滚轮）都重新显示底栏
        if getattr(self, '_fullscreen', False) and event.type() in (QEvent.MouseMove, QEvent.MouseButtonPress,
                                                 QEvent.MouseButtonRelease, QEvent.Wheel):
            self._fs_show_controls()
        return super().eventFilter(obj, event)

    def toggle_playlist(self):
        if hasattr(self, 'settings_panel') and self.settings_panel.isVisible():
            self._pl_was_visible = True
            self.close_settings()
            return
        self.pl_panel.setVisible(not self.pl_panel.isVisible())

    def remove_selected(self):
        row = self.pl_list.currentRow()
        if row < 0 or row >= len(self.playlist):
            return
        was_current = (row == self.index)
        self.playlist.pop(row)
        if was_current:
            if self.playlist:
                self.index = -1
                self._refresh_playlist()
                self.play_index(min(row, len(self.playlist) - 1))
            else:
                self.index = -1
                self.stop_play()
                self._refresh_playlist()
        else:
            if row < self.index:
                self.index -= 1
            self._refresh_playlist()

    def clear_playlist(self):
        self.playlist = []
        self.index = -1
        self.stop_play()
        self._refresh_playlist()

    def _build_main_menu(self):
        m = RoundMenu('', self)

        def sub(menu, title):
            s2 = RoundMenu(title, self)
            menu.addMenu(s2)
            return s2

        def add(menu, text, fn):
            a = Action(text, triggered=lambda checked=False, f=fn: self._safe(f))
            menu.addAction(a)
            return a

        def mark(cond):
            return '✓  ' if cond else '　  '

        tracks = self._prop('track-list', []) or []

        # ---- 文件 ----
        filem = sub(m, '文件')
        add(filem, '打开文件…', self.open_dialog)
        add(filem, '打开文件夹…', self.open_folder)
        add(filem, '打开文件夹（含子文件夹）…', self.open_folder_deep)
        add(filem, '添加文件到播放列表…', self.append_files_dialog)
        add(filem, '打开网络地址…', self.open_url_dialog)
        add(filem, '加载字幕文件…', self.load_subtitle_dialog)
        filem.addSeparator()
        add(filem, ('停止录制' if self._recording else '录制当前播放（Ctrl+Shift+R）'), self.toggle_record)
        add(filem, '打开录制文件夹', self.open_record_dir)
        add(filem, '转码 / 转换格式…', self.transcode_dialog)
        filem.addSeparator()
        rec = sub(filem, '最近播放')
        if self.recent:
            for r in self.recent[:12]:
                add(rec, entry_title(r), lambda r=r: self.open_recent(r))
            rec.addSeparator()
            add(rec, '清空最近播放记录', self.clear_recent)
        else:
            a = rec.addAction('（暂无记录）')
            a.setEnabled(False)
        filem.addSeparator()
        add(filem, '导入播放列表（M3U / PLS）…', self.import_playlist_dialog)
        add(filem, '导出播放列表（M3U）…', self.export_playlist_dialog)
        filem.addSeparator()
        add(filem, '打开所在文件夹', self.reveal_current)
        add(filem, '复制当前文件路径', self.copy_current_path)

        # ---- 播放控制 ----
        play = sub(m, '播放控制')
        add(play, '播放 / 暂停（空格）', self.toggle_pause)
        add(play, '停止', self.stop_play)
        add(play, '从头重播', self.replay_current)
        play.addSeparator()
        add(play, '上一个', self.play_prev)
        add(play, '下一个', self.play_next)
        play.addSeparator()
        add(play, '快退 5 秒（←）', lambda: self.seek_delta(-5))
        add(play, '快进 5 秒（→）', lambda: self.seek_delta(5))
        add(play, '快退 30 秒（Shift+←）', lambda: self.seek_delta(-30))
        add(play, '快进 30 秒（Shift+→）', lambda: self.seek_delta(30))
        play.addSeparator()
        add(play, '逐帧后退（,）', self.frame_back)
        add(play, '逐帧前进（.）', self.frame_forward)
        add(play, '上一章（PageUp）', lambda: self._cmd('add', 'chapter', '-1'))
        add(play, '下一章（PageDown）', lambda: self._cmd('add', 'chapter', '1'))
        add(play, '跳转到时间…（Ctrl+G）', self.jump_time_dialog)

        # ---- 播放模式 ----
        mode = sub(m, '播放模式')
        for i, name in enumerate(LOOP_NAMES):
            add(mode, mark(self.loop_mode == i) + name, lambda i=i: self.set_loop_mode(i))
        mode.addSeparator()
        add(mode, '设 A-B 循环起点', self.ab_set_a)
        add(mode, '设 A-B 循环终点', self.ab_set_b)
        add(mode, '清除 A-B 循环', self.ab_clear)
        mode.addSeparator()
        add(mode, '打乱播放列表', self.shuffle_playlist)
        add(mode, '按文件名排序', lambda: self.sort_playlist_by_name(False))
        add(mode, '按文件名倒序', lambda: self.sort_playlist_by_name(True))
        add(mode, '反转当前列表顺序', self.reverse_playlist)

        # ---- 播放速度 ----
        spd = sub(m, '播放速度')
        add(spd, '无级调速面板…', lambda: QTimer.singleShot(0, self.open_speed_popup))
        spd.addSeparator()
        for sp in self.speeds:
            add(spd, mark(abs(self._speed - sp) < 0.005) + self._speed_text(sp),
                lambda v=sp: self.set_speed_exact(v))
        spd.addSeparator()
        add(spd, '减速 %g×（[）' % SPEED_STEP, lambda: self.adjust_speed(-SPEED_STEP))
        add(spd, '加速 %g×（]）' % SPEED_STEP, lambda: self.adjust_speed(SPEED_STEP))
        add(spd, '微调 −%g×（滚轮）' % SPEED_FINE, lambda: self.adjust_speed(-SPEED_FINE))
        add(spd, '微调 +%g×（滚轮）' % SPEED_FINE, lambda: self.adjust_speed(SPEED_FINE))
        add(spd, '恢复 1×（Backspace）', self.reset_speed)

        # ---- 画面 ----
        vid = sub(m, '画面')
        asp = sub(vid, '画面比例')
        for val, label in (('auto', '自动'), ('16:9', '16:9'), ('4:3', '4:3'),
                           ('2.35:1', '2.35:1'), ('1:1', '1:1')):
            add(asp, mark(self._aspect == val) + label, lambda v=val: self.set_aspect(v))
        add(vid, '旋转 90°（Ctrl+R）', self.rotate_video)
        vid.addSeparator()
        vt = sub(vid, '选择视频轨')
        for t in tracks:
            if not isinstance(t, dict) or t.get('type') != 'video':
                continue
            add(vt, mark(bool(t.get('selected'))) + self._track_label(t),
                lambda tid=t.get('id'): self._cmd('set_property', 'vid', str(tid)))
        add(vt, '跟随文件默认（自动）', lambda: self._cmd('set_property', 'vid', 'auto'))
        add(vt, '关闭视频', lambda: self._cmd('set_property', 'vid', 'no'))
        vid.addSeparator()
        add(vid, '放大画面', lambda: self.adjust_zoom(0.1))
        add(vid, '缩小画面', lambda: self.adjust_zoom(-0.1))
        add(vid, '重置缩放', self.reset_zoom)
        vid.addSeparator()
        adj = sub(vid, '画面调节')
        add(adj, '亮度 +', lambda: self.adjust_picture('brightness', 5))
        add(adj, '亮度 −', lambda: self.adjust_picture('brightness', -5))
        add(adj, '对比度 +', lambda: self.adjust_picture('contrast', 5))
        add(adj, '对比度 −', lambda: self.adjust_picture('contrast', -5))
        add(adj, '饱和度 +', lambda: self.adjust_picture('saturation', 5))
        add(adj, '饱和度 −', lambda: self.adjust_picture('saturation', -5))
        add(adj, '伽马 +', lambda: self.adjust_picture('gamma', 5))
        add(adj, '伽马 −', lambda: self.adjust_picture('gamma', -5))
        add(adj, '重置画面调节', self.reset_picture)
        vid.addSeparator()
        add(vid, mark(self._deinterlace) + '去隔行', self.toggle_deinterlace)
        add(vid, mark(self._deband) + '去色带', self.toggle_deband)
        add(vid, mark(self._hwdec_on) + '硬件解码', self.toggle_hwdec)

        # ---- 滤镜 ----
        flt = sub(m, '滤镜')
        vf_menu = sub(flt, '视频滤镜')
        for key, label, spec in VIDEO_FILTER_PRESETS:
            add(vf_menu, mark(self.filter_active('vf', key)) + label,
                lambda k=key, sp=spec: self.toggle_named_filter('vf', k, sp))
        vf_menu.addSeparator()
        add(vf_menu, '添加自定义视频滤镜…', lambda: self.add_custom_filter('vf'))
        add(vf_menu, '清除全部视频滤镜', lambda: self.clear_filters('vf'))
        af_menu = sub(flt, '音频滤镜')
        for key, label, spec in AUDIO_FILTER_PRESETS:
            add(af_menu, mark(self.filter_active('af', key)) + label,
                lambda k=key, sp=spec: self.toggle_named_filter('af', k, sp))
        af_menu.addSeparator()
        add(af_menu, '添加自定义音频滤镜…', lambda: self.add_custom_filter('af'))
        add(af_menu, '清除全部音频滤镜', lambda: self.clear_filters('af'))
        flt.addSeparator()
        add(flt, '均衡器…', self.open_equalizer)

        # ---- 着色器 ----
        shd = sub(m, '着色器')
        for label, fname, _ in SHADER_PRESETS:
            spath = os.path.join(SHADER_DIR, fname)
            add(shd, mark(self.shader_active(spath)) + label,
                lambda p=spath: self.toggle_shader(p))
        shd.addSeparator()
        add(shd, '加载外部着色器（.glsl / .hook）…', self.load_shader_dialog)
        add(shd, '清除全部着色器', self.clear_shaders)
        add(shd, '打开着色器文件夹', self.open_shader_dir)

        # ---- 音频 ----
        aud = sub(m, '音频')
        add(aud, '下一个音轨（A）', lambda: self._cmd('cycle', 'audio'))
        at = sub(aud, '选择音轨')
        for t in tracks:
            if not isinstance(t, dict) or t.get('type') != 'audio':
                continue
            add(at, mark(bool(t.get('selected'))) + self._track_label(t),
                lambda tid=t.get('id'): self._cmd('set_property', 'aid', str(tid)))
        add(at, '跟随文件默认（自动）', lambda: self._cmd('set_property', 'aid', 'auto'))
        add(at, '关闭音频', lambda: self._cmd('set_property', 'aid', 'no'))
        aud.addSeparator()
        add(aud, '音量 +', lambda: self.nudge_volume(5))
        add(aud, '音量 −', lambda: self.nudge_volume(-5))
        add(aud, '静音（M）', self.toggle_mute)
        aud.addSeparator()
        add(aud, '音频延迟 +0.1 秒（X）', lambda: self._cmd('add', 'audio-delay', '0.1'))
        add(aud, '音频延迟 −0.1 秒（Shift+X）', lambda: self._cmd('add', 'audio-delay', '-0.1'))
        add(aud, '重置音频延迟', self.reset_audio_delay)
        aud.addSeparator()
        chs = sub(aud, '声道')
        cur_ch = self._prop('audio-channels', 'auto-safe')
        for val, label in (('auto-safe', '自动'), ('stereo', '立体声'), ('mono', '单声道')):
            add(chs, mark(cur_ch == val) + label, lambda v=val: self.set_channels(v))
        aud.addSeparator()
        devs = self._prop('audio-device-list', []) or []
        cur_dev = self._prop('audio-device', 'auto')
        dv = sub(aud, '音频输出设备')
        if devs:
            for d in devs:
                if not isinstance(d, dict):
                    continue
                nm = d.get('name') or ''
                label = d.get('description') or nm
                add(dv, mark(nm == cur_dev) + label,
                    lambda n=nm: self._cmd('set_property', 'audio-device', n))
        else:
            a = dv.addAction('（未获取到设备列表）')
            a.setEnabled(False)
        aud.addSeparator()
        add(aud, mark(self._eq_enabled) + '均衡器…', self.open_equalizer)

        # ---- 字幕 ----
        subt = sub(m, '字幕')
        subv = self._prop('sub-visibility', True)
        add(subt, mark(bool(subv)) + '显示字幕（V）',
            lambda: self._cmd('cycle', 'sub-visibility'))
        add(subt, '切换字幕轨（J）', lambda: self._cmd('cycle', 'sub'))
        add(subt, '关闭字幕', lambda: self._cmd('set_property', 'sid', 'no'))
        st = sub(subt, '选择字幕轨')
        for t in tracks:
            if not isinstance(t, dict) or t.get('type') != 'sub':
                continue
            add(st, mark(bool(t.get('selected'))) + self._track_label(t),
                lambda tid=t.get('id'): self._cmd('set_property', 'sid', str(tid)))
        add(st, '无字幕', lambda: self._cmd('set_property', 'sid', 'no'))
        sec = sub(subt, '第二字幕轨（双语）')
        cur_sec = self._prop('secondary-sid', 'no')
        for t in tracks:
            if not isinstance(t, dict) or t.get('type') != 'sub':
                continue
            add(sec, mark(str(cur_sec) == str(t.get('id'))) + self._track_label(t),
                lambda tid=t.get('id'): self._cmd('set_property', 'secondary-sid', str(tid)))
        add(sec, '关闭第二字幕', lambda: self._cmd('set_property', 'secondary-sid', 'no'))
        add(subt, '加载字幕文件…', self.load_subtitle_dialog)
        add(subt, '在线搜索字幕（射手网）…', self.online_subtitle_search)
        subt.addSeparator()
        add(subt, '字幕延迟 +0.1 秒（Z）', lambda: self._cmd('add', 'sub-delay', '0.1'))
        add(subt, '字幕延迟 −0.1 秒（Shift+Z）', lambda: self._cmd('add', 'sub-delay', '-0.1'))
        add(subt, '重置字幕延迟', self.reset_sub_delay)
        subt.addSeparator()
        add(subt, '字幕放大', lambda: self._cmd('add', 'sub-scale', '0.1'))
        add(subt, '字幕缩小', lambda: self._cmd('add', 'sub-scale', '-0.1'))
        add(subt, '重置字幕大小', self.reset_sub_scale)
        add(subt, '字幕上移', lambda: self._cmd('add', 'sub-pos', '-2'))
        add(subt, '字幕下移', lambda: self._cmd('add', 'sub-pos', '2'))
        add(subt, '重置字幕位置', self.reset_sub_pos)

        # ---- 截图 ----
        shot = sub(m, '截图')
        add(shot, '截图（含字幕）（S）', self.screenshot)
        add(shot, '截图（纯画面）', self.screenshot_video_only)
        add(shot, '打开截图文件夹', self.open_screenshot_dir)

        # ---- 窗口 ----
        win = sub(m, '窗口')
        add(win, '全屏 / 退出全屏（F）', self.toggle_fullscreen)
        add(win, mark(self._pinned) + '窗口置顶（Ctrl+T）', lambda: self.toggle_pin())
        add(win, mark(self.pl_panel.isVisible()) + '显示播放列表（Ctrl+P）', self.toggle_playlist)

        # ---- 外观主题 ----
        thm = sub(m, '外观主题')
        for tkey, tlabel in FLUENT_THEME_CHOICES:
            add(thm, mark(self._theme_key == tkey) + tlabel, lambda k=tkey: self.set_theme_choice(k))

        # ---- 背景图片 ----
        bgm = sub(m, '背景图片')
        add(bgm, '选择背景图片…', self.choose_background)
        add(bgm, mark(not self._bg_path) + '不使用背景图片', self.clear_background)
        if self._bg_path:
            add(bgm, '当前：' + os.path.basename(self._bg_path), lambda: None)
        bgm.addSeparator()
        for lv, lname in BG_SCRIM_CHOICES:
            add(bgm, mark(self._bg_scrim == lv) + '遮罩：' + lname, lambda v=lv: self.set_bg_scrim(v))

        m.addSeparator()
        add(m, '媒体信息（I）', self.show_media_info)
        add(m, '快捷键说明（F1）', self.show_shortcuts)
        return m

    def _menu_fingerprint(self):
        return (self.loop_mode, bool(self._pinned), bool(self._hwdec_on), self._theme_key,
                self._accent_key, bool(self._bg_path), int(self._bg_scrim),
                bool(self.pl_panel.isVisible()), self._last.get('path') or '',
                self._rotate, self._aspect, bool(self._deinterlace), bool(self._deband),
                bool(self._eq_enabled), tuple(self._eq_gains), bool(self._recording))

    def _prewarm_menu(self):
        """空闲时预构建“更多”菜单，点击时直接弹出不卡顿。"""
        try:
            if getattr(self, '_closing', False) or not self.isVisible():
                return
            if QApplication.activePopupWidget() is not None:
                return
            fp = self._menu_fingerprint()
            if self._menu_cache is None or self._menu_cache_fp != fp:
                old = self._menu_cache
                self._menu_cache = self._build_main_menu()
                self._menu_cache_fp = fp
                if old is not None:
                    try:
                        old.deleteLater()
                    except Exception:
                        pass
        except Exception:
            pass

    def _invalidate_menu(self):
        old = getattr(self, '_menu_cache', None)
        self._menu_cache = None
        self._menu_cache_fp = None
        if old is not None:
            try:
                old.deleteLater()
            except Exception:
                pass
        QTimer.singleShot(120, self._prewarm_menu)

    def show_more_menu(self):
        fp = self._menu_fingerprint()
        if self._menu_cache is None or self._menu_cache_fp != fp:
            old = self._menu_cache
            self._menu_cache = self._build_main_menu()
            self._menu_cache_fp = fp
            if old is not None:
                try:
                    old.deleteLater()
                except Exception:
                    pass
        self._popup_menu_above(self._menu_cache, self.btn_more)
        # 菜单关闭后刷新缓存（期间状态可能变化）
        QTimer.singleShot(350, self._prewarm_menu)

    def _popup_menu_above(self, m, anchor):
        """把菜单放在 anchor 上方并右对齐，夹在屏幕可用范围内，避免被裁掉。"""
        m.adjustSize()
        w = max(m.width(), 220)
        h = m.height()
        ax = anchor.mapToGlobal(QPoint(0, 0))
        scr = QApplication.screenAt(ax) or QApplication.primaryScreen()
        g = scr.availableGeometry()
        max_h = g.height() - 16
        if h > max_h:
            h = max_h
        x = ax.x() + anchor.width() - w
        x = max(g.left() + 4, min(x, g.right() - w - 4))
        y = ax.y() - h - 4
        if y < g.top() + 4:
            y = ax.y() + anchor.height() + 4
            y = min(y, g.bottom() - h - 4)
        m.exec(QPoint(int(x), int(y)))

    def _popup_menu_below(self, m, anchor):
        """把菜单弹在 anchor 下方并左对齐（标题栏按钮用），夹在屏幕可用范围内。"""
        m.adjustSize()
        w = max(m.width(), 180)
        h = m.height()
        ax = anchor.mapToGlobal(QPoint(0, 0))
        scr = QApplication.screenAt(ax) or QApplication.primaryScreen()
        g = scr.availableGeometry()
        x = max(g.left() + 4, min(ax.x(), g.right() - w - 4))
        y = ax.y() + anchor.height() + 4
        if y + h > g.bottom() - 4:
            y = max(g.top() + 4, g.bottom() - h - 4)
        m.exec(QPoint(int(x), int(y)))

    def show_shortcuts(self):
        QMessageBox.information(self, '快捷键', '\n'.join([
            '空格　　　　播放 / 暂停',
            '鼠标左键单击视频　播放 / 暂停',
            '鼠标左键双击视频　全屏 / 退出全屏',
            '鼠标右键单击视频　打开功能菜单',
            '鼠标滚轮（视频区）　音量 ±5',
            '鼠标中键单击视频　静音',
            '← / →　　　 快退 / 快进 5 秒',
            'Shift + ←/→　快退 / 快进 30 秒',
            '↑ / ↓　　　 音量 ±5',
            'M　　　　　 静音',
            'F　　　　　 全屏 / 退出全屏',
            'S　　　　　 截图（含字幕）',
            'V　　　　　 显示 / 隐藏字幕',
            'J　　　　　 切换字幕轨',
            'A　　　　　 切换音轨',
            'Z / Shift+Z　字幕延迟 ±0.1 秒',
            'X / Shift+X　音频延迟 ±0.1 秒',
            ', / .　　　 逐帧后退 / 前进',
            '[ / ]　　　 减速 / 加速 0.1×',
            '速度按钮滚轮　微调 ±0.05×（0.10×–8.00× 无级）',
            '点击速度按钮　打开无级调速面板（滑块 / 精确输入）',
            'Backspace　 恢复 1× 速度',
            'PageUp/Down　上一章 / 下一章',
            'L　　　　　 切换循环模式',
            'Ctrl+R　　　旋转画面 90°',
            'Ctrl+Shift+R　开始 / 停止录制',
            'Ctrl+G　　　跳转到指定时间',
            'Ctrl+T　　　窗口置顶',
            'Ctrl+O　　　打开文件',
            'Ctrl+Shift+O　打开文件夹',
            'Ctrl+P　　　显示 / 隐藏播放列表',
            'I　　　　　 媒体信息',
            'F1　　　　　 本快捷键说明',
            'Delete　　　从播放列表移除选中项',
        ]))

    # -------------------------- 无边框窗口控制 --------------------------
    def _make_grips(self):
        E = Qt.Edge
        specs = [(E.LeftEdge | E.TopEdge, Qt.SizeFDiagCursor),
                 (E.RightEdge | E.TopEdge, Qt.SizeBDiagCursor),
                 (E.LeftEdge | E.BottomEdge, Qt.SizeBDiagCursor),
                 (E.RightEdge | E.BottomEdge, Qt.SizeFDiagCursor),
                 (E.LeftEdge, Qt.SizeHorCursor), (E.RightEdge, Qt.SizeHorCursor),
                 (E.TopEdge, Qt.SizeVerCursor), (E.BottomEdge, Qt.SizeVerCursor)]
        self._grips = [EdgeGrip(self, edges, cursor) for edges, cursor in specs]

    def _update_grips(self):
        if not hasattr(self, '_grips'):
            return
        vis = (not self.isMaximized()) and (not self._fullscreen)
        t = 5
        w, h = max(self.width(), 1), max(self.height(), 1)
        for g in self._grips:
            e = g._edges
            x0, x1, y0, y1 = 0, w, 0, h
            if e & Qt.Edge.LeftEdge:
                x1 = t
            if e & Qt.Edge.RightEdge:
                x0 = w - t
            if e & Qt.Edge.TopEdge:
                y1 = t
            if e & Qt.Edge.BottomEdge:
                y0 = h - t
            g.setGeometry(x0, y0, max(1, x1 - x0), max(1, y1 - y0))
            g.setVisible(vis)
            if vis:
                g.raise_()

    def toggle_max(self):
        if self._fullscreen:
            return
        if self.isMaximized():
            self.showNormal()
        else:
            self.showMaximized()

    def resizeEvent(self, e):
        super().resizeEvent(e)
        self._update_grips()

    def changeEvent(self, e):
        super().changeEvent(e)

    # -------------------------- 拖放 / 窗口事件 --------------------------
    def dragEnterEvent(self, e):
        if e.mimeData().hasUrls():
            e.acceptProposedAction()

    def dropEvent(self, e):
        files, subs = [], []
        for u in e.mimeData().urls():
            if u.isLocalFile():
                p = u.toLocalFile()
                if os.path.isdir(p):
                    files.extend(self._scan_folder(p, recursive=True))
                elif os.path.splitext(p)[1].lower() in SUB_EXTS:
                    subs.append(p)
                elif os.path.isfile(p):
                    files.append(p)
            elif u.scheme().lower() in ('http', 'https', 'rtsp', 'rtmp', 'rtmps', 'mms', 'mmsh', 'ftp'):
                files.append(u.toString())
        if files:
            self.add_files(files, play_first=True)
        for s in subs:
            self._cmd('sub-add', s, 'select')
        e.acceptProposedAction()

    def showEvent(self, e):
        super().showEvent(e)
        self._update_grips()

    def closeEvent(self, e):
        try:
            self._fs_hide_timer.stop()
        except Exception:
            pass
        try:
            self._native_fix_timer.stop()
        except Exception:
            pass
        try:
            QApplication.instance().removeEventFilter(self)
        except Exception:
            pass
        self._save_settings()
        if self._recording:
            try:
                self._cmd('set_property', 'stream-record', '')
            except Exception:
                pass
            self._recording = False
        self._closing = True
        self.worker_running = False
        try:
            self._hide_seek_preview()
            self._thumb_provider.stop()
        except Exception:
            pass
        try:
            if self.mpv:
                self.mpv.cmd('quit')
        except Exception:
            pass
        try:
            if self.mpv_proc and self.mpv_proc.poll() is None:
                self.mpv_proc.terminate()
                time.sleep(0.15)
                if self.mpv_proc.poll() is None:
                    self.mpv_proc.kill()
        except Exception:
            pass
        e.accept()


def main():
    app = QApplication(sys.argv)
    app.setApplicationName(APP_NAME)
    try:
        set_fluent_theme(FluentTheme.AUTO, save=False)
        ic = make_app_icon()
        app.setWindowIcon(ic)
    except Exception:
        ic = None
    files = [a for a in sys.argv[1:] if entry_ok(a)]
    win = PlayerWindow(files)
    if ic is not None:
        win.setWindowIcon(ic)
    win.show()
    sys.exit(app.exec())


if __name__ == '__main__':
    main()

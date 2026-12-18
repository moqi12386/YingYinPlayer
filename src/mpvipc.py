# -*- coding: utf-8 -*-
"""基于 win32file 的 mpv 命名管道 IPC 客户端。"""
import time, json, threading
import win32file, win32pipe

class MPV:
    def __init__(self, ipc_path):
        self.path = ipc_path
        self.h = None
        self.buf = b''
        self.req_id = 0
        self.lock = threading.Lock()
        self.pid = None

    def connect(self, timeout=15):
        end = time.time()+timeout
        while time.time() < end:
            try:
                h = win32file.CreateFile(
                    self.path, win32file.GENERIC_READ | win32file.GENERIC_WRITE,
                    0, None, win32file.OPEN_EXISTING,
                    win32file.FILE_ATTRIBUTE_NORMAL, None)
                # 设为消息模式读取按字节流处理即可
                self.h = h
                return True
            except Exception:
                time.sleep(0.2)
        return False

    def cmd(self, *args):
        if not self.h: return None
        with self.lock:
            self.req_id += 1
            rid = self.req_id
            payload = (json.dumps({'command': list(args), 'request_id': rid})+'\n').encode('utf-8')
            try:
                win32file.WriteFile(self.h, payload)
            except Exception:
                return None
            end = time.time()+2.0
            while time.time() < end:
                line = self._readline()
                if not line:
                    time.sleep(0.01); continue
                try: msg = json.loads(line)
                except Exception: continue
                if msg.get('request_id') == rid:
                    return msg.get('data')
                # 事件消息（observe_property）忽略但缓存到最后
            return None

    def _readline(self):
        while b'\n' in self.buf:
            line, self.buf = self.buf.split(b'\n', 1)
            return line.decode('utf-8','replace')
        try:
            hr, data = win32file.ReadFile(self.h, 65536)
            if data:
                self.buf += data
                return None
        except Exception:
            return None
        return None

    def get(self, prop): return self.cmd('get_property', prop)
    def set(self, prop, val): return self.cmd('set_property', prop, val)

    def close(self):
        if self.h:
            try: win32file.CloseHandle(self.h)
            except Exception: pass
            self.h = None

import os
import sys
import json
import socket
import subprocess
import threading
import io
import win32gui
import win32process
import win32con
import win32ui
import win32api
import ctypes
import psutil
from PIL import Image
from flask import Flask, render_template, request, jsonify, send_file

# ─────────────────────────────────────────────
# PATH HELPER
# When bundled by PyInstaller, files live in sys._MEIPASS (a temp folder).
# When running normally, they live next to app.py.
# This function finds them correctly in both cases.
# ─────────────────────────────────────────────
def resource_path(relative_path):
    if hasattr(sys, '_MEIPASS'):
        return os.path.join(sys._MEIPASS, relative_path)
    return os.path.join(os.path.dirname(os.path.abspath(__file__)), relative_path)


# Flask needs to know where templates/ and static/ are
app = Flask(
    __name__,
    template_folder=resource_path('templates'),
    static_folder=resource_path('static')
)

# config.json lives next to the .exe (user-editable, NOT bundled inside)
CONFIG_PATH = os.path.join(os.path.dirname(sys.executable if getattr(sys, 'frozen', False) else os.path.abspath(__file__)), 'config.json')
with open(CONFIG_PATH, 'r', encoding='utf-8') as f:
    CONFIG = json.load(f)

LAUNCH_MAP = {btn['process']: btn['command'] for btn in CONFIG['buttons']}

IGNORED_PROCESSES = {
    'textinputhost.exe',
    'searchhost.exe',
    'startmenuexperiencehost.exe',
    'applicationframehost.exe',
    'systemsettings.exe',
    'widgets.exe',
    'python.exe',
    'pythonw.exe',
    'nvidia share.exe',
    'nvdisplay.container.exe',
    'nvcontainer.exe',
    'gamebar.exe',
    'gamebarftserver.exe',
}

_icon_cache = {}


# ─────────────────────────────────────────────
# GET LOCAL IP  (the address your phone connects to)
# ─────────────────────────────────────────────
def get_local_ip():
    try:
        # Connect to a public address without actually sending data
        # This forces the OS to pick the right network interface
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(('8.8.8.8', 80))
        ip = s.getsockname()[0]
        s.close()
        return ip
    except Exception:
        return '127.0.0.1'


@app.route('/')
def home():
    return render_template('index.html')


# ─────────────────────────────────────────────
# ICON: Auto-extract from .exe with transparency
# ─────────────────────────────────────────────
@app.route('/api/icon/<process_name>')
def get_icon(process_name):
    if process_name in _icon_cache:
        return send_file(io.BytesIO(_icon_cache[process_name]), mimetype='image/png')

    exe_path = None
    for proc in psutil.process_iter(['name', 'exe']):
        try:
            if proc.info['name'] and proc.info['name'].lower() == process_name.lower():
                exe_path = proc.info['exe']
                break
        except (psutil.NoSuchProcess, psutil.AccessDenied):
            continue

    if exe_path and os.path.exists(exe_path):
        try:
            large, small = win32gui.ExtractIconEx(exe_path, 0)
            for s in small:
                win32gui.DestroyIcon(s)

            if large:
                hicon = large[0]
                size = 256

                hdc_screen = ctypes.windll.user32.GetDC(0)
                hdc = win32ui.CreateDCFromHandle(hdc_screen)
                hdc_mem = hdc.CreateCompatibleDC()

                bmi = ctypes.create_string_buffer(40)
                ctypes.memset(bmi, 0, 40)
                ctypes.cast(bmi, ctypes.POINTER(ctypes.c_int32))[0] = 40
                ctypes.cast(bmi, ctypes.POINTER(ctypes.c_int32))[1] = size
                ctypes.cast(bmi, ctypes.POINTER(ctypes.c_int32))[2] = -size
                ctypes.cast(bmi, ctypes.POINTER(ctypes.c_int16))[6] = 1
                ctypes.cast(bmi, ctypes.POINTER(ctypes.c_int16))[7] = 32

                ppvBits = ctypes.c_void_p()
                hbmp = ctypes.windll.gdi32.CreateDIBSection(
                    hdc_mem.GetHandleOutput(), bmi, 0,
                    ctypes.byref(ppvBits), None, 0
                )
                old_bmp = ctypes.windll.gdi32.SelectObject(hdc_mem.GetHandleOutput(), hbmp)
                ctypes.windll.gdi32.PatBlt(hdc_mem.GetHandleOutput(), 0, 0, size, size, 0x00000042)
                ctypes.windll.user32.DrawIconEx(
                    hdc_mem.GetHandleOutput(), 0, 0, hicon,
                    size, size, 0, None, 0x0003
                )

                buf_size = size * size * 4
                raw = ctypes.string_at(ppvBits, buf_size)
                img = Image.frombytes('RGBA', (size, size), raw, 'raw', 'BGRA')
                img = img.resize((64, 64), Image.LANCZOS)

                buf = io.BytesIO()
                img.save(buf, format='PNG')
                png_bytes = buf.getvalue()
                _icon_cache[process_name] = png_bytes

                win32gui.DestroyIcon(hicon)
                ctypes.windll.gdi32.SelectObject(hdc_mem.GetHandleOutput(), old_bmp)
                ctypes.windll.gdi32.DeleteObject(hbmp)
                hdc_mem.DeleteDC()
                hdc.DeleteDC()
                ctypes.windll.user32.ReleaseDC(0, hdc_screen)

                return send_file(io.BytesIO(png_bytes), mimetype='image/png')
        except Exception as e:
            print(f"Icon extraction failed for {process_name}: {e}")

    fallback = Image.new('RGBA', (64, 64), (0, 0, 0, 0))
    buf = io.BytesIO()
    fallback.save(buf, format='PNG')
    buf.seek(0)
    return send_file(buf, mimetype='image/png')


# ─────────────────────────────────────────────
# 1. THE GRID
# ─────────────────────────────────────────────
@app.route('/api/running', methods=['GET'])
def get_running_apps():
    open_apps = []
    seen_processes = set()

    def enum_win_handler(hwnd, ctx):
        if win32gui.IsWindowVisible(hwnd) and win32gui.GetWindowText(hwnd):
            title = win32gui.GetWindowText(hwnd)
            if (title not in ['Program Manager', 'Settings']
                    and "Default IME" not in title
                    and "MSCTFIME" not in title):
                _, pid = win32process.GetWindowThreadProcessId(hwnd)
                try:
                    proc = psutil.Process(pid)
                    process_name = proc.name().lower()
                    if process_name not in IGNORED_PROCESSES:
                        if process_name not in seen_processes:
                            seen_processes.add(process_name)
                            open_apps.append({
                                "hwnd": str(hwnd),
                                "title": title,
                                "process": process_name
                            })
                except (psutil.NoSuchProcess, psutil.AccessDenied):
                    pass

    win32gui.EnumWindows(enum_win_handler, None)
    open_apps.sort(key=lambda x: x['process'])
    return jsonify({"apps": open_apps})


# ─────────────────────────────────────────────
# Helper: force focus on Windows 10/11
# ─────────────────────────────────────────────
def force_focus(hwnd):
    VK_MENU = 0x12
    KEYEVENTF_KEYUP = 0x0002

    if win32gui.IsIconic(hwnd):
        win32gui.ShowWindow(hwnd, win32con.SW_RESTORE)

    ctypes.windll.user32.keybd_event(VK_MENU, 0, 0, 0)
    ctypes.windll.user32.keybd_event(VK_MENU, 0, KEYEVENTF_KEYUP, 0)

    current_thread = ctypes.windll.kernel32.GetCurrentThreadId()
    target_thread, _ = win32process.GetWindowThreadProcessId(hwnd)

    attached = False
    if current_thread != target_thread:
        ctypes.windll.user32.AttachThreadInput(current_thread, target_thread, True)
        attached = True

    win32gui.ShowWindow(hwnd, win32con.SW_SHOW)
    ctypes.windll.user32.BringWindowToTop(hwnd)
    ctypes.windll.user32.SetForegroundWindow(hwnd)

    if attached:
        ctypes.windll.user32.AttachThreadInput(current_thread, target_thread, False)


# ─────────────────────────────────────────────
# 2. FOCUS / MINIMIZE
# ─────────────────────────────────────────────
@app.route('/api/focus', methods=['POST'])
def focus_window():
    hwnd_str = request.json.get('hwnd')
    hwnd = int(hwnd_str)
    try:
        current_hwnd = win32gui.GetForegroundWindow()
        if current_hwnd == hwnd:
            win32gui.ShowWindow(hwnd, win32con.SW_MINIMIZE)
            return jsonify({"status": "success", "action": "minimized"})
        else:
            force_focus(hwnd)
            return jsonify({"status": "success", "action": "focused"})
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)})


# ─────────────────────────────────────────────
# 3. LAUNCH
# ─────────────────────────────────────────────
@app.route('/api/launch', methods=['POST'])
def launch_app():
    process = request.json.get('process')
    command = LAUNCH_MAP.get(process)
    if not command:
        return jsonify({"status": "error", "message": f"No launch command configured for {process}"})
    try:
        subprocess.Popen(command, shell=True)
        return jsonify({"status": "success", "action": "launched"})
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)})


# ─────────────────────────────────────────────
# 4. ACTIVE WINDOW BANNER
# ─────────────────────────────────────────────
@app.route('/api/active', methods=['GET'])
def get_active_window():
    try:
        hwnd = win32gui.GetForegroundWindow()
        _, pid = win32process.GetWindowThreadProcessId(hwnd)
        process_name = psutil.Process(pid).name().lower()
        window_title = win32gui.GetWindowText(hwnd)

        if process_name in IGNORED_PROCESSES:
            return jsonify({"skip": True})

        return jsonify({
            "name": process_name.replace('.exe', ''),
            "process": process_name,
            "title": window_title,
            "skip": False
        })
    except Exception as e:
        return jsonify({"name": "Unknown", "process": "unknown", "title": "", "skip": False})


# ─────────────────────────────────────────────
# SYSTEM TRAY  (uses pystray + Pillow)
# Shows a tray icon with the server IP so you
# know what to type on your phone
# ─────────────────────────────────────────────
def run_tray(ip, port):
    try:
        import pystray
        from PIL import Image, ImageDraw, ImageFont

        # Draw a simple tray icon: dark square with "RD" text
        size = 64
        img = Image.new('RGBA', (size, size), (30, 30, 32, 255))
        draw = ImageDraw.Draw(img)
        draw.ellipse([4, 4, size-4, size-4], fill=(99, 102, 241))
        draw.text((size//2, size//2), "RD", fill="white", anchor="mm")

        url = f"http://{ip}:{port}"

        def on_open(icon, item):
            import webbrowser
            webbrowser.open(url)

        def on_quit(icon, item):
            icon.stop()
            os._exit(0)

        menu = pystray.Menu(
            pystray.MenuItem(f"Open: {url}", on_open, default=True),
            pystray.MenuItem(f"IP: {ip}:{port}", None, enabled=False),
            pystray.Menu.SEPARATOR,
            pystray.MenuItem("Quit Remote Deck", on_quit)
        )

        icon = pystray.Icon("RemoteDeck", img, f"Remote Deck  •  {ip}:{port}", menu)
        icon.run()

    except ImportError:
        # pystray not installed — fall back to a simple console window
        print(f"\n✅ Remote Deck is running!")
        print(f"📱 Open this on your phone: http://{ip}:{port}")
        print(f"\nPress Ctrl+C to stop.\n")


# ─────────────────────────────────────────────
# ENTRY POINT
# ─────────────────────────────────────────────
if __name__ == '__main__':
    PORT = 5000
    ip = get_local_ip()

    print(f"\n{'='*40}")
    print(f"  Remote Deck starting...")
    print(f"  Phone URL: http://{ip}:{PORT}")
    print(f"{'='*40}\n")

    # Run Flask in a background thread so the tray can run on the main thread
    flask_thread = threading.Thread(
        target=lambda: app.run(host='0.0.0.0', port=PORT, debug=False, use_reloader=False),
        daemon=True
    )
    flask_thread.start()

    # Tray icon runs on main thread (required by Windows)
    run_tray(ip, PORT)
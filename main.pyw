import psutil
import customtkinter as ctk
import time
import sys
import winreg as reg
import ctypes
from pathlib import Path

# --- CONFIGURATION ---
TARGET_APPS = ["msedge.exe", "chrome.exe", "brave.exe", "opera.exe"]
SECRET_CODE = "1234"  # Default PIN
authorized_apps = set()
instance_mutex = None

# --- DESIGN PALETTE ---
COLOR_BG = ("#f3f3f3", "#0a0a0a")
COLOR_CARD = ("#ffffff", "#1c1c1c")
COLOR_TEXT = ("#1a1a1a", "#ffffff")
COLOR_SUBTEXT = ("#5d5d5d", "#a0a0a0")
COLOR_BORDER = ("#d1d1d1", "#333333")
COLOR_INPUT = ("#ffffff", "#000000")
COLOR_CANCEL_BTN = ("#e5e5e5", "#2b2b2b")
WIN_BLUE = "#0067c0"
WIN_BLUE_HOVER = "#005a9e"


class AdaptiveSecurityLock(ctk.CTk):
    def __init__(self, app_name):
        super().__init__()
        self.app_name = app_name
        ctk.set_appearance_mode("system")

        self.attributes("-fullscreen", True)
        self.attributes("-topmost", True)
        self.configure(fg_color=COLOR_BG)

        self.card = ctk.CTkFrame(
            self,
            fg_color=COLOR_CARD,
            corner_radius=12,
            width=540,
            height=580,
            border_width=1,
            border_color=COLOR_BORDER,
        )
        self.card.place(relx=0.5, rely=0.5, anchor="center")
        self.card.grid_propagate(False)

        self.icon_label = ctk.CTkLabel(
            self.card, text="", font=("Segoe Fluent Icons", 72), text_color=WIN_BLUE
        )
        self.icon_label.pack(pady=(80, 20))

        self.title = ctk.CTkLabel(
            self.card,
            text="Windows Security",
            font=("Segoe UI Variable Display", 32, "bold"),
            text_color=COLOR_TEXT,
        )
        self.title.pack(pady=5, padx=70)

        display_name = app_name.replace(".exe", "").capitalize()
        self.subtitle = ctk.CTkLabel(
            self.card,
            text=f"{display_name} is Protected",
            font=("Segoe UI Variable Display", 16),
            text_color=COLOR_SUBTEXT,
        )
        self.subtitle.pack(padx=70)

        self.instruction = ctk.CTkLabel(
            self.card,
            text="Please enter your PIN to continue.",
            font=("Segoe UI Variable Small", 13),
            text_color=COLOR_SUBTEXT,
        )
        self.instruction.pack(pady=(30, 0), padx=70)

        self.entry = ctk.CTkEntry(
            self.card,
            placeholder_text="PIN",
            show="●",
            width=340,
            height=50,
            font=("Segoe UI", 24),
            fg_color=COLOR_INPUT,
            text_color=COLOR_TEXT,
            border_color=COLOR_BORDER,
            border_width=2,
            corner_radius=4,
            justify="center",
        )
        self.entry.pack(pady=30, padx=70)
        self.entry.focus_set()

        self.btn_container = ctk.CTkFrame(self.card, fg_color="transparent")
        self.btn_container.pack(pady=(10, 60), padx=70, fill="x")

        self.unlock_btn = ctk.CTkButton(
            self.btn_container,
            text="OK",
            command=self.validate,
            fg_color=WIN_BLUE,
            hover_color=WIN_BLUE_HOVER,
            width=160,
            height=40,
            corner_radius=4,
            font=("Segoe UI Variable Text", 14, "bold"),
        )
        self.unlock_btn.pack(side="left", padx=(0, 10))

        self.cancel_btn = ctk.CTkButton(
            self.btn_container,
            text="Cancel",
            command=self.close_this_browser,
            fg_color=COLOR_CANCEL_BTN,
            text_color=COLOR_TEXT,
            hover_color=("#d5d5d5", "#3d3d3d"),
            width=160,
            height=40,
            corner_radius=4,
            font=("Segoe UI Variable Text", 14),
        )
        self.cancel_btn.pack(side="left")

        self.bind("<Return>", lambda e: self.validate())
        self.protocol("WM_DELETE_WINDOW", lambda: None)

    def validate(self):
        if self.entry.get() == SECRET_CODE:
            authorized_apps.add(self.app_name)
            self.destroy()
        else:
            self.entry.configure(border_color="#ff4b4b")
            self.entry.delete(0, "end")
            self.after(1000, lambda: self.entry.configure(border_color=COLOR_BORDER))

    def close_this_browser(self):
        """Close the browser gracefully, forcing only processes that remain."""
        target = self.app_name.lower()

        target_pids = set()
        for proc in psutil.process_iter(["pid", "name"]):
            try:
                if (proc.info.get("name") or "").lower() == target:
                    target_pids.add(proc.info["pid"])
            except (psutil.NoSuchProcess, psutil.AccessDenied):
                pass

        if target_pids:
            user32 = ctypes.windll.user32
            enum_callback = ctypes.WINFUNCTYPE(
                ctypes.c_bool, ctypes.c_void_p, ctypes.c_void_p
            )

            def request_window_close(hwnd, _):
                pid = ctypes.c_ulong()
                user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
                if pid.value in target_pids:
                    user32.PostMessageW(hwnd, 0x0010, 0, 0)  # WM_CLOSE
                return True

            user32.EnumWindows(enum_callback(request_window_close), 0)

        graceful_deadline = time.monotonic() + 4
        while time.monotonic() < graceful_deadline:
            if not any_process_named(target):
                break
            time.sleep(0.2)

        # Browsers may leave helper processes behind after their windows close.
        # Use a bounded fallback so Cancel cannot leave the lock screen stuck.
        force_deadline = time.monotonic() + 3
        clear_checks = 0
        while time.monotonic() < force_deadline and clear_checks < 2:
            matches = []
            for proc in psutil.process_iter(["name"]):
                try:
                    if (proc.info.get("name") or "").lower() == target:
                        matches.append(proc)
                        proc.kill()
                except (psutil.NoSuchProcess, psutil.AccessDenied):
                    pass

            if matches:
                clear_checks = 0
                psutil.wait_procs(matches, timeout=0.5)
            else:
                clear_checks += 1
                time.sleep(0.25)

        self.destroy()


# --- SYSTEM UTILITIES ---


def is_windows_locked():
    res = ctypes.windll.user32.GetForegroundWindow()
    return res == 0


def any_process_named(target):
    """Return whether a process with the given executable name is running."""
    for proc in psutil.process_iter(["name"]):
        try:
            if (proc.info.get("name") or "").lower() == target:
                return True
        except (psutil.NoSuchProcess, psutil.AccessDenied):
            pass
    return False


def get_running_targets():
    """Return each configured application at most once per process scan."""
    running_targets = set()
    for proc in psutil.process_iter(["name"]):
        try:
            name = (proc.info.get("name") or "").lower()
            if name in TARGET_APPS:
                running_targets.add(name)
        except (psutil.NoSuchProcess, psutil.AccessDenied):
            pass
    return running_targets


def ensure_single_instance():
    """Allow only one WinLock instance without terminating Python processes."""
    global instance_mutex
    kernel32 = ctypes.windll.kernel32
    kernel32.CreateMutexW.restype = ctypes.c_void_p
    instance_mutex = kernel32.CreateMutexW(None, False, r"Local\WinLockApp")
    if not instance_mutex:
        raise ctypes.WinError()
    if kernel32.GetLastError() == 183:  # ERROR_ALREADY_EXISTS
        sys.exit(0)


def add_to_startup():
    script_path = str(Path(sys.argv[0]).resolve())
    executable = Path(sys.executable)
    pythonw_candidate = executable.with_name("pythonw.exe")
    pythonw_exe = pythonw_candidate if pythonw_candidate.exists() else executable
    cmd = f'"{pythonw_exe}" "{script_path}"'
    try:
        key = reg.OpenKey(
            reg.HKEY_CURRENT_USER,
            r"Software\Microsoft\Windows\CurrentVersion\Run",
            0,
            reg.KEY_SET_VALUE,
        )
        reg.SetValueEx(key, "WinLockApp", 0, reg.REG_SZ, cmd)
        reg.CloseKey(key)
    except OSError as error:
        print(f"Unable to configure WinLock auto-start: {error}", file=sys.stderr)


def start_service():
    global authorized_apps
    ensure_single_instance()
    add_to_startup()

    while True:
        if is_windows_locked():
            authorized_apps.clear()

        # Browsers use multiple processes with the same executable name. Treat
        # each protected application as one target per scan.
        running_targets = get_running_targets()

        for app in running_targets:
            if app not in authorized_apps:
                lock_ui = AdaptiveSecurityLock(app)
                lock_ui.mainloop()

        for auth_app in list(authorized_apps):
            if auth_app not in running_targets:
                authorized_apps.remove(auth_app)

        time.sleep(1)


if __name__ == "__main__":
    start_service()

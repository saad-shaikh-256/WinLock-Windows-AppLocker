import psutil
import customtkinter as ctk
import time
import os
import sys
import winreg as reg
import ctypes

# --- CONFIGURATION ---
TARGET_APPS = ["msedge.exe", "chrome.exe", "brave.exe", "opera.exe"]
SECRET_CODE = "1234"  # Edit your passcode here
authorized_apps = set()

# --- DESIGN PALETTE (Windows 11 Light/Dark Mode) ---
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

        # Strict Security: Solid Fullscreen & Topmost
        self.attributes("-fullscreen", True)
        self.attributes("-topmost", True)
        self.configure(fg_color=COLOR_BG)

        # The Central Card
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

        # UI Elements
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
        self.protocol("WM_DELETE_WINDOW", lambda: None)  # Prevents closing via Alt+F4

    def validate(self):
        if self.entry.get() == SECRET_CODE:
            authorized_apps.add(self.app_name)
            self.destroy()
        else:
            self.entry.configure(border_color="#ff4b4b")
            self.entry.delete(0, "end")
            self.after(1000, lambda: self.entry.configure(border_color=COLOR_BORDER))

    def close_this_browser(self):
        """Shuts down the specific app that triggered the lock"""
        for proc in psutil.process_iter(["name"]):
            if proc.info["name"].lower() == self.app_name.lower():
                try:
                    proc.kill()
                except:
                    pass
        self.destroy()


def is_windows_locked():
    """Detects if Win+L was pressed"""
    res = ctypes.windll.user32.GetForegroundWindow()
    return res == 0


def kill_existing_instance():
    """Kills old versions of the script on reload"""
    current_pid = os.getpid()
    for proc in psutil.process_iter(["pid", "name", "cmdline"]):
        try:
            if "python" in proc.info["name"].lower() and any(
                "main.pyw" in cmd for cmd in proc.info["cmdline"]
            ):
                if proc.info["pid"] != current_pid:
                    proc.kill()
        except:
            pass


def add_to_startup():
    """Self-registers as a background startup service"""
    script_path = os.path.realpath(sys.argv[0])
    pythonw_exe = sys.executable.lower().replace("python.exe", "pythonw.exe")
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
    except:
        pass


def start_service():
    global authorized_apps
    kill_existing_instance()
    add_to_startup()

    while True:
        # Security: Re-lock everything if Windows was locked (Win+L)
        if is_windows_locked():
            authorized_apps.clear()

        # Get list of currently running target apps
        running_targets = []
        for proc in psutil.process_iter(["name"]):
            name = proc.info["name"].lower()
            if name in TARGET_APPS:
                running_targets.append(name)

        # Trigger lock for any unauthorized running apps
        for app in running_targets:
            if app not in authorized_apps:
                lock_ui = AdaptiveSecurityLock(app)
                lock_ui.mainloop()

        # Cleanup Guest List for closed apps
        for auth_app in list(authorized_apps):
            if auth_app not in running_targets:
                authorized_apps.remove(auth_app)

        time.sleep(1)


if __name__ == "__main__":
    start_service()

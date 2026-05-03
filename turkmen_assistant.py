import speech_recognition as sr
import pyttsx3
import subprocess
import webbrowser
import threading
import time
import sys
import os
import wave
import tempfile
import random
import tkinter as tk
from tkinter import scrolledtext
import numpy as np
import sounddevice as sd
from datetime import datetime

BG          = "#0d0f1a"   # main window background
PANEL       = "#141726"   # card / panel background
ACCENT      = "#4f8ef7"   # blue accent
ACCENT2     = "#7c5af5"   # purple accent
GREEN       = "#3ddc84"   # success / listening
YELLOW      = "#f7c948"   # processing
RED         = "#ff5c5c"   # error / shutdown
FG          = "#e8eaf0"   # main text
FG_DIM      = "#6b7280"   # dimmed text
FG_YOU      = "#a8c8ff"   # "you said" bubble colour
FG_BOT      = "#b3ffda"   # "assistant" bubble colour

FONT_TITLE  = ("Segoe UI", 18, "bold")
FONT_STATUS = ("Segoe UI", 13, "bold")
FONT_LOG    = ("Consolas", 11)
FONT_BTN    = ("Segoe UI", 11, "bold")
FONT_SMALL  = ("Segoe UI", 9)
FONT_CMD    = ("Segoe UI", 10)


# ════════════════════════════════════════════════════════════
#  AUDIO SETTINGS
# ════════════════════════════════════════════════════════════

SAMPLE_RATE = 16000
CHANNELS    = 1
RECORD_SECS = 6
DTYPE       = "int16"



SEARCH_FOLDERS = [
    os.path.join(os.path.expanduser("~"), "Music"),
    os.path.join(os.path.expanduser("~"), "Downloads"),
    os.path.join(os.path.expanduser("~"), "Desktop"),
    os.path.join(os.path.expanduser("~"), "Videos"),
    os.path.join(os.path.expanduser("~"), "Documents"),
    r"D:\\",
]
MUSIC_EXTENSIONS = (".mp3", ".wav", ".flac", ".aac", ".m4a", ".ogg", ".wma")


# ════════════════════════════════════════════════════════════
#  VOICE ASSISTANT  (all logic, no UI dependencies)
# ════════════════════════════════════════════════════════════

class VoiceAssistant:
    def __init__(self, ui_callback):
        """
        ui_callback(event, data) is called to push updates to the UI.
        Events: "status", "log_you", "log_bot", "log_sys", "pulse", "stop_pulse"
        """
        self.cb       = ui_callback
        self.running  = False
        self.engine   = self._init_tts()

    # ── TTS ──────────────────────────────────────────────────
    def _init_tts(self):
        engine = pyttsx3.init()
        for v in engine.getProperty("voices"):
            if "female" in v.name.lower() or "zira" in v.name.lower():
                engine.setProperty("voice", v.id)
                break
        engine.setProperty("rate", 160)
        engine.setProperty("volume", 1.0)
        return engine

    def speak(self, text: str):
        self.cb("status",  ("SPEAKING", ACCENT2))
        self.cb("log_bot", text)
        self.engine.say(text)
        self.engine.runAndWait()

    # ── LISTEN ───────────────────────────────────────────────
    def listen(self) -> str:
        recognizer = sr.Recognizer()
        self.cb("status",  ("LISTENING…", GREEN))
        self.cb("pulse",   None)
        self.cb("log_sys", f"Recording for {RECORD_SECS}s…")

        try:
            audio_array = sd.rec(
                frames     = int(RECORD_SECS * SAMPLE_RATE),
                samplerate = SAMPLE_RATE,
                channels   = CHANNELS,
                dtype      = DTYPE,
                blocking   = True,
            )
        except sd.PortAudioError as e:
            self.cb("stop_pulse", None)
            self.cb("status", ("MIC ERROR", RED))
            self.cb("log_sys", f"Microphone error: {e}")
            self.speak("Mikrofon tapylmady. Barlaň.")
            return ""

        self.cb("stop_pulse", None)
        self.cb("status", ("PROCESSING…", YELLOW))

        tmp_path = None
        try:
            with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as tmp:
                tmp_path = tmp.name
            with wave.open(tmp_path, "wb") as wf:
                wf.setnchannels(CHANNELS)
                wf.setsampwidth(2)
                wf.setframerate(SAMPLE_RATE)
                wf.writeframes(audio_array.tobytes())
            with sr.AudioFile(tmp_path) as source:
                audio_data = recognizer.record(source)
        finally:
            if tmp_path and os.path.exists(tmp_path):
                os.unlink(tmp_path)

        try:
            text = recognizer.recognize_google(audio_data, language="en-US")
            text = text.lower().strip()
            self.cb("log_you", text)
            return text
        except sr.UnknownValueError:
            self.cb("log_sys", "Could not understand audio.")
            self.speak("Düşünmedim täzeden gaýtalaň !")
            return ""
        except sr.RequestError as e:
            self.cb("log_sys", f"Google API error: {e}")
            self.speak("Internet bağlantysyny barlaň.")
            return ""

    # ── HELPERS ──────────────────────────────────────────────
    @staticmethod
    def has(text, keywords):
        return any(k in text for k in keywords)

    def _open_chrome(self, url=None):
        paths = [
            r"C:\Program Files\Google\Chrome\Application\chrome.exe",
            r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
        ]
        for p in paths:
            if os.path.exists(p):
                cmd = [p, url] if url else [p]
                subprocess.Popen(cmd)
                return True
        if url:
            webbrowser.open(url)
        else:
            webbrowser.open("https://www.google.com")
        return False

    def _find_music(self):
        found = []
        for folder in SEARCH_FOLDERS:
            if not os.path.isdir(folder):
                continue
            self.cb("log_sys", f"Scanning: {folder}")
            for root, dirs, files in os.walk(folder):
                dirs[:] = [d for d in dirs if not d.startswith(".")]
                for f in files:
                    if f.lower().endswith(MUSIC_EXTENSIONS):
                        found.append(os.path.join(root, f))
        return found

    # ── COMMAND HANDLER ──────────────────────────────────────
    def execute(self, text: str) -> bool:
        """Returns True if the assistant should stop."""
        has = self.has   # shortcut

        # SALAM
        if has(text, ["salam", "salaam", "hello", "hi", "hey"]):
            self.speak("Salam! Name komek edýäň?")
            return False

        # CHROME
        if has(text, ["chrome", "hrom", "krom", "google", "gogle"]):
            self.cb("log_sys", "Opening Google Chrome…")
            self.speak("Google Chrome açylýar...")
            self._open_chrome()
            return False

        # YOUTUBE
        if has(text, ["youtube", "you tube", "utube"]):
            self.cb("log_sys", "Opening YouTube…")
            self.speak("YouTube açylýar...")
            webbrowser.open("https://www.youtube.com")
            return False

        # CAMERA
        if has(text, ["kamera", "camera", "cam", "webcam",'panera','donuts','palmer','kamera','ranch']):
            self.cb("log_sys", "Opening Camera…")
            self.speak("Kamera açylýar...")
            os.system("start microsoft.windows.camera:")
            return False

        # MUSIC (random from PC)
        if has(text, ["saz", "music", "myzyk","itom","aydym",'items','saz',"i'd much",'buy the match',"match"]): 
            self.speak("Saz gözleýärin...")
            files = self._find_music()
            if not files:
                self.cb("log_sys", "No music files found.")
                self.speak("Hiç saz faýly tapylmady.")
            else:
                chosen = random.choice(files)
                self.cb("log_sys", f"Playing: {os.path.basename(chosen)}")
                self.speak("Açylýar!")
                os.startfile(chosen)
            return False

        # SHUTDOWN
        if has(text, ["yap", "ýap", "shut down", "shutdown"]):
            self.speak("Kompýuter öçürilýär. Hoş!")
            self.cb("status", ("SHUTTING DOWN", RED))
            time.sleep(2)
            os.system("shutdown /s /t 10")
            return True

        # GOODBYE
        if has(text, ["sag bol", "sagbol", "goodbye", "bye", "exit", "quit","how old",'power']):
            self.speak("Sag boluň! Görüşýänçäk!")
            return True

        # UNKNOWN
        if text:
            self.cb("log_sys", f"Unknown command: {text}")
            self.speak("Bagyşlaň men bu kamandany bilemok !.")
        return False

    # ── MAIN LOOP (runs in background thread) ────────────────
    def run(self):
        self.running = True
        self.speak("Salam! Name komek edip bilern?")
        while self.running:
            try:
                self.cb("status", ("READY", ACCENT))
                command = self.listen()
                if command and self.running:
                    should_stop = self.execute(command)
                    if should_stop:
                        self.running = False
                        break
                time.sleep(0.3)
            except Exception as e:
                self.cb("log_sys", f"Error: {e}")
                time.sleep(1)
        self.cb("status", ("STOPPED", RED))

    def stop(self):
        self.running = False




class AssistantUI:
    def __init__(self, root: tk.Tk):
        self.root        = root
        self.assistant   = None
        self.thread      = None
        self._pulse_job  = None
        self._pulse_on   = False

        self._build_window()
        self._build_header()
        self._build_orb()
        self._build_log()
        self._build_commands_panel()
        self._build_footer()

        # Start the assistant automatically
        self.root.after(500, self._start)

    # ── WINDOW SETUP ─────────────────────────────────────────
    def _build_window(self):
        self.root.title("Türkmen Ses Kömekçisi")
        self.root.geometry("780x700")
        self.root.minsize(680, 580)
        self.root.configure(bg=BG)
        self.root.resizable(True, True)
        # Center on screen
        self.root.update_idletasks()
        w = self.root.winfo_width()
        h = self.root.winfo_height()
        x = (self.root.winfo_screenwidth()  - w) // 2
        y = (self.root.winfo_screenheight() - h) // 2
        self.root.geometry(f"+{x}+{y}")

    # ── HEADER ───────────────────────────────────────────────
    def _build_header(self):
        hdr = tk.Frame(self.root, bg=PANEL, pady=14)
        hdr.pack(fill="x")

        tk.Label(hdr, text="🎙  Türkmen Ses Kömekçisi",
                 font=FONT_TITLE, bg=PANEL, fg=FG).pack(side="left", padx=20)

        self.btn_toggle = tk.Button(
            hdr, text="⏹  Stop", font=FONT_BTN,
            bg=RED, fg="white", activebackground="#cc4444",
            relief="flat", padx=14, pady=6, cursor="hand2",
            command=self._toggle
        )
        self.btn_toggle.pack(side="right", padx=20)

        # Clock label
        self.lbl_clock = tk.Label(hdr, font=FONT_SMALL, bg=PANEL, fg=FG_DIM)
        self.lbl_clock.pack(side="right", padx=10)
        self._tick_clock()

    def _tick_clock(self):
        self.lbl_clock.config(text=datetime.now().strftime("%H:%M:%S"))
        self.root.after(1000, self._tick_clock)

    # ── ORB (animated mic circle) ────────────────────────────
    def _build_orb(self):
        frame = tk.Frame(self.root, bg=BG, pady=10)
        frame.pack(fill="x")

        self.canvas = tk.Canvas(frame, width=160, height=160,
                                bg=BG, highlightthickness=0)
        self.canvas.pack()

        # Outer glow rings
        self.ring3 = self.canvas.create_oval(10, 10, 150, 150,
                                              outline=ACCENT, width=1)
        self.ring2 = self.canvas.create_oval(20, 20, 140, 140,
                                              outline=ACCENT, width=2)
        # Main circle
        self.orb   = self.canvas.create_oval(30, 30, 130, 130,
                                              fill=PANEL, outline=ACCENT, width=3)
        # Mic icon (text)
        self.mic_txt = self.canvas.create_text(80, 80, text="🎙",
                                               font=("Segoe UI Emoji", 36))
        # Status label under orb
        self.lbl_status = tk.Label(frame, text="STARTING…",
                                   font=FONT_STATUS, bg=BG, fg=ACCENT)
        self.lbl_status.pack(pady=(4, 0))

    # ── LOG PANEL ────────────────────────────────────────────
    def _build_log(self):
        outer = tk.Frame(self.root, bg=BG, padx=16)
        outer.pack(fill="both", expand=True, pady=(6, 0))

        tk.Label(outer, text="Conversation Log",
                 font=FONT_SMALL, bg=BG, fg=FG_DIM).pack(anchor="w")

        self.log = scrolledtext.ScrolledText(
            outer, bg=PANEL, fg=FG, font=FONT_LOG,
            relief="flat", wrap="word",
            insertbackground=FG, bd=0,
            padx=10, pady=10,
            state="disabled",
        )
        self.log.pack(fill="both", expand=True)

        # Tag colours for different message types
        self.log.tag_config("you",    foreground=FG_YOU)
        self.log.tag_config("bot",    foreground=FG_BOT)
        self.log.tag_config("system", foreground=FG_DIM)
        self.log.tag_config("time",   foreground="#444c60")

    # ── COMMANDS REFERENCE PANEL ─────────────────────────────
    def _build_commands_panel(self):
        outer = tk.Frame(self.root, bg=BG, padx=16)
        outer.pack(fill="x", pady=6)

        tk.Label(outer, text="Voice Commands",
                 font=FONT_SMALL, bg=BG, fg=FG_DIM).pack(anchor="w")

        grid_frame = tk.Frame(outer, bg=PANEL, pady=8)
        grid_frame.pack(fill="x")

        commands = [
            ("salam",             "Greeting"),
            ("chrome aç",         "Open Chrome"),
            ("youtube aç",        "Open YouTube"),
            ("aydym aç",          "Open Aydym.com"),
            ("saz çal",           "Play random music"),
            ("kamera aç",         "Open Camera"),
            ("ýap",               "Shut down PC"),
            ("sag bol",           "Exit assistant"),
        ]
        cols = 4
        for i, (cmd, desc) in enumerate(commands):
            col = (i % cols) * 2
            row = i // cols

            tk.Label(grid_frame, text=cmd, font=("Consolas", 10, "bold"),
                     bg=PANEL, fg=ACCENT, padx=8, pady=4).grid(
                row=row, column=col, sticky="w", padx=(10, 2), pady=2)

            tk.Label(grid_frame, text=desc, font=FONT_CMD,
                     bg=PANEL, fg=FG_DIM, padx=4).grid(
                row=row, column=col+1, sticky="w", pady=2)

    # ── FOOTER ───────────────────────────────────────────────
    def _build_footer(self):
        ft = tk.Frame(self.root, bg=PANEL, pady=6)
        ft.pack(fill="x", side="bottom")
        tk.Label(ft, text="Python • tkinter • sounddevice • pyttsx3 • Google SR",
                 font=FONT_SMALL, bg=PANEL, fg=FG_DIM).pack()

    # ── LOG HELPERS ──────────────────────────────────────────
    def _append_log(self, prefix, text, tag):
        ts = datetime.now().strftime("%H:%M:%S")
        self.log.config(state="normal")
        self.log.insert("end", f"[{ts}] ", "time")
        self.log.insert("end", f"{prefix} {text}\n", tag)
        self.log.config(state="disabled")
        self.log.see("end")

    # ── ORB PULSE ANIMATION ──────────────────────────────────
    def _start_pulse(self):
        self._pulse_on = True
        self._pulse_step(0)

    def _pulse_step(self, step):
        if not self._pulse_on:
            # Reset rings to default
            self.canvas.itemconfig(self.ring2, outline=ACCENT, width=2)
            self.canvas.itemconfig(self.ring3, outline=ACCENT, width=1)
            self.canvas.itemconfig(self.orb,   outline=ACCENT, fill=PANEL)
            return
        # Oscillate between bright and dim
        alpha = (step % 20) / 20.0
        bright = GREEN if alpha < 0.5 else ACCENT
        self.canvas.itemconfig(self.orb,   outline=GREEN, fill="#1a2e20")
        self.canvas.itemconfig(self.ring2, outline=GREEN,
                               width=int(2 + 4 * abs(alpha - 0.5) * 2))
        self.canvas.itemconfig(self.ring3, outline=GREEN, width=1)
        self._pulse_job = self.root.after(80, self._pulse_step, step + 1)

    def _stop_pulse(self):
        self._pulse_on = False
        if self._pulse_job:
            self.root.after_cancel(self._pulse_job)
            self._pulse_job = None

    # ── UI CALLBACK (called from assistant thread) ────────────
    def ui_callback(self, event, data):
        """Thread-safe bridge from assistant → UI."""
        self.root.after(0, self._handle_event, event, data)

    def _handle_event(self, event, data):
        if event == "status":
            label, colour = data
            self.lbl_status.config(text=label, fg=colour)
            self.canvas.itemconfig(self.orb, outline=colour)
        elif event == "log_you":
            self._append_log("🧑 Sen:", data, "Sen")
        elif event == "log_bot":
            self._append_log("🤖 Bot:", data, "bot")
        elif event == "log_sys":
            self._append_log("⚙️ ", data, "system")
        elif event == "pulse":
            self._start_pulse()
        elif event == "stop_pulse":
            self._stop_pulse()

    # ── START / STOP ─────────────────────────────────────────
    def _start(self):
        self.assistant = VoiceAssistant(self.ui_callback)
        self.thread    = threading.Thread(target=self.assistant.run,
                                          daemon=True)
        self.thread.start()
        self.btn_toggle.config(text="⏹  Dur", bg=RED)

    def _toggle(self):
        if self.assistant and self.assistant.running:
            self._stop()
        else:
            self._start()

    def _stop(self):
        if self.assistant:
            self.assistant.stop()
        self._stop_pulse()
        self.btn_toggle.config(text="▶  Başla", bg=GREEN, fg="#000")
        self.lbl_status.config(text="Duzuruldy", fg=RED)

    def on_close(self):
        self._stop()
        self.root.destroy()


# ════════════════════════════════════════════════════════════
#  ENTRY POINT
# ════════════════════════════════════════════════════════════

if __name__ == "__main__":
    root = tk.Tk()
    app  = AssistantUI(root)
    root.protocol("WM_DELETE_WINDOW", app.on_close)
    root.mainloop()

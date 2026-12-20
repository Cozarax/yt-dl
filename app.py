import customtkinter as ctk
from tkinter import filedialog
import subprocess
import threading
import shutil
import sys
import os
import re


# --- Chemins (fonctionne en script et en exe PyInstaller) ---
if getattr(sys, 'frozen', False):
    BASE_DIR = os.path.dirname(sys.executable)
else:
    BASE_DIR = os.path.dirname(os.path.abspath(__file__))

BIN_DIR    = os.path.join(BASE_DIR, "bin")
OUTPUT_DIR = os.path.join(BASE_DIR, "downloads")
TEMP_DIR   = os.path.join(BASE_DIR, "temp")
YTDLP_EXE  = os.path.join(BIN_DIR, "yt-dlp.exe")
FFMPEG_EXE = os.path.join(BIN_DIR, "ffmpeg.exe")
DENO_EXE   = os.path.join(BIN_DIR, "deno.exe")  # runtime JavaScript exigé par YouTube

FORMAT_VIDEO = "Vidéo MP4"
FORMAT_AUDIO = "Audio MP3"

# Choix proposés dans le menu « Cookies » -> nom du navigateur pour yt-dlp
COOKIE_NONE     = "Aucun"
COOKIE_FILE     = "Fichier cookies.txt…"
COOKIE_BROWSERS = {
    "Firefox": "firefox",
    "Chrome":  "chrome",
    "Edge":    "edge",
    "Brave":   "brave",
    "Opera":   "opera",
}

# Messages d'erreur yt-dlp reconnus -> conseil affiché à l'utilisateur
ERROR_HINTS = [
    ("Sign in to confirm your age",
     "Vidéo avec limite d'âge : choisis dans « Cookies » un navigateur où tu es connecté à YouTube, puis relance."),
    ("Sign in to confirm you",  # « ...you're not a bot »
     "YouTube demande une vérification : choisis dans « Cookies » un navigateur où tu es connecté à YouTube."),
    ("Could not copy Chrome cookie database",
     "Le navigateur bloque ses cookies : ferme-le complètement puis relance (ou utilise Firefox / un fichier cookies.txt)."),
    ("Failed to decrypt with DPAPI",
     "Chrome / Edge chiffrent leurs cookies et yt-dlp ne peut pas les lire : utilise Firefox ou un fichier cookies.txt."),
    ("cookies database",  # « could not find firefox cookies database in ... »
     "Navigateur introuvable sur ce PC : choisis-en un autre dans « Cookies »."),
]

# Regex pour extraire le pourcentage depuis les logs yt-dlp
# Exemple : [download]  23.3% of ~ 108.80MiB at 397.97KiB/s ETA 03:33
PROGRESS_RE = re.compile(r'\[download\]\s+(\d+\.?\d*)%')


def build_ytdlp_cmd(url, audio_only=False, cookie_args=()):
    """Construit la ligne de commande yt-dlp selon le format choisi."""
    if audio_only:
        format_args = [
            "-f", "bestaudio/best",
            "-x",
            "--audio-format", "mp3",
            "--audio-quality", "0",  # meilleure qualité VBR (~245 kb/s)
        ]
    else:
        format_args = [
            "-S", "res:1080,codec:avc,fps,br",
            "-f", "bv*[ext=mp4]+ba[ext=m4a]/bv*+ba/best",
            "--merge-output-format", "mp4",
            "--compat-options", "no-keep-subs",
            "--extractor-args", "vimeo:dash=0",
        ]

    cmd = [
        YTDLP_EXE,
        *format_args,
        # Chemin relatif dans -o, sinon yt-dlp ignore --paths (et le dossier temp)
        "-o", "%(title)s [%(id)s].%(ext)s",
        "--paths", f"home:{OUTPUT_DIR}",
        "--paths", f"temp:{TEMP_DIR}",
        "--embed-thumbnail",
        "--embed-metadata",
        "--ffmpeg-location", BIN_DIR,
        "--no-keep-fragments",
    ]
    if os.path.exists(DENO_EXE):
        cmd += ["--js-runtimes", f"deno:{DENO_EXE}"]
    cmd += [*cookie_args, url]
    return cmd


ctk.set_appearance_mode("dark")
ctk.set_default_color_theme("blue")


class App(ctk.CTk):
    def __init__(self):
        super().__init__()
        self.title("FetchUrl")
        self.geometry("700x600")
        self.minsize(600, 520)
        self.resizable(True, True)
        self._process = None    # process yt-dlp en cours
        self._cancelled = False  # flag pour distinguer annulation et erreur
        self._cookies_file = None  # chemin du cookies.txt choisi, le cas échéant
        self._hint = None          # conseil à afficher si le téléchargement échoue
        self._build_ui()
        self._check_binaries()
        self._update_ytdlp_at_startup()

    def _build_ui(self):
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(4, weight=1)

        # --- En-tête ---
        header = ctk.CTkFrame(self, fg_color="transparent")
        header.grid(row=0, column=0, padx=24, pady=(24, 0), sticky="ew")

        ctk.CTkLabel(header, text="FetchUrl", font=ctk.CTkFont(size=28, weight="bold")).pack(side="left")
        ctk.CTkLabel(
            header,
            text="YouTube · Vimeo · et plus",
            font=ctk.CTkFont(size=13),
            text_color="gray",
        ).pack(side="left", padx=(12, 0), pady=(6, 0))

        # --- Champ URL ---
        url_frame = ctk.CTkFrame(self, fg_color="transparent")
        url_frame.grid(row=1, column=0, padx=24, pady=(20, 0), sticky="ew")
        url_frame.grid_columnconfigure(0, weight=1)

        ctk.CTkLabel(url_frame, text="URL de la vidéo", font=ctk.CTkFont(size=13)).grid(
            row=0, column=0, columnspan=3, sticky="w", pady=(0, 6)
        )

        self.url_var = ctk.StringVar()
        self.url_entry = ctk.CTkEntry(
            url_frame,
            textvariable=self.url_var,
            placeholder_text="Colle le lien ici…",
            height=40,
            font=ctk.CTkFont(size=13),
        )
        self.url_entry.grid(row=1, column=0, sticky="ew", padx=(0, 10))
        self.url_entry.bind("<Return>", lambda _: self._start_download())

        self.btn_download = ctk.CTkButton(
            url_frame,
            text="Télécharger",
            height=40,
            width=140,
            font=ctk.CTkFont(size=13, weight="bold"),
            command=self._start_download,
        )
        self.btn_download.grid(row=1, column=1, padx=(0, 8))

        self.btn_cancel = ctk.CTkButton(
            url_frame,
            text="Annuler",
            height=40,
            width=100,
            font=ctk.CTkFont(size=13),
            fg_color="transparent",
            border_width=1,
            text_color=("gray60", "gray40"),
            border_color=("gray60", "gray40"),
            state="disabled",
            command=self._cancel_download,
        )
        self.btn_cancel.grid(row=1, column=2)

        # --- Options : format + cookies ---
        options_frame = ctk.CTkFrame(self, fg_color="transparent")
        options_frame.grid(row=2, column=0, padx=24, pady=(14, 0), sticky="ew")
        options_frame.grid_columnconfigure(2, weight=1)

        ctk.CTkLabel(options_frame, text="Format", font=ctk.CTkFont(size=13)).grid(
            row=0, column=0, padx=(0, 10)
        )
        self.format_selector = ctk.CTkSegmentedButton(
            options_frame,
            values=[FORMAT_VIDEO, FORMAT_AUDIO],
            height=32,
            font=ctk.CTkFont(size=13),
        )
        self.format_selector.set(FORMAT_VIDEO)
        self.format_selector.grid(row=0, column=1, sticky="w")

        ctk.CTkLabel(options_frame, text="Cookies", font=ctk.CTkFont(size=13)).grid(
            row=0, column=3, padx=(0, 10)
        )
        self.cookies_menu = ctk.CTkOptionMenu(
            options_frame,
            values=[COOKIE_NONE, *COOKIE_BROWSERS, COOKIE_FILE],
            height=32,
            width=170,
            dynamic_resizing=False,
            font=ctk.CTkFont(size=13),
            # Gris neutre : le bleu reste réservé à l'action principale
            fg_color=("gray75", "gray29"),
            button_color=("gray68", "gray24"),
            button_hover_color=("gray60", "gray20"),
            text_color=("gray10", "gray90"),
            command=self._on_cookies_selected,
        )
        self.cookies_menu.set(COOKIE_NONE)
        self.cookies_menu.grid(row=0, column=4)

        # --- Barre de progression ---
        progress_frame = ctk.CTkFrame(self, fg_color="transparent")
        progress_frame.grid(row=3, column=0, padx=24, pady=(16, 0), sticky="ew")
        progress_frame.grid_columnconfigure(0, weight=1)

        self.progress = ctk.CTkProgressBar(progress_frame, height=10)
        self.progress.grid(row=0, column=0, sticky="ew", padx=(0, 12))
        self.progress.set(0)

        self.pct_label = ctk.CTkLabel(
            progress_frame, text="", width=40, font=ctk.CTkFont(size=12), text_color="gray"
        )
        self.pct_label.grid(row=0, column=1)

        # --- Zone de log ---
        self.log = ctk.CTkTextbox(
            self,
            font=ctk.CTkFont(family="Consolas", size=11),
            wrap="word",
            state="disabled",
        )
        self.log.grid(row=4, column=0, padx=24, pady=(12, 0), sticky="nsew")

        # --- Barre de statut ---
        status_frame = ctk.CTkFrame(self, fg_color="transparent")
        status_frame.grid(row=5, column=0, padx=24, pady=(8, 16), sticky="ew")

        self.status_var = ctk.StringVar(value="Prêt.")
        ctk.CTkLabel(
            status_frame,
            textvariable=self.status_var,
            font=ctk.CTkFont(size=12),
            text_color="gray",
        ).pack(side="left")

        self.btn_open_folder = ctk.CTkButton(
            status_frame,
            text="Ouvrir le dossier",
            height=28,
            width=130,
            font=ctk.CTkFont(size=12),
            fg_color="transparent",
            border_width=1,
            command=self._open_downloads_folder,
        )
        # Le bouton est caché par défaut, il apparaît après un téléchargement réussi

    def _check_binaries(self):
        missing = []
        if not os.path.exists(YTDLP_EXE):
            missing.append("yt-dlp.exe introuvable dans bin/")
        if not os.path.exists(FFMPEG_EXE):
            missing.append("ffmpeg.exe introuvable dans bin/")
        for msg in missing:
            self._append_log(f"[ERREUR] {msg}\n")
        if missing:
            self.btn_download.configure(state="disabled")
            self.status_var.set("Binaires manquants — lance setup.bat d'abord.")
        elif not os.path.exists(DENO_EXE):
            # Pas bloquant (les autres sites marchent), mais YouTube en a besoin
            self._append_log(
                "[ATTENTION] deno.exe introuvable dans bin/ — YouTube risque d'échouer "
                "ou de manquer de formats. Relance setup.bat pour l'installer.\n"
            )

    def _update_ytdlp_at_startup(self):
        # Mise à jour silencieuse de yt-dlp au démarrage, en arrière-plan
        threading.Thread(target=self._run_ytdlp_update, daemon=True).start()

    def _run_ytdlp_update(self):
        try:
            subprocess.run(
                [YTDLP_EXE, "-U"],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                creationflags=subprocess.CREATE_NO_WINDOW,
            )
        except Exception:
            pass  # La mise à jour est optionnelle, on ne bloque pas l'app

    def _on_cookies_selected(self, choice):
        if choice != COOKIE_FILE:
            self._cookies_file = None
            return
        path = filedialog.askopenfilename(
            title="Choisir un fichier cookies.txt",
            filetypes=[("Fichier cookies", "*.txt"), ("Tous les fichiers", "*.*")],
        )
        if path:
            self._cookies_file = path
            self.cookies_menu.set(os.path.basename(path))
        else:
            self._cookies_file = None
            self.cookies_menu.set(COOKIE_NONE)

    def _cookie_args(self):
        choice = self.cookies_menu.get()
        if choice in COOKIE_BROWSERS:
            return ["--cookies-from-browser", COOKIE_BROWSERS[choice]]
        if self._cookies_file:
            return ["--cookies", self._cookies_file]
        return []

    def _set_inputs_enabled(self, enabled):
        state = "normal" if enabled else "disabled"
        self.url_entry.configure(state=state)
        self.format_selector.configure(state=state)
        self.cookies_menu.configure(state=state)

    def _append_log(self, text):
        self.log.configure(state="normal")
        self.log.insert("end", text)
        self.log.see("end")
        self.log.configure(state="disabled")

    def _start_download(self):
        url = self.url_var.get().strip()
        if not url:
            self.status_var.set("Colle une URL d'abord.")
            return

        self.btn_download.configure(state="disabled")
        self.btn_cancel.configure(state="normal")
        self.btn_open_folder.pack_forget()
        self._set_inputs_enabled(False)
        self._cancelled = False
        self._hint = None
        self.log.configure(state="normal")
        self.log.delete("1.0", "end")
        self.log.configure(state="disabled")
        self.progress.set(0)
        self.progress.configure(mode="indeterminate")
        self.progress.start()
        self.pct_label.configure(text="")
        self.status_var.set("Téléchargement en cours…")

        cmd = build_ytdlp_cmd(
            url,
            audio_only=self.format_selector.get() == FORMAT_AUDIO,
            cookie_args=self._cookie_args(),
        )
        threading.Thread(target=self._run_download, args=(cmd,), daemon=True).start()

    def _cancel_download(self):
        self._cancelled = True
        if self._process and self._process.poll() is None:
            # taskkill /F /T tue le process et tous ses enfants (ffmpeg inclus)
            subprocess.run(
                ["taskkill", "/F", "/T", "/PID", str(self._process.pid)],
                creationflags=subprocess.CREATE_NO_WINDOW,
                capture_output=True,
            )

    def _run_download(self, cmd):
        os.makedirs(OUTPUT_DIR, exist_ok=True)
        os.makedirs(TEMP_DIR, exist_ok=True)

        try:
            self._process = subprocess.Popen(
                cmd,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                encoding="utf-8",
                errors="replace",
                creationflags=subprocess.CREATE_NO_WINDOW,
            )

            determinate_started = False

            for line in self._process.stdout:
                self.after(0, self._append_log, line)

                if self._hint is None:
                    for pattern, hint in ERROR_HINTS:
                        if pattern in line:
                            self._hint = hint
                            break

                match = PROGRESS_RE.search(line)
                if match:
                    percent = float(match.group(1))
                    if not determinate_started:
                        self.after(0, self._switch_to_determinate)
                        determinate_started = True
                    self.after(0, self._update_progress, percent)

            self._process.wait()
            success = self._process.returncode == 0

        except Exception as exc:
            self.after(0, self._append_log, f"[ERREUR] {exc}\n")
            success = False

        self._process = None
        self.after(0, self._on_done, success)

    def _switch_to_determinate(self):
        self.progress.stop()
        self.progress.configure(mode="determinate")

    def _update_progress(self, percent):
        self.progress.set(percent / 100)
        self.pct_label.configure(text=f"{int(percent)}%")

    def _open_downloads_folder(self):
        os.startfile(OUTPUT_DIR)

    def _on_done(self, success):
        self.progress.stop()
        self.progress.configure(mode="determinate")  # sinon la barre reste figée en mode animé
        self.btn_download.configure(state="normal")
        self.btn_cancel.configure(state="disabled")
        self._set_inputs_enabled(True)

        if self._cancelled:
            self.progress.set(0)
            self.pct_label.configure(text="")
            self.status_var.set("Téléchargement annulé.")
            shutil.rmtree(TEMP_DIR, ignore_errors=True)
            return

        if success:
            self.progress.set(1)
            self.pct_label.configure(text="100%")
            self.url_var.set("")
            self.status_var.set("Terminé !")
            self._append_log(f"\n--- Terminé. Fichier dans : {OUTPUT_DIR} ---\n")
            self.btn_open_folder.pack(side="right")
            shutil.rmtree(TEMP_DIR, ignore_errors=True)
        else:
            self.progress.set(0)
            self.pct_label.configure(text="")
            if self._hint:
                self._append_log(f"\n>>> {self._hint}\n")
                self.status_var.set("Échec — voir le conseil en bas du log.")
            else:
                self.status_var.set("Échec — voir le log ci-dessus.")


if __name__ == "__main__":
    app = App()
    app.mainloop()

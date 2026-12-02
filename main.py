import os
import threading

from kivy.app import App
from kivy.clock import Clock
from kivy.lang import Builder
from kivy.utils import platform

KV = """
BoxLayout:
    orientation: 'vertical'
    padding: dp(16)
    spacing: dp(12)

    Label:
        text: 'Téléchargeur de vidéos'
        font_size: '22sp'
        size_hint_y: None
        height: dp(50)

    TextInput:
        id: url
        hint_text: 'Colle le lien de la vidéo ici'
        multiline: False
        size_hint_y: None
        height: dp(48)

    Button:
        id: btn
        text: 'Télécharger'
        size_hint_y: None
        height: dp(52)
        on_release: app.start_download(url.text)

    ProgressBar:
        id: bar
        max: 100
        value: 0
        size_hint_y: None
        height: dp(20)

    Label:
        id: status
        text: 'Prêt.'
        text_size: self.width, None
        halign: 'center'
        valign: 'top'
"""


def get_download_dir():
    if platform == "android":
        from jnius import autoclass

        activity = autoclass("org.kivy.android.PythonActivity").mActivity
        base = activity.getExternalFilesDir(None).getAbsolutePath()
        path = os.path.join(base, "Download")
    else:
        path = os.path.join(os.path.expanduser("~"), "Downloads")
    os.makedirs(path, exist_ok=True)
    return path


class VideoDLApp(App):
    def build(self):
        self.title = "Video Downloader"
        self.root_widget = Builder.load_string(KV)
        return self.root_widget

    def on_start(self):
        if platform == "android":
            try:
                from android.permissions import Permission, request_permissions

                request_permissions(
                    [Permission.INTERNET,
                     Permission.WRITE_EXTERNAL_STORAGE,
                     Permission.READ_EXTERNAL_STORAGE]
                )
            except Exception:
                pass

    # ---------- UI helpers (thread-safe) ----------
    def set_status(self, text):
        Clock.schedule_once(lambda dt: setattr(self.root_widget.ids.status, "text", text))

    def set_progress(self, value):
        Clock.schedule_once(lambda dt: setattr(self.root_widget.ids.bar, "value", value))

    def set_busy(self, busy):
        Clock.schedule_once(lambda dt: setattr(self.root_widget.ids.btn, "disabled", busy))

    # ---------- Téléchargement ----------
    def start_download(self, url):
        url = url.strip()
        if not url.startswith(("http://", "https://")):
            self.set_status("Lien invalide.")
            return
        self.set_busy(True)
        self.set_progress(0)
        self.set_status("Démarrage...")
        threading.Thread(target=self._download, args=(url,), daemon=True).start()

    def _hook(self, d):
        if d["status"] == "downloading":
            total = d.get("total_bytes") or d.get("total_bytes_estimate") or 0
            done = d.get("downloaded_bytes", 0)
            if total:
                pct = done * 100 / total
                self.set_progress(pct)
                self.set_status(f"Téléchargement : {pct:.0f} %")
        elif d["status"] == "finished":
            self.set_progress(100)
            self.set_status("Finalisation...")

    def _download(self, url):
        try:
            import certifi
            os.environ.setdefault("SSL_CERT_FILE", certifi.where())
            from yt_dlp import YoutubeDL

            folder = get_download_dir()
            opts = {
                # un seul fichier (pas de fusion, ffmpeg n'est pas dispo sur Android)
                "format": "best[ext=mp4]/best",
                "outtmpl": os.path.join(folder, "%(title).80s.%(ext)s"),
                "restrictfilenames": True,
                "noplaylist": True,
                "quiet": True,
                "no_warnings": True,
                "progress_hooks": [self._hook],
            }
            with YoutubeDL(opts) as ydl:
                ydl.download([url])
            self.set_status(f"Terminé !\nEnregistré dans :\n{folder}")
        except Exception as e:
            self.set_status(f"Erreur : {str(e)[:200]}")
        finally:
            self.set_busy(False)


if __name__ == "__main__":
    VideoDLApp().run()

import os
import sys
import subprocess
import time
import webbrowser
import tkinter as tk
from tkinter import messagebox

class LauncherApp:
    def __init__(self, root):
        self.root = root
        self.root.title("MoneyPrinterTurbo Desktop")
        self.root.geometry("400x200")
        self.root.resizable(False, False)
        
        # Center the window on screen
        window_width = 400
        window_height = 200
        screen_width = self.root.winfo_screenwidth()
        screen_height = self.root.winfo_screenheight()
        position_top = int(screen_height/2 - window_height/2)
        position_right = int(screen_width/2 - window_width/2)
        self.root.geometry(f"{window_width}x{window_height}+{position_right}+{position_top}")
        
        if getattr(sys, 'frozen', False):
            self.project_dir = os.path.dirname(sys.executable)
        else:
            self.project_dir = os.path.dirname(os.path.realpath(__file__))
        self.venv_python = os.path.join(self.project_dir, ".venv", "Scripts", "python.exe")
        self.streamlit_script = os.path.join(self.project_dir, "webui", "Main.py")
        self.process = None

        # Build UI elements
        self.label = tk.Label(
            root, 
            text="MoneyPrinterTurbo Desktop", 
            font=("Arial", 16, "bold"), 
            fg="#1E88E5"
        )
        self.label.pack(pady=15)

        self.status_label = tk.Label(
            root, 
            text="Sunucu başlatılıyor...", 
            font=("Arial", 10, "italic"),
            fg="#FFA000"
        )
        self.status_label.pack(pady=5)

        self.btn_open = tk.Button(
            root, 
            text="Arayüzü Tarayıcıda Aç", 
            command=self.open_browser,
            width=22,
            state=tk.DISABLED,
            bg="#2196F3",
            fg="white",
            font=("Arial", 9, "bold")
        )
        self.btn_open.pack(pady=5)

        self.btn_stop = tk.Button(
            root, 
            text="Durdur ve Kapat", 
            command=self.stop_and_exit,
            width=22,
            bg="#F44336",
            fg="white",
            font=("Arial", 9, "bold")
        )
        self.btn_stop.pack(pady=5)

        # Start server
        self.root.after(100, self.start_server)

    def start_server(self):
        try:
            startupinfo = subprocess.STARTUPINFO()
            startupinfo.dwFlags |= subprocess.STARTF_USESHOWWINDOW
            startupinfo.wShowWindow = subprocess.SW_HIDE

            self.process = subprocess.Popen(
                [self.venv_python, "-m", "streamlit", "run", self.streamlit_script],
                cwd=self.project_dir,
                startupinfo=startupinfo,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                creationflags=subprocess.CREATE_NO_WINDOW
            )
            
            # Check server ready in 3 seconds
            self.root.after(3000, self.server_ready)
        except Exception as e:
            messagebox.showerror("Hata", f"Sunucu başlatılamadı:\n{str(e)}")
            self.root.destroy()

    def server_ready(self):
        self.status_label.config(text="Sunucu aktif ve arka planda çalışıyor. 🚀", fg="#4CAF50", font=("Arial", 10, "bold"))
        self.btn_open.config(state=tk.NORMAL)
        self.open_browser()

    def open_browser(self):
        webbrowser.open("http://localhost:8501")

    def stop_and_exit(self):
        if self.process:
            self.process.terminate()
            try:
                self.process.wait(timeout=3)
            except subprocess.TimeoutExpired:
                self.process.kill()
        self.root.destroy()

if __name__ == "__main__":
    root = tk.Tk()
    app = LauncherApp(root)
    
    # Handle window close button
    root.protocol("WM_DELETE_WINDOW", app.stop_and_exit)
    root.mainloop()

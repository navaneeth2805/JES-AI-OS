"""Optional Tk desktop launcher for the local web UI, not a native chat renderer."""
import subprocess
import sys
import webbrowser
from pathlib import Path

def main():
    import tkinter as tk
    from tkinter import messagebox
    root=tk.Tk();root.title('JES AI OS 1.3');root.geometry('420x235');root.resizable(False,False)
    child=None;status=tk.StringVar(value='Server not started by this launcher.')
    def start():
        nonlocal child
        if child is not None and child.poll() is None:return
        try:child=subprocess.Popen([sys.executable,'-m','uvicorn','app:app','--host','127.0.0.1','--port','8765'],cwd=Path(__file__).resolve().parent)
        except OSError as e:messagebox.showerror('Launch failed',str(e));return
        status.set('Starting server; check the console for errors.')
    def stop():
        nonlocal child
        if child is not None and child.poll() is None:
            child.terminate()
            try:child.wait(timeout=3)
            except subprocess.TimeoutExpired:child.kill();child.wait()
        child=None;status.set('Launcher-owned server stopped.')
    def close():stop();root.destroy()
    def check():
        if child is not None and child.poll() is not None:status.set('Server exited; check the console.')
        root.after(1000,check)
    tk.Label(root,text='JES Infinity',font=('Segoe UI',20,'bold')).pack(pady=12)
    tk.Label(root,textvariable=status,wraplength=380).pack()
    tk.Button(root,text='Start local personal server',command=start).pack(pady=4)
    tk.Button(root,text='Open chat in browser',command=lambda:webbrowser.open('http://127.0.0.1:8765')).pack(pady=4)
    tk.Button(root,text='Stop launcher-owned server',command=stop).pack(pady=4)
    root.protocol('WM_DELETE_WINDOW',close);check();root.mainloop()
if __name__=='__main__':main()

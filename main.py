from pathlib import Path
import subprocess,os
def main():
    root=Path(__file__).resolve().parent
    executable=root/'dist/win-unpacked/VideoNoteStudio.exe'
    if not executable.is_file():raise SystemExit('Сборка не найдена. См. README.md.')
    subprocess.Popen([str(executable)],cwd=root,creationflags=subprocess.CREATE_NO_WINDOW if os.name=='nt' else 0)
if __name__=='__main__':main()

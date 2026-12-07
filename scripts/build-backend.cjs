const { spawnSync } = require("node:child_process");
const path = require("node:path");
const root = path.resolve(__dirname, "..");
const python = path.join(root, ".build-env/Scripts/python.exe");
const result = spawnSync(
  python,
  [
    "-m",
    "PyInstaller",
    "--noconfirm",
    "--name",
    "videonote-backend",
    "--onedir",
    "--console",
    "--paths",
    root,
    "--distpath",
    path.join(root, "build/backend"),
    "--workpath",
    path.join(root, "build/pyinstaller"),
    "--specpath",
    path.join(root, "build"),
    "backend/worker.py",
  ],
  { cwd: root, stdio: "inherit", windowsHide: true },
);
if (result.error) throw result.error;
process.exitCode = result.status || 0;

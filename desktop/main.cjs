const {
  app,
  BrowserWindow,
  ipcMain,
  dialog,
  safeStorage,
  protocol,
  net,
} = require("electron");
const path = require("node:path"),
  fs = require("node:fs");
const { pathToFileURL } = require("node:url");
const { BackendBridge } = require("./backend-bridge.cjs");
protocol.registerSchemesAsPrivileged([
  {
    scheme: "media",
    privileges: {
      standard: true,
      secure: true,
      supportFetchAPI: true,
      stream: true,
    },
  },
]);
const isolated = process.argv.find((v) => v.startsWith("--profile-dir="));
if (isolated) app.setPath("userData", path.resolve(isolated.slice(14)));
const root = path.resolve(__dirname, ".."),
  renderer = path.join(root, "renderer/index.html");
let window,
  bridge,
  closing = false,
  prompt = false,
  confirming = false;
const previews = new Map();
function decorate(state) {
  const result = state.local.result;
  if (result) {
    const file = path.resolve(result.path),
      allowed = path.join(app.getPath("userData"), "preview") + path.sep;
    if (!file.startsWith(allowed))
      throw new Error("Недопустимый путь предпросмотра.");
    previews.clear();
    previews.set(result.id, file);
    result.url = "media://preview/" + result.id;
    delete result.path;
  }
  return {
    ...state,
    token_saved: fs.existsSync(path.join(app.getPath("userData"), "token.bin")),
  };
}
function backend() {
  if (!bridge)
    bridge = new BackendBridge({
      packaged: app.isPackaged,
      resources: process.resourcesPath,
      root,
      profile: app.getPath("userData"),
      onJob: (state) => {
        if (window && !window.isDestroyed())
          window.webContents.send("state:changed", decorate(state));
      },
      onError: (error) => window?.webContents.send("backend:error", error),
    });
  return bridge;
}
function register(channel, handler) {
  ipcMain.handle(channel, (event, ...args) => {
    if (
      event.sender !== window.webContents ||
      event.senderFrame?.url !== pathToFileURL(renderer).href
    )
      throw new Error("Недопустимый источник.");
    return handler(...args);
  });
}
function tokenPath() {
  return path.join(app.getPath("userData"), "token.bin");
}
function createWindow() {
  protocol.handle("media", (request) => {
    const url = new URL(request.url);
    const file =
      url.hostname === "preview" ? previews.get(url.pathname.slice(1)) : null;
    if (!file) return new Response("", { status: 404 });
    return net.fetch(pathToFileURL(file).href, { headers: request.headers });
  });
  window = new BrowserWindow({
    width: 1280,
    height: 900,
    minWidth: 920,
    minHeight: 680,
    title: "VideoNote Studio",
    icon: path.join(root, "assets/icon.ico"),
    backgroundColor: "#f5f5f7",
    webPreferences: {
      preload: path.join(__dirname, "preload.cjs"),
      sandbox: true,
      contextIsolation: true,
      nodeIntegration: false,
    },
  });
  window.setMenuBarVisibility(false);
  window.webContents.setWindowOpenHandler(() => ({ action: "deny" }));
  window.webContents.on("will-navigate", (event, url) => {
    if (url !== pathToFileURL(renderer).href) event.preventDefault();
  });
  register("bootstrap", async () =>
    decorate(await backend().request("bootstrap")),
  );
  register("snapshot", async () =>
    decorate(await backend().request("snapshot")),
  );
  register("configure", async (value) =>
    decorate(await backend().request("configure", value)),
  );
  register("select", async () => {
    const result = await dialog.showOpenDialog(window, {
      title: "Видео для локальной проверки",
      properties: ["openFile"],
      filters: [
        { name: "Видео", extensions: ["mp4", "mov", "mkv", "webm", "gif"] },
      ],
    });
    return result.canceled
      ? null
      : decorate(
          await backend().request("select", { path: result.filePaths[0] }),
        );
  });
  for (const method of ["convert", "cancel", "stop_bot"])
    register(method, async () => decorate(await backend().request(method)));
  register("export", async () => {
    const result = await dialog.showSaveDialog(window, {
      title: "Сохранить кружок",
      defaultPath: "video-note.mp4",
      filters: [{ name: "MP4", extensions: ["mp4"] }],
    });
    if (result.canceled) return false;
    return backend().request("export", { path: result.filePath });
  });
  register("token:save", async (token) => {
    const current = await backend().request("snapshot");
    if (["running", "connecting", "stopping"].includes(current.bot.status))
      throw new Error("Сначала остановите бота.");
    if (typeof token !== "string" || !/^\d{5,}:[A-Za-z0-9_-]{20,}$/.test(token))
      throw new Error("Проверьте формат токена BotFather.");
    if (!safeStorage.isEncryptionAvailable())
      throw new Error("Шифрование Windows недоступно. Токен не сохранён.");
    fs.mkdirSync(app.getPath("userData"), { recursive: true });
    const file = tokenPath(),
      temp = file + ".tmp";
    fs.writeFileSync(temp, safeStorage.encryptString(token));
    fs.renameSync(temp, file);
    return decorate(await backend().request("snapshot"));
  });
  register("token:delete", async () => {
    const state = await backend().request("snapshot");
    if (["running", "connecting", "stopping"].includes(state.bot.status))
      throw new Error("Сначала остановите бота.");
    fs.rmSync(tokenPath(), { force: true });
    return decorate(state);
  });
  register("bot:start", async () => {
    if (confirming) return null;
    confirming = true;
    try {
      const answer = await dialog.showMessageBox(window, {
        type: "question",
        buttons: ["Отмена", "Подключить бота"],
        defaultId: 0,
        cancelId: 0,
        message: "Подключиться к Telegram и обрабатывать входящие видео?",
        detail:
          "Бот будет скачивать входящие ролики и отправлять готовые кружки. Проверьте список разрешённых Telegram ID в настройках. При пустом списке доступ открыт всем пользователям бота.",
      });
      if (answer.response !== 1) return null;
      if (!fs.existsSync(tokenPath()))
        throw new Error("Сначала сохраните токен в настройках.");
      let token;
      try {
        token = safeStorage.decryptString(fs.readFileSync(tokenPath()));
      } catch {
        throw new Error("Не удалось расшифровать токен. Сохраните его заново.");
      }
      return decorate(await backend().request("start_bot", { token }));
    } finally {
      confirming = false;
    }
  });
  window.on("close", async (event) => {
    if (closing) return;
    event.preventDefault();
    if (prompt || confirming) return;
    prompt = true;
    try {
      if (bridge?.closed) {
        closing = true;
        window.close();
        return;
      }
      const state = await backend().request("snapshot");
      if (
        state.local.status === "running" ||
        ["running", "connecting", "stopping"].includes(state.bot.status)
      ) {
        const response = await dialog.showMessageBox(window, {
          type: "question",
          buttons: ["Продолжить работу", "Остановить работу"],
          defaultId: 0,
          cancelId: 0,
          message: "Приложение ещё работает.",
          detail:
            "Остановите бота и обработку, дождитесь завершения, затем повторите выход. Очередь Telegram при остановке очищается.",
        });
        if (response.response === 1) {
          await backend().request("cancel");
          await backend().request("stop_bot");
        }
        return;
      }
      if (bridge && !(await bridge.dispose()))
        throw new Error("Обработчик ещё завершается. Повторите выход позже.");
      closing = true;
      window.close();
    } catch (error) {
      dialog.showErrorBox("VideoNote Studio", error.message);
    } finally {
      prompt = false;
    }
  });
  window.loadFile(renderer);
}
if (!app.requestSingleInstanceLock()) app.quit();
else {
  app.whenReady().then(createWindow);
  app.on("second-instance", () => {
    window?.show();
    window?.focus();
  });
  app.on("before-quit", (event) => {
    if (bridge && !bridge.closed && !closing) {
      event.preventDefault();
      window?.close();
    }
  });
  app.on("window-all-closed", () => app.quit());
}

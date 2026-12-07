const { contextBridge, ipcRenderer } = require("electron");
contextBridge.exposeInMainWorld("studio", {
  request: (method, value) => {
    if (
      ![
        "bootstrap",
        "snapshot",
        "configure",
        "select",
        "convert",
        "cancel",
        "export",
        "stop_bot",
        "bot:start",
        "token:save",
        "token:delete",
      ].includes(method)
    )
      throw new Error("Недопустимая команда.");
    return ipcRenderer.invoke(method, value);
  },
  onState: (callback) => {
    const listener = (_, value) => callback(value);
    ipcRenderer.on("state:changed", listener);
    return () => ipcRenderer.removeListener("state:changed", listener);
  },
  onError: (callback) => {
    const listener = (_, value) => callback(value);
    ipcRenderer.on("backend:error", listener);
    return () => ipcRenderer.removeListener("backend:error", listener);
  },
});

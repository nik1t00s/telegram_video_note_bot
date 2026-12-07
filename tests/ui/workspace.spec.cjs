const { test, expect, _electron: electron } = require("@playwright/test");
const fs = require("node:fs"),
  path = require("node:path"),
  os = require("node:os"),
  { spawnSync } = require("node:child_process");
const root = path.resolve(__dirname, "../..");
let app, page, home;
const errors = [];
async function launch() {
  app = await electron.launch({
    executablePath: process.env.VIDEONOTE_EXE || require("electron"),
    args: [
      ...(process.env.VIDEONOTE_EXE ? [] : [root]),
      `--profile-dir=${path.join(home, "profile")}`,
    ],
    cwd: root,
  });
  page = await app.firstWindow();
  page.on("pageerror", (e) => errors.push(e.message));
  await expect(
    page.getByRole("heading", { name: "Всё внимание — в круг." }),
  ).toBeVisible();
  await app.evaluate(({ dialog }) => {
    global.selectedFile = null;
    global.exportFile = null;
    global.answer = 0;
    global.prompts = [];
    dialog.showOpenDialog = async () => ({
      canceled: !global.selectedFile,
      filePaths: global.selectedFile ? [global.selectedFile] : [],
    });
    dialog.showSaveDialog = async () => ({
      canceled: !global.exportFile,
      filePath: global.exportFile,
    });
    dialog.showMessageBox = async (_window, options) => {
      global.prompts.push(options);
      return { response: global.answer };
    };
  });
}
async function state() {
  return page.evaluate(() => window.studio.request("snapshot"));
}
async function close() {
  const exit = app.waitForEvent("close");
  await app.evaluate(({ BrowserWindow }) =>
    BrowserWindow.getAllWindows()[0].close(),
  );
  await exit;
}
test.describe.configure({ mode: "serial" });
test.beforeAll(async () => {
  home = fs.mkdtempSync(path.join(os.tmpdir(), "videonote-ui-"));
  const source = path.join(home, "own.mp4");
  const result = spawnSync(
    "ffmpeg",
    [
      "-v",
      "error",
      "-f",
      "lavfi",
      "-i",
      "testsrc2=size=320x180:rate=24:duration=2",
      "-f",
      "lavfi",
      "-i",
      "sine=frequency=440:duration=2",
      "-c:v",
      "libx264",
      "-c:a",
      "aac",
      "-pix_fmt",
      "yuv420p",
      "-shortest",
      source,
    ],
    { windowsHide: true },
  );
  if (result.status !== 0) throw new Error(String(result.stderr));
  await launch();
});
test.afterAll(async () => {
  if (app) {
    try {
      await close();
    } catch {
      await app.close();
    }
  }
  if (home) fs.rmSync(home, { recursive: true, force: true });
});
test("startup is offline and renderer isolated", async () => {
  expect((await state()).bot.status).toBe("stopped");
  await expect(
    page.getByRole("button", { name: "Запустить бота", exact: true }),
  ).toBeDisabled();
  expect(
    await page.evaluate(() => [typeof window.require, typeof window.process]),
  ).toEqual(["undefined", "undefined"]);
  expect(
    await page.locator(".brand img").evaluate((el) => el.naturalWidth),
  ).toBeGreaterThan(0);
});
test("select and convert real video, play preview, save MP4", async () => {
  await app.evaluate(
    (_, file) => (global.selectedFile = file),
    path.join(home, "own.mp4"),
  );
  await page.getByRole("button", { name: /Выберите видео для кружка/ }).click();
  await expect(page.getByText("own.mp4", { exact: true })).toBeVisible();
  await page
    .getByRole("button", { name: "Создать предпросмотр", exact: true })
    .click();
  await expect(
    page.getByRole("heading", { name: "Можно посмотреть поближе" }),
  ).toBeVisible({ timeout: 30000 });
  await expect
    .poll(() => page.locator("video").evaluate((el) => el.readyState))
    .toBeGreaterThan(0);
  const info = await page.locator("video").evaluate(async (el) => {
    el.muted = true;
    await el.play();
    return [el.videoWidth, el.videoHeight, el.duration];
  });
  expect(info[0]).toBe(640);
  expect(info[1]).toBe(640);
  expect(info[2]).toBeGreaterThan(1.8);
  await app.evaluate(
    (_, file) => (global.exportFile = file),
    path.join(home, "export.mp4"),
  );
  await page
    .getByRole("button", { name: "Сохранить MP4", exact: true })
    .click();
  expect(fs.statSync(path.join(home, "export.mp4")).size).toBeGreaterThan(0);
});
test("export does not overwrite existing file", async () => {
  const before = fs.readFileSync(path.join(home, "export.mp4"));
  await page
    .getByRole("button", { name: "Сохранить MP4", exact: true })
    .click();
  await expect(page.getByRole("alert")).toContainText("не перезаписываются");
  expect(fs.readFileSync(path.join(home, "export.mp4")).equals(before)).toBe(
    true,
  );
});
test("settings persist, token encrypted and bot start cancelled without network", async () => {
  await page.getByRole("button", { name: "Настройки", exact: true }).click();
  await page.getByLabel("Размер кадра").selectOption("320");
  await page.getByLabel("Максимальная длительность").selectOption("15");
  await page.getByLabel("Разрешённые Telegram ID").fill("123456789");
  await page
    .getByRole("button", { name: "Сохранить параметры", exact: true })
    .click();
  const fake = ["123456789", "A".repeat(37)].join(":");
  await page.getByLabel("Токен BotFather", { exact: true }).fill(fake);
  await page
    .getByRole("button", { name: "Сохранить токен", exact: true })
    .click();
  await expect(page.getByText("Токен сохранён", { exact: true })).toBeVisible();
  await expect(page.getByLabel("Токен BotFather", { exact: true })).toHaveValue(
    "",
  );
  expect(
    fs
      .readFileSync(path.join(home, "profile/token.bin"))
      .includes(Buffer.from(fake)),
  ).toBe(false);
  expect(JSON.stringify(await state())).not.toContain(fake);
  await page.getByRole("button", { name: "Мастерская", exact: true }).click();
  await page
    .getByRole("button", { name: "Запустить бота", exact: true })
    .click();
  expect((await state()).bot.status).toBe("stopped");
  expect((await app.evaluate(() => global.prompts)).at(-1).defaultId).toBe(0);
});
test("full restart retains settings/history/token and stays offline", async () => {
  await close();
  app = null;
  await launch();
  const value = await state();
  expect(value.settings.size).toBe(320);
  expect(value.settings.allowed_ids).toEqual([123456789]);
  expect(value.history.length).toBe(1);
  expect(value.token_saved).toBe(true);
  expect(value.bot.status).toBe("stopped");
  await page.getByRole("button", { name: "Настройки", exact: true }).click();
  await page
    .getByRole("button", { name: "Удалить сохранённый токен", exact: true })
    .click();
  expect(fs.existsSync(path.join(home, "profile/token.bin"))).toBe(false);
});
for (const [width, height, theme] of [
  [1400, 940, "light"],
  [1100, 760, "dark"],
  [940, 680, "light"],
])
  test(`layout ${width} ${theme}`, async () => {
    await app.evaluate(
      ({ BrowserWindow }, size) =>
        BrowserWindow.getAllWindows()[0].setContentSize(...size),
      [width, height],
    );
    await page.evaluate(
      (value) => localStorage.setItem("videonote-theme", value),
      theme,
    );
    await page.reload();
    await expect(page.locator("html")).toHaveAttribute("data-theme", theme);
    for (const name of ["Мастерская", "Настройки", "История"]) {
      await page.getByRole("button", { name, exact: true }).click();
      expect(
        await page.evaluate(
          () => document.documentElement.scrollWidth <= innerWidth + 1,
        ),
      ).toBe(true);
    }
    await page.getByRole("button", { name: "Мастерская", exact: true }).click();
    fs.mkdirSync(path.join(root, "docs/screenshots"), { recursive: true });
    await page.screenshot({
      path: path.join(root, `docs/screenshots/${width}-${theme}.png`),
    });
  });
test("zoom 150 percent and keyboard", async () => {
  await app.evaluate(({ BrowserWindow }) => {
    BrowserWindow.getAllWindows()[0].setContentSize(1400, 940);
    BrowserWindow.getAllWindows()[0].webContents.setZoomFactor(1.5);
  });
  await page.keyboard.press("Tab");
  expect(await page.evaluate(() => document.activeElement.tagName)).not.toBe(
    "BODY",
  );
  expect(errors).toEqual([]);
});
test("clean exit", async () => {
  await close();
  app = null;
});

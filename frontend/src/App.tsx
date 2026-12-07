import { useEffect, useState } from "react";
import {
  ArrowDownToLine,
  ArrowRight,
  CheckCircle2,
  CircleHelp,
  Clock3,
  Film,
  FolderOpen,
  History,
  KeyRound,
  LoaderCircle,
  LockKeyhole,
  Moon,
  Play,
  Power,
  Radio,
  Settings2,
  ShieldCheck,
  Square,
  Sun,
  Upload,
  Video,
  WifiOff,
} from "lucide-react";
import "./style.css";
type Settings = {
  duration: number;
  size: number;
  crf: number;
  allowed_ids: number[];
};
type Result = {
  id: string;
  url: string;
  name: string;
  duration: number;
  bytes: number;
  width: number;
  height: number;
  audio: boolean;
};
type State = {
  settings: Settings;
  token_saved: boolean;
  source: {
    name: string;
    duration: number;
    width: number;
    height: number;
    audio: boolean;
    bytes: number;
  } | null;
  local: {
    status: string;
    progress: number;
    result: Result | null;
    error?: string;
    warning?: string;
  };
  bot: {
    status: string;
    username: string | null;
    queued: number;
    completed: number;
    failed: number;
    stage: string;
    message?: string;
    error?: string;
  };
  history: { name: string; time: string; duration: number; bytes: number }[];
  error: string | null;
};
declare global {
  interface Window {
    studio: {
      request: (
        method: string,
        value?: unknown,
      ) => Promise<State | null | boolean>;
      onState: (callback: (value: State) => void) => () => void;
      onError: (callback: (error: string) => void) => () => void;
    };
  }
}
const size = (bytes: number) => `${(bytes / 1024 / 1024).toFixed(1)} МБ`;
const botStatus = (status: string) =>
  ({
    stopped: "Бот остановлен",
    connecting: "Подключение…",
    running: "Бот работает",
    stopping: "Останавливаем…",
    error: "Ошибка подключения",
  })[status] || status;
export default function App() {
  const [state, setState] = useState<State | null>(null),
    [tab, setTab] = useState("studio"),
    [error, setError] = useState(""),
    [busy, setBusy] = useState(false),
    [theme, setTheme] = useState(
      () => localStorage.getItem("videonote-theme") || "light",
    ),
    [token, setToken] = useState(""),
    [settings, setSettings] = useState<Settings>({
      duration: 60,
      size: 640,
      crf: 20,
      allowed_ids: [],
    }),
    [ids, setIds] = useState("");
  useEffect(() => {
    document.documentElement.dataset.theme = theme;
    localStorage.setItem("videonote-theme", theme);
  }, [theme]);
  useEffect(() => {
    const off = window.studio.onState(setState),
      offError = window.studio.onError(setError);
    window.studio
      .request("bootstrap")
      .then((value) => {
        const s = value as State;
        setState(s);
        setSettings(s.settings);
        setIds(s.settings.allowed_ids.join(", "));
      })
      .catch((e) => setError(e.message));
    return () => {
      off();
      offError();
    };
  }, []);
  async function perform(method: string, value?: unknown) {
    setBusy(true);
    setError("");
    try {
      const result = await window.studio.request(method, value);
      if (result && typeof result === "object") setState(result);
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  }
  const running = state?.local.status === "running",
    online = ["running", "connecting", "stopping"].includes(
      state?.bot.status || "",
    ),
    disabled = busy || running;
  const result = state?.local.result;
  return (
    <div className="app">
      <header className="header">
        <div className="brand">
          <img src="../assets/icon.png" alt="" />
          <div>
            <strong>
              VideoNote<span>Studio</span>
            </strong>
            <small>Маленький формат. Большое внимание.</small>
          </div>
        </div>
        <div className="header-right">
          <span
            className={`bot-indicator ${state?.bot.status === "running" ? "live" : ""}`}
          >
            <span />
            {botStatus(state?.bot.status || "stopped")}
          </span>
          <button
            className="icon-button"
            aria-label="Сменить тему"
            onClick={() => setTheme(theme === "light" ? "dark" : "light")}
          >
            {theme === "light" ? <Moon size={18} /> : <Sun size={18} />}
          </button>
        </div>
      </header>
      <div className="navigation">
        <nav className="segmented">
          {[
            { key: "studio", label: "Мастерская", icon: Video },
            { key: "settings", label: "Настройки", icon: Settings2 },
            { key: "history", label: "История", icon: History },
          ].map((item) => (
            <button
              key={item.key}
              className={tab === item.key ? "active" : ""}
              onClick={() => setTab(item.key)}
            >
              <item.icon size={16} />
              {item.label}
            </button>
          ))}
        </nav>
        <span>
          <LockKeyhole size={13} />
          Локальная обработка видео
        </span>
      </div>
      <main>
        {error && (
          <div className="notice error" role="alert">
            <CircleHelp size={18} />
            {error}
          </div>
        )}
        {state?.error && <div className="notice error">{state.error}</div>}
        {state?.bot.error && (
          <div className="notice error">{state.bot.error}</div>
        )}
        {!state ? (
          <section className="panel">
            <div className="empty">
              <LoaderCircle className="spin" />
              <h3>Подготавливаем мастерскую…</h3>
              <button
                className="secondary"
                onClick={() => perform("bootstrap")}
              >
                Повторить подключение
              </button>
            </div>
          </section>
        ) : (
          <>
            {tab === "studio" && (
              <>
                <div className="page-heading">
                  <div>
                    <div className="eyebrow">ВАШИ ВИДЕО, ЧУТЬ БЛИЖЕ</div>
                    <h1>Всё внимание — в круг.</h1>
                    <p>
                      Проверьте ролик локально или подключите бота к Telegram.
                    </p>
                  </div>
                  <span className="heading-symbol">
                    <Video size={35} strokeWidth={1.4} />
                  </span>
                </div>
                <section className="bot-banner">
                  <div
                    className={`bot-orb ${state.bot.status === "running" ? "active" : ""}`}
                  >
                    <Radio size={24} />
                  </div>
                  <div>
                    <h2>
                      {state.bot.username
                        ? "@" + state.bot.username
                        : "Ваш Telegram-бот"}
                    </h2>
                    <p>
                      {state.bot.status === "running"
                        ? state.bot.message || "Ожидаем входящие видео"
                        : "Подключение запускается только по вашей команде."}
                    </p>
                  </div>
                  <div className="bot-count">
                    <span>
                      В очереди<strong>{state.bot.queued}</strong>
                    </span>
                    <span>
                      Отправлено<strong>{state.bot.completed}</strong>
                    </span>
                    <span>
                      Ошибок<strong>{state.bot.failed}</strong>
                    </span>
                  </div>
                  {online ? (
                    <button
                      className="secondary"
                      disabled={busy || state.bot.status === "stopping"}
                      onClick={() => perform("stop_bot")}
                    >
                      <Square size={14} />
                      Остановить бота
                    </button>
                  ) : (
                    <button
                      className="primary"
                      disabled={busy || !state.token_saved}
                      onClick={() => perform("bot:start")}
                    >
                      <Power size={15} />
                      Запустить бота
                    </button>
                  )}
                </section>
                {!state.token_saved && (
                  <p className="connection-help">
                    <KeyRound size={13} />
                    Сначала сохраните токен в{" "}
                    <button
                      className="text-button"
                      onClick={() => setTab("settings")}
                    >
                      настройках
                    </button>
                    . Локальная проверка работает без него.
                  </p>
                )}
                <div className="studio-grid">
                  <section className="panel converter">
                    <div className="section-top">
                      <div>
                        <span className="section-number">01</span>
                        <h2>Проверка на своём видео</h2>
                      </div>
                      <span className="badge">
                        <WifiOff size={11} />
                        Без Telegram
                      </span>
                    </div>
                    <button
                      className={`upload-area ${state.source ? "chosen" : ""}`}
                      disabled={disabled}
                      onClick={() => perform("select")}
                    >
                      <span>
                        <Upload size={25} />
                      </span>
                      <strong>
                        {state.source?.name || "Выберите видео для кружка"}
                      </strong>
                      <small>
                        MP4, MOV, MKV, WEBM или GIF · локально до 2 ГБ
                      </small>
                      <em>
                        {state.source
                          ? "Нажмите, чтобы заменить файл"
                          : "Оригинал останется на месте"}
                      </em>
                    </button>
                    {state.source && (
                      <div className="source-meta">
                        <span>
                          {state.source.width} × {state.source.height}
                        </span>
                        <span>{state.source.duration.toFixed(1)} сек</span>
                        <span>{size(state.source.bytes)}</span>
                        <span>
                          {state.source.audio ? "Со звуком" : "Без звука"}
                        </span>
                      </div>
                    )}
                    <div className="recipe">
                      <span className="recipe-icon">
                        <Film size={19} />
                      </span>
                      <div>
                        <strong>Центр кадра, без чёрных полей</strong>
                        <p>
                          {state.settings.size} × {state.settings.size} · первые{" "}
                          {state.settings.duration} сек · MP4 / H.264
                        </p>
                      </div>
                      <button
                        className="text-button"
                        onClick={() => setTab("settings")}
                      >
                        Изменить
                      </button>
                    </div>
                    {running ? (
                      <div className="encode-progress" role="status">
                        <div>
                          <LoaderCircle className="spin" size={16} />
                          <strong>Готовим кружок</strong>
                          <span>{state.local.progress}%</span>
                        </div>
                        <progress max={100} value={state.local.progress} />
                        <button
                          className="text-button"
                          disabled={busy}
                          onClick={() => perform("cancel")}
                        >
                          Остановить обработку
                        </button>
                      </div>
                    ) : (
                      <div className="action-row">
                        <span>
                          <ShieldCheck size={14} />
                          Ничего не отправляется
                        </span>
                        <button
                          className="primary"
                          disabled={disabled || !state.source}
                          onClick={() => perform("convert")}
                        >
                          <Play size={15} />
                          Создать предпросмотр
                          <ArrowRight size={15} />
                        </button>
                      </div>
                    )}
                    {state.local.status === "error" && (
                      <div className="notice error" role="alert">
                        {state.local.error}
                      </div>
                    )}
                    {state.local.status === "cancelled" && (
                      <p className="helper">
                        Обработка остановлена. Предыдущий результат сохранён.
                      </p>
                    )}
                    {state.local.warning && (
                      <p className="helper">{state.local.warning}</p>
                    )}
                  </section>
                  <section className="panel preview">
                    <div className="eyebrow">ТАК БУДЕТ ВЫГЛЯДЕТЬ КРУЖОК</div>
                    <div className={`video-circle ${result ? "ready" : ""}`}>
                      {result ? (
                        <video
                          key={result.id}
                          src={result.url}
                          controls
                          loop
                          playsInline
                          preload="metadata"
                        />
                      ) : (
                        <div>
                          <Video size={48} strokeWidth={1.2} />
                          <span>
                            Ваше видео
                            <br />в центре внимания
                          </span>
                        </div>
                      )}
                    </div>
                    <h2>
                      {result
                        ? "Можно посмотреть поближе"
                        : "Сначала — пробный дубль"}
                    </h2>
                    <p>
                      {result
                        ? `${result.width} × ${result.height} · ${result.duration.toFixed(1)} сек · ${size(result.bytes)}`
                        : "Выберите ролик слева. Здесь появится готовое видео, обрезанное по центру."}
                    </p>
                    {result && (
                      <button
                        className="secondary"
                        disabled={disabled}
                        onClick={() => perform("export")}
                      >
                        <ArrowDownToLine size={16} />
                        Сохранить MP4
                      </button>
                    )}
                    <span className="preview-note">
                      Отправка кружком выполняется ботом в Telegram
                    </span>
                  </section>
                </div>
                <div className="notes-grid">
                  <div>
                    <Clock3 size={20} />
                    <h3>До 60 секунд</h3>
                    <p>
                      Длинные ролики обрезаются с начала до выбранной
                      длительности.
                    </p>
                  </div>
                  <div>
                    <ShieldCheck size={20} />
                    <h3>По одному, без суеты</h3>
                    <p>
                      Бот обрабатывает одно видео за раз. В очереди помещается
                      до 10 роликов.
                    </p>
                  </div>
                  <div>
                    <LockKeyhole size={20} />
                    <h3>Под вашим контролем</h3>
                    <p>
                      Разрешите доступ конкретным Telegram ID. Без списка бот
                      доступен всем.
                    </p>
                  </div>
                </div>
              </>
            )}
            {tab === "settings" && (
              <>
                <div className="page-heading">
                  <div>
                    <div className="eyebrow">ПОД ВАШ СЦЕНАРИЙ</div>
                    <h1>Настроить один раз.</h1>
                    <p>Токен, доступ к боту и аккуратные параметры видео.</p>
                  </div>
                  <span className="heading-symbol">
                    <Settings2 size={34} />
                  </span>
                </div>
                <div className="settings-grid">
                  <section className="panel">
                    <div className="section-top">
                      <div>
                        <KeyRound size={20} />
                        <h2>Подключение к Telegram</h2>
                      </div>
                      <span
                        className={`badge ${state.token_saved ? "safe" : ""}`}
                      >
                        {state.token_saved
                          ? "Токен сохранён"
                          : "Токен не задан"}
                      </span>
                    </div>
                    <label className="field">
                      Токен BotFather
                      <input
                        aria-label="Токен BotFather"
                        type="password"
                        autoComplete="off"
                        spellCheck={false}
                        value={token}
                        onChange={(e) => setToken(e.target.value)}
                        placeholder="Вставьте токен, выданный BotFather"
                        disabled={online}
                      />
                    </label>
                    <p className="helper">
                      Сохраняется в зашифрованном виде средствами Windows.
                      Сохранённое значение не возвращается в интерфейс.
                    </p>
                    <div className="button-group">
                      <button
                        className="primary"
                        disabled={busy || online || !token.trim()}
                        onClick={async () => {
                          await perform("token:save", token.trim());
                          setToken("");
                        }}
                      >
                        <KeyRound size={15} />
                        Сохранить токен
                      </button>
                      <button
                        className="secondary"
                        disabled={busy || online || !state.token_saved}
                        onClick={() => perform("token:delete")}
                      >
                        Удалить сохранённый токен
                      </button>
                    </div>
                    <div className="notice">
                      <CircleHelp size={17} />
                      <span>
                        Существующий .env сохранён. Для панели введите токен
                        вручную; автоматического чтения или запуска старого бота
                        нет.
                      </span>
                    </div>
                  </section>
                  <section className="panel">
                    <div className="section-top">
                      <div>
                        <Settings2 size={20} />
                        <h2>Видео и доступ</h2>
                      </div>
                    </div>
                    <div className="fields">
                      <label className="field">
                        Максимальная длительность
                        <select
                          aria-label="Максимальная длительность"
                          value={settings.duration}
                          disabled={disabled || online}
                          onChange={(e) =>
                            setSettings({
                              ...settings,
                              duration: Number(e.target.value),
                            })
                          }
                        >
                          {[15, 30, 45, 60].map((n) => (
                            <option key={n} value={n}>
                              {n} секунд
                            </option>
                          ))}
                        </select>
                      </label>
                      <label className="field">
                        Размер кадра
                        <select
                          aria-label="Размер кадра"
                          value={settings.size}
                          disabled={disabled || online}
                          onChange={(e) =>
                            setSettings({
                              ...settings,
                              size: Number(e.target.value),
                            })
                          }
                        >
                          {[320, 480, 640].map((n) => (
                            <option key={n} value={n}>
                              {n} × {n}
                            </option>
                          ))}
                        </select>
                      </label>
                    </div>
                    <label className="field">
                      Качество
                      <select
                        aria-label="Качество"
                        value={settings.crf}
                        disabled={disabled || online}
                        onChange={(e) =>
                          setSettings({
                            ...settings,
                            crf: Number(e.target.value),
                          })
                        }
                      >
                        <option value={18}>Высокое · больше размер</option>
                        <option value={20}>Сбалансированное</option>
                        <option value={26}>Компактное</option>
                      </select>
                    </label>
                    <label className="field ids">
                      Разрешённые Telegram ID
                      <input
                        aria-label="Разрешённые Telegram ID"
                        value={ids}
                        disabled={online || disabled}
                        onChange={(e) => setIds(e.target.value)}
                        placeholder="123456789, 987654321"
                      />
                    </label>
                    <p className="helper">
                      Числовые ID через запятую. Пустой список открывает доступ
                      всем пользователям бота. Это ID пользователей, а не имена
                      @username.
                    </p>
                    <button
                      className="primary full"
                      disabled={disabled || online}
                      onClick={() => {
                        const values = ids.trim()
                          ? ids.split(",").map((v) => Number(v.trim()))
                          : [];
                        perform("configure", {
                          ...settings,
                          allowed_ids: values,
                        });
                      }}
                    >
                      Сохранить параметры
                      <CheckCircle2 size={16} />
                    </button>
                    {online && (
                      <p className="helper">
                        Для изменения параметров сначала остановите бота.
                      </p>
                    )}
                  </section>
                </div>
              </>
            )}
            {tab === "history" && (
              <>
                <div className="page-heading">
                  <div>
                    <div className="eyebrow">ЛОКАЛЬНЫЕ ПРОБЫ</div>
                    <h1>Ваши последние дубли.</h1>
                    <p>
                      Последние 50 локальных преобразований. Входящие видео
                      Telegram здесь не сохраняются.
                    </p>
                  </div>
                </div>
                <section className="panel">
                  {state.history.length ? (
                    <div className="history-list">
                      {[...state.history].reverse().map((row, i) => (
                        <div key={i}>
                          <span className="history-icon">
                            <Video size={21} />
                          </span>
                          <div>
                            <h3>{row.name}</h3>
                            <p>{new Date(row.time).toLocaleString("ru-RU")}</p>
                          </div>
                          <span className="history-size">
                            {row.duration.toFixed(1)} сек · {size(row.bytes)}
                          </span>
                        </div>
                      ))}
                    </div>
                  ) : (
                    <div className="empty">
                      <History size={35} />
                      <h3>Пока без дублей</h3>
                      <p>
                        Создайте локальный предпросмотр — здесь появится запись
                        об обработке.
                      </p>
                    </div>
                  )}
                </section>
              </>
            )}
          </>
        )}
        <footer>
          <Video size={14} />
          <span>Меньше формата. Больше живого общения.</span>
          <span>VideoNote Studio 2.0</span>
        </footer>
      </main>
    </div>
  );
}

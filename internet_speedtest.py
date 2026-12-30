#!/usr/bin/env python3
"""
Быстрая оценка скорости интернета по диапазонам:
    <10, 10-50, 50-100, 100-200, 200-500, >500 Мбит/с

Без сторонних зависимостей. Обычно занимает 5-8 секунд.

Вывод: прогресс-бары во время теста, двойное значение скорости
       (Мбит/с + Мбайт/с), цветовая индикация результата.
"""

from __future__ import annotations

import os
import ssl
import sys
import threading
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed

USER_AGENT = "internet-speedtest-fast/6.0"
CONNECT_TIMEOUT = 10.0  # сек: подключение к серверу
PARALLEL = 16           # параллельных соединений для загрузки

# Google CDN — без ограничений пропускной способности
DOWNLOAD_URL = "https://dl.google.com/dl/android/studio/ide-zips/2023.1.1.26/android-studio-2023.1.1.26-windows.zip"
UPLOAD_URL = "https://httpbin.org/post"
PING_URL = "https://dl.google.com/favicon.ico"

BUCKETS = [
    (10.0, "<10"),
    (50.0, "10-50"),
    (100.0, "50-100"),
    (200.0, "100-200"),
    (500.0, "200-500"),
    (float("inf"), ">500"),
]


# ── Цвета ────────────────────────────────────────────────────────────────

def _is_tty() -> bool:
    return sys.stdout.isatty()


def _color_support() -> bool:
    # Windows 10+ с включённым VT-sequences
    if _is_tty():
        if os.name == "nt":
            try:
                import ctypes
                kernel32 = ctypes.windll.kernel32
                handle = kernel32.GetStdHandle(-11)  # STD_OUTPUT_HANDLE
                mode = ctypes.c_ulong()
                return kernel32.GetConsoleMode(handle, ctypes.byref(mode)) == 0 or True
            except Exception:
                pass
        return True
    return False


_ENABLED = _color_support()

_C = {
    "green":    "\033[92m" if _ENABLED else "",
    "yellow":   "\033[93m" if _ENABLED else "",
    "red":      "\033[91m" if _ENABLED else "",
    "cyan":     "\033[96m" if _ENABLED else "",
    "bold":     "\033[1m"  if _ENABLED else "",
    "dim":      "\033[2m"  if _ENABLED else "",
    "reset":    "\033[0m"  if _ENABLED else "",
}


def _c(text: str, color: str) -> str:
    """Обернуть текст в цвет, если терминал поддерживает."""
    code = _C.get(color, "")
    return f"{code}{text}{_C['reset']}" if code and _ENABLED else text


# ── Утилиты ──────────────────────────────────────────────────────────────

def configure_console() -> None:
    for name in ("stdout", "stderr"):
        stream = getattr(sys, name, None)
        if stream is None:
            continue
        reconfigure = getattr(stream, "reconfigure", None)
        if reconfigure is not None:
            try:
                reconfigure(encoding="utf-8", errors="replace")
            except Exception:
                pass
    os.environ.setdefault("PYTHONIOENCODING", "utf-8")


def ssl_context() -> ssl.SSLContext:
    return ssl.create_default_context()


def bucket(mbps: float) -> str:
    for limit, label in BUCKETS:
        if mbps < limit:
            return label
    return ">10"


def speed_emoji(mbps: float) -> str:
    if mbps >= 10:
        return "🟢"
    if mbps >= 3:
        return "🟡"
    return "🔴"


def speed_color(mbps: float) -> str:
    if mbps >= 10:
        return "green"
    if mbps >= 3:
        return "yellow"
    return "red"


def _progress_bar(frac: float, width: int = 20, filled: str = "█", empty: str = "░") -> str:
    """Нарисовать прогресс-бар:  ████████████░░░░░░░░"""
    filled_count = max(0, min(width, int(width * frac + 0.5)))
    return filled * filled_count + empty * (width - filled_count)


def _format_bytes(b: int) -> str:
    """Отформатировать байты в КБ/МБ/ГБ."""
    if b < 1024 * 1024:
        return f"{b / 1024:.0f} КБ"
    gb = b / (1024 * 1024 * 1024)
    if gb >= 1.0:
        return f"{gb:.1f} ГБ"
    return f"{b / (1024 * 1024):.1f} МБ"


def _speed_scale(value: float, max_val: float = 1000.0, width: int = 20) -> str:
    """Горизонтальная шкала с маркером текущей скорости."""
    frac = min(value / max_val, 1.0) if max_val > 0 else 0.0
    marker_pos = max(0, min(width - 1, int(frac * width)))
    parts = []
    for i in range(width):
        if i == marker_pos:
            parts.append("▼")
        elif i < marker_pos:
            parts.append("━")
        else:
            parts.append("·")
    return "".join(parts)


# ── Замер скорости ───────────────────────────────────────────────────────

def _download_worker(ctx: ssl.SSLContext, deadline: float, state: dict) -> int:
    total = 0
    req = urllib.request.Request(DOWNLOAD_URL, headers={
        "User-Agent": USER_AGENT,
        "Referer": "https://developer.android.com/studio",
    })
    try:
        with urllib.request.urlopen(req, timeout=CONNECT_TIMEOUT, context=ctx) as resp:
            while time.perf_counter() < deadline:
                remaining = deadline - time.perf_counter()
                chunk = resp.read(min(262144, max(32768, int(remaining * 5_000_000))))
                if not chunk:
                    break
                total += len(chunk)
                state["bytes"] += len(chunk)
                state["speed"] = (state["bytes"] * 8) / max(time.perf_counter() - state["start"], 0.001) / 1_000_000
    except Exception:
        pass
    return total


def measure_download(
    ctx: ssl.SSLContext,
    duration: float = 2.5,
    state: dict | None = None,
) -> tuple[float | None, int, float]:
    """Возвращает (скорость_Мбит/с, скачано_байт, пиковая_скорость).
    state — общий словарь для обновления прогресса в реальном времени.
    """
    start = time.perf_counter()
    deadline = start + duration
    if state is None:
        state = {"bytes": 0, "speed": 0.0}
    state["bytes"] = 0
    state["speed"] = 0.0
    state["start"] = start
    with ThreadPoolExecutor(max_workers=PARALLEL) as pool:
        futures = [pool.submit(_download_worker, ctx, deadline, state) for _ in range(PARALLEL)]
        for f in as_completed(futures):
            f.result()
    elapsed = max(time.perf_counter() - start, 0.001)
    total_bytes = state["bytes"]
    if total_bytes <= 0:
        return None, 0, 0.0
    speed = (total_bytes * 8) / elapsed / 1_000_000
    peak = state.get("speed", speed)
    return speed, total_bytes, peak


class _TimedBody:
    """Генератор тела запроса, считающий реально отправленные байты."""

    def __init__(self, deadline: float, max_bytes: int = 50_000_000, state: dict | None = None):
        self.deadline = deadline
        self.max_bytes = max_bytes
        self.sent = 0
        self._state = state
        self._start = time.perf_counter()

    def __iter__(self):
        chunk = b"0" * 32768
        while time.perf_counter() < self.deadline and self.sent < self.max_bytes:
            remaining_time = self.deadline - time.perf_counter()
            remaining_bytes = self.max_bytes - self.sent
            size = min(len(chunk), remaining_bytes, max(4096, int(remaining_time * 200_000)))
            yield chunk[:size]
            self.sent += size
            # Обновляем state в реальном времени
            if self._state is not None:
                self._state["bytes"] = self.sent
                elapsed = time.perf_counter() - self._start
                self._state["speed"] = (self.sent * 8) / max(elapsed, 0.001) / 1_000_000


def measure_upload(
    ctx: ssl.SSLContext,
    duration: float = 2.5,
    state: dict | None = None,
) -> tuple[float | None, int, float]:
    start = time.perf_counter()
    deadline = start + duration
    if state is None:
        state = {"bytes": 0, "speed": 0.0}
    state["bytes"] = 0
    state["speed"] = 0.0
    state["start"] = start

    body = _TimedBody(deadline, state=state)
    req = urllib.request.Request(
        UPLOAD_URL,
        data=body,
        headers={"User-Agent": USER_AGENT, "Content-Type": "application/octet-stream"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=CONNECT_TIMEOUT + duration + 2, context=ctx) as resp:
            resp.read(512)
    except Exception:
        pass
    elapsed = max(time.perf_counter() - start, 0.001)
    if body.sent <= 0:
        return None, 0, 0.0
    speed = (body.sent * 8) / elapsed / 1_000_000
    state["bytes"] = body.sent
    state["speed"] = speed
    return speed, body.sent, speed


def measure_ping(ctx: ssl.SSLContext) -> float | None:
    req = urllib.request.Request(PING_URL, headers={"User-Agent": USER_AGENT})
    start = time.perf_counter()
    try:
        with urllib.request.urlopen(req, timeout=CONNECT_TIMEOUT, context=ctx) as resp:
            resp.read(1)
        return (time.perf_counter() - start) * 1000
    except Exception:
        return None


# ── Вывод ────────────────────────────────────────────────────────────────

def _print_speed_line(label: str, mbps: float | None) -> None:
    """Вывести итоговую строку скорости с эмодзи."""
    if mbps is None:
        print(f"  {label}: нет данных")
        return
    emoji = speed_emoji(mbps)
    color = speed_color(mbps)
    label_colored = _c(f"{mbps:.1f} Мбит/с  ({mbps/8:.2f} Мбайт/с)", color)
    print(f"  {label}:  {label_colored}  {emoji}")


# ── Основной поток ───────────────────────────────────────────────────────

def _pulse_ping() -> None:
    """Показать пульсирующий индикатор во время ожидания пинга."""
    frames = ["◜", "◠", "◝", "◡"]
    line = "  ⏱ Измерение пинга... "
    for i in range(4):
        sys.stdout.write(f"\r{line}{frames[i]}")
        sys.stdout.flush()
        time.sleep(0.15)
    sys.stdout.write("\r" + " " * len(line + " ") + "\r")
    sys.stdout.flush()


def main() -> int:
    import argparse
    parser = argparse.ArgumentParser(description="Быстрая оценка скорости интернета")
    parser.add_argument("--json", action="store_true", help="Вывести результат в JSON для парсинга")
    args = parser.parse_args()
    
    configure_console()
    ctx = ssl_context()

    # Заголовок
    print(_c("⚡ Быстрая оценка скорости интернета", "cyan"))
    print(_c("   Google CDN  •  без зависимостей", "dim"))
    print()

    # Пинг
    _pulse_ping()
    ping = measure_ping(ctx)
    ping_str = f"{ping:.0f} мс" if ping is not None else "—"
    ping_color = "green" if ping is not None and ping < 50 else "yellow" if ping is not None and ping < 150 else "red"
    print(f"  Пинг  {_c(ping_str, ping_color)}")
    print()

    # ── Прогресс-бар ──────────────────────────────────────────────────
    bar_width = 30
    duration = 3.0
    start_time = time.perf_counter()
    done_event = threading.Event()

    # shared state для потоков
    state_down = {"bytes": 0, "speed": 0.0}
    state_up = {"bytes": 0, "speed": 0.0}

    def _download_thread():
        speed, total_bytes, peak = measure_download(ctx, duration, state_down)
        state_down["speed"] = speed or 0
        state_down["bytes"] = total_bytes
        done_event.set()

    def _upload_thread():
        speed, total_bytes, peak = measure_upload(ctx, duration, state_up)
        state_up["speed"] = speed or 0
        state_up["bytes"] = total_bytes

    # Запускаем замеры
    t_down = threading.Thread(target=_download_thread, daemon=True)
    t_up = threading.Thread(target=_upload_thread, daemon=True)
    t_down.start()
    t_up.start()

    # Основной поток показывает прогресс
    while not done_event.is_set():
        elapsed = time.perf_counter() - start_time
        frac = min(elapsed / duration, 1.0)
        d_bytes = state_down["bytes"]
        u_bytes = state_up["bytes"]
        d_speed = state_down["speed"]
        u_speed = state_up["speed"]
        d_bar = _progress_bar(frac, bar_width)
        u_bar = _progress_bar(frac, bar_width)
        d_color = speed_color(d_speed) if d_speed > 0 else "dim"
        u_color = speed_color(u_speed) if u_speed > 0 else "dim"
        line = (
            f"  ↓ {_c('Загрузка', 'cyan')} {d_bar} {_format_bytes(d_bytes)}  "
            f"{_c(f'{d_speed:.1f} Мбит/с', d_color)}"
        )
        line += (
            f"  │  ↑ {_c('Отдача', 'cyan')} {u_bar} {_format_bytes(u_bytes)}  "
            f"{_c(f'{u_speed:.1f} Мбит/с', u_color)}"
        )
        # Перезаписываем строку
        sys.stdout.write("\r" + " " * 90 + "\r")
        sys.stdout.write(line + "\n")
        sys.stdout.flush()
        time.sleep(0.15)

    # Финальная очистка
    sys.stdout.write("\r" + " " * 90 + "\r")
    sys.stdout.flush()

    # Считаем результаты
    down = state_down["speed"]
    down_bytes = state_down["bytes"]
    up = state_up["speed"]
    up_bytes = state_up["bytes"]

    # Итоги — элегантный формат без рамки
    print()
    print(_c("  ─" * 38, "dim"))
    if down > 0:
        print(f"  ↓ Загрузка:  {_c(f'{down:.1f} Мбит/с  ({down/8:.2f} Мбайт/с)', speed_color(down))}  {speed_emoji(down)}")
        print(f"             скачано {_format_bytes(down_bytes)}")
    else:
        print(f"  ↓ Загрузка:  нет данных")
    if up > 0:
        print(f"  ↑ Отдача:    {_c(f'{up:.1f} Мбит/с  ({up/8:.2f} Мбайт/с)', speed_color(up))}  {speed_emoji(up)}")
        print(f"             отправлено {_format_bytes(up_bytes)}")
    else:
        print(f"  ↑ Отдача:    нет данных")
    print(f"  Пинг:        {_c(ping_str, ping_color)}")
    if down > 0:
        b = bucket(down)
        print(f"  Диапазон:    {_c(b, speed_color(down))} Мбит/с")
    print(_c("  ─" * 38, "dim"))
    print()

    # JSON-вывод для парсинга
    if args.json:
        import json
        result = {
            "download_mbps": round(down, 2) if down else None,
            "upload_mbps": round(up, 2) if up else None,
            "ping_ms": round(ping, 1) if ping else None,
            "bucket": bucket(down) if down else None,
        }
        print(json.dumps(result))

    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        print("\n\nПрервано.")
        sys.exit(130)

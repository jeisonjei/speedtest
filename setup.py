#!/usr/bin/env python3
"""
Скрипт настройки alias 'speedtest' для запуска internet_speedtest.py.

Поддерживаемые ОС: Windows, Linux, macOS
Поддерживаемые shell: bash, zsh, PowerShell, cmd

Использование:
    python setup.py              # автоматическая настройка
    python setup.py --uninstall  # удалить alias
"""

from __future__ import annotations

import os
import sys
import pathlib
import subprocess


def get_script_path() -> pathlib.Path:
    """Путь к интернет_speedtest.py относительно этого скрипта."""
    return pathlib.Path(__file__).parent / "internet_speedtest.py"


def get_home() -> pathlib.Path:
    return pathlib.Path.home()


# ── Shell detection ──────────────────────────────────────────────────────

def detect_shell() -> str | None:
    """Определяет текущий shell и возвращает его имя."""
    if sys.platform == "win32":
        return _detect_windows_shell()
    return os.environ.get("SHELL", "").split("/")[-1] or None


def _detect_windows_shell() -> str | None:
    if os.environ.get("TERM_PROGRAM") == "vscode":
        return "powershell"
    if os.environ.get("WT_SESSION"):
        return "powershell"
    if os.environ.get("CONDA_DEFAULT_ENV"):
        return "powershell"
    return "powershell"  # default on Windows


# ── Profile paths ────────────────────────────────────────────────────────

def get_profile_path(shell: str) -> pathlib.Path:
    home = get_home()
    if sys.platform == "win32":
        if shell == "powershell":
            # PowerShell profile
            ps_path = home / "Documents" / "PowerShell" / "Microsoft.PowerShell_profile.ps1"
            if ps_path.exists():
                return ps_path
            return ps_path
        elif shell == "cmd":
            return home / "_speedtest_cmd.bat"
    else:
        if shell == "bash":
            for p in [home / ".bashrc", home / ".bash_profile"]:
                if p.exists():
                    return p
            return home / ".bashrc"
        elif shell == "zsh":
            for p in [home / ".zshrc", home / ".zprofile"]:
                if p.exists():
                    return p
            return home / ".zshrc"
        elif shell == "fish":
            return home / ".config" / "fish" / "config.fish"
    return home / f".speedtest_{shell}_alias"


# ── Aliases ──────────────────────────────────────────────────────────────

def _get_script_abs() -> str:
    return str(get_script_path().resolve())


def _alias_bash(script: str) -> str:
    return f'\n# speedtest - быстрая оценка скорости интернета\nalias speedtest="python3 \'{script}\' "$@"\n"'


def _alias_zsh(script: str) -> str:
    return _alias_bash(script)


def _alias_powershell(script: str) -> str:
    # Используем двойные кавычки и escaped одинарные
    return (
        f'\n# speedtest - быстрая оценка скорости интернета\n'
        f'function speedtest {{ python "{script}" @args }}\n'
        f'\nSet-Alias -Name speedtest -Value speedtest\n'
    )


def _alias_fish(script: str) -> str:
    return f'\n# speedtest - быстрая оценка скорости интернета\nalias speedtest "python3 \'{script}\' "$@"\n"'


def _alias_cmd(script: str) -> str:
    bat_path = get_home() / "_speedtest_cmd.bat"
    content = f'@echo off\r\npython "{script}" %*\r\n'
    bat_path.write_text(content, encoding="utf-8")
    return None


def _remove_bash(profile: pathlib.Path, script: str) -> pathlib.Path:
    content = profile.read_text(encoding="utf-8")
    lines = content.split("\n")
    new_lines = []
    skip = False
    for line in lines:
        if f"alias speedtest" in line or (line.startswith("#") and "speedtest" in line):
            skip = True
            continue
        if skip and line.strip() == "":
            skip = False
            continue
        if skip and line.strip() != "":
            skip = False
        if not skip:
            new_lines.append(line)
    profile.write_text("\n".join(new_lines), encoding="utf-8")
    return profile


def _remove_powershell(profile: pathlib.Path) -> pathlib.Path:
    content = profile.read_text(encoding="utf-8")
    lines = content.split("\n")
    new_lines = []
    skip = False
    for line in lines:
        if "speedtest" in line.lower() and ("function speedtest" in line or "Set-Alias" in line):
            skip = True
            continue
        if skip and line.strip() == "":
            skip = False
            continue
        if not skip:
            new_lines.append(line)
    profile.write_text("\n".join(new_lines), encoding="utf-8")
    return profile


# ── Main ─────────────────────────────────────────────────────────────────

def install() -> int:
    script = get_script_path()
    if not script.exists():
        print(f"❌ Не найден: {script}")
        return 1

    script_abs = str(script.resolve())
    shell = detect_shell() or "unknown"
    profile = get_profile_path(shell)

    print(f"🔍 Shell: {shell}")
    print(f"📁 Профиль: {profile}")
    print(f"📍 Скрипт: {script_abs}")
    print()

    # Создаём родительскую директорию если нужно
    profile.parent.mkdir(parents=True, exist_ok=True)

    # Определяем тип shell
    if shell == "cmd":
        _alias_cmd(script_abs)
        print("✅ Создан _speedtest_cmd.bat в домашней папке")
        print("   Добавьте его в PATH или запускайте напрямую")
        return 0

    # Генерируем alias
    generators = {
        "bash": _alias_bash,
        "zsh": _alias_zsh,
        "powershell": _alias_powershell,
        "fish": _alias_fish,
    }
    gen = generators.get(shell)
    if not gen:
        print(f"⚠️  Shell '{shell}' не поддерживается автоматически.")
        print(f"   Добавьте вручную:")
        print(f"   python3 '{script_abs}'")
        return 1

    alias_text = gen(script_abs)

    # Проверяем, есть ли уже
    if profile.exists() and "speedtest" in profile.read_text(encoding="utf-8"):
        print("⚠️  Alias 'speedtest' уже есть в профиле")
        print(f"   {profile}")
        return 0

    # Добавляем
    if profile.exists():
        profile.write_text(profile.read_text(encoding="utf-8") + alias_text, encoding="utf-8")
    else:
        profile.write_text(alias_text, encoding="utf-8")

    print("✅ Alias 'speedtest' добавлен в профиль")
    print()
    print("📌 Чтобы начать использовать, выполните:")
    if shell in ("bash", "zsh", "fish"):
        print(f"   source {profile}")
    elif shell == "powershell":
        print(f"   . {profile}")
    else:
        print(f"   Перезапустите терминал")
    print()
    print("🚀 Или просто перезапустите терминал и попробуйте:")
    print("   speedtest")
    print()
    return 0


def uninstall() -> int:
    shell = detect_shell() or "unknown"
    profile = get_profile_path(shell)

    if not profile.exists():
        print(f"❌ Профиль не найден: {profile}")
        return 1

    print(f"🗑  Удаление alias из: {profile}")

    if shell == "cmd":
        bat = get_home() / "_speedtest_cmd.bat"
        if bat.exists():
            bat.unlink()
            print("✅ _speedtest_cmd.bat удалён")
        return 0

    if shell in ("bash", "zsh"):
        _remove_bash(profile, str(get_script_abs()))
    elif shell == "powershell":
        _remove_powershell(profile)
    elif shell == "fish":
        _remove_bash(profile, str(get_script_abs()))
    else:
        print(f"⚠️  Shell '{shell}' не поддерживается для удаления")
        return 1

    print("✅ Alias удалён")
    print("   Перезапустите терминал")
    return 0


def main() -> int:
    if len(sys.argv) > 1 and sys.argv[1] == "--uninstall":
        return uninstall()
    return install()


if __name__ == "__main__":
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        print("\nПрервано.")
        sys.exit(130)

"""Run each required check without hiding failures and append its real output."""

import argparse
from collections import Counter
from datetime import datetime, timedelta, timezone
from importlib.metadata import version
import json
import os
from pathlib import Path
import platform
import re
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
REPORT = ROOT / "reports" / "actual.md"
LOGS = ROOT / "reports" / "ci"
CHECKS = {
    "black": [
        "black",
        "--check",
        "--diff",
        "src",
        "tests",
        "scripts",
        "vulture_whitelist.py",
    ],
    "flake8": ["flake8", "src", "--extend-ignore=CCR001"],
    "complexity": ["flake8", "src", "--select=CCR001", "--max-cognitive-complexity=7"],
    "pyrefly": ["pyrefly", "check"],
    "vulture": ["vulture", "src", "tests", "vulture_whitelist.py"],
    "bandit": ["bandit", "-r", "src"],
    "pytest": ["pytest", "-q"],
}


def start_report():
    LOGS.mkdir(parents=True, exist_ok=True)
    now = datetime.now(timezone(timedelta(hours=3))).isoformat(timespec="seconds")
    tools = [
        "black",
        "flake8",
        "flake8-cognitive-complexity",
        "pyrefly",
        "vulture",
        "bandit",
        "pytest",
        "requests",
        "types-requests",
    ]
    lines = [
        "# Фактический отчёт: статический анализ и CI",
        "",
        f"Время (Москва): {now}",
        f"Python: {platform.python_version()}; платформа: {platform.system()}",
        f"Коммит: {os.getenv('GITHUB_SHA', 'локальный запуск')}",
        "",
        "| Инструмент | Версия |",
        "| --- | --- |",
        *[f"| {name} | {version(name)} |" for name in tools],
        "",
        "Проверки выполняются в порядке задания. Код возврата каждой основной проверки",
        "передаётся GitHub Actions без подмены. Дополнительная диагностика тестов",
        "отдельно проверяет и объясняет ожидаемые срабатывания; см. analysis.md.",
        "",
    ]
    REPORT.write_text("\n".join(lines) + "\n", encoding="utf-8")


def run_tool(name, arguments):
    env = dict(os.environ, PYTHONIOENCODING="utf-8", NO_COLOR="1")
    result = subprocess.run(
        [sys.executable, "-m", *arguments],
        cwd=ROOT,
        env=env,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    command = "python -m " + " ".join(arguments)
    output = result.stdout
    LOGS.mkdir(parents=True, exist_ok=True)
    (LOGS / f"{name}.txt").write_text(
        f"$ {command}\n{output}\nExit code: {result.returncode}\n", encoding="utf-8"
    )
    with REPORT.open("a", encoding="utf-8") as report:
        report.write(
            f"\n## {name}\n\nКоманда: `{command}`\n\n"
            f"Код возврата: **{result.returncode}**\n\n"
            f"````text\n{output}\n````\n"
        )
    print(f"$ {command}", flush=True)
    print(output, end="", flush=True)
    print(f"Exit code: {result.returncode}", flush=True)
    return result


def analyze_tests():
    # These are diagnostic scans, not substitutes for the six strict source checks.
    vulture = run_tool("vulture-tests", ["vulture", "tests"])
    expected_mock = re.compile(
        r".*unused attribute '(?:return_value|side_effect|text)' \(60% confidence\)$"
    )
    findings = vulture.stdout.splitlines()
    vulture_ok = vulture.returncode in {0, 3} and all(
        expected_mock.fullmatch(line) for line in findings
    )
    bandit = run_tool("bandit-tests", ["bandit", "-r", "tests", "-f", "json"])
    report_data = json.loads(bandit.stdout[bandit.stdout.index("{") :])
    (LOGS / "bandit-tests.json").write_text(
        json.dumps(report_data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    results = report_data["results"]
    allowed = {"B101", "B105", "B404", "B603"}
    bandit_ok = bandit.returncode in {0, 1} and not report_data["errors"]
    for issue in results:
        bandit_ok = bandit_ok and issue["test_id"] in allowed
        if issue["test_id"] in {"B404", "B603"}:
            bandit_ok = bandit_ok and issue["filename"].endswith(
                "TestServerClientSystem.py"
            )
    counts = Counter(issue["test_id"] for issue in results)
    with REPORT.open("a", encoding="utf-8") as report:
        report.write(
            "\n### Разбор дополнительной диагностики\n\n"
            f"Vulture: {len(findings)} ссылок на динамические атрибуты моков. "
            "Их читает unittest.mock или код src; это не мёртвые присваивания.\n\n"
            f"Bandit: {dict(sorted(counts.items()))}. "
            "B101: проверки pytest; B105: вымышленные пароли тестовых аккаунтов; "
            "B404/B603: запуск комплектного Java-сервера без shell, "
            "с абсолютным путём к Java.\n\n"
            "Сканы не отфильтрованы: исходные коды возврата и все замечания приведены выше. "
            "Неожиданные замечания или ошибка сканера завершают этот этап с ошибкой.\n"
        )
    return 0 if vulture_ok and bandit_ok else 1


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("check", choices=[*CHECKS, "analyze-tests"])
    args = parser.parse_args()
    if args.check == "black":
        start_report()
    if args.check == "analyze-tests":
        return analyze_tests()
    return run_tool(args.check, CHECKS[args.check]).returncode


if __name__ == "__main__":
    raise SystemExit(main())

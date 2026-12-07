from __future__ import annotations

import html
import traceback
import unittest
from datetime import datetime
from pathlib import Path
from typing import cast


class ReportingTestResult(unittest.TextTestResult):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.outcomes: list[tuple[str, str, str]] = []

    def addSuccess(self, test: unittest.case.TestCase) -> None:
        self.outcomes.append((test.id(), "Passed", ""))
        super().addSuccess(test)

    def addFailure(self, test: unittest.case.TestCase, err) -> None:
        self.outcomes.append((test.id(), "Failed", "".join(traceback.format_exception(*err))))
        super().addFailure(test, err)

    def addError(self, test: unittest.case.TestCase, err) -> None:
        self.outcomes.append((test.id(), "Error", "".join(traceback.format_exception(*err))))
        super().addError(test, err)

    def addSkip(self, test: unittest.case.TestCase, reason: str) -> None:
        self.outcomes.append((test.id(), "Skipped", reason))
        super().addSkip(test, reason)


class ReportingTestRunner(unittest.TextTestRunner):
    resultclass = ReportingTestResult


def main() -> None:
    project_dir = Path(__file__).resolve().parent
    suite = unittest.defaultTestLoader.discover(
        start_dir=str(project_dir),
        pattern="test*.py",
    )
    result = cast(ReportingTestResult, ReportingTestRunner(verbosity=0).run(suite))

    counts = {
        "Passed": sum(status == "Passed" for _, status, _ in result.outcomes),
        "Failed": sum(status == "Failed" for _, status, _ in result.outcomes),
        "Errors": sum(status == "Error" for _, status, _ in result.outcomes),
        "Skipped": sum(status == "Skipped" for _, status, _ in result.outcomes),
    }
    overall_status = "All tests passed" if result.wasSuccessful() else "Some tests failed"

    rows = "\n".join(
        "<tr>"
        f'<td><code>{html.escape(name)}</code></td>'
        f'<td class="status {status_class(status)}">{html.escape(status)}</td>'
        f"<td><pre>{html.escape(detail) if detail else '—'}</pre></td>"
        "</tr>"
        for name, status, detail in result.outcomes
    )
    summary_cards = "\n".join(
        f'<div class="card"><span>{label}</span><strong>{value}</strong></div>'
        for label, value in counts.items()
    )
    generated_at = datetime.now().astimezone().strftime("%Y-%m-%d %H:%M:%S %Z")
    report = f"""<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Test Report</title>
  <style>
    :root {{ color-scheme: light; font-family: system-ui, sans-serif; background: #f4f6f8; color: #17212b; }}
    body {{ margin: 0; padding: 2rem; }}
    main {{ max-width: 1000px; margin: auto; }}
    h1 {{ margin-bottom: .35rem; }}
    .generated {{ color: #526170; margin-top: 0; }}
    .overall {{ padding: 1rem; border-radius: 8px; background: {"#e6f4ea" if result.wasSuccessful() else "#fde8e7"}; }}
    .cards {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(140px, 1fr)); gap: .75rem; margin: 1rem 0 1.5rem; }}
    .card {{ background: white; border: 1px solid #dce2e8; border-radius: 8px; padding: 1rem; }}
    .card span, .card strong {{ display: block; }}
    .card span {{ color: #526170; }}
    .card strong {{ font-size: 1.5rem; margin-top: .25rem; }}
    .table-wrap {{ overflow-x: auto; background: white; border: 1px solid #dce2e8; border-radius: 8px; }}
    table {{ border-collapse: collapse; width: 100%; }}
    th, td {{ padding: .8rem 1rem; text-align: left; vertical-align: top; border-bottom: 1px solid #e6eaee; }}
    th {{ background: #f8fafb; }}
    tr:last-child td {{ border-bottom: 0; }}
    .status {{ font-weight: 700; white-space: nowrap; }}
    .passed {{ color: #18753c; }}
    .failed, .error {{ color: #b42318; }}
    .skipped {{ color: #946200; }}
    pre {{ white-space: pre-wrap; margin: 0; font-size: .85rem; }}
    code {{ overflow-wrap: anywhere; }}
  </style>
</head>
<body>
  <main>
    <h1>Test Report</h1>
    <p class="generated">Generated: {html.escape(generated_at)} · Test suite: test*.py</p>
    <p class="overall"><strong>{html.escape(overall_status)}</strong> — {result.testsRun} test(s) executed.</p>
    <section class="cards" aria-label="Test results summary">
      {summary_cards}
    </section>
    <h2>Test Details</h2>
    <div class="table-wrap">
      <table>
        <thead><tr><th>Test</th><th>Result</th><th>Details</th></tr></thead>
        <tbody>{rows}</tbody>
      </table>
    </div>
  </main>
</body>
</html>
"""
    report_dir = project_dir / "xv"
    report_dir.mkdir(exist_ok=True)
    report_path = report_dir / "test_report.html"
    report_path.write_text(report, encoding="utf-8")
    print(f"Relatório salvo em: {report_path}")
    print(f"{overall_status}: {counts}")
    if not result.wasSuccessful():
        raise SystemExit(1)


def status_class(status: str) -> str:
    return {
        "Passed": "passed",
        "Failed": "failed",
        "Error": "error",
        "Skipped": "skipped",
    }[status]


if __name__ == "__main__":
    main()

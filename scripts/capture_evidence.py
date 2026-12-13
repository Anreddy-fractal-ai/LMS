import html
import logging
import os
import secrets
import shutil
import subprocess
import sys
import tempfile
import threading
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from cachelib import FileSystemCache
from playwright.sync_api import sync_playwright
from werkzeug.serving import make_server

from api_app.app import create_app as create_api_app
from api_app.app.extensions import db
from api_app.app.logging_config import JsonFormatter as ApiJsonFormatter
from api_app.app.models import Employee
from client_app.app import create_app as create_client_app
from client_app.app.logging_config import JsonFormatter as ClientJsonFormatter


EVIDENCE = ROOT / "docs" / "evidence"


class EvidenceLogHandler(logging.Handler):
    def __init__(self, formatter):
        super().__init__()
        self.setFormatter(formatter)
        self.lines = []

    def emit(self, record):
        self.lines.append(self.format(record))


def start_server(app):
    server = make_server("127.0.0.1", 0, app, threaded=True)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    return server, thread


def save_evidence_pages(browser, log_lines):
    page = browser.new_page(viewport={"width": 1440, "height": 1000})
    log_text = html.escape("\n".join(log_lines))
    page.set_content(
        "<html><body style='margin:0;background:#142a25;color:#eaf4e9;font:13px monospace'>"
        "<h1 style='font:700 22px sans-serif;padding:22px 26px 0'>Sanitized application events</h1>"
        "<pre style='white-space:pre-wrap;overflow-wrap:anywhere;line-height:1.55;padding:0 26px 26px'>"
        + log_text
        + "</pre></body></html>"
    )
    page.screenshot(path=str(EVIDENCE / "logs.png"), full_page=True)

    graph = subprocess.check_output(
        ["git", "log", "--graph", "--oneline", "--decorate", "--all"],
        cwd=str(ROOT),
        text=True,
    )
    graph_text = html.escape(graph)
    page.set_content(
        "<html><body style='margin:0;background:#101d1a;color:#d5f270;font:16px monospace'>"
        "<h1 style='font:700 22px sans-serif;color:#f5f8f3;padding:22px 26px 0'>Git history</h1>"
        "<pre style='line-height:1.8;padding:0 26px 26px'>"
        + graph_text
        + "</pre></body></html>"
    )
    page.screenshot(path=str(EVIDENCE / "git-history.png"), full_page=True)
    page.close()


def main():
    EVIDENCE.mkdir(parents=True, exist_ok=True)
    chrome = shutil.which("google-chrome") or shutil.which("chromium")
    if not chrome:
        raise SystemExit("Install Google Chrome or Chromium before capturing evidence.")

    with tempfile.TemporaryDirectory(prefix="leaveflow-demo-") as temporary_dir:
        temporary = Path(temporary_dir)
        api_app = create_api_app(
            {
                "TESTING": True,
                "SECRET_KEY": secrets.token_hex(32),
                "JWT_SECRET_KEY": secrets.token_hex(32),
                "SQLALCHEMY_DATABASE_URI": "sqlite:///{}".format(temporary / "demo.db"),
            }
        )
        with api_app.app_context():
            db.create_all()
            employee_password = secrets.token_urlsafe(24)
            admin_password = secrets.token_urlsafe(24)
            employee = Employee(
                full_name="Casey Employee",
                email="casey@example.test",
                role="Employee",
            )
            employee.set_password(employee_password)
            admin = Employee(
                full_name="Morgan Admin", email="morgan@example.test", role="Admin"
            )
            admin.set_password(admin_password)
            db.session.add_all([employee, admin])
            db.session.commit()

        api_server, api_thread = start_server(api_app)
        client_app = create_client_app(
            {
                "TESTING": True,
                "SECRET_KEY": secrets.token_hex(32),
                "API_BASE_URL": "http://127.0.0.1:{}".format(api_server.server_port),
                "SESSION_TYPE": "cachelib",
                "SESSION_CACHELIB": FileSystemCache(str(temporary / "sessions")),
            }
        )
        api_log_handler = EvidenceLogHandler(ApiJsonFormatter())
        client_log_handler = EvidenceLogHandler(ClientJsonFormatter())
        api_app.logger.addHandler(api_log_handler)
        client_app.logger.addHandler(client_log_handler)
        client_server, client_thread = start_server(client_app)
        client_url = "http://127.0.0.1:{}".format(client_server.server_port)

        try:
            with sync_playwright() as playwright:
                browser = playwright.chromium.launch(
                    executable_path=chrome,
                    headless=True,
                    args=["--no-sandbox", "--disable-dev-shm-usage"],
                )
                context = browser.new_context(
                    viewport={"width": 1440, "height": 1000},
                    record_video_dir=str(temporary / "video"),
                    record_video_size={"width": 1440, "height": 1000},
                )
                page = context.new_page()
                page.goto(client_url, wait_until="domcontentloaded")
                page.wait_for_timeout(800)
                page.screenshot(path=str(EVIDENCE / "login.png"), full_page=True)
                page.set_viewport_size({"width": 390, "height": 844})
                page.screenshot(path=str(EVIDENCE / "mobile-login.png"), full_page=True)
                page.set_viewport_size({"width": 1440, "height": 1000})

                page.fill("#email", "casey@example.test")
                page.fill("#password", employee_password)
                page.locator("#login-form button[type='submit']").click()
                page.wait_for_url("**/dashboard", timeout=15000)
                page.locator("#leave-rows").wait_for()
                page.locator("#leave-type").select_option(label="Annual")
                page.locator("#start-date").fill("2027-01-18")
                page.locator("#end-date").fill("2027-01-22")
                page.locator("#reason").fill("A week to recharge with family.")
                page.locator("#submit-leave").click()
                page.locator("#leave-rows tr[data-id]").wait_for(timeout=15000)
                page.get_by_text("Pending", exact=True).wait_for()
                page.locator("#cache-indicator").filter(has_text="CACHE MISS").wait_for()
                page.screenshot(
                    path=str(EVIDENCE / "employee-workflow.png"), full_page=True
                )
                page.wait_for_timeout(3800)
                page.set_viewport_size({"width": 390, "height": 844})
                page.wait_for_timeout(300)
                if page.evaluate("document.documentElement.scrollWidth > window.innerWidth"):
                    raise RuntimeError("The employee dashboard overflows its mobile viewport.")
                page.screenshot(
                    path=str(EVIDENCE / "mobile-dashboard.png"), full_page=True
                )
                page.set_viewport_size({"width": 1440, "height": 1000})

                page.locator("#logout-button").click()
                page.wait_for_url("**/login", timeout=10000)
                page.fill("#email", "morgan@example.test")
                page.fill("#password", admin_password)
                page.locator("#login-form button[type='submit']").click()
                page.wait_for_url("**/dashboard", timeout=15000)
                page.locator("#leave-rows tr[data-id]").wait_for(timeout=15000)
                page.locator("#refresh-button").click()
                page.locator("#cache-indicator").filter(has_text="CACHE HIT").wait_for()
                page.screenshot(path=str(EVIDENCE / "cache-hit.png"), full_page=True)

                page.locator(
                    '#leave-rows button[data-decision="Approved"]'
                ).click()
                page.locator(".status-approved").wait_for(timeout=15000)
                page.locator("#cache-indicator").filter(has_text="CACHE MISS").wait_for()
                page.wait_for_timeout(250)
                page.screenshot(
                    path=str(EVIDENCE / "admin-workflow.png"), full_page=True
                )
                page.screenshot(
                    path=str(EVIDENCE / "cache-invalidation.png"), full_page=True
                )
                recorded_video = page.video
                context.close()
                recorded_video.save_as(str(EVIDENCE / "leaveflow-demo.webm"))
                save_evidence_pages(
                    browser, api_log_handler.lines + client_log_handler.lines
                )
                browser.close()
        finally:
            client_server.shutdown()
            api_server.shutdown()
            client_thread.join(timeout=3)
            api_thread.join(timeout=3)

    print("Captured screenshots, sanitized event log image, Git graph, and workflow video in docs/evidence/.")


if __name__ == "__main__":
    main()

import json
import shutil
import socket
import subprocess
import time
from urllib.request import Request, urlopen

import pytest

from shared.access.models import Person
from yonder.actions.activities import create_activity
from yonder.actions.waypoints import create_waypoint

pytestmark = [pytest.mark.area_waypoints, pytest.mark.django_db(transaction=True)]


def test_map_remembers_view_and_filters_and_resets(live_server):
    browser = shutil.which("chromium") or shutil.which("chromium-browser")
    driver = shutil.which("chromedriver")
    if not browser or not driver:
        pytest.skip("Chromium and chromedriver are required")

    owner = Person.objects.get(email="owner@example.invalid")
    create_waypoint(owner, title="Located waypoint", latitude=51, longitude=-1)
    create_activity(owner, title="Unlocated activity", start_date="2026-01-01")
    create_activity(
        owner,
        title="Located activity",
        start_date="2026-01-01",
        latitude=52,
        longitude=-2,
    )

    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    process = subprocess.Popen(
        [driver, f"--port={port}"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL
    )
    base = f"http://127.0.0.1:{port}"

    def command(path, data=None, method=None):
        body = json.dumps(data).encode() if data is not None else None
        request = Request(
            base + path,
            data=body,
            headers={"Content-Type": "application/json"},
            method=method,
        )
        with urlopen(request, timeout=15) as response:
            return json.load(response)["value"]

    def wait_for(check):
        for _ in range(100):
            if result := check():
                return result
            time.sleep(0.1)
        pytest.fail("Browser did not reach the expected state")

    try:
        wait_for(lambda: process.poll() is None and _driver_ready(base))
        session = command(
            "/session",
            {
                "capabilities": {
                    "alwaysMatch": {
                        "browserName": "chrome",
                        "goog:chromeOptions": {
                            "binary": browser,
                            "args": [
                                "--headless",
                                "--no-sandbox",
                                "--disable-dev-shm-usage",
                                "--enable-unsafe-swiftshader",
                            ],
                        },
                    }
                }
            },
        )["sessionId"]
        session_path = f"/session/{session}"

        def navigate(path):
            command(session_path + "/url", {"url": live_server.url + path})

        def script(code):
            return command(session_path + "/execute/sync", {"script": code, "args": []})

        def open_marker():
            return script(
                "const canvas = document.querySelector('.maplibregl-canvas');"
                "if (!canvas) return false;"
                "const box = canvas.getBoundingClientRect();"
                "canvas.dispatchEvent(new MouseEvent('click', {bubbles: true,"
                "clientX: box.left + box.width / 2, clientY: box.top + box.height / 2}));"
                "return !!document.querySelector('.maplibregl-popup a');"
            )

        def visit_popup_and_return(title):
            wait_for(open_marker)
            script("document.querySelector('.maplibregl-popup a').click()")
            wait_for(lambda: script("return !location.pathname.startsWith('/map/')"))
            command(session_path + "/back", {})
            wait_for(
                lambda: script("return document.querySelector('.maplibregl-popup a')")
            )
            assert title in script(
                "return document.querySelector('.maplibregl-popup').innerText"
            )
            script("document.querySelector('.maplibregl-popup a').click()")
            wait_for(lambda: script("return !location.pathname.startsWith('/map/')"))
            script("document.querySelector('main a').click()")
            wait_for(
                lambda: script("return document.querySelector('.maplibregl-popup a')")
            )

        command(
            session_path + "/goog/cdp/execute",
            {
                "cmd": "Page.addScriptToEvaluateOnNewDocument",
                "params": {
                    "source": """
                        const originalFetch = window.fetch;
                        window.fetch = (input, options) => {
                          const url = typeof input === 'string' ? input : input.url;
                          if (url === 'https://tiles.openfreemap.org/styles/liberty') {
                            return Promise.resolve(new Response(
                              JSON.stringify({version: 8, sources: {}, layers: []}),
                              {headers: {'Content-Type': 'application/json'}}
                            ));
                          }
                          return originalFetch(input, options);
                        };
                    """
                },
            },
        )
        navigate("/dev/people/")
        script("document.querySelector('button').click()")
        wait_for(lambda: script("return location.pathname === '/'"))
        navigate("/map/?type=waypoint&status=to+do")
        wait_for(
            lambda: script("return document.querySelector('.maplibregl-ctrl-zoom-in')")
        )
        visit_popup_and_return("Located waypoint")
        script("document.querySelector('.maplibregl-ctrl-zoom-in').click()")
        saved = wait_for(
            lambda: script("return JSON.parse(localStorage.getItem('yonder-map-view'))")
        )
        navigate("/waypoints/")
        navigate("/map/")
        wait_for(lambda: script("return location.search.includes('type=waypoint')"))
        assert script("return document.querySelector('#map-status').value") == "to do"
        assert "Located waypoint" in script("return document.body.innerText")
        assert "Unlocated activity" not in script("return document.body.innerText")
        wait_for(
            lambda: script("return document.querySelector('.maplibregl-ctrl-zoom-in')")
        )
        script("document.querySelector('.maplibregl-ctrl-zoom-in').click()")
        restored = wait_for(
            lambda: script(
                "const v = JSON.parse(localStorage.getItem('yonder-map-view'));"
                "return v && v.zoom > arguments[0] + 0.9 ? v : null;".replace(
                    "arguments[0]", str(saved["zoom"])
                )
            )
        )
        assert restored["center"] == pytest.approx(saved["center"])

        navigate("/map/?type=activity")
        assert script("return document.querySelector('#map-type').value") == "activity"
        assert script("return document.querySelector('#map-status').value") == ""
        assert "Unlocated activity" in script("return document.body.innerText")
        script("document.querySelector('[name=reset]').click()")
        wait_for(lambda: script("return location.search === '?type=&status='"))
        assert script("return localStorage.getItem('yonder-map-view')") is None
        assert script("return document.querySelector('#map-type').value") == ""
        assert "Located waypoint" in script("return document.body.innerText")
        assert "Unlocated activity" in script("return document.body.innerText")
        navigate("/map/?type=activity&q=Located+activity")
        visit_popup_and_return("Located activity")
        navigate("/waypoints/")
        navigate("/map/")
        wait_for(lambda: script("return location.search.includes('q=Located')"))
        assert (
            script("return document.querySelector('#map-search').value")
            == "Located activity"
        )
        script("document.querySelector('[name=reset]').click()")
        wait_for(
            lambda: script("return document.querySelector('#map-search').value === ''")
        )
        command(session_path, method="DELETE")
    finally:
        process.terminate()
        process.wait(timeout=10)


def _driver_ready(base):
    try:
        with urlopen(base + "/status", timeout=1) as response:
            return json.load(response)["value"]["ready"]
    except OSError:
        return False

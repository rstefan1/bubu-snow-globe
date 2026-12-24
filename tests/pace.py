#!/usr/bin/env python3
"""The globe gets lighter when it stays slow, and sharp again when it is fast: python3 tests/pace.py"""
import glob
import os
import socket
import subprocess
import sys
import time

from playwright.sync_api import sync_playwright

os.chdir(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
with socket.socket() as probe:
    probe.bind(('localhost', 0))
    PORT = probe.getsockname()[1]
SHELL = sorted(glob.glob(os.path.expanduser('~/.cache/ms-playwright/chromium_headless_shell-*/*/*headless*shell')))

# The page gets its own clock, so the test decides how fast the pictures come.
CLOCK = """(() => {
  let clock = 1000;
  window.frameTime = 16;
  const next = window.requestAnimationFrame.bind(window);
  const run = () => { clock += window.frameTime; next(run); };
  next(run);
  performance.now = () => clock;
  window.requestAnimationFrame = act => next(() => act(clock));
})()"""
# The test browser draws with the processor. Pretend that there is a graphics card, and keep the globe moving.
CARD = """(() => {
  const ask = WebGLRenderingContext.prototype.getParameter;
  WebGLRenderingContext.prototype.getParameter = function (what) { return what === 0x9246 || what === this.RENDERER ? 'Card' : ask.call(this, what); };
  setInterval(() => { if (window.globeDebug) globeDebug.snow.jolt(0, 0.2, 0, 0.5); }, 200);
})()"""
LOOK = "() => [globeDebug.pace.level, globeDebug.stage.density, Math.round(globeDebug.stage.most / 1e4), globeDebug.snow.count]"
KEY = "localStorage.getItem('bubu-snow-globe:too-slow')"

server = subprocess.Popen([sys.executable, 'serve.py', str(PORT)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
try:
    time.sleep(.5)
    with sync_playwright() as play:
        browser = play.chromium.launch(executable_path=SHELL[-1] if SHELL else None)
        page = browser.new_context(viewport={'width': 900, 'height': 600}).new_page()
        errors, files = [], []
        page.on('pageerror', lambda error: errors.append(str(error)))
        page.on('request', lambda request: files.append(request.url.rsplit('/', 1)[-1]))
        page.add_init_script(CLOCK)
        page.add_init_script(CARD)
        page.goto('http://localhost:%d/?debug' % PORT)
        page.wait_for_function('window.globeDebug', timeout=30000)
        # Only the rules are looked at, and drawing without a graphics card takes long.
        page.evaluate('globeDebug.globe.draw = () => {}')
        full = page.evaluate(LOOK)
        assert 'village.bin' in files and 'village-small.bin' not in files
        files.clear()
        page.evaluate('frameTime = 80')
        page.wait_for_function('globeDebug.pace.level === 4', timeout=30000)
        light = page.evaluate(LOOK)
        assert 'village-small.bin' in files and page.evaluate(KEY)
        page.evaluate('frameTime = 20; globeDebug.pace.retry = 0')
        page.wait_for_function('globeDebug.pace.level === 0', timeout=60000)
        page.wait_for_timeout(500)
        after = page.evaluate(LOOK)
        print(full, light, after, errors or 'ok')
        # The big pictures come from the memory of the browser, without a new request.
        assert 'village.bin' in files, files
        assert light[1] == .85 and light[2] == 64 and light[3] < full[3] / 2
        assert after == full and page.evaluate(KEY) is None and not errors
        browser.close()
finally:
    server.terminate()

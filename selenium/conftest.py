"""selenium 系列共享夹具：driver 工厂 + 靶场会话级拉起。

- SELENIUM_BROWSER 环境变量选浏览器（chrome/firefox/safari，默认 chrome）
- HEADLESS=0 关闭无头（默认无头；Safari 不支持无头，恒为有头）
"""
import os
import subprocess
import time
import urllib.request

import pytest
from selenium import webdriver

SHOP_PORT = 8946
SHOP_URL = f"http://127.0.0.1:{SHOP_PORT}"


def make_driver(name: str = "chrome", headless: bool | None = None):
    """按名字造 driver。首会话等实验直接用它跑多浏览器。"""
    headless = (os.environ.get("HEADLESS", "1") == "1") if headless is None else headless
    if name == "chrome":
        opts = webdriver.ChromeOptions()
        if headless:
            opts.add_argument("--headless=new")
        opts.add_argument("--window-size=1400,1000")
        opts.add_argument("--disable-search-engine-choice-screen")
        return webdriver.Chrome(options=opts)
    if name == "firefox":
        opts = webdriver.FirefoxOptions()
        if headless:
            opts.add_argument("-headless")
        return webdriver.Firefox(options=opts)
    if name == "safari":
        import subprocess
        # Safari 会话握手要求前台 + 允许远程自动化；非前台/状态异常时握手超时
        subprocess.run(["osascript", "-e", 'tell application "Safari" to activate'], capture_output=True)
        time.sleep(1)
        last_err = None
        for _attempt in range(2):  # 两次尝试：第一次常被焦点抢占，激活后重试可过
            try:
                return webdriver.Safari()
            except Exception as e:  # noqa: BLE001
                last_err = str(e)
                if "timed out while connecting to a Safari instance" not in last_err:
                    raise
                subprocess.run(["osascript", "-e", 'tell application "Safari" to activate'], capture_output=True)
                time.sleep(2)
        raise AssertionError(
            "Safari 会话创建超时（自动化握手未完成）。排查顺序：\n"
            "  1) sudo safaridriver --enable   # 一次性授权（需密码，由本人执行）\n"
            "  2) Safari 菜单 开发 → 允许远程自动化 勾选\n"
            "  3) 强杀过 Safari（pkill -9）会让配对状态失效——先 osascript quit 再重开\n"
            f"  底层报错：{last_err[:120]}")
    raise ValueError(f"未知浏览器: {name}")


@pytest.fixture(scope="session", autouse=True)
def shop():
    """会话级确保靶场在线（幂等：已运行则直接用）。"""
    try:
        urllib.request.urlopen(f"{SHOP_URL}/api/health", timeout=2)
        yield SHOP_URL
        return
    except Exception:
        pass
    shop_sh = os.path.join(os.path.dirname(os.path.abspath(__file__)), "shop", "shop.sh")
    subprocess.run(["bash", shop_sh, "apply"], check=True)
    yield SHOP_URL


@pytest.fixture
def shop_url(shop):
    return shop


@pytest.fixture
def driver(browser_name):
    d = make_driver(browser_name)
    d.set_window_size(1400, 1000)
    yield d
    d.quit()


@pytest.fixture
def browser_name():
    return os.environ.get("SELENIUM_BROWSER", "chrome")

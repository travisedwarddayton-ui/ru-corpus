import re, sys, json
from playwright.sync_api import sync_playwright

URL = "https://photos.app.goo.gl/AN6sYRxVGyfrCxpR7"
media = []

with sync_playwright() as p:
    b = p.chromium.launch(headless=True, args=["--autoplay-policy=no-user-gesture-required"])
    ctx = b.new_context(user_agent=("Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
          "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"),
          viewport={"width":1280,"height":900})
    pg = ctx.new_page()
    def on_req(r):
        u = r.url
        if any(k in u for k in ("video-downloads", "videoplayback", ".mp4", "video/mp4")):
            media.append(u)
    pg.on("request", on_req)
    pg.goto(URL, wait_until="domcontentloaded", timeout=60000)
    pg.wait_for_timeout(9000)
    print("FINAL_URL:", pg.url)
    print("TITLE:", pg.title())
    html = pg.content()
    open("/tmp/gp_rendered.html","w").write(html)
    # video element
    try:
        srcs = pg.eval_on_selector_all("video", "els=>els.map(e=>({src:e.src, cur:e.currentSrc, dur:e.duration}))")
        print("VIDEO_ELS:", json.dumps(srcs))
    except Exception as e:
        print("videoels err", e)
    for pat in [r'https://video-downloads\.googleusercontent\.com/[^"\\\s]+',
                r'https://lh3\.googleusercontent\.com/[A-Za-z0-9_\-]{20,}[^"\\\s]{0,80}']:
        m = sorted(set(re.findall(pat, html)))
        print(f"PATTERN {pat[:45]} -> {len(m)}")
        for x in m[:5]: print("   ", x[:220])
    print("NET_MEDIA:", json.dumps(sorted(set(media))[:10], indent=1)[:2000])
    pg.screenshot(path="/mnt/projects/dev/ru-corpus/work/video/page.png", full_page=False)
    b.close()

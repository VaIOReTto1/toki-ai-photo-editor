"""Turn the offline guide into a phone-sized PDF. Requires Playwright and Chromium.

No external content is loaded. Run with a local path for the PDF.
"""
import argparse
from pathlib import Path
import shutil

from playwright.sync_api import sync_playwright
from guide import generate, pages

SIZES = [320, 375, 430, 768, 1024, 1440]


def export(path, screenshots=None):
    with sync_playwright() as pw:
        browser = pw.chromium.launch(headless=True, executable_path=shutil.which("chromium"))
        try:
            page = browser.new_page(locale="zh-CN", viewport={"width": 375, "height": 812})
            errors = []
            page.on("pageerror", lambda exc: errors.append(str(exc)))
            page.route("**/*", lambda route: route.abort())
            page.set_content(generate(), wait_until='load')
            page.evaluate("document.fonts.ready")
            for width in SIZES:
                page.set_viewport_size({"width":width, "height":812})
                overflow = page.evaluate("document.documentElement.scrollWidth - innerWidth")
                if overflow > 1:
                    raise ValueError(f"horizontal overflow at width {width}: {overflow}")
                if screenshots and width in (375,1024):
                    page.screenshot(path=str(screenshots / f"mobile-{width}.png"))
            page.emulate_media(media="print")
            page.set_viewport_size({"width":466, "height":724})
            stats = page.eval_on_selector_all('.sheet', '''pages => pages.map(p => {
              const r = p.getBoundingClientRect()
              const b = p.querySelector(".foot").getBoundingClientRect()
              const beyond = [...p.querySelectorAll('p,li,table,h2,h3,.bar,.small,.foot,aside')].filter(x => {
                const t = x.getBoundingClientRect()
                return t.width && (t.left < r.left - 1 || t.right > r.right + 1)
              }).length
              let last = p.querySelector('.foot').previousElementSibling
              if(last.matches('.hop'))last=last.previousElementSibling
              return [p.id, Math.round(r.bottom-b.bottom), beyond, Math.round(b.top-last.getBoundingClientRect().bottom)]
            })''')
            print("Margins and remaining space",[(s[0],s[1],s[3]) for s in stats])
            bad = [q for q in stats if q[1] < 18 or q[2] or q[3] < 11]
            if bad or len(stats)!=len(pages()) or errors:
                raise ValueError((bad,len(stats),errors))
            path.parent.mkdir(exist_ok=True,parents=True)
            page.pdf(path=str(path), print_background=True, prefer_css_page_size=True, tagged=True, outline=True)
            print(f"{len(stats)} pages, minimum bottom margin {min(s[1] for s in stats)} px")
        finally:
            browser.close()


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pdf", type=Path)
    parser.add_argument("--screenshots",type=Path)
    args=parser.parse_args()
    if args.screenshots: args.screenshots.mkdir(exist_ok=True,parents=True)
    export(args.pdf,args.screenshots)

#!/usr/bin/env python3
"""
배민셀프서비스 메뉴 품절 토글 (Playwright + CDP)

사전 준비
1) 크롬을 디버깅 포트로 실행 (기존 크롬은 모두 종료 후):
   Windows:
     "C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe" ^
       --remote-debugging-port=9222 --user-data-dir="C:\\chrome-baemin"
   macOS:
     /Applications/Google\\ Chrome.app/Contents/MacOS/Google\\ Chrome \
       --remote-debugging-port=9222 --user-data-dir="$HOME/chrome-baemin"
   (Chrome 136+ 는 기본 프로필에서 원격 디버깅이 막혀 있어 --user-data-dir 필수)
2) 그 크롬에서 배민셀프서비스에 직접 로그인 (아이디/비번은 코드에 넣지 않음)
3) pip install playwright   (CDP 연결만 쓰므로 playwright install 은 불필요)

사용 예
  python baemin_soldout.py "치즈돈가스" --url "https://self.baemin.com/...메뉴관리 URL..."
  python baemin_soldout.py "치즈돈가스" --restore     # 품절 해제
  python baemin_soldout.py "치즈돈가스" --dry-run     # 클릭 없이 상태만 확인
  python baemin_soldout.py "치즈돈가스" --dump        # 셀렉터 조정용 HTML 출력

※ 배민 화면 구조를 확인하지 않고 작성한 코드입니다. 동작하지 않으면 --dump 로
   메뉴 행 HTML을 확인해 아래 '설정' 값을 수정하세요.
"""
import argparse
import re
import sys
import time

from playwright.sync_api import sync_playwright

# ───────────────────────── 설정 (화면에 맞게 수정) ─────────────────────────
CDP_URL = "http://localhost:9222"

# 메뉴관리 페이지 주소. 브라우저에서 해당 페이지를 열고 주소창 URL을 복사해 넣으세요.
MENU_URL = "https://self.baemin.com/shops/14546875/menu-status"

# 메뉴 행에 토글이 여러 개일 때 구분하기 위한 접근성 이름(라벨). 없으면 첫 토글 사용.
TOGGLE_LABEL = re.compile("품절")

# 토글 후보 셀렉터 (행 안에서 탐색)
TOGGLE_SELECTOR = "[role='switch'], input[type='checkbox']"

# 토글이 ON(켜짐)일 때 '품절'을 의미하면 True, '판매중'을 의미하면 False
TOGGLE_ON_MEANS_SOLDOUT = True

# 토글 후 확인 팝업이 뜨면 누를 버튼 텍스트 (없으면 빈 리스트)
CONFIRM_BUTTON_TEXTS = ["확인", "품절 처리", "저장"]
# ─────────────────────────────────────────────────────────────────────────


def find_row(page, menu_name: str):
    """메뉴명 텍스트를 찾고, 그 위로 올라가며 토글을 포함한 가장 가까운 조상(=메뉴 행)을 반환."""
    name_loc = page.get_by_text(menu_name, exact=True)
    count = name_loc.count()
    if count == 0:
        sys.exit(f"[오류] '{menu_name}' 메뉴를 화면에서 찾지 못했습니다. "
                 "스크롤/탭/카테고리 접힘 여부와 메뉴명 철자를 확인하세요.")
    if count > 1:
        sys.exit(f"[오류] '{menu_name}' 와 일치하는 요소가 {count}개입니다. "
                 "더 구체적인 메뉴명을 쓰거나 카테고리를 먼저 펼쳐주세요.")
    return name_loc.first.locator(
        "xpath=ancestor::*[.//*[@role='switch' or @type='checkbox']][1]"
    )


def find_toggle(row):
    labeled = row.get_by_role("switch", name=TOGGLE_LABEL)
    if labeled.count() == 1:
        return labeled.first
    toggles = row.locator(TOGGLE_SELECTOR)
    if toggles.count() == 0:
        sys.exit("[오류] 메뉴 행에서 토글을 찾지 못했습니다. --dump 로 HTML을 확인하세요.")
    if toggles.count() > 1:
        print(f"[경고] 토글이 {toggles.count()}개입니다. 첫 번째를 사용합니다. "
              "TOGGLE_LABEL / TOGGLE_SELECTOR 조정을 권장합니다.")
    return toggles.first


def is_on(toggle) -> bool:
    aria = toggle.get_attribute("aria-checked")
    if aria is not None:
        return aria == "true"
    return toggle.is_checked()


def is_soldout(toggle) -> bool:
    return is_on(toggle) == TOGGLE_ON_MEANS_SOLDOUT


def main():
    ap = argparse.ArgumentParser(description="배민셀프서비스 메뉴 품절 토글")
    ap.add_argument("menu", help="정확한 메뉴명")
    ap.add_argument("--url", default=MENU_URL, help="메뉴관리 페이지 URL")
    ap.add_argument("--cdp", default=CDP_URL, help="크롬 CDP 주소")
    ap.add_argument("--restore", action="store_true", help="품절 해제(판매 재개)")
    ap.add_argument("--dry-run", action="store_true", help="클릭하지 않고 현재 상태만 출력")
    ap.add_argument("--dump", action="store_true", help="메뉴 행 HTML 출력 후 종료")
    args = ap.parse_args()

    want_soldout = not args.restore

    with sync_playwright() as p:
        try:
            browser = p.chromium.connect_over_cdp(args.cdp)
        except Exception as e:
            sys.exit(f"[오류] 크롬 CDP 연결 실패({args.cdp}): {e}\n"
                     "크롬을 --remote-debugging-port=9222 로 실행했는지 확인하세요.")

        context = browser.contexts[0]
        page = context.pages[0] if context.pages else context.new_page()

        print(f"[이동] {args.url}")
        page.goto(args.url, wait_until="domcontentloaded")
        page.wait_for_load_state("networkidle")

        if re.search(r"login|signin", page.url, re.I):
            sys.exit("[중단] 로그인 페이지입니다. 크롬에서 직접 로그인한 뒤 다시 실행하세요.")

        row = find_row(page, args.menu)
        row.scroll_into_view_if_needed()

        if args.dump:
            print(row.evaluate("el => el.outerHTML"))
            return

        toggle = find_toggle(row)
        current = is_soldout(toggle)
        print(f"[상태] '{args.menu}' 현재: {'품절' if current else '판매중'}")

        if current == want_soldout:
            print("[완료] 이미 원하는 상태입니다. 변경하지 않습니다.")
            return
        if args.dry_run:
            print(f"[dry-run] '{'품절' if want_soldout else '판매중'}'(으)로 바꿀 예정이었습니다.")
            return

        try:
            toggle.click(timeout=5000)
        except Exception:
            # 커스텀 스타일로 input 이 가려진 경우 대비
            toggle.click(force=True, timeout=5000)

        # 확인 팝업 처리 (있을 때만)
        for text in CONFIRM_BUTTON_TEXTS:
            btn = page.get_by_role("button", name=text, exact=True)
            if btn.count() == 1 and btn.first.is_visible():
                print(f"[팝업] '{text}' 클릭")
                btn.first.click()
                break

        # 결과 검증 (최대 5초)
        for _ in range(10):
            time.sleep(0.5)
            try:
                if is_soldout(find_toggle(find_row(page, args.menu))) == want_soldout:
                    print(f"[성공] '{args.menu}' → {'품절' if want_soldout else '판매중'}")
                    return
            except SystemExit:
                pass
        sys.exit("[경고] 클릭했지만 상태 변경을 확인하지 못했습니다. 화면에서 직접 확인하세요.")


if __name__ == "__main__":
    main()

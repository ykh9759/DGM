import time
import pyautogui
import pytesseract
from PIL import ImageGrab

pytesseract.pytesseract.tesseract_cmd = r"C:\Program Files\Tesseract-OCR\tesseract.exe"

print("프로그램 시작")

# 좌표는 본인 화면에 맞게 조정 (기준 해상도에서 측정)
TIME_COL = (1748, 619, 1838, 1219)   # 남은시간 열 영역 (left, top, right, bottom)
ROW_HEIGHT = 60                    # 행 간격
FIRST_ROW_Y = 639                  # 첫 행 중심 y
ROW_CLICK_X = 1792                  # 행 클릭 x
DONE_BTN = (2518, 1258)            # 조리완료 버튼 좌표
MAX_ROWS = 10

done_orders = set()

def read_row_text(row_idx):
    y = FIRST_ROW_Y + row_idx * ROW_HEIGHT
    img = ImageGrab.grab(bbox=(TIME_COL[0], y-30, TIME_COL[2], y+30))
    return pytesseract.image_to_string(img, lang="kor", config="--psm 7").strip()

while True:
    for i in range(MAX_ROWS):
        print(str(i + 1) + "번째행실행")
        text = read_row_text(i)
        if text.startswith("9분"):
            # 주문번호도 읽어서 중복 클릭 방지
            order_key = i
            pyautogui.click(ROW_CLICK_X, FIRST_ROW_Y + i * ROW_HEIGHT)
            time.sleep(0.5)
            pyautogui.click(*DONE_BTN)
            time.sleep(1)
        print(str(i + 1) + "번째행종료")
    time.sleep(2)
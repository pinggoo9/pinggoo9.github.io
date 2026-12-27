import datetime
import hashlib
import hmac
import json
import os
import pathlib
import sys
import urllib.request

ACCESS_KEY = os.environ.get("COUPANG_ACCESS_KEY", "").strip()
SECRET_KEY = os.environ.get("COUPANG_SECRET_KEY", "").strip()
if not ACCESS_KEY or not SECRET_KEY:
    print("Missing COUPANG_ACCESS_KEY or COUPANG_SECRET_KEY", file=sys.stderr)
    sys.exit(1)

CATEGORY_MAP = {
    "식품": "식품",
    "신선식품": "식품",
    "가공식품": "식품",
    "음료": "식품",
    "건강식품": "식품",
    "출산/유아동": "생활",
    "생활용품": "생활",
    "주방용품": "생활",
    "홈인테리어": "생활",
    "반려동물용품": "생활",
    "문구/오피스": "생활",
    "도서/음반": "생활",
    "완구/취미": "생활",
    "뷰티": "뷰티",
    "패션의류/잡화": "패션",
    "여성패션": "패션",
    "남성패션": "패션",
    "스포츠/레저": "레저",
    "자동차용품": "생활",
    "가전/디지털": "가전",
    "컴퓨터/디지털": "가전",
    "국내투어": "기타",
}


def simplify_category(raw: str, product_name: str = "") -> str:
    raw = (raw or "").strip()
    name = (product_name or "").strip()
    if any(w in name for w in ("[로켓프레시]", "볶음밥", "미역", "사과", "파인애플", "쭈꾸미", "샌드위치", "브리오쉬", "아이스티", "젤리", "김", "견과", "콜라")):
        return "식품"
    if raw in CATEGORY_MAP:
        return CATEGORY_MAP[raw]
    for k, v in CATEGORY_MAP.items():
        if k in raw or raw in k:
            return v
    if any(w in raw for w in ("식품", "과일", "간식", "커피", "음료", "건강")):
        return "식품"
    if any(w in raw for w in ("뷰티", "화장", "스킨", "헤어", "바디", "향수")):
        return "뷰티"
    if any(w in raw for w in ("가전", "디지털", "컴퓨터", "전자", "TV", "휴대폰")):
        return "가전"
    if any(w in raw for w in ("패션", "의류", "신발", "잡화", "가방")):
        return "패션"
    return "생활"


def fetch_goldbox():
    method = "GET"
    path = "/v2/providers/affiliate_open_api/apis/openapi/v1/products/goldbox"
    now_utc = datetime.datetime.now(datetime.timezone.utc)
    dt = now_utc.strftime("%y%m%dT%H%M%SZ")
    msg = dt + method + path
    sig = hmac.new(SECRET_KEY.encode("utf-8"), msg.encode("utf-8"), hashlib.sha256).hexdigest()
    auth = f"CEA algorithm=HmacSHA256, access-key={ACCESS_KEY}, signed-date={dt}, signature={sig}"
    url = "https://api-gateway.coupang.com" + path
    req = urllib.request.Request(url, headers={"Authorization": auth})
    with urllib.request.urlopen(req, timeout=25) as resp:
        payload = json.loads(resp.read().decode("utf-8"))
    if str(payload.get("rCode")) != "0":
        raise RuntimeError(f"Coupang API error: {payload.get('rCode')} {payload.get('rMessage')}")
    return payload.get("data") or []


def main():
    raw_items = fetch_goldbox()
    kst = datetime.timezone(datetime.timedelta(hours=9))
    now_kst = datetime.datetime.now(kst)

    items = []
    for idx, it in enumerate(raw_items, 1):
        price = it.get("productPrice")
        try:
            price_int = int(round(float(price)))
        except (TypeError, ValueError):
            price_int = 0
        raw_cat = (it.get("categoryName") or "").strip()
        items.append(
            {
                "rank": it.get("rank") or idx,
                "productId": it.get("productId"),
                "name": (it.get("productName") or "").strip(),
                "price": price_int,
                "image": (it.get("productImage") or "").strip(),
                "url": (it.get("productUrl") or "").strip(),
                "category": simplify_category(raw_cat, it.get("productName") or ""),
                "categoryRaw": raw_cat,
                "isRocket": bool(it.get("isRocket")),
                "isFreeShipping": bool(it.get("isFreeShipping")),
            }
        )

    out = {
        "updatedAt": now_kst.isoformat(timespec="seconds"),
        "dateLabel": f"{now_kst.month}월 {now_kst.day}일",
        "count": len(items),
        "items": items,
    }

    out_path = pathlib.Path(__file__).resolve().parent.parent / "data" / "goldbox.json"
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(out, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Saved {len(items)} items to {out_path} ({out['updatedAt']})")


if __name__ == "__main__":
    main()

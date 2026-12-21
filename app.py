"""app.py : 사용자 화면(GUI) 및 메인 실행

Flask 로 웹 화면을 제공합니다.
  · 내 컴퓨터(.exe): 실행하면 브라우저가 자동으로 열립니다.
  · 클라우드(Render):  gunicorn app:app 으로 실행 → 라이브 URL
"""
import socket
import threading
import time
import webbrowser

from flask import Flask, jsonify, render_template, request

import collector
import config
import processor

app = Flask(__name__,
            template_folder=str(config.RESOURCE_DIR / "templates"),
            static_folder=str(config.RESOURCE_DIR / "static"))
app.json.ensure_ascii = False
processor.init_db()


def _valid_area(area: str) -> bool:
    return area.isdigit() and len(area) in (2, 4) and area[:2] in config.SIDO


# ───────────────────────── 화면 ─────────────────────────
@app.get("/")
def index():
    return render_template("index.html")


# ───────────────────────── API ─────────────────────────
@app.get("/api/meta")
def meta():
    return jsonify(products=config.PRODUCTS, sido=config.SIDO, brands=config.BRANDS,
                   has_key=bool(config.get_api_key()), key_editable=config.key_is_editable())


@app.get("/api/districts")
def districts():
    sido = request.args.get("sido", "01")
    if sido not in config.SIDO:
        return jsonify(error="알 수 없는 시/도입니다."), 400
    if not config.get_api_key():  # 데모 모드: 저장하지 않고 바로 돌려줌
        demo = collector.fetch_districts(sido)
        return jsonify(districts=[{"code": o["AREA_CD"], "name": o["AREA_NM"]} for o in demo])
    rows = processor.get_districts(sido)
    if not rows:
        try:
            processor.save_districts(sido, collector.fetch_districts(sido))
            rows = processor.get_districts(sido)
        except collector.ApiError:
            pass  # 저장된 목록이 없으면 빈 목록 → '전체'만 선택 가능
    return jsonify(districts=rows)


@app.get("/api/stations")
def stations():
    area = request.args.get("area", "01")
    prod = request.args.get("prod", "B027")
    sort = request.args.get("sort", "price")
    force = request.args.get("refresh") == "1"
    if not _valid_area(area) or prod not in config.PRODUCTS:
        return jsonify(error="잘못된 요청입니다."), 400

    info = processor.cache_info(area, prod)
    has_key = bool(config.get_api_key())
    stale = info is not None and time.time() - info["updated"] > config.CACHE_TTL
    need = force or info is None or stale or (info["source"] == "demo" and has_key)

    source = info["source"] if info else None
    message = ""
    if need:
        try:
            raw = collector.fetch_lowest(area, prod)
            source = "live" if has_key else "demo"
            if processor.save_stations(raw, area, prod, source) == 0:
                message = "이 지역에는 표시할 주유소가 없습니다."
        except collector.ApiError as e:
            if info is None:
                return jsonify(error=str(e), stations=[]), 502
            source = "cache"
            message = f"{e} 저장된 데이터를 보여줍니다."

    rows = processor.query(area, prod, sort)
    cur = processor.cache_info(area, prod)
    return jsonify(stations=rows, stats=processor.stats(rows), source=source,
                   updated=int(cur["updated"] * 1000) if cur else None, message=message)


@app.get("/api/detail/<uni_id>")
def detail(uni_id):
    prod = request.args.get("prod", "")
    station = processor.get_station(uni_id, prod)
    raw, ts = processor.get_cached_detail(uni_id)
    note = ""
    if raw is None or time.time() - ts > config.CACHE_TTL:
        try:
            raw = collector.fetch_detail(uni_id)
            processor.save_detail(uni_id, raw)
        except collector.ApiError as e:
            if raw is None and station is None:
                return jsonify(error=str(e)), 502
            note = "최신 정보를 불러오지 못해 저장된 정보를 보여줍니다."
    data = processor.build_detail(raw, station)
    data["note"] = note
    return jsonify(data)


@app.post("/api/key")
def set_key():
    if not config.key_is_editable():
        return jsonify(error="이 환경에서는 화면에서 키를 바꿀 수 없습니다."), 403
    key = (request.get_json(silent=True) or {}).get("key", "").strip()
    if not key:
        return jsonify(error="키를 입력하세요."), 400
    config.save_api_key(key)
    return jsonify(ok=True)


# ───────────────────────── 실행 ─────────────────────────
def _free_port(start: int) -> int:
    for port in range(start, start + 20):
        with socket.socket() as s:
            if s.connect_ex(("127.0.0.1", port)) != 0:
                return port
    return start


def main() -> None:
    if config.IS_CLOUD:
        import os
        app.run(host="0.0.0.0", port=int(os.environ["PORT"]))
        return
    port = _free_port(5000)
    url = f"http://127.0.0.1:{port}"
    print(f"\n  최저가 주유소 찾기 실행 중 → {url}\n  (끝내려면 이 창에서 Ctrl+C)\n")
    threading.Timer(1.2, lambda: webbrowser.open(url)).start()
    app.run(host="127.0.0.1", port=port, debug=False)


if __name__ == "__main__":
    main()

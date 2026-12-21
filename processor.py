"""processor.py : 데이터 가공, DB 저장, 분석

- 오피넷 좌표(KATEC)를 지도용 위도/경도(WGS84)로 변환
- Local Storage(SQLite)에 저장 → 새로고침/재실행해도 데이터가 남습니다.
- 가격/이름/브랜드 정렬, 가격 통계
"""
import json
import sqlite3
import time
from contextlib import contextmanager

from pyproj import Transformer

import config

# 오피넷 좌표계(KATEC) → 위도/경도
_KATEC = ("+proj=tmerc +lat_0=38 +lon_0=128 +k=0.9999 +x_0=400000 +y_0=600000 "
          "+ellps=bessel +towgs84=-115.80,474.99,674.11,1.16,-2.31,-1.63,6.43 "
          "+units=m +no_defs")
_transformer = Transformer.from_crs(_KATEC, "EPSG:4326", always_xy=True)


# ═══════════════════════════ DB ═══════════════════════════
@contextmanager
def _db():
    con = sqlite3.connect(config.DB_PATH)
    con.row_factory = sqlite3.Row
    try:
        yield con
        con.commit()
    finally:
        con.close()


def init_db() -> None:
    with _db() as c:
        c.executescript("""
            CREATE TABLE IF NOT EXISTS stations(
                id TEXT, area TEXT, prodcd TEXT,
                name TEXT, brand TEXT, price INTEGER,
                addr TEXT, addr_old TEXT, lat REAL, lng REAL,
                updated REAL, source TEXT,
                PRIMARY KEY (id, area, prodcd));
            CREATE TABLE IF NOT EXISTS districts(
                code TEXT PRIMARY KEY, sido TEXT, name TEXT);
            CREATE TABLE IF NOT EXISTS details(
                id TEXT PRIMARY KEY, payload TEXT, updated REAL);
        """)


# ═══════════════════════════ 주유소 ═══════════════════════════
def _latlng(o: dict):
    if "LAT" in o:  # 데모 데이터는 이미 위도/경도
        return float(o["LAT"]), float(o["LNG"])
    lng, lat = _transformer.transform(float(o["GIS_X_COOR"]), float(o["GIS_Y_COOR"]))
    return lat, lng


def save_stations(raw: list, area: str, prodcd: str, source: str) -> int:
    """API 결과를 가공해서 저장합니다. 같은 지역/유종의 옛 데이터는 교체합니다."""
    now = time.time()
    rows = []
    for o in raw:
        try:
            lat, lng = _latlng(o)
            rows.append((o["UNI_ID"], area, prodcd, o.get("OS_NM", "").strip(),
                         o.get("POLL_DIV_CD") or o.get("POLL_DIV_CO") or "ETC",
                         int(float(o["PRICE"])),
                         (o.get("NEW_ADR") or o.get("VAN_ADR") or "").strip(),
                         (o.get("VAN_ADR") or "").strip(), lat, lng, now, source))
        except (KeyError, ValueError, TypeError):
            continue  # 형식이 이상한 행은 건너뜀
    if not rows:
        return 0
    with _db() as c:
        c.execute("DELETE FROM stations WHERE area=? AND prodcd=?", (area, prodcd))
        c.executemany("INSERT OR REPLACE INTO stations VALUES (?,?,?,?,?,?,?,?,?,?,?,?)", rows)
    return len(rows)


def cache_info(area: str, prodcd: str):
    with _db() as c:
        r = c.execute("SELECT MAX(updated) AS t, source FROM stations "
                      "WHERE area=? AND prodcd=?", (area, prodcd)).fetchone()
    return {"updated": r["t"], "source": r["source"]} if r and r["t"] else None


def query(area: str, prodcd: str, sort: str = "price") -> list:
    """저장된 주유소를 정렬해서 돌려줍니다. (sort: price / name / brand)"""
    with _db() as c:
        rows = [dict(r) for r in c.execute(
            "SELECT * FROM stations WHERE area=? AND prodcd=? ORDER BY price, name",
            (area, prodcd))]
    for r in rows:
        r["brand_name"] = config.BRANDS.get(r["brand"], r["brand"])
    # 가격 순위는 정렬 방식과 상관없이 '싼 순서'로 매깁니다.
    for rank, r in enumerate(rows, start=1):
        r["rank"] = rank
    if sort == "name":
        rows.sort(key=lambda r: r["name"])
    elif sort == "brand":
        rows.sort(key=lambda r: (r["brand_name"], r["price"]))
    return rows


def get_station(uni_id: str, prodcd: str = ""):
    with _db() as c:
        r = c.execute("SELECT * FROM stations WHERE id=? ORDER BY (prodcd=?) DESC LIMIT 1",
                      (uni_id, prodcd)).fetchone()
    if not r:
        return None
    d = dict(r)
    d["brand_name"] = config.BRANDS.get(d["brand"], d["brand"])
    return d


def stats(rows: list) -> dict:
    if not rows:
        return {"min": None, "max": None, "avg": None}
    prices = [r["price"] for r in rows]
    return {"min": min(prices), "max": max(prices), "avg": round(sum(prices) / len(prices))}


# ═══════════════════════════ 구/군 ═══════════════════════════
def save_districts(sido: str, raw: list) -> None:
    with _db() as c:
        c.execute("DELETE FROM districts WHERE sido=?", (sido,))
        c.executemany("INSERT OR REPLACE INTO districts VALUES (?,?,?)",
                      [(o["AREA_CD"], sido, o["AREA_NM"]) for o in raw if "AREA_CD" in o])


def get_districts(sido: str) -> list:
    with _db() as c:
        return [dict(r) for r in c.execute(
            "SELECT code, name FROM districts WHERE sido=? ORDER BY name", (sido,))]


# ═══════════════════════════ 상세 정보 ═══════════════════════════
def save_detail(uni_id: str, raw: dict) -> None:
    with _db() as c:
        c.execute("INSERT OR REPLACE INTO details VALUES (?,?,?)",
                  (uni_id, json.dumps(raw, ensure_ascii=False), time.time()))


def get_cached_detail(uni_id: str):
    with _db() as c:
        r = c.execute("SELECT payload, updated FROM details WHERE id=?", (uni_id,)).fetchone()
    return (json.loads(r["payload"]), r["updated"]) if r else (None, None)


def _fmt_time(dt: str, tm: str) -> str:
    if len(dt or "") == 8:
        s = f"{dt[:4]}-{dt[4:6]}-{dt[6:]}"
        if len(tm or "") >= 4:
            s += f" {tm[:2]}:{tm[2:4]}"
        return s
    return ""


def build_detail(raw, station) -> dict:
    """API 상세 결과 + 저장된 목록 정보를 합쳐 화면용 데이터로 만듭니다."""
    raw = raw or {}
    station = station or {}
    prices = []
    for p in raw.get("OIL_PRICE", []) or []:
        try:
            prices.append({"prodcd": p["PRODCD"],
                           "name": config.PRODUCTS.get(p["PRODCD"], p["PRODCD"]),
                           "price": int(float(p["PRICE"])),
                           "when": _fmt_time(p.get("TRADE_DT"), p.get("TRADE_TM"))})
        except (KeyError, ValueError):
            continue
    if station.get("price"):  # 목록에서 본 가격과 상세 가격을 일치시킴
        for p in prices:
            if p["prodcd"] == station.get("prodcd"):
                p["price"] = station["price"]
    brand = raw.get("POLL_DIV_CO") or raw.get("POLL_DIV_CD") or station.get("brand", "")
    flags = [("LPG_YN", "LPG 겸업"), ("MAINT_YN", "경정비"), ("CAR_WASH_YN", "세차장"),
             ("CVS_YN", "편의점"), ("KPETRO_YN", "품질인증")]
    return {
        "id": raw.get("UNI_ID") or station.get("id"),
        "name": raw.get("OS_NM") or station.get("name", ""),
        "brand_name": config.BRANDS.get(brand, brand),
        "addr_new": raw.get("NEW_ADR") or station.get("addr", ""),
        "addr_old": raw.get("VAN_ADR") or station.get("addr_old", ""),
        "tel": raw.get("TEL", ""),
        "lat": station.get("lat"), "lng": station.get("lng"),
        "facilities": [{"label": lb, "on": raw.get(k) == "Y"} for k, lb in flags],
        "prices": prices,
        "hours": "",  # 오피넷 API는 영업시간을 제공하지 않습니다.
    }

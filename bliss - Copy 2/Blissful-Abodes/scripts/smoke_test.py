"""Local end-to-end checks against a running Flask server."""

from datetime import date, timedelta
import urllib.parse
import urllib.request
from http.cookiejar import CookieJar

BASE = "http://127.0.0.1:5000"
jar = CookieJar()
opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(jar))


def request(path, data=None, method=None):
    body = None
    headers = {}
    if data is not None:
        body = urllib.parse.urlencode(data).encode()
        headers["Content-Type"] = "application/x-www-form-urlencoded"
    req = urllib.request.Request(BASE + path, data=body, headers=headers, method=method)
    try:
        with opener.open(req) as resp:
            return resp.status, resp.geturl(), resp.read().decode("utf-8", "ignore")
    except urllib.error.HTTPError as exc:
        return exc.code, BASE + path, exc.read().decode("utf-8", "ignore")


def must(cond, msg):
    if not cond:
        raise SystemExit("FAIL: " + msg)
    print("OK:", msg)


status, _, body = request("/health")
must(status == 200 and '"ok": true' in body, "health local ok")

start = (date.today() + timedelta(days=10)).isoformat()
end = (date.today() + timedelta(days=12)).isoformat()

status, url, _ = request("/login", {"email": "guest@blissfulabodes.com", "password": "Guest@123"})
must(status == 200 and "/account" in url, "guest login lands on account")

status, _, body = request(f"/rooms?check_in={start}&check_out={end}&guests=2")
must(status == 200 and "Book now" in body, "room search returns bookable rooms")

status, url, body = request(
    f"/book/rm-102",
    {"check_in": start, "check_out": end, "guests": "2", "notes": "quiet room"},
)
must(status == 200 and "/account" in url and "confirmed" in body.lower() or "bkg-" in body, "booking created")

status, _, body = request(
    f"/book/rm-102",
    {"check_in": start, "check_out": end, "guests": "2"},
)
must("not available" in body.lower() or "already reserved" in body.lower(), "double booking blocked")

request("/logout", {}, method="POST")
status, url, _ = request("/login", {"email": "staff@blissfulabodes.com", "password": "Staff@123"})
must("/staff" in url, "staff login")
status, _, body = request("/staff")
must(status == 200 and "All bookings" in body, "staff dashboard")

request("/logout", {}, method="POST")
status, url, _ = request("/login", {"email": "admin@blissfulabodes.com", "password": "Admin@123"})
must("/admin" in url, "admin login")
status, _, body = request("/admin")
must(status == 200 and "Occupancy" in body, "admin dashboard")

print("All smoke tests passed.")

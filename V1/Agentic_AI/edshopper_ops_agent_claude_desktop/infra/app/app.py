"""edshopper, the online store. One image, five roles, chosen by the SERVICE variable: web, catalog, cart, payment, traffic.

web      the store pages you browse            catalog  the products
cart     the shopping carts (in memory)       payment  takes the payment
traffic  browses the store all the time, so there are always logs and metrics

The fault variables (all off by default) are switched on by scripts/faults.sh:
PAYMENT_FAIL_RATE (payment), LEAK_MB_PER_SECOND (cart), BURN_CPU (catalog).
"""
import contextvars
import json
import os
import random
import subprocess
import sys
import threading
import time
import uuid
from collections import Counter as Tally

import httpx
import uvicorn
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import HTMLResponse, RedirectResponse, Response
from prometheus_client import CONTENT_TYPE_LATEST, Counter, generate_latest

import ui

SERVICE = os.getenv("SERVICE", "web")
CATALOG = os.getenv("CATALOG_URL", "http://catalog:8080")
CART = os.getenv("CART_URL", "http://cart:8080")
PAYMENT = os.getenv("PAYMENT_URL", "http://payment:8080")
WEB = os.getenv("WEB_URL", "http://web:8080")
PORT = int(os.getenv("PORT", "8080"))

PRODUCTS = [
    {"id": "1", "name": "DevOps Handbook", "price": 29, "category": "Books", "art": "book", "color": "#1d4ed8",
     "description": "How high-performing teams plan, build, ship and run software, with practices you can start on Monday."},
    {"id": "2", "name": "Kubernetes T-shirt", "price": 18, "category": "Apparel", "art": "shirt", "color": "#4f46e5",
     "description": "Soft cotton tee for the person who can explain a CrashLoopBackOff without looking it up."},
    {"id": "3", "name": "Terraform Mug", "price": 12, "category": "Accessories", "art": "mug", "color": "#7c3aed",
     "description": "350 ml ceramic mug. Holds enough coffee for one long plan and apply."},
    {"id": "4", "name": "On-call Hoodie", "price": 45, "category": "Apparel", "art": "hoodie", "color": "#0f766e",
     "description": "Warm hoodie for 3 a.m. incident calls. Kangaroo pocket fits a phone that will not stop ringing."},
    {"id": "5", "name": "SRE Field Guide", "price": 34, "category": "Books", "art": "book", "color": "#b45309",
     "description": "SLOs, error budgets and incident reviews explained with worked examples."},
    {"id": "6", "name": "Sticker Pack", "price": 8, "category": "Accessories", "art": "sticker", "color": "#db2777",
     "description": "Twelve vinyl stickers to cover the logo on your laptop."},
    {"id": "7", "name": "Pipeline Cap", "price": 16, "category": "Apparel", "art": "cap", "color": "#0369a1",
     "description": "Adjustable cap. Green builds only."},
    {"id": "8", "name": "Hydration Bottle", "price": 22, "category": "Accessories", "art": "bottle", "color": "#15803d",
     "description": "750 ml steel bottle that stays cold through a whole migration window."},
    {"id": "9", "name": "Laptop Backpack", "price": 59, "category": "Accessories", "art": "bag", "color": "#334155",
     "description": "Padded 16 inch sleeve, charger pocket and room for the spare cables."},
]

REQUESTS = Counter("shop_requests_total", "Requests handled", ["app", "path", "status"])


# One ID per customer request. It travels to every service, so one search in the logs shows the whole story.
REQUEST_ID = contextvars.ContextVar("request_id", default="")


def log(level, message, **fields):
    """One JSON line per event. Fluent Bit sends these lines to CloudWatch Logs."""
    if REQUEST_ID.get():
        fields["request_id"] = REQUEST_ID.get()
    print(json.dumps({"level": level, "service": SERVICE, "message": message, **fields}), flush=True)


app = FastAPI()


@app.middleware("http")
async def count_and_log(request: Request, call_next):
    REQUEST_ID.set(request.headers.get("x-request-id") or uuid.uuid4().hex[:12])
    response = await call_next(request)
    route = request.scope.get("route")
    path = route.path if route else "unknown"
    if path not in ("/healthz", "/metrics"):
        REQUESTS.labels(SERVICE, path, str(response.status_code)).inc()
        level = "ERROR" if response.status_code >= 500 else "INFO"
        log(level, f"{request.method} {path} {response.status_code}", status=response.status_code)
    return response


@app.get("/healthz")
def healthz():
    return {"ok": True}


@app.get("/metrics")
def metrics():
    return Response(generate_latest(), media_type=CONTENT_TYPE_LATEST)


# ---------------------------------------------------------------- catalog
if SERVICE == "catalog":
    @app.get("/products")
    def products():
        return PRODUCTS

    @app.get("/products/{product_id}")
    def product(product_id: str):
        found = [p for p in PRODUCTS if p["id"] == product_id]
        if not found:
            raise HTTPException(404, "no such product")
        return found[0]


# ---------------------------------------------------------------- cart
if SERVICE == "cart":
    CARTS = {}
    ORDERS = {}

    @app.get("/cart/{session}")
    def get_cart(session: str):
        return CARTS.get(session, [])

    @app.post("/cart/{session}/{product_id}")
    def add_to_cart(session: str, product_id: str):
        CARTS.setdefault(session, []).append(product_id)
        return CARTS[session]

    @app.post("/cart/{session}/{product_id}/remove")
    def remove_one(session: str, product_id: str):
        if product_id in CARTS.get(session, []):
            CARTS[session].remove(product_id)
        return CARTS.get(session, [])

    @app.get("/orders/{session}")
    def get_orders(session: str):
        return ORDERS.get(session, [])

    @app.post("/orders/{session}")
    def save_order(session: str, total: int, items: int):
        order = {"id": uuid.uuid4().hex[:8].upper(), "total": total, "items": items,
                 "time": time.strftime("%d %b %Y, %H:%M UTC", time.gmtime())}
        ORDERS[session] = ORDERS.get(session, [])[-19:] + [order]
        log("INFO", "order saved", order_id=order["id"], amount=total)
        return order

    @app.delete("/cart/{session}")
    def empty_cart(session: str):
        CARTS.pop(session, None)
        return []


# ---------------------------------------------------------------- payment
if SERVICE == "payment":
    @app.post("/pay")
    def pay(amount: int):
        if random.random() < float(os.getenv("PAYMENT_FAIL_RATE", "0")):
            log("ERROR", "payment gateway timeout: no answer from the card processor", amount=amount)
            raise HTTPException(504, "payment gateway timeout")
        log("INFO", "payment accepted", amount=amount)
        return {"paid": amount}


# ---------------------------------------------------------------- web (the pages)
if SERVICE == "web":
    def pass_request_id(upstream_request):
        upstream_request.headers["x-request-id"] = REQUEST_ID.get()

    client = httpx.Client(timeout=5, event_hooks={"request": [pass_request_id]})

    def session_of(request):
        return request.cookies.get("session") or uuid.uuid4().hex

    def cart_count(session):
        """The number on the cart icon. If the cart service is down, the rest of the page still works."""
        try:
            return len(client.get(f"{CART}/cart/{session}").raise_for_status().json())
        except httpx.HTTPError as error:
            log("WARNING", f"cart count not available: {type(error).__name__}")
            return None

    def page(request, body, status=200, session=None, **header):
        session = session or session_of(request)
        response = HTMLResponse(ui.layout(body, cart_count(session), **header), status_code=status)
        response.set_cookie("session", session)
        return response

    def go_to(url, session):
        response = RedirectResponse(url, status_code=303)
        response.set_cookie("session", session)
        return response

    def sorry(request, title, text):
        reference = f"Reference: <code>{REQUEST_ID.get()}</code>"
        return page(request, ui.message("bad", "!", title, f"{text}<br><br>{reference}"), status=502)

    @app.exception_handler(httpx.HTTPError)
    def upstream_down(request: Request, error: httpx.HTTPError):
        host = error.request.url.host
        log("ERROR", f"cannot reach {host}: {type(error).__name__}", url=str(error.request.url))
        return sorry(request, "Something went wrong", "We could not complete that just now. Please try again in a minute.")

    @app.get("/")
    def home(request: Request, category: str = "", q: str = ""):
        products = client.get(f"{CATALOG}/products").raise_for_status().json()
        if category:
            products = [p for p in products if p["category"] == category]
        if q:
            products = [p for p in products if q.lower() in (p["name"] + " " + p["description"]).lower()]
            log("INFO", "product search", query=q[:80], results=len(products))
        return page(request, ui.home(products, category, q), category=category, query=q)

    @app.get("/product/{product_id}")
    def product_detail(product_id: str, request: Request):
        answer = client.get(f"{CATALOG}/products/{product_id}")
        if answer.status_code == 404:
            return page(request, ui.message("none", "?", "Product not found", "We do not sell that."), status=404)
        return page(request, ui.product_page(answer.raise_for_status().json()))

    @app.post("/cart/add/{product_id}")
    def add(product_id: str, request: Request):
        session = session_of(request)
        client.get(f"{CATALOG}/products/{product_id}").raise_for_status()
        client.post(f"{CART}/cart/{session}/{product_id}").raise_for_status()
        return go_to("/cart", session)

    @app.post("/cart/remove/{product_id}")
    def remove(product_id: str, request: Request):
        session = session_of(request)
        client.post(f"{CART}/cart/{session}/{product_id}/remove").raise_for_status()
        return go_to("/cart", session)

    def cart_lines(session):
        """[(product, quantity)] and the total price."""
        ids = client.get(f"{CART}/cart/{session}").raise_for_status().json()
        lines = [(client.get(f"{CATALOG}/products/{i}").raise_for_status().json(), n) for i, n in Tally(ids).items()]
        return lines, sum(p["price"] * n for p, n in lines)

    def empty_cart_page(request, session):
        return page(request, ui.message("none", "○", "Your cart is empty", "Add something you like."), session=session)

    @app.get("/cart")
    def cart(request: Request):
        session = session_of(request)
        lines, total = cart_lines(session)
        if not lines:
            return empty_cart_page(request, session)
        return page(request, ui.cart_page(lines, total), session=session)

    @app.get("/checkout")
    def checkout_form(request: Request):
        session = session_of(request)
        lines, total = cart_lines(session)
        if not lines:
            return go_to("/cart", session)
        return page(request, ui.checkout_page(total), session=session)

    @app.post("/checkout")
    def checkout(request: Request):
        session = session_of(request)
        lines, total = cart_lines(session)
        if not lines:
            return go_to("/cart", session)
        answer = client.post(f"{PAYMENT}/pay", params={"amount": total})
        if answer.status_code != 200:
            log("ERROR", "checkout failed: payment was not accepted", amount=total, payment_status=answer.status_code)
            return sorry(request, "Payment failed", "You have not been charged and your cart is saved. Please try again.")
        items = sum(n for _, n in lines)
        order = client.post(f"{CART}/orders/{session}", params={"total": total, "items": items}).raise_for_status().json()
        client.delete(f"{CART}/cart/{session}").raise_for_status()
        return go_to(f"/orders/{order['id']}", session)

    def orders_of(session):
        return client.get(f"{CART}/orders/{session}").raise_for_status().json()

    @app.get("/orders")
    def orders(request: Request):
        return page(request, ui.orders_page(orders_of(session_of(request))))

    @app.get("/orders/{order_id}")
    def order_placed(order_id: str, request: Request):
        order = next((o for o in orders_of(session_of(request)) if o["id"] == order_id), None)
        if not order:
            return page(request, ui.message("none", "?", "Order not found", "We cannot find that order."), status=404)
        text = f"Order <code>{order['id']}</code> · you paid {ui.money(order['total'])}."
        return page(request, ui.message("ok", "✓", "Thank you for your order", text, "/orders", "View my orders"))


# ---------------------------------------------------------------- faults and traffic
def leak_memory(mb_per_second):
    """Keeps allocating until the container passes its memory limit and Kubernetes kills it (OOMKilled)."""
    hoard = []
    while True:
        hoard.append(b"x" * (mb_per_second * 1024 * 1024))
        log("WARNING", "cart cache keeps growing", cache_mb=len(hoard) * mb_per_second)
        time.sleep(1)


def browse():
    """A customer who never stops shopping."""
    while True:
        with httpx.Client(base_url=WEB, timeout=10, follow_redirects=True) as shopper:
            try:
                shopper.get("/")
                if random.random() < 0.3:
                    shopper.get("/", params=random.choice([{"category": "Books"}, {"category": "Apparel"}, {"q": "mug"}]))
                for _ in range(random.randint(1, 3)):
                    product = random.choice(PRODUCTS)["id"]
                    shopper.get(f"/product/{product}")
                    shopper.post(f"/cart/add/{product}")
                if random.random() < 0.7:
                    shopper.post("/checkout")
            except httpx.HTTPError as error:
                log("ERROR", f"edshopper is not reachable: {type(error).__name__}")
        time.sleep(random.uniform(0.5, 1.5))


if __name__ == "__main__":
    if SERVICE == "traffic":
        log("INFO", "traffic started")
        browse()
    if int(os.getenv("LEAK_MB_PER_SECOND", "0")):
        threading.Thread(target=leak_memory, args=(int(os.getenv("LEAK_MB_PER_SECOND")),), daemon=True).start()
    for _ in range(int(os.getenv("BURN_CPU", "0"))):
        subprocess.Popen([sys.executable, "-c", "while True: pass"])          # one busy process per unit
        log("WARNING", "background job started: recalculating all recommendations")
    log("INFO", f"{SERVICE} started on port {PORT}")
    uvicorn.run(app, host="0.0.0.0", port=PORT, log_level="warning", access_log=False)

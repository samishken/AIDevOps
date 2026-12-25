"""How edshopper looks. Only HTML and CSS here: the logic is in app.py."""
import base64
from html import escape
from pathlib import Path


def data_uri(name):
    """A picture from this folder, put straight into the page, so no extra request is needed for it."""
    return "data:image/png;base64," + base64.b64encode(Path(__file__).with_name(name).read_bytes()).decode()


LOGO, ICON = data_uri("logo.png"), data_uri("icon.png")

CSS = """
:root{--bg:#f4f6fa;--card:#fff;--ink:#0f172a;--muted:#64748b;--line:#e2e8f0;--accent:#c2410c;--brand:#f15a29;--dark:#0f172a}
*{box-sizing:border-box}
body{margin:0;font:15px/1.5 system-ui,-apple-system,"Segoe UI",sans-serif;background:var(--bg);color:var(--ink);min-height:100vh;display:flex;flex-direction:column}
a{color:inherit;text-decoration:none}
.wrap{width:100%;max-width:1120px;margin:0 auto;padding-inline:20px}
header{background:var(--card);border-bottom:1px solid var(--line);position:sticky;top:0;z-index:2}
header .wrap{display:flex;align-items:center;gap:24px;height:68px}
.logo{display:flex;flex:none} .logo img{height:38px;width:auto}
.search{flex:1;display:flex;gap:8px;max-width:520px}
.search input{flex:1;min-width:0;border:1px solid var(--line);background:var(--bg);border-radius:8px;padding:9px 14px;font:inherit}
.links{margin-left:auto;display:flex;gap:18px;align-items:center;white-space:nowrap}
.badge{background:var(--accent);color:#fff;border-radius:999px;padding:1px 8px;font-size:12px;font-weight:700;margin-left:4px}
nav.cats{background:var(--card);border-bottom:1px solid var(--line)}
nav.cats .wrap{display:flex;gap:6px;padding-block:8px;overflow-x:auto}
nav.cats a{padding:5px 14px;border-radius:999px;color:var(--muted)}
nav.cats a.on{background:var(--dark);color:#fff}
main{flex:1;padding-block:24px 40px}
.hero{background:linear-gradient(120deg,#111827,#7c2d12 55%,#f15a29);color:#fff;border-radius:16px;padding:34px 36px;margin-bottom:24px}
.hero h1{margin:0 0 6px;font-size:30px;letter-spacing:-.5px} .hero p{margin:0;opacity:.9}
h2{margin:0 0 16px;font-size:20px}
.grid{display:grid;gap:18px;grid-template-columns:repeat(auto-fill,minmax(230px,1fr))}
.card{background:var(--card);border:1px solid var(--line);border-radius:14px;overflow:hidden}
.product{display:flex;flex-direction:column;transition:box-shadow .15s,transform .15s}
.product:hover{box-shadow:0 10px 24px rgba(15,23,42,.10);transform:translateY(-2px)}
.art{display:block;width:100%;aspect-ratio:4/3}
.info{padding:12px 14px 14px;display:flex;flex-direction:column;gap:6px;flex:1}
.cat{font-size:11px;text-transform:uppercase;letter-spacing:.8px;color:var(--muted)}
.name{font-weight:600}
.buy{display:flex;justify-content:space-between;align-items:center;margin-top:auto;gap:8px}
.price{font-size:18px;font-weight:700}
button,.btn{background:var(--accent);color:#fff;border:0;border-radius:9px;padding:9px 16px;font:inherit;font-weight:600;cursor:pointer;display:inline-block}
button:hover,.btn:hover{filter:brightness(1.08)}
.search button{background:#334155}
.detail{display:grid;grid-template-columns:1fr 1fr;gap:28px;padding:24px}
.detail .art{border-radius:12px} .detail h1{margin:6px 0 10px;font-size:28px}
.stock{color:#15803d;font-weight:600;font-size:13px}
.two{display:grid;grid-template-columns:1fr 320px;gap:20px;align-items:start}
.pad{padding:20px}
.line{display:flex;align-items:center;gap:14px;padding:14px 18px;border-bottom:1px solid var(--line)}
.line:last-child{border-bottom:0}
.line .art{width:84px;flex:none;border-radius:8px}
.line .grow{flex:1;min-width:0}
.qty{display:flex;align-items:center;gap:8px}
.qty button{background:var(--bg);color:var(--ink);border:1px solid var(--line);width:30px;padding:3px 0}
.sum{display:flex;justify-content:space-between;padding:5px 0;color:var(--muted)}
.sum.total{color:var(--ink);font-size:19px;font-weight:700;border-top:1px solid var(--line);margin-top:8px;padding-top:12px}
.wide{width:100%;text-align:center;margin-top:12px}
label{display:block;font-size:13px;color:var(--muted);margin-bottom:12px}
label input{display:block;width:100%;margin-top:4px;padding:10px 12px;border:1px solid var(--line);border-radius:9px;font:inherit;color:var(--ink)}
.pay{border:2px solid var(--brand);border-radius:10px;padding:12px 14px;background:#fff4ef}
.message{max-width:560px;margin:30px auto;text-align:center;padding:36px 28px}
.message .icon{width:60px;height:60px;border-radius:50%;margin:0 auto 14px;display:grid;place-items:center;font-size:30px;color:#fff}
.ok .icon{background:#16a34a} .bad .icon{background:#dc2626} .none .icon{background:#94a3b8}
code{background:var(--bg);border:1px solid var(--line);border-radius:6px;padding:2px 8px;font-size:13px}
footer{background:var(--card);border-top:1px solid var(--line);color:var(--muted);font-size:13px;padding:18px 0}
@media(max-width:760px){
 header .wrap{flex-wrap:wrap;height:auto;padding-block:10px;gap:10px} .search{order:3;flex-basis:100%;max-width:none}
 .two,.detail{grid-template-columns:1fr} .line{flex-wrap:wrap} .hero{padding:24px}
}
"""

CATEGORIES = ["Books", "Apparel", "Accessories"]

# One drawing per product, so the store has pictures without downloading anything from the internet.
SHAPES = {
    "book": '<path d="M62 22h68a8 8 0 0 1 8 8v90H70a8 8 0 0 1-8-8z" fill="#fff"/><path d="M62 112a8 8 0 0 1 8-8h68" stroke="#0f172a" stroke-width="3" fill="none" opacity=".25"/><rect x="78" y="42" width="44" height="7" rx="3" fill="#0f172a" opacity=".6"/><rect x="78" y="56" width="30" height="5" rx="2" fill="#0f172a" opacity=".3"/>',
    "shirt": '<path d="M78 28l-30 18 12 24 14-7v57h52V63l14 7 12-24-30-18c-4 10-14 14-22 14s-18-4-22-14z" fill="#fff"/>',
    "mug": '<rect x="62" y="40" width="62" height="76" rx="10" fill="#fff"/><path d="M124 56h8a18 18 0 0 1 0 36h-8" stroke="#fff" stroke-width="10" fill="none"/>',
    "hoodie": '<path d="M76 38c4-20 44-20 48 0l24 14 6 66h-22l-4-44v50H72V74l-4 44H46l6-66z" fill="#fff"/><path d="M82 40c4 18 32 18 36 0" stroke="#0f172a" stroke-width="3" fill="none" opacity=".3"/>',
    "sticker": '<circle cx="82" cy="62" r="30" fill="#fff"/><rect x="100" y="64" width="48" height="48" rx="10" fill="#fff" opacity=".85"/><path d="M72 62l8 8 16-18" stroke="#0f172a" stroke-width="6" fill="none" opacity=".5"/>',
    "cap": '<path d="M52 94c0-34 22-54 48-54s48 20 48 54z" fill="#fff"/><path d="M100 94h62c4 0 5 12-2 12h-60z" fill="#fff" opacity=".8"/><circle cx="100" cy="40" r="6" fill="#fff"/>',
    "bottle": '<rect x="88" y="18" width="24" height="18" rx="4" fill="#fff" opacity=".8"/><path d="M82 46c0-8 6-10 6-10h24s6 2 6 10v76a10 10 0 0 1-10 10H92a10 10 0 0 1-10-10z" fill="#fff"/>',
    "bag": '<path d="M80 40c0-26 40-26 40 0" stroke="#fff" stroke-width="9" fill="none"/><rect x="58" y="38" width="84" height="90" rx="22" fill="#fff"/><rect x="74" y="82" width="52" height="32" rx="8" fill="#0f172a" opacity=".18"/>',
}


def art(product):
    return (f'<svg class="art" viewBox="0 0 200 150" role="img" aria-label="{escape(product["name"])}">'
            f'<rect width="200" height="150" fill="{product["color"]}"/>{SHAPES[product["art"]]}</svg>')


def money(amount):
    return f"${amount:,}"


def layout(body, cart_count, category="", query=""):
    chips = "".join(
        f'<a class="{"on" if name == (category or ("All" if not query else "")) else ""}" href="{"/" if name == "All" else "/?category=" + name}">{name}</a>'
        for name in ["All", *CATEGORIES])
    badge = "–" if cart_count is None else cart_count
    return f"""<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>edshopper</title><link rel="icon" href="{ICON}"><style>{CSS}</style></head><body>
<header><div class="wrap"><a class="logo" href="/"><img src="{LOGO}" alt="edshopper"></a>
<form class="search" action="/"><input name="q" value="{escape(query)}" placeholder="Search products" aria-label="Search products"><button>Search</button></form>
<div class="links"><a href="/orders">My orders</a><a href="/cart">Cart<span class="badge">{badge}</span></a></div></div></header>
<nav class="cats"><div class="wrap">{chips}</div></nav>
<main class="wrap">{body}</main>
<footer><div class="wrap">edshopper by EDUeki · Gear for people on call · Demo store: no real payments are taken and nothing is shipped.</div></footer>
</body></html>"""


def add_button(product, label="Add to cart"):
    return f'<form method="post" action="/cart/add/{product["id"]}"><button>{label}</button></form>'


def home(products, category, query):
    cards = "".join(
        f'<div class="card product"><a href="/product/{p["id"]}">{art(p)}</a><div class="info">'
        f'<span class="cat">{p["category"]}</span><a class="name" href="/product/{p["id"]}">{escape(p["name"])}</a>'
        f'<div class="buy"><span class="price">{money(p["price"])}</span>{add_button(p)}</div></div></div>' for p in products)
    hero = "" if category or query else (
        '<section class="hero"><h1>Gear for people on call</h1><p>Books, apparel and desk essentials for DevOps and platform engineers.</p></section>')
    title = f'Results for “{escape(query)}”' if query else (escape(category) or "All products")
    grid = f'<div class="grid">{cards}</div>' if products else '<p>No products found. <a class="btn" href="/">See all products</a></p>'
    return f"{hero}<h2>{title}</h2>{grid}"


def product_page(p):
    return (f'<div class="card detail">{art(p)}<div><span class="cat">{p["category"]}</span><h1>{escape(p["name"])}</h1>'
            f'<p class="price">{money(p["price"])}</p><p>{escape(p["description"])}</p>'
            f'<p class="stock">In stock · ships in 2 days</p>{add_button(p)}</div></div>')


def summary(total, extra=""):
    return (f'<div class="card pad"><h2>Order summary</h2><div class="sum"><span>Subtotal</span><span>{money(total)}</span></div>'
            f'<div class="sum"><span>Delivery</span><span>Free</span></div>'
            f'<div class="sum total"><span>Total</span><span>{money(total)}</span></div>{extra}</div>')


def cart_page(lines, total):
    rows = "".join(
        f'<div class="line">{art(p)}<div class="grow"><div class="name">{escape(p["name"])}</div><span class="cat">{money(p["price"])} each</span></div>'
        f'<div class="qty"><form method="post" action="/cart/remove/{p["id"]}"><button aria-label="Remove one">−</button></form>'
        f'<b>{quantity}</b><form method="post" action="/cart/add/{p["id"]}"><button aria-label="Add one">+</button></form></div>'
        f'<b>{money(p["price"] * quantity)}</b></div>' for p, quantity in lines)
    checkout = '<a class="btn wide" href="/checkout">Proceed to checkout</a>'
    return f'<h2>Your cart</h2><div class="two"><div class="card">{rows}</div>{summary(total, checkout)}</div>'


def checkout_page(total):
    return f"""<h2>Checkout</h2><form method="post" action="/checkout" class="two"><div class="card pad">
<h2>Delivery details</h2>
<label>Full name<input name="name" value="Demo Customer"></label>
<label>Address<input name="address" value="12 Pipeline Street"></label>
<label>City<input name="city" value="Austin"></label>
<h2>Payment</h2><div class="pay">Demo card ending 4242. No card details are asked for or stored.</div>
</div>{summary(total, '<button class="wide">Place order</button>')}</form>"""


def message(kind, symbol, title, text, link="/", link_text="Continue shopping"):
    return (f'<div class="card message {kind}"><div class="icon">{symbol}</div><h2>{title}</h2><p>{text}</p>'
            f'<a class="btn" href="{link}">{link_text}</a></div>')


def orders_page(orders):
    if not orders:
        return message("none", "○", "No orders yet", "Your orders will appear here.")
    rows = "".join(
        f'<div class="line"><div class="grow"><div class="name">Order {escape(o["id"])}</div><span class="cat">{escape(o["time"])} · {o["items"]} item(s)</span></div>'
        f'<b>{money(o["total"])}</b></div>' for o in reversed(orders))
    return f'<h2>My orders</h2><div class="card">{rows}</div>'

"""Employer pages: product reference list and printable QR cards (docs/06 employer journeys; SAFE-018).

A QR card is a COMPANION to the postings the law requires, never a substitute for them: every card and the list say so. Each QR opens the
worker app on the identity-confirmation screen for that product (`#/p/<productId>?qr=1`), never directly on safety text, so scanning
cannot select a product silently. Every QR is decoded again after encoding and the build fails if it does not read back identically.
Nothing here computes, confirms or implies re-entry (REI) or WPS clearance.
"""

from __future__ import annotations

import base64
import html
import re
from typing import Any
from urllib.parse import quote

import cv2
import numpy as np

QR_MODULE_PX = 8
BORDER = 4  # quiet zone, in modules
SAFE_BASE = re.compile(r"^https?://[A-Za-z0-9.\-:]+(/[A-Za-z0-9._~\-/]*)?$")
PRODUCT_ID = re.compile(r"^\d{1,6}-\d{1,5}(-\d{1,6})?$")


class QrError(RuntimeError):
    pass


def deep_link(base_url: str, product_id: str) -> str:
    if not SAFE_BASE.match(base_url):
        raise ValueError("base URL must be http(s) with a plain host and path")
    if not PRODUCT_ID.match(product_id):
        raise ValueError(f"not an EPA registration number: {product_id!r}")
    return f"{base_url.rstrip('/')}/#/p/{quote(product_id, safe='')}?qr=1"


def qr_png(url: str) -> bytes:
    """PNG of a QR code for `url`, verified by decoding it back. Raises QrError if the round trip does not return the same URL."""
    enc = cv2.QRCodeEncoder.create()
    modules = enc.encode(url)
    if modules is None or modules.size == 0:
        raise QrError("encoder returned nothing")
    binary = np.where(np.asarray(modules) > 0, 255, 0).astype(np.uint8)
    scaled = np.kron(binary, np.ones((QR_MODULE_PX, QR_MODULE_PX), dtype=np.uint8)).astype(np.uint8)
    pad = BORDER * QR_MODULE_PX
    img = cv2.copyMakeBorder(scaled, pad, pad, pad, pad, cv2.BORDER_CONSTANT, value=255)
    ok, buf = cv2.imencode(".png", img)
    if not ok:
        raise QrError("PNG encoding failed")
    png = buf.tobytes()
    back = decode_png(png)
    if back != url:
        raise QrError(f"QR round trip failed: encoded {url!r}, decoded {back!r}")
    return png


def decode_png(png: bytes) -> str:
    arr = cv2.imdecode(np.frombuffer(png, np.uint8), cv2.IMREAD_GRAYSCALE)
    if arr is None:
        return ""
    text, _pts, _ = cv2.QRCodeDetector().detectAndDecode(arr)
    return str(text)


def _e(s: Any) -> str:
    return html.escape(str(s), quote=True)


STYLE = """
body{font:16px/1.4 system-ui,"Segoe UI",sans-serif;margin:1.2rem;color:#111}
h1{font-size:1.4rem} h2{font-size:1.1rem;margin:.2rem 0}
.note{border:2px solid #7a4a00;background:#fff4d6;padding:.6rem .8rem;border-radius:6px;margin:.8rem 0}
.demo{border-color:#c62828;background:#fde8e8;font-weight:700}
table{border-collapse:collapse;width:100%} th,td{border:1px solid #bbb;padding:.35rem .5rem;text-align:left;vertical-align:top} th{background:#f0f0f0}
.cards{display:grid;grid-template-columns:repeat(auto-fill,minmax(300px,1fr));gap:1rem;margin-top:1rem}
.card{border:2px solid #111;border-radius:8px;padding:.8rem;break-inside:avoid;page-break-inside:avoid;position:relative}
.card img{width:200px;height:200px;image-rendering:pixelated;display:block;margin:.4rem 0}
.card .reg{font-weight:700;font-size:1.1rem} .small{font-size:.8rem;color:#333}
.watermark{position:absolute;top:.4rem;right:.6rem;color:#c62828;font-weight:800;border:2px solid #c62828;padding:0 .4rem;transform:rotate(-6deg)}
@media print{.noprint{display:none}.cards{grid-template-columns:repeat(2,1fr)}body{margin:.4in}}
"""

# Bilingual card footer. Interface text authored by the project, not safety content, and flagged NEEDS_NATIVE_REVIEW in docs/20.
# ev-allow-spanish: card chrome (not pesticide instructions); a native speaker must review before printing for real use
FOOTER_ES = "Material de apoyo. No sustituye la etiqueta del producto, los avisos exigidos por la ley ni la capacitación."  # ev-allow-spanish: card chrome
FOOTER_EN = "Supporting material. It does not replace the product label, legally required postings or training."
SCAN_ES = "Escanee con la cámara del teléfono"  # ev-allow-spanish: card chrome
SCAN_EN = "Scan with the phone camera"
REI_NOTE = "This page does not calculate or confirm re-entry intervals (REI) or WPS clearance. Follow the label and your posted WPS information."


def build_employer_page(index: dict[str, Any], base_url: str) -> str:
    """One static HTML page: the reference list, then a printable QR card per product. No script; safe to host anywhere."""
    products = index.get("products", [])
    synthetic_any = bool(index.get("synthetic"))
    rows, cards = [], []
    for p in products:
        pid = p["productId"]
        latest = max(p["labels"], key=lambda l: (l.get("acceptedDate") or "", l["labelFileId"])) if p["labels"] else None
        link = deep_link(base_url, pid)
        img = base64.b64encode(qr_png(link)).decode("ascii")
        syn = bool(latest and latest.get("synthetic"))
        cov = (latest or {}).get("coverage", {})
        per_source = ", ".join(f"{k} {v['count']}" for k, v in cov.items() if isinstance(v, dict) and v.get("count"))
        rows.append(
            f"<tr><td>{_e(p['name'])}{' <b>(DEMO)</b>' if syn else ''}</td><td>EPA {_e(pid)}</td><td>{_e(p.get('registrant', ''))}</td>"
            f"<td>{_e((latest or {}).get('acceptedDate') or '')}<br><span class=small>{_e((latest or {}).get('labelFileId') or '')}</span></td>"
            f"<td>{_e(per_source or 'no Spanish text published')}{'' if (latest or {}).get('complete', True) else '<br><b>some label pages unreadable</b>'}</td></tr>")
        cards.append(
            f"<section class=card>{'<span class=watermark>DEMO</span>' if syn else ''}<h2>{_e(p['name'])}</h2><p class=reg>EPA {_e(pid)}</p>"
            f"<img src=\"data:image/png;base64,{img}\" alt=\"QR code for {_e(p['name'])}\" width=200 height=200>"
            f"<p>{_e(SCAN_ES)}<br><span class=small>{_e(SCAN_EN)}</span></p><p class=small>{_e(link)}</p>"
            f"<p class=small>{_e(FOOTER_ES)}<br>{_e(FOOTER_EN)}</p></section>")
    demo = "<p class='note demo'>DEMONSTRATION DATA. Do not print these cards for real use.</p>" if synthetic_any else ""
    return (
        "<!doctype html><html lang=en><head><meta charset=utf-8><meta name=viewport content='width=device-width,initial-scale=1'>"
        "<meta http-equiv=Content-Security-Policy content=\"default-src 'none'; img-src data:; style-src 'unsafe-inline'\">"
        f"<title>Etiqueta Viva - employer reference</title><style>{STYLE}</style></head><body>"
        f"<h1>Etiqueta Viva: product reference and QR cards</h1>{demo}"
        f"<p class=note><b>Companion material only.</b> QR cards supplement, and never replace, the label, the safety information and the postings that the law requires. {_e(REI_NOTE)}</p>"
        "<h2>Products</h2><table><thead><tr><th>Product</th><th>EPA reg. no.</th><th>Registrant</th><th>Label version</th><th>Spanish text published, by source</th></tr></thead>"
        f"<tbody>{''.join(rows) or '<tr><td colspan=5>No products have been published.</td></tr>'}</tbody></table>"
        "<p class=small>Spanish text is shown to workers only when it comes from a human-verified EPA guide entry, a person-confirmed pairing on the same registered label, "
        "or a translation written by one person and approved by another. Sources are counted separately; they are not combined into one percentage.</p>"
        f"<h2>QR cards</h2><p class=noprint>Print this page. Each card opens the app on the screen where the worker confirms the product against the container.</p><div class=cards>{''.join(cards)}</div>"
        "</body></html>")

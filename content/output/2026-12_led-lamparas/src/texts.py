#!/usr/bin/env python3
import json, datetime, csv, os
items = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "copy.json")))
OUT = os.environ.get("OUT", "/tmp/lamps/out")
COMMON = """✅ Lámpara LED de 50 cm con sensor de movimiento (3 m, 120°)
✅ Batería recargable USB-C · 4 modos · imán + adhesivo 3M
💰 Por mayor: 20–49 u. 28 Bs · 50–199 u. 27 Bs · 200–499 u. 26 Bs · 500+ u. 25 Bs
🏷️ Precio sugerido al público: 40 Bs
📦 Pedido mínimo 20 unidades · Stock en Santa Cruz · Pago con QR
📩 Escríbenos por mensaje privado"""
TAGS = "#Bolivia #SantaCruz #VentaPorMayor #Mayorista #Emprendedores #LamparaLED #SensorDeMovimiento #Solidora"
start = datetime.date(2026, 12, 8)
rows = []
md = ["# 60 роликов: заголовки и описания\n"]
for i, it in enumerate(items):
    n = i + 1
    day = start + datetime.timedelta(days=i // 2)
    slot = "12:00" if i % 2 == 0 else "19:00"
    title = it["t"].replace("|", " ")
    desc = f"{title}\n\n{it['h']}\n\n{COMMON}\n\n{TAGS}"
    open(f"{OUT}/{n:02d}.txt", "w").write(desc + "\n")
    rows.append([n, day.isoformat(), slot, f"{n:02d}.mp4", title, it["p"]])
    md.append(f"## {n:02d} · боли {it['p']}\n\n**Заголовок:** {title}\n\n```\n{desc}\n```\n")
open(f"{OUT}/descripciones.md", "w").write("\n".join(md))
print(len(rows))

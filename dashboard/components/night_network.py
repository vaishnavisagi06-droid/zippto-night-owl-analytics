from __future__ import annotations

import json
from pathlib import Path

import pandas as pd
import streamlit as st

ROOT = Path(__file__).resolve().parents[2]


CITY_SCENES = {
    "Bengaluru": {
        "state": "Karnataka", "accent": "#8fb99c", "water": False,
        "landmarks": ["Vidhana Soudha", "Bengaluru Palace", "UB City"],
        "description": "Neo-Dravidian civic landmark · Tudor palace silhouette · glass commercial towers",
        "insight": "A broad civic core framed by palace roofs and the UB City-inspired skyline.",
    },
    "Mumbai": {
        "state": "Maharashtra", "accent": "#87b9c7", "water": True,
        "landmarks": ["Gateway of India", "Chhatrapati Shivaji Maharaj Terminus", "Bandra–Worli Sea Link"],
        "description": "Harbour arch · Gothic railway terminal · cable-stayed coastal bridge",
        "insight": "A harbour edge, historic terminal roofline and cable-stayed bridge anchor the coast.",
    },
    "Gurugram": {
        "state": "Haryana", "accent": "#8fb5cd", "water": False,
        "landmarks": ["Cyber Hub", "Millennium City skyline"],
        "description": "Contemporary commercial pavilion · dense glass corporate towers",
        "insight": "A compact commercial hub sits within a taller, modern corporate skyline.",
    },
    "Hyderabad": {
        "state": "Telangana", "accent": "#c3a3ce", "water": False,
        "landmarks": ["Charminar", "Golconda Fort", "HITEC City"],
        "description": "Four-minaret historic monument · fortified stone ramparts · glass office towers",
        "insight": "Historic stone forms and the HITEC City-inspired towers contrast across the scene.",
    },
}


def normalize_scene_selection(city: str, landmark: str | None = None, store_id: str | None = None,
                              valid_store_ids: set[str] | None = None) -> dict[str, str | None]:
    """Keep the optional focus target valid for the active city."""
    active = city if city in CITY_SCENES else "Bengaluru"
    selected_landmark = landmark if landmark in CITY_SCENES[active]["landmarks"] else None
    valid = valid_store_ids or set()
    selected_store = store_id if store_id in valid else None
    return {"city": active, "landmark": selected_landmark, "store": selected_store}


def network_payload(frame: pd.DataFrame, city: str) -> dict:
    """Aggregate actual validated orders into schematic store and hour activity."""
    subset = frame.loc[frame["city"] == city].copy()
    if subset.empty:
        store_ids = sorted(pd.read_csv(ROOT / "data/raw/stores.csv").loc[lambda x: x.city == city, "store_id"].astype(str).unique())
        stores = pd.DataFrame({"store_id": store_ids})
    else:
        stores = pd.DataFrame({"store_id": sorted(subset["store_id"].dropna().astype(str).unique())})
    # Keep enabled store nodes even when filters leave a store without an order.
    store_dim = pd.read_csv(ROOT / "data/raw/stores.csv", dtype={"store_id": "string"})
    store_dim = store_dim.loc[(store_dim["city"] == city) & store_dim["night_enabled"].astype(bool)]
    ids = sorted(store_dim["store_id"].astype(str).unique())
    stores = pd.DataFrame({"store_id": ids})
    if subset.empty:
        agg = pd.DataFrame(columns=["store_id", "night_orders", "order_count", "net_gmv", "contribution_inr", "rider_cost_inr", "on_time", "avg_delivery"])
        hourly = pd.DataFrame(columns=["store_id", "hour_ist", "orders"])
    else:
        agg = subset.groupby("store_id", dropna=True).agg(
            order_count=("order_id", "size"), net_gmv=("net_gmv", "sum"),
            contribution_inr=("contribution_inr", "sum"), rider_cost_inr=("rider_cost_inr", "sum"),
            avg_delivery=("delivered_minutes_num", "mean"),
        ).reset_index()
        night_frame = subset.loc[subset["daypart"] == "night"].copy()
        night_frame["on_time_flag"] = night_frame["delivered_minutes_num"] <= night_frame["promised_minutes_num"]
        night = night_frame.groupby("store_id").agg(
            night_orders=("order_id", "size"), night_gmv=("net_gmv", "sum"),
            night_gross_gmv=("gmv_num", "sum"), night_contribution=("contribution_inr", "sum"),
            night_rider_cost=("rider_cost_inr", "sum"), night_on_time=("on_time_flag", "sum"),
            night_avg_delivery=("delivered_minutes_num", "mean"),
        ).reset_index()
        agg = agg.merge(night, on="store_id", how="left")
        hourly = night_frame.groupby(["store_id", "hour_ist"]).size().rename("orders").reset_index()
    stores = stores.merge(agg, on="store_id", how="left")
    for col in ["order_count", "night_orders", "net_gmv", "contribution_inr", "rider_cost_inr", "avg_delivery",
                "night_gmv", "night_gross_gmv", "night_contribution", "night_rider_cost", "night_on_time", "night_avg_delivery"]:
        if col not in stores:
            stores[col] = 0
        stores[col] = stores[col].fillna(0)
    stores["night_orders"] = stores["night_orders"].astype(int)
    stores["order_count"] = stores["order_count"].astype(int)
    stores["aov"] = stores["net_gmv"] / stores["order_count"].where(stores["order_count"] > 0, 1)
    stores["cm_per_order"] = stores["night_contribution"] / stores["night_orders"].where(stores["night_orders"] > 0, 1)
    stores["on_time_pct"] = 100 * stores["night_on_time"] / stores["night_orders"].where(stores["night_orders"] > 0, 1)
    if not subset.empty:
        night_refunds = subset.loc[subset["daypart"] == "night"].groupby("store_id")["refund_gmv"].sum().abs().reindex(stores.store_id).fillna(0).to_numpy()
        night_gross = stores["night_gross_gmv"].replace(0, 1).to_numpy()
        stores["refund_rate_pct"] = 100 * night_refunds / night_gross
    else:
        stores["refund_rate_pct"] = 0
    total_orders = int(subset.shape[0])
    night_orders = int((subset["daypart"] == "night").sum()) if not subset.empty else 0
    total_contribution = float(subset.loc[subset["daypart"] == "night", "contribution_inr"].sum()) if not subset.empty else 0.0
    hours = []
    for hour in range(4):
        h = subset.loc[(subset["daypart"] == "night") & (subset["hour_ist"] == hour)] if not subset.empty else subset
        hours.append({"hour": hour, "orders": int(len(h)), "gmv": float(h["net_gmv"].sum()) if len(h) else 0.0})
    store_records = []
    for _, row in stores.iterrows():
        store_records.append({
            "id": str(row["store_id"]), "orders": int(row["order_count"]), "nightOrders": int(row["night_orders"]),
            "gmv": float(row["night_gmv"]), "cm": float(row["night_contribution"]), "rider": float(row["night_rider_cost"]),
            "aov": float(row["night_gmv"] / row["night_orders"] if row["night_orders"] else 0), "cmPerOrder": float(row["cm_per_order"]),
            "onTimePct": float(row["on_time_pct"]), "avgDelivery": float(row["night_avg_delivery"]),
            "refundPct": float(row["refund_rate_pct"]),
        })
    return {"city": city, "stores": store_records, "hours": hours,
            "stats": {"orders": total_orders, "nightOrders": night_orders,
                      "contribution": total_contribution,
            "aov": float(subset.loc[subset["daypart"] == "night", "gmv_num"].mean()) if night_orders else 0,
                      "nightShare": night_orders / total_orders if total_orders else 0,
                      "onTimePct": 100 * float((subset["delivered_minutes_num"] <= subset["promised_minutes_num"]).mean()) if total_orders else 0},
            "activity": [{"store": str(r.store_id), "hour": int(r.hour_ist), "orders": int(r.orders)} for r in hourly.itertuples()]}


def _scene_html(data: dict) -> str:
    payload = json.dumps(data, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
    scene_defs = json.dumps(CITY_SCENES, ensure_ascii=False, separators=(",", ":"))
    return r'''<!doctype html><html><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1,maximum-scale=1,user-scalable=no">
<style>
*{box-sizing:border-box}body{margin:0;width:100%;max-width:100vw;background:#0c1118;color:#eaf0f4;font:12px Inter,ui-sans-serif,system-ui,-apple-system,BlinkMacSystemFont,"Segoe UI",sans-serif;overflow:hidden}.stage{width:100%;max-width:100vw;height:clamp(620px,72vh,730px);position:relative;isolation:isolate;background:radial-gradient(ellipse at 50% 42%,#263a46 0,#17232d 48%,#0a1118 100%);overflow:hidden;border:1px solid #334653;border-radius:17px}.canvas{position:absolute;inset:0;touch-action:none}.canvas canvas{display:block;width:100%;height:100%;touch-action:none;cursor:grab}.canvas canvas:active{cursor:grabbing}.top{position:absolute;z-index:3;top:16px;left:18px;right:18px;display:flex;align-items:flex-start;justify-content:space-between;gap:12px;pointer-events:none}.top>*{pointer-events:auto}.overline{font-size:9px;letter-spacing:1.8px;font-weight:700;color:#a9bac5}.title{font-size:21px;font-weight:650;letter-spacing:-.55px;margin-top:4px}.subtitle{font-size:11px;color:#b0bec7;margin-top:3px}.citytabs{display:flex;gap:4px;padding:4px;border:1px solid #435662;background:#101a23f2;border-radius:10px}.citytabs button,.control,.hour{background:transparent;border:0;color:#cad5db;font:inherit;cursor:pointer;transition:.2s}.citytabs button{padding:8px 10px;border-radius:7px;font-size:11px}.citytabs button.active{background:#304550;color:#fff;box-shadow:inset 0 0 0 1px #66818b}.pill{margin-top:10px;color:#c0cdd2;border:1px solid #52646b;background:#14242bea;border-radius:20px;padding:6px 9px;font-size:9px;letter-spacing:.35px;display:inline-flex;align-items:center;gap:6px}.dot{width:6px;height:6px;background:#9ad4a9;border-radius:50%;box-shadow:0 0 8px #8cbd9e}.statstack{position:absolute;left:18px;top:112px;width:174px;z-index:2;display:grid;gap:7px;pointer-events:none}.stat{padding:10px 11px;background:#0d171feF;border:1px solid #40535e;border-radius:9px;backdrop-filter:blur(12px);box-shadow:0 8px 24px #02070b70}.statlabel{color:#a5b5bf;font-size:9px;letter-spacing:.8px;text-transform:uppercase}.statvalue{font-size:17px;letter-spacing:-.35px;margin-top:4px;font-weight:650}.statvalue small{font-size:10px;color:#bac8ce;font-weight:500}.statneg{color:#ffaaa0}.side{position:absolute;right:17px;top:112px;width:218px;z-index:3;background:#0d171ff2;border:1px solid #485a64;border-radius:11px;padding:12px;backdrop-filter:blur(14px);min-height:157px;box-shadow:0 10px 28px #02070b80}.sidetop{display:flex;justify-content:space-between;align-items:center}.eyebrow{font-size:8px;letter-spacing:1.5px;color:#a9bdc6;font-weight:700}.selection{font-size:15px;font-weight:650;margin:8px 0 3px;color:#fff0d1}.muted{color:#b1c0c8;font-size:10px;line-height:1.5}.close{border:0;background:#26363e;color:#e0eaed;border-radius:6px;width:22px;height:22px;cursor:pointer}.metrics{display:grid;grid-template-columns:1fr 1fr;gap:9px;margin-top:12px;padding-top:10px;border-top:1px solid #34464f}.metric label{display:block;color:#a4b4bc;font-size:8px;text-transform:uppercase;letter-spacing:.7px}.metric b{display:block;font-size:11px;margin-top:4px;font-weight:600;color:#eef3f2}.metric b.negative{color:#ffaaa0}.negative{color:#ffaaa0}.legend{position:absolute;left:18px;bottom:76px;z-index:2;color:#c0ccd1;font-size:9px;display:flex;align-items:center;gap:8px;padding:7px 9px;background:#0c171feF;border:1px solid #42535c;border-radius:7px;box-shadow:0 6px 18px #02070b60}.legnode{width:8px;height:8px;border-radius:50%;background:#f0c27c;box-shadow:0 0 9px #e8b868}.legline{width:18px;height:1px;background:#98bbc2}.bottom{position:absolute;z-index:4;left:14px;right:14px;bottom:13px;padding:10px 12px 9px;background:#0c161eeF;border:1px solid #40525c;border-radius:11px;display:flex;align-items:center;gap:12px;backdrop-filter:blur(14px);box-shadow:0 8px 24px #02070b70}.timeline-title{white-space:nowrap;font-size:9px;letter-spacing:1px;color:#b5c3c9;font-weight:700}.play{width:28px;height:28px;border-radius:7px;border:1px solid #526670;background:#1a2b34;color:#eaf1f2;cursor:pointer;font-size:12px}.hours{display:flex;gap:4px;flex:1}.hour{padding:7px 11px;border-radius:6px;font-size:10px}.hour.active{color:#10191d;background:#b9d8bd;font-weight:700}.barwrap{width:24%;min-width:105px}.barlabel{display:flex;justify-content:space-between;color:#aabac2;font-size:8px;margin-bottom:5px}.bar{height:4px;background:#3a4c55;border-radius:6px;overflow:hidden}.bar i{display:block;height:100%;width:0;background:#b9d8bd;transition:width .25s}.controls{position:absolute;bottom:77px;right:17px;z-index:3;display:flex;gap:5px}.control{background:#0d171feF;border:1px solid #43555f;border-radius:7px;padding:7px 9px;font-size:9px;color:#d7e1e5}.control:hover,.close:hover,.play:hover{background:#30434d;color:white}.webgl-fail{display:none;position:absolute;inset:0;z-index:10;background:#111a21;padding:30px;color:#eef2f4}.footnote{display:none}.credit{position:absolute;right:19px;bottom:77px;color:#a8b7be;font-size:8px;z-index:2}
@media(max-width:900px){.stage{height:680px;border-radius:12px}.top{left:12px;right:12px;top:12px;display:block}.citytabs{margin-top:9px;display:grid;grid-template-columns:repeat(4,minmax(0,1fr))}.citytabs button{padding:7px 2px;font-size:9px;white-space:nowrap}.title{font-size:18px}.subtitle{font-size:10px}.footnote{display:none}.statstack{top:140px;bottom:auto;left:10px;right:10px;width:auto;grid-template-columns:repeat(4,minmax(0,1fr));gap:4px}.stat{min-width:0;padding:7px 6px}.statvalue{font-size:14px}.statvalue small{font-size:8px}.statlabel{font-size:7px;letter-spacing:.35px}.side{top:auto;right:10px;bottom:60px;width:min(62%,330px);min-height:0;padding:9px}.selection{font-size:13px;margin:6px 0 2px}.metrics{gap:6px;margin-top:8px;padding-top:7px}.metric label{font-size:7px}.metric b{font-size:9px}.legend{bottom:170px;left:10px;max-width:44%;font-size:8px;flex-wrap:wrap;gap:5px}.controls{bottom:170px;right:10px;gap:3px}.control{padding:6px;font-size:8px}.credit{display:none}.bottom{left:8px;right:8px;bottom:8px;display:grid;grid-template-columns:auto auto 1fr;gap:6px;padding:8px}.timeline-title{font-size:8px}.hours{gap:2px}.hour{padding:6px 5px;font-size:8px}.barwrap{grid-column:1/-1;width:100%;min-width:0}}
@media(max-width:520px){.stage{height:660px}.statstack{top:146px}.stat{padding:6px 4px}.statlabel{font-size:6px}.statvalue{font-size:12px}.statvalue small{display:block;margin-top:2px}.side{width:calc(100% - 20px);bottom:60px;max-height:155px;overflow:auto}.side:has(.metric[style]){max-height:126px}.legend{bottom:224px;max-width:calc(100% - 20px)}.controls{bottom:185px}.control{font-size:8px}.footnote{max-width:90%;line-height:1.4}.bottom{grid-template-columns:auto auto 1fr}.timeline-title{letter-spacing:.5px}}
</style></head><body><div class="stage" id="stage"><div class="canvas" id="canvas"></div>
<div class="top"><div><div class="overline">NIGHT OPERATIONS INTELLIGENCE</div><div class="title" id="title"></div><div class="subtitle" id="sub"></div><div class="pill"><i class="dot"></i> HISTORICAL DATA · NOT LIVE TRACKING</div></div><div class="citytabs" id="tabs"></div></div>
<div class="footnote">ILLUSTRATIVE ARCHITECTURE · SCHEMATIC STORE NETWORK · NOT GEO-LOCATED</div>
<div class="statstack"><div class="stat"><div class="statlabel">Eligible orders</div><div class="statvalue" id="orders"></div></div><div class="stat"><div class="statlabel">Night orders</div><div class="statvalue" id="night"></div></div><div class="stat"><div class="statlabel">Night contribution</div><div class="statvalue statneg" id="cm"></div></div><div class="stat"><div class="statlabel">On-time delivery</div><div class="statvalue" id="ontime"></div></div></div>
<div id="side" class="side"></div><div class="legend"><i class="legnode"></i> Store · size = selected-hour orders <i class="legline"></i> schematic link · gold rings mark landmarks</div>
<div class="controls"><button class="control" id="reset">Reset view</button><button class="control" id="focus">Focus landmark</button></div><div class="credit">3D landmarks are illustrative reconstructions</div>
<div class="bottom"><div class="timeline-title">NIGHT TIMELINE · IST</div><button class="play" id="play" title="Play / pause">▶</button><div class="hours" id="hours"></div><div class="barwrap"><div class="barlabel"><span>Selected hour activity</span><b id="hourCount">0 orders</b></div><div class="bar"><i id="bar"></i></div></div></div>
<div class="webgl-fail" id="fail"><h2>3D view unavailable</h2><p>This browser could not start WebGL or load the Three.js renderer. The historical operating totals remain available in the surrounding dashboard. Try a WebGL-enabled browser to explore the schematic city scene.</p></div></div>
<script type="module">
const DATA=__PAYLOAD__;
const DEFINITIONS=__SCENES__;
const LANDMARK_DESCRIPTION={'Vidhana Soudha':'Stepped neo-Dravidian civic mass, columned portico and central dome.','Bengaluru Palace':'Tudor revival silhouette with corner turrets and steep roofs.','UB City':'Modern glass commercial towers inspired by the UB City district.','Gateway of India':'Harbour-facing ceremonial arch with domed corner pavilions.','Chhatrapati Shivaji Maharaj Terminus':'Gothic railway terminal silhouette with gables, turrets and central dome.','Bandra–Worli Sea Link':'Cable-stayed bridge reference across the illustrative coastal edge.','Cyber Hub':'Low-rise commercial pavilion in a corporate high-rise district.','Millennium City skyline':'Contemporary glass towers representing Gurugram’s corporate skyline.','Charminar':'Square historic monument marked by four corner minarets and arched faces.','Golconda Fort':'Stepped fortified ramparts, bastions and an elevated keep.','HITEC City':'Modern glass office towers representing Hyderabad’s technology district.'};
const fmt=n=>new Intl.NumberFormat('en-IN',{maximumFractionDigits:0}).format(n||0);
const money=n=>{n=Number(n)||0;return (n<0?'−₹':'₹')+new Intl.NumberFormat('en-IN',{maximumFractionDigits:0}).format(Math.abs(n));};
let active=DATA.city, selectedStore=DATA.selectedStore||null, selectedLandmark=DATA.selectedLandmark||null, hour=0, playing=false, timer=null, scene, camera, renderer, controls, cityGroup, raycaster, pointer, pointerStart=null, storeMeshes=[], landmarkMeshes=[], networkParticles=[], focusTargets={};
const canvas=document.getElementById('canvas');
function cityData(){return DATA.cities[active]}
function showCity(){const c=DEFINITIONS[active],d=cityData();document.getElementById('title').textContent=active;document.getElementById('sub').textContent=c.state+' · '+c.description;document.getElementById('orders').innerHTML=fmt(d.stats.orders)+' <small>orders</small>';document.getElementById('night').innerHTML=fmt(d.stats.nightOrders)+' <small>night</small>';document.getElementById('cm').textContent=money(d.stats.contribution);document.getElementById('ontime').textContent=(d.stats.onTimePct||0).toFixed(1)+'%';document.querySelectorAll('.citytab').forEach(b=>b.classList.toggle('active',b.dataset.city===active));updateHours();showSelection();}
function buildChrome(){document.getElementById('tabs').innerHTML=Object.keys(DEFINITIONS).map(x=>`<button class="citytab ${x===active?'active':''}" data-city="${x}">${x}</button>`).join('');document.querySelectorAll('.citytab').forEach(b=>b.onclick=()=>switchCity(b.dataset.city));document.getElementById('hours').innerHTML=[0,1,2,3].map(h=>`<button class="hour" data-hour="${h}">${h===0?'12 AM':h+' AM'}</button>`).join('');document.querySelectorAll('.hour').forEach(b=>b.onclick=()=>selectHour(Number(b.dataset.hour)));document.getElementById('play').onclick=()=>{playing=!playing;document.getElementById('play').textContent=playing?'Ⅱ':'▶';if(playing){timer=setInterval(()=>selectHour((hour+1)%4),1250)}else clearInterval(timer)};document.getElementById('reset').onclick=resetCamera;document.getElementById('focus').onclick=()=>focusTarget(selectedLandmark||'primary');}
function showSelection(){const box=document.getElementById('side'),d=cityData();if(selectedStore){const s=d.stores.find(x=>x.id===selectedStore);if(s){const selectedHour=(d.activity.find(x=>x.store===s.id&&x.hour===hour)||{orders:0}).orders;box.innerHTML=`<div class="sidetop"><span class="eyebrow">STORE INTELLIGENCE</span><button class="close" id="close">×</button></div><div class="selection">${s.id}</div><div class="muted">${active} · schematic store node</div><div class="metrics"><div class="metric"><label>Night orders</label><b>${fmt(s.nightOrders)}</b></div><div class="metric"><label>Selected-hour orders</label><b>${fmt(selectedHour)}</b></div><div class="metric"><label>Night net GMV</label><b>${money(s.gmv)}</b></div><div class="metric"><label>Night contribution</label><b class="${s.cm<0?'negative':''}">${money(s.cm)}</b></div><div class="metric"><label>Margin / order</label><b class="${s.cmPerOrder<0?'negative':''}">${money(s.cmPerOrder)}</b></div><div class="metric"><label>Night rider cost</label><b>${money(s.rider)}</b></div><div class="metric"><label>Night on-time</label><b>${s.onTimePct.toFixed(1)}%</b></div><div class="metric"><label>Avg delivery</label><b>${s.avgDelivery.toFixed(1)} min</b></div><div class="metric"><label>Refund rate</label><b>${s.refundPct.toFixed(2)}%</b></div></div>`;document.getElementById('close').onclick=()=>{selectedStore=null;showSelection();};return;}}
if(selectedLandmark){const desc=LANDMARK_DESCRIPTION[selectedLandmark]||'Illustrative architectural reference for this city scene.';box.innerHTML=`<div class="sidetop"><span class="eyebrow">LANDMARK · ILLUSTRATIVE</span><button class="close" id="close">×</button></div><div class="selection">${selectedLandmark}</div><div class="muted">${active}, ${DEFINITIONS[active].state} · ${desc}</div><div class="metrics"><div class="metric" style="grid-column:1/-1"><label>Visual role</label><b>Geographic context only. This landmark does not indicate a Zippto store or delivery location.</b></div></div>`;document.getElementById('close').onclick=()=>{selectedLandmark=null;showSelection();};return;}
const h=cityData().hours[hour]||{orders:0};box.innerHTML=`<div class="eyebrow">CITY INTELLIGENCE · ${DEFINITIONS[active].state.toUpperCase()}</div><div class="selection">${DEFINITIONS[active].landmarks[0]}</div><div class="muted">${DEFINITIONS[active].insight}</div><div class="metrics"><div class="metric"><label>Night AOV</label><b>${money(d.stats.aov)}</b></div><div class="metric"><label>Night share</label><b>${(d.stats.nightShare*100).toFixed(1)}%</b></div><div class="metric"><label>${hour===0?'12 AM':hour+' AM'} demand</label><b>${fmt(h.orders)} orders</b></div><div class="metric"><label>Store nodes</label><b>${d.stores.length} stores</b></div></div>`;}
function updateHours(){document.querySelectorAll('.hour').forEach(b=>b.classList.toggle('active',Number(b.dataset.hour)===hour));const d=cityData(),h=d.hours[hour]||{orders:0};document.getElementById('hourCount').textContent=fmt(h.orders)+' orders';document.getElementById('bar').style.width=(d.stats.nightOrders?100*h.orders/Math.max(...d.hours.map(x=>x.orders),1):0)+'%';updateNodes();showSelection();}
function selectHour(h){hour=h;updateHours();}
function positionStores(){const arr=cityData().stores, n=arr.length;return arr.map((s,i)=>{const a=(i/n)*Math.PI*2+Math.PI/8, r=7.2+(i%2)*1.4;return {...s,x:Math.cos(a)*r,z:Math.sin(a)*r};});}
function updateNodes(){if(!cityGroup)return;const vals=cityData().activity.filter(x=>x.hour===hour);const by=new Map(vals.map(x=>[x.store,x.orders]));for(const m of storeMeshes){const count=by.get(m.userData.storeId)||0,scale=.75+Math.min(count/18,1.8);m.scale.setScalar(scale);m.material.color.set(m.userData.storeId===selectedStore?'#e5d3a7':count?'#adcfb1':'#72818a');m.material.emissive.set(m.userData.storeId===selectedStore?'#6d5637':count?'#2c4d3b':'#17232a');}for(const p of networkParticles){p.active=(by.get(p.storeId)||0)>0;p.mesh.visible=p.active;}}
function switchCity(next){if(!(next in DEFINITIONS)||next===active)return;active=next;selectedStore=null;selectedLandmark=null;hour=0;buildCity(true);showCity();}
function focusTarget(id){if(!focusTargets[id])id='primary';const p=focusTargets[id];if(!p)return;const target=new THREE.Vector3(p.x,p.y,p.z);const offset=new THREE.Vector3(9,11,18);animateCamera(target.clone().add(offset),target);}
let camTween=null;function animateCamera(pos,target){camTween={start:performance.now(),from:camera.position.clone(),to:pos,fromTarget:controls.target.clone(),toTarget:target};}
function resetCamera(){animateCamera(new THREE.Vector3(12,15,24),new THREE.Vector3(0,2,0));selectedStore=null;selectedLandmark=null;showSelection();}
function mat(color,rough=.75,metal=0){return new THREE.MeshStandardMaterial({color,roughness:rough,metalness:metal});}
function box(g,x,y,z,w,h,d,m){const o=new THREE.Mesh(new THREE.BoxGeometry(w,h,d),m);o.position.set(x,y,z);o.castShadow=true;o.receiveShadow=true;g.add(o);return o;}
function cyl(g,x,y,z,r1,r2,h,m,seg=12){const o=new THREE.Mesh(new THREE.CylinderGeometry(r1,r2,h,seg),m);o.position.set(x,y,z);o.castShadow=true;o.receiveShadow=true;g.add(o);return o;}
function sphere(g,x,y,z,r,m){const o=new THREE.Mesh(new THREE.SphereGeometry(r,16,12),m);o.position.set(x,y,z);o.castShadow=true;g.add(o);return o;}
function label(g,x,y,z,name,primary=false){const o=new THREE.Mesh(new THREE.SphereGeometry(primary?1.35:.95,16,10),new THREE.MeshBasicMaterial({transparent:true,opacity:0,depthWrite:false}));o.position.set(x,y-.55,z);o.userData.landmark=name;o.userData.kind='landmark';g.add(o);landmarkMeshes.push(o);const ring=new THREE.Mesh(new THREE.TorusGeometry(primary?.78:.48,.065,8,28),new THREE.MeshBasicMaterial({color:primary?'#f2c982':'#d9bd86',transparent:true,opacity:.96}));ring.rotation.x=Math.PI/2;ring.position.set(x,.12,z);ring.userData={kind:'landmark',landmark:name};g.add(ring);landmarkMeshes.push(ring);return o;}
function roof(g,x,y,z,w,d,m){const shape=new THREE.Shape();shape.moveTo(-w/2,0);shape.lineTo(0,.8);shape.lineTo(w/2,0);shape.lineTo(w/2,-.05);shape.lineTo(-w/2,-.05);shape.closePath();const geo=new THREE.ExtrudeGeometry(shape,{depth:d,bevelEnabled:false});const o=new THREE.Mesh(geo,m);o.rotation.x=Math.PI/2;o.position.set(x,y,z+d/2);g.add(o);o.castShadow=true;return o;}
function arch(g,x,y,z,w,h,depth,m){const s=new THREE.Shape();s.moveTo(-w/2,0);s.lineTo(-w/2,h);s.quadraticCurveTo(0,h+0.15,w/2,h);s.lineTo(w/2,0);s.closePath();const hole=new THREE.Path();hole.moveTo(-w*.31,0);hole.lineTo(-w*.31,h*.54);hole.quadraticCurveTo(0,h*.9,w*.31,h*.54);hole.lineTo(w*.31,0);hole.closePath();s.holes.push(hole);const geo=new THREE.ExtrudeGeometry(s,{depth,bevelEnabled:false,curveSegments:12});const o=new THREE.Mesh(geo,m);o.position.set(x,y,z);o.castShadow=true;g.add(o);return o;}
function tower(g,x,z,h,glass,accent,seed){const w=1.35+(seed%4)*.28,d=1.45+((seed>>1)%3)*.2,style=seed%4;const levels=Math.max(3,Math.floor(h/1.65));if(style===0){box(g,x,h*.42,z,w,h*.84,d,glass);box(g,x,h*.86,z,w*.82,h*.28,d*.84,glass);box(g,x,h+.08,z,w*1.04,.16,d*1.04,accent);}else if(style===1){box(g,x,h*.30,z,w*1.25,h*.60,d*1.18,glass);box(g,x,h*.72,z,w*.82,h*.28,d*.84,glass);box(g,x,h*.91,z,w*.62,h*.18,d*.66,glass);}else if(style===2){box(g,x,h*.48,z,w,h*.96,d,glass);const crown=new THREE.Mesh(new THREE.CylinderGeometry(.18,w*.72,1.1,4),glass);crown.rotation.y=Math.PI/4;crown.position.set(x,h+.48,z);crown.castShadow=true;g.add(crown);}else{for(let i=0;i<3;i++){const tierH=h*(.34-i*.06),tierW=w*(1-i*.19),tierD=d*(1-i*.16),base=i*h*.28;box(g,x,base+tierH/2,z,tierW,tierH,tierD,i===1?glass:glass);}box(g,x,h+.1,z,w*.55,.2,d*.5,accent);}for(let i=1;i<levels;i++){const yy=i*(h/levels);box(g,x,yy,z+d*.505,w*.92,.045,.035,accent);box(g,x+w*.505,yy,z,.035,.045,d*.9,accent);}for(let j=-1;j<=1;j++){box(g,x+j*w*.28,h*.53,z+d*.509,.035,h*.76,.025,accent);}return h;}
function buildCity(transition=false){if(cityGroup)scene.remove(cityGroup);cityGroup=new THREE.Group();scene.add(cityGroup);storeMeshes=[];landmarkMeshes=[];focusTargets={};const floor=new THREE.MeshBasicMaterial({color:'#0b1318'}),stone=mat('#776a57',.86),stoneLight=mat('#aa906b',.82),roofmat=mat('#263941',.8),glass=mat('#294957',.28,.48),glass2=mat('#1e3645',.24,.55),gold=mat('#c9a15f',.42,.35),road=mat('#18272c',.98),water=mat('#123444',.22,.42),green=mat('#1c362d',.9);
const c=DEFINITIONS[active];box(cityGroup,0,-.42,0,42,.7,42,floor);
// Two low-contrast arterial streets establish urban scale without a repeated grid.
box(cityGroup,0,-.105,0,2.7,.08,40,road);box(cityGroup,0,-.095,0,40,.08,2.7,road);
for(const t of [-1.48,1.48]){box(cityGroup,t,-.058,0,.12,.025,39,mat('#344044'));box(cityGroup,0,-.052,t,39,.025,.12,mat('#344044'));}
// Small landscaped greens and understated street lighting.
for(const [x,z] of [[-7,-7],[8,7],[-11,8],[11,-9]]){box(cityGroup,x,.03,z,2.3,.12,2.3,green);for(const [dx,dz] of [[-.6,-.5],[.55,.55]]){cyl(cityGroup,x+dx,.45,z+dz,.09,.13,.75,mat('#536b58'),8);sphere(cityGroup,x+dx,.95,z+dz,.34,mat('#42634c'));}}
const lm=[];
if(active==='Bengaluru'){
 // Vidhana Soudha: wide stepped neo-Dravidian civic mass, columned portico, central dome.
box(cityGroup,0,.14,3.0,7.2,.18,1.15,stoneLight);box(cityGroup,0,.31,2.55,6.2,.18,1.0,stone);box(cityGroup,0,.48,2.1,5.3,.18,.9,stoneLight);box(cityGroup,0,.72,-1,13,.65,7.4,stone);box(cityGroup,0,1.37,-1,11.6,.65,6.5,stoneLight);box(cityGroup,0,2.12,-1,10.2,.85,5.6,stone);box(cityGroup,0,2.58,-1,8.3,.18,5.1,gold);for(const x of [-4.5,-3.65,3.65,4.5])for(const y of [1.15,1.92])box(cityGroup,x,y,2.76,.34,.38,.05,roofmat);for(let x=-4.2;x<=4.21;x+=.76){cyl(cityGroup,x,1.54,2.0,.17,.17,1.45,stoneLight,10);cyl(cityGroup,x,1.0,2.0,.25,.22,.16,gold,10);}arch(cityGroup,0,.76,1.95,2.5,1.85,.28,roofmat);roof(cityGroup,0,2.34,1.85,4.2,1.15,stoneLight);box(cityGroup,0,2.78,-1,6.5,.38,4.2,stoneLight);for(const x of [-5.2,5.2])for(const z of [-3.35,1.35]){box(cityGroup,x,2.25,z,1.2,.32,1.2,stone);cyl(cityGroup,x,2.82,z,.48,.62,.85,stoneLight,14);const dome=new THREE.Mesh(new THREE.SphereGeometry(.48,14,10,0,Math.PI*2,0,Math.PI/2),roofmat);dome.position.set(x,3.24,z);cityGroup.add(dome);}cyl(cityGroup,0,3.35,-1,.4,1.5,.75,stoneLight,20);sphere(cityGroup,0,3.95,-1,.68,stoneLight);cyl(cityGroup,0,4.62,-1,.12,.12,.55,gold,10);for(const x of [-5.6,-4.8,4.8,5.6]){box(cityGroup,x,2.0,-1,.16,1.6,.2,stoneLight);}
lm.push(label(cityGroup,0,5.4,-1,'Vidhana Soudha',true));focusTargets.primary={x:0,y:2,z:-1};focusTargets['Vidhana Soudha']=focusTargets.primary;
// Palace: crenellated Tudor mass, four corner turrets and steep roofs.
box(cityGroup,-10,.9,1,5.8,1.8,4.5,stoneLight);box(cityGroup,-10,2.0,1,4.8,.45,3.6,roofmat);for(const x of [-12.4,-7.6])for(const z of [-.8,2.8]){cyl(cityGroup,x,1.8,z,.48,.45,2.7,stoneLight,10);const co=new THREE.Mesh(new THREE.ConeGeometry(.7,1,8),roofmat);co.position.set(x,3.55,z);cityGroup.add(co);}for(let x=-12;x<=-8;x+=.65)box(cityGroup,x,.28,-1.29,.28,.95,.08,roofmat);lm.push(label(cityGroup,-10,4.2,1,'Bengaluru Palace'));focusTargets['Bengaluru Palace']={x:-10,y:2,z:1};
for(const [x,h] of [[9,7],[11,9],[13,6]])tower(cityGroup,x,-4,h,glass,gold,x);lm.push(label(cityGroup,11,10,-4,'UB City'));focusTargets['UB City']={x:11,y:5,z:-4};
}else if(active==='Mumbai'){
// Coastal strip and water plane.
box(cityGroup,0,-.02,13,42,.08,16,water);for(let z=7;z<20;z+=1.4)box(cityGroup,0,.04,z,40,.025,.025,mat('#55717a'));
// Gateway: deep portal arch with projecting wings and domed corner pavilions.
box(cityGroup,0,.18,8,8,.25,4,stone);box(cityGroup,-4.15,2.65,7.05,1.2,4.7,2.8,stoneLight);box(cityGroup,4.15,2.65,7.05,1.2,4.7,2.8,stoneLight);arch(cityGroup,0,.3,6.5,5.6,5.0,1.4,stoneLight);box(cityGroup,0,5.45,7.2,8.2,.42,2.8,stone);for(const x of [-2.8,2.8]){cyl(cityGroup,x,5.8,7.2,.62,.72,.95,stoneLight,12);const q=new THREE.Mesh(new THREE.SphereGeometry(.62,12,8,0,Math.PI*2,0,Math.PI/2),stoneLight);q.position.set(x,6.26,7.2);cityGroup.add(q);cyl(cityGroup,x,6.75,7.2,.1,.1,.48,gold,8);}lm.push(label(cityGroup,0,7.4,7.4,'Gateway of India',true));focusTargets.primary={x:0,y:3,z:7};focusTargets['Gateway of India']=focusTargets.primary;
// CST inspired Gothic terminal: long station hall, steep gables, central dome and turrets.
box(cityGroup,-11,.8,3,9,1.6,4,stoneLight);box(cityGroup,-11,1.8,3,8,.4,3.5,roofmat);roof(cityGroup,-11,2.1,1.3,8,3.4,stoneLight);for(const x of [-14.6,-12.8,-9.2,-7.4]){cyl(cityGroup,x,2.1,2.9,.26,.34,2.2,stoneLight,10);const q=new THREE.Mesh(new THREE.ConeGeometry(.42,.8,8),roofmat);q.position.set(x,3.6,2.9);cityGroup.add(q);}cyl(cityGroup,-11,3.6,3,.8,.9,1.1,stoneLight,12);const dome=new THREE.Mesh(new THREE.SphereGeometry(.85,16,10,0,Math.PI*2,0,Math.PI/2),roofmat);dome.position.set(-11,4.15,3);cityGroup.add(dome);lm.push(label(cityGroup,-11,5,3,'Chhatrapati Shivaji Maharaj Terminus'));focusTargets['CSMT']={x:-11,y:2,z:3};focusTargets['Chhatrapati Shivaji Maharaj Terminus']={x:-11,y:2,z:3};
// Select coastal skyline silhouettes behind the historic waterfront.
for(const [x,z,h] of [[-16,-8,10],[-12,-10,15],[-8,-11,8],[0,-12,12],[5,-11,16]])tower(cityGroup,x,z,h,glass,gold,Math.abs(x+z));
// Cable-stayed sea link schematic: deck, two pylons and fan cables.
box(cityGroup,9,2,12,18,.32,1.1,mat('#75858a',.42,.35));for(const x of [3,14]){box(cityGroup,x,4.2,12,.35,4.5,.4,stoneLight);for(let dx=-3;dx<=3;dx+=1){const points=[new THREE.Vector3(x,6.4,12),new THREE.Vector3(x+dx,2.16,12+Math.abs(dx)*.08)];const geo=new THREE.BufferGeometry().setFromPoints(points);cityGroup.add(new THREE.Line(geo,new THREE.LineBasicMaterial({color:'#9db2b5',transparent:true,opacity:.75})));}}lm.push(label(cityGroup,9,7,12,'Bandra–Worli Sea Link'));focusTargets['Bandra–Worli Sea Link']={x:9,y:2,z:12};
}else if(active==='Gurugram'){
// Dense corporate district with varied glass tower profiles.
for(const [x,z,h] of [[-10,-8,10],[-5,-9,14],[1,-9,18],[8,-8,13],[13,-5,16],[-11,3,13],[-5,8,11],[10,8,15]])tower(cityGroup,x,z,h,glass,gold,Math.abs(x+z));
// Cyber Hub reference pavilion: circular plaza and a low, glazed commercial arcade.
cyl(cityGroup,0,.08,5,5.2,5.2,.18,mat('#333c3e'),32);for(let i=0;i<12;i++){const a=i*Math.PI/6,x=Math.cos(a)*4,z=5+Math.sin(a)*4,h=1.1+(i%3)*.28;box(cityGroup,x,h/2,z,1.15,h,.76,i%3===0?glass2:glass);box(cityGroup,x,h+.08,z,1.2,.12,.82,gold);}cyl(cityGroup,0,1.8,5,2.5,2.5,.18,gold,24);for(let i=0;i<8;i++){const a=i*Math.PI/4;const p=new THREE.Vector3(Math.cos(a)*2.5,1.9,5+Math.sin(a)*2.5);const q=new THREE.Vector3(0,3.0,5);cityGroup.add(new THREE.Line(new THREE.BufferGeometry().setFromPoints([p,q]),new THREE.LineBasicMaterial({color:'#a9bbc0'})));}lm.push(label(cityGroup,0,4,5,'Cyber Hub',true));focusTargets.primary={x:0,y:1,z:5};focusTargets['Cyber Hub']=focusTargets.primary;lm.push(label(cityGroup,4,18,2,'Millennium City skyline'));focusTargets['Millennium City skyline']={x:4,y:8,z:2};
}else{
// Charminar: four arched faces, four minarets, balconies and bulbous domes.
box(cityGroup,-7,.42,1,7,.8,7,stoneLight);box(cityGroup,-7,1.1,1,5.6,.55,5.6,stone);box(cityGroup,-7,2.0,1,4.5,1.25,4.5,stoneLight);for(const x of [-9.2,-4.8])for(const z of [-1.2,3.2]){cyl(cityGroup,x,3.25,z,.36,.43,3.1,stoneLight,12);cyl(cityGroup,x,3.75,z,.57,.57,.2,gold,12);cyl(cityGroup,x,4.35,z,.28,.28,1.0,stoneLight,12);const d=new THREE.Mesh(new THREE.SphereGeometry(.38,12,8,0,Math.PI*2,0,Math.PI/2),stoneLight);d.position.set(x,4.83,z);cityGroup.add(d);cyl(cityGroup,x,5.32,z,.08,.08,.35,gold,8);}for(const z of [-1.3,3.25])arch(cityGroup,-7,1.1,z,2.2,2.5,.45,stone);for(const x of [-9.25,-4.75])arch(cityGroup,x,1.1,.8,2.1,2.5,.45,stone);lm.push(label(cityGroup,-7,6,1,'Charminar',true));focusTargets.primary={x:-7,y:2.5,z:1};focusTargets.Charminar=focusTargets.primary;
// Golconda fort: stepped ramparts, bastions and upper keep.
for(let i=0;i<3;i++){const w=10-i*2.1,d=5.7-i*1.2,y=.35+i*.65;box(cityGroup,8,y,3,w,.55,d,stone);for(let x=8-w/2+.5;x<8+w/2;x+=.9)box(cityGroup,x,y+.45,3-d/2,.24,.38,.35,stoneLight);for(const x of [8-w/2,8+w/2])cyl(cityGroup,x,y+.35,3,.8-i*.1,.8-i*.1,.85,stoneLight,12);}box(cityGroup,8,2.6,3,2.1,1.4,1.7,stoneLight);lm.push(label(cityGroup,8,4,3,'Golconda Fort'));focusTargets['Golconda Fort']={x:8,y:1.5,z:3};
for(const [x,z,h] of [[10,-7,12],[13,-5,16],[8,-10,9],[16,-9,13],[5,-8,11]])tower(cityGroup,x,z,h,glass,gold,x);lm.push(label(cityGroup,12,18,-7,'HITEC City'));focusTargets['HITEC City']={x:12,y:8,z:-7};
}
// Store markers and schematic hub connections are based only on observed store activity.
const positions=positionStores(), hub=new THREE.Vector3(0,.55,0);networkParticles=[];for(const [i,s] of positions.entries()){const p=new THREE.Vector3(s.x,.42,s.z);focusTargets[s.id]={x:s.x,y:.5,z:s.z};const mid=new THREE.Vector3(s.x*.55,1.35,s.z*.55);const curve=new THREE.QuadraticBezierCurve3(hub.clone(),mid,p.clone());const line=new THREE.Line(new THREE.BufferGeometry().setFromPoints(curve.getPoints(18)),new THREE.LineBasicMaterial({color:'#8ba6a7',transparent:true,opacity:.42}));line.userData.storeId=s.id;cityGroup.add(line);const node=new THREE.Mesh(new THREE.OctahedronGeometry(.28,1),mat('#b2d7bc',.28,.28));node.position.copy(p);node.userData={kind:'store',storeId:s.id};cityGroup.add(node);sphere(cityGroup,s.x,.1,s.z,.36,mat('#233037'));storeMeshes.push(node);for(let j=0;j<2;j++){const particle=new THREE.Mesh(new THREE.SphereGeometry(.075,8,6),new THREE.MeshBasicMaterial({color:'#d4bd91',transparent:true,opacity:.88}));particle.userData={kind:'particle'};cityGroup.add(particle);networkParticles.push({mesh:particle,curve,storeId:s.id,phase:j*.48+i*.13,active:false});}}
const hubmesh=new THREE.Mesh(new THREE.OctahedronGeometry(.38,1),mat('#d4ba88',.3,.2));hubmesh.position.copy(hub);hubmesh.userData={kind:'hub'};cityGroup.add(hubmesh);
for(const l of landmarkMeshes){l.userData.kind='landmark';}updateNodes();if(transition){const p=focusTargets.primary||{x:0,y:2,z:0};const target=new THREE.Vector3(p.x,p.y,p.z);animateCamera(target.clone().add(new THREE.Vector3(12,15,24)),target);}}
function hitTest(e){const rect=renderer.domElement.getBoundingClientRect();pointer.x=((e.clientX-rect.left)/rect.width)*2-1;pointer.y=-((e.clientY-rect.top)/rect.height)*2+1;raycaster.setFromCamera(pointer,camera);let hit=raycaster.intersectObjects([...storeMeshes,...landmarkMeshes],true)[0]?.object;while(hit&&hit!==cityGroup&&!hit.userData.kind)hit=hit.parent;return hit;}
function selectHit(hit){if(hit?.userData.kind==='store'){selectedStore=hit.userData.storeId;selectedLandmark=null;showSelection();focusTarget(selectedStore);}else if(hit?.userData.kind==='landmark'){selectedLandmark=hit.userData.landmark;selectedStore=null;showSelection();focusTarget(selectedLandmark);}}
function onPointerDown(e){pointerStart={id:e.pointerId,x:e.clientX,y:e.clientY,moved:false};}
function onPointerMove(e){if(pointerStart?.id===e.pointerId&&Math.hypot(e.clientX-pointerStart.x,e.clientY-pointerStart.y)>7)pointerStart.moved=true;if(!pointerStart?.moved)renderer.domElement.style.cursor=hitTest(e)?'pointer':'grab';}
function onPointerUp(e){if(!pointerStart||pointerStart.id!==e.pointerId)return;const start=pointerStart;pointerStart=null;if(!start.moved&&Math.hypot(e.clientX-start.x,e.clientY-start.y)<=7)selectHit(hitTest(e));}
function frame(now){requestAnimationFrame(frame);if(camTween){const t=Math.min(1,(now-camTween.start)/850),u=1-Math.pow(1-t,3);camera.position.lerpVectors(camTween.from,camTween.to,u);controls.target.lerpVectors(camTween.fromTarget,camTween.toTarget,u);if(t>=1)camTween=null;}for(const p of networkParticles){if(p.active){const t=((now*.00012+p.phase)%1);p.mesh.position.copy(p.curve.getPoint(t));}}controls.update();renderer.render(scene,camera);}
function boot(){try{renderer=new THREE.WebGLRenderer({antialias:true,alpha:true,powerPreference:'low-power'});renderer.setPixelRatio(Math.min(devicePixelRatio,1.5));renderer.shadowMap.enabled=true;renderer.shadowMap.type=THREE.PCFSoftShadowMap;if('outputColorSpace' in renderer)renderer.outputColorSpace=THREE.SRGBColorSpace;else renderer.outputEncoding=THREE.sRGBEncoding;renderer.toneMapping=THREE.ACESFilmicToneMapping;renderer.toneMappingExposure=.88;renderer.setSize(canvas.clientWidth,canvas.clientHeight);canvas.appendChild(renderer.domElement);renderer.domElement.style.touchAction='none';scene=new THREE.Scene();scene.background=new THREE.Color('#0c151d');scene.fog=new THREE.FogExp2('#111923',.012);camera=new THREE.PerspectiveCamera(40,canvas.clientWidth/canvas.clientHeight,.1,180);camera.position.set(10,12,20);scene.add(new THREE.HemisphereLight('#ccdce4','#18221f',1.15));const key=new THREE.DirectionalLight('#ffe0ad',1.55);key.position.set(-12,24,14);key.castShadow=true;key.shadow.mapSize.set(1024,1024);scene.add(key);const rim=new THREE.DirectionalLight('#6f9bac',1.1);rim.position.set(12,13,-18);scene.add(rim);const fill=new THREE.DirectionalLight('#d0d9db',.42);fill.position.set(8,8,14);scene.add(fill);
// No floor grid: the city sits on a subdued dark site plane with only two arterial streets.
controls=new OrbitControls(camera,renderer.domElement);controls.enableDamping=true;controls.dampingFactor=.07;controls.enablePan=true;controls.enableZoom=true;controls.minDistance=13;controls.maxDistance=48;controls.maxPolarAngle=Math.PI*.47;controls.target.set(0,1,0);raycaster=new THREE.Raycaster();pointer=new THREE.Vector2();renderer.domElement.addEventListener('pointerdown',onPointerDown);renderer.domElement.addEventListener('pointermove',onPointerMove);renderer.domElement.addEventListener('pointerup',onPointerUp);renderer.domElement.addEventListener('pointercancel',()=>{pointerStart=null;});new ResizeObserver(()=>{if(!renderer)return;const w=canvas.clientWidth,h=canvas.clientHeight;if(!w||!h)return;renderer.setSize(w,h);camera.aspect=w/h;camera.updateProjectionMatrix();}).observe(canvas);buildCity();requestAnimationFrame(frame);showCity();}catch(e){const fail=document.getElementById('fail');fail.style.display='block';fail.innerHTML='<h2>3D scene startup error</h2><p>'+String(e&&e.message||e)+'</p>';}}
try{buildChrome();showCity();document.getElementById('focus').onclick=()=>focusTarget(selectedLandmark||selectedStore||'primary');boot();if(selectedLandmark)focusTarget(selectedLandmark);}catch(e){const fail=document.getElementById('fail');fail.style.display='block';fail.innerHTML='<h2>3D scene initialization error</h2><p>'+String(e&&e.message||e)+'</p>';}
</script></body></html>'''.replace("__PAYLOAD__", payload).replace("__SCENES__", scene_defs).replace(
        "<script type=\"module\">",
        "<script src=\"https://cdn.jsdelivr.net/npm/three@0.128.0/build/three.min.js\"></script>"
        "<script src=\"https://cdn.jsdelivr.net/npm/three@0.128.0/examples/js/controls/OrbitControls.js\"></script>"
        "<script>",
    ).replace("new OrbitControls(camera,renderer.domElement)", "new THREE.OrbitControls(camera,renderer.domElement)")


def render_network(frame: pd.DataFrame, city: str, selected_store: str | None = None,
                   selected_landmark: str | None = None) -> None:
    store_ids: set[str] = set()
    if selected_store:
        stores = pd.read_csv(ROOT / "data/raw/stores.csv", dtype={"store_id": "string"})
        store_ids = set(stores.loc[(stores["city"] == city) & stores["night_enabled"].astype(bool), "store_id"].astype(str))
    selection = normalize_scene_selection(city, selected_landmark, selected_store, store_ids)
    cities = {name: network_payload(frame, name) for name in CITY_SCENES}
    data = {"city": selection["city"], "cities": cities,
            "selectedStore": selection["store"], "selectedLandmark": selection["landmark"]}
    html = _scene_html(data)
    st.iframe(html, height=740, tab_index=0, alt="Interactive 3D Night Network city scene")


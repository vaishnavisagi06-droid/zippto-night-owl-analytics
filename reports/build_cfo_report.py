#!/usr/bin/env python3
"""Build the Zippto Night Owl CFO report from validated aggregate reports."""
from pathlib import Path
import csv, json, math, re
from decimal import Decimal
from PIL import Image, ImageDraw, ImageFont
from docx import Document
from docx.shared import Inches, Pt, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT, WD_CELL_VERTICAL_ALIGNMENT
from docx.oxml import OxmlElement
from docx.oxml.ns import qn

ROOT = Path(__file__).resolve().parents[1]
R = ROOT / 'reports'
WORK = ROOT / 'tmp' / 'cfo_report'
WORK.mkdir(parents=True, exist_ok=True)
NAVY='14283F'; INK='263746'; GREEN='287A62'; GOLD='C28A35'; RED='B64F4F'; PALE='EAF0F3'; GRAY='677783'; WHITE='FFFFFF'

def rows(name):
    with (R/name).open(encoding='utf-8-sig', newline='') as f: return list(csv.DictReader(f))
def fnum(v):
    if v is None or str(v).strip() in ('','N/A'): return None
    return float(str(v).replace(',','').replace('INR','').replace('%','').strip())
ANS={x['question_number']:x for x in rows('answer_table.csv')}
CITIES=rows('city_economics.csv'); EXP={x['metric']:x for x in rows('experiment_metrics.csv')}; WEEKS=rows('experiment_weekly.csv')
HOURS=rows('hourly_economics.csv')
CALENDAR=rows('../data/processed/store_night_calendar.csv')
REFUNDS=rows('../data/processed/refund_linkage.csv')
PIPELINE=json.loads((ROOT/'data/processed/pipeline_summary.json').read_text())
COSTS=json.loads((ROOT/'data/raw/cost_sheet.json').read_text())
# Customer cohort aggregates below were independently checked against
# dashboard.utils.data.customer_behavior() on the validated order-economics
# view; only these aggregate values enter the report (no customer rows).
assert sum(int(x['night_orders_since_launch']) for x in CITIES)==29343
assert round(sum(float(x['net_gmv_since_launch_inr']) for x in CITIES),2)==95121024.41
assert ANS['1']['answer']=='316,981'
assert ANS['3']['answer']=='16.89%'
assert ANS['6']['answer']=='Night: INR -24.36/order; day: INR 94.88/order'
assert int(EXP['night_orders_per_assigned_user']['treatment_assigned_users'])==21098
assert int(EXP['night_orders_per_assigned_user']['control_assigned_users'])==20902
assert EXP['night_orders_per_assigned_user']['relative_lift_pct']=='14.855'
assert EXP['contribution_per_assigned_user']['treatment_value']=='301.9674'
assert EXP['contribution_per_assigned_user']['control_value']=='316.4138'
assert round(sum(float(x['night_contribution_inr']) for x in CITIES),2)==-714893.05
assert round(sum(float(x['night_fixed_store_cost_inr']) for x in CITIES),2)==2060800.00
assert len(CALENDAR)==896 and sum(float(x['fixed_store_night_cost_inr']) for x in CALENDAR)==2060800.00
assert sum(int(x['delivered_night_order_count'])==0 for x in CALENDAR)==0
assert len(REFUNDS)==10128 and all(x['parent_found_delivered']=='True' for x in REFUNDS)
assert PIPELINE['refund_distinct_ids']==10005 and PIPELINE['refund_duplicate_id_groups']==123
assert COSTS['gross_margin_on_goods']==0.22 and COSTS['packaging_cost_per_order']==7 and COSTS['night_store_cost_per_store_per_night_inr']==2300
assert round(sum(float(x['night_contribution_inr']) for x in CITIES),2)==-714893.05
assert abs(97003805.44-1882781.03-95121024.41)<0.001
assert int(EXP['night_orders_per_assigned_user']['treatment_assigned_users'])+int(EXP['night_orders_per_assigned_user']['control_assigned_users'])==42000
assert int(EXP['night_orders_per_assigned_user']['bootstrap_replicates'])==10000
assert len(WEEKS)==8 and sum(int(x['treatment_night_orders']) for x in WEEKS)==15754 and sum(int(x['control_night_orders']) for x in WEEKS)==13589

def font(size,bold=False):
    candidates=['/System/Library/Fonts/Supplemental/Arial Bold.ttf' if bold else '/System/Library/Fonts/Supplemental/Arial.ttf','/Library/Fonts/Arial.ttf']
    for p in candidates:
        try:return ImageFont.truetype(p,size)
        except:pass
    return ImageFont.load_default()
def chart_base(title,sub,w=1400,h=620):
    im=Image.new('RGB',(w,h),'white'); d=ImageDraw.Draw(im); d.text((48,30),title,font=font(30,True),fill='#'+NAVY); d.text((49,75),sub,font=font(17),fill='#'+GRAY); return im,d
def save(im,name): p=WORK/name; im.save(p); return p
def bar_chart(name,title,sub,labels,vals,colors=None,fmt=None,zero=False):
    im,d=chart_base(title,sub); left,right,top,bottom=300,1320,145,540; mx=max([abs(x) for x in vals] or [1]); mx=max(mx,1e-9)
    for i,(lab,v) in enumerate(zip(labels,vals)):
        y=top+i*(bottom-top)/max(len(vals),1)+12; d.text((50,y+8),lab,font=font(20,True),fill='#'+INK)
        width=abs(v)/mx*(right-left-150); col=(colors or [GREEN]*len(vals))[i]
        if v>=0:d.rounded_rectangle((left,y,right if width>right-left else left+width,y+38),radius=6,fill='#'+col)
        else:d.rounded_rectangle((left-width,y,left,y+38),radius=6,fill='#'+col)
        text=fmt(v) if fmt else f'{v:,.2f}'; d.text((min(right-140,left+width+14) if v>=0 else max(55,left-width-150),y+6),text,font=font(18,True),fill='#'+INK)
    return save(im,name)
def weekly_chart():
    im,d=chart_base('Weekly night orders per assigned user','Assignment-group difference; weekly rates include all assigned users (28 Sep–23 Nov 2026)',1400,620)
    x0,x1,y0,y1=120,1320,150,520; vals=[float(x['weekly_treatment_lift_pct']) for x in WEEKS]; lo=min(float(x['weekly_treatment_lift_ci_low_pct']) for x in WEEKS); hi=max(float(x['weekly_treatment_lift_ci_high_pct']) for x in WEEKS)
    scale=(y1-y0)/(hi-lo+8); base=y1-(0-lo+4)*scale; d.line((x0,base,x1,base),fill='#9AA8B2',width=2)
    for i,x in enumerate(WEEKS):
        px=x0+i*(x1-x0)/7; v=vals[i]; py=base-v*scale; col=GREEN if v>=0 else RED
        d.line((px,base,px,py),fill='#'+col,width=18); d.ellipse((px-8,py-8,px+8,py+8),fill='#'+col)
        d.text((px-22,y1+12),f'W{i+1}',font=font(17,True),fill='#'+INK); d.text((px-34,py-32),f'{v:+.1f}%',font=font(16,True),fill='#'+INK)
        cl=float(x['weekly_treatment_lift_ci_low_pct']); ch=float(x['weekly_treatment_lift_ci_high_pct']); d.line((px,base-ch*scale,px,base-cl*scale),fill='#'+NAVY,width=3); d.line((px-7,base-ch*scale,px+7,base-ch*scale),fill='#'+NAVY,width=3); d.line((px-7,base-cl*scale,px+7,base-cl*scale),fill='#'+NAVY,width=3)
    return save(im,'weekly_lift.png')

def economics_chart():
    im,d=chart_base('Night and day contribution bridge','Since-launch delivered orders; values shown in INR millions; costs are deductions',1400,680)
    bands=[('NIGHT',3.253,1.702,.205,2.061,-.715),('DAY',19.736,5.026,1.011,0,13.699)]
    for idx,(lab,rev,rider,pkg,store,cm) in enumerate(bands):
        y=135+idx*260; d.text((55,y+10),lab,font=font(24,True),fill='#'+NAVY)
        items=[('Recognised revenue',rev,GREEN),('Rider cost',rider,RED),('Packaging',pkg,GOLD)]
        if store: items.append(('Fixed store-night',store,NAVY))
        items.append(('Contribution',abs(cm),GREEN if cm>=0 else RED))
        maxval=max(v for _,v,_ in items); scale=610/maxval
        for j,(label,val,col) in enumerate(items):
            yy=y+j*38; d.text((210,yy+5),label,font=font(17,True),fill='#'+INK)
            width=max(3,val*scale); d.rounded_rectangle((470,yy,470+width,yy+27),radius=4,fill='#'+col)
            sign='−' if label!='Recognised revenue' and label!='Contribution' else ('−' if label=='Contribution' and cm<0 else '')
            d.text((1095,yy+4),f'{sign}INR {val:.3f}m',font=font(16,True),fill=('#'+RED if sign else '#'+INK))
    return save(im,'contribution_bridge.png')

def city_margin_chart():
    im,d=chart_base('Night contribution per delivered order by city','Since launch; full city store-night cost included; INR per night order',1400,620)
    vals=[('Hyderabad',-54.67,RED),('Gurugram',-53.49,RED),('Mumbai',-12.34,GOLD),('Bengaluru',-4.69,GREEN)]
    baseline=1000; scale=12.0
    for i,(city,value,color) in enumerate(vals):
        y=145+i*100; d.text((90,y+10),city,font=font(22,True),fill='#'+INK)
        width=abs(value)*scale; d.rounded_rectangle((baseline-width,y,baseline,y+44),radius=6,fill='#'+color)
        d.text((1030,y+10),f'INR {value:,.2f}',font=font(20,True),fill='#'+INK)
    d.line((baseline,130,baseline,545),fill='#9AA8B2',width=2)
    return save(im,'city_margin.png')

def performance_chart():
    im,d=chart_base('Demand, basket value and delivery performance','Since-launch delivered orders; daypart classification in IST; bars scaled within each measure',1400,690)
    orders=[29343,144383]
    aov=[float(x.replace(',','')) for x in re.findall(r'INR ([\d,]+\.\d+)',ANS['4']['answer'])]
    ontime=[float(x) for x in re.findall(r'([\d.]+)%',ANS['5']['answer'])]
    sections=[('Delivered orders',orders,[GOLD,NAVY],lambda v:f'{v:,.0f}'),('Gross GMV / order',aov,[GOLD,NAVY],lambda v:f'INR {v:,.2f}'),('On-time delivery',ontime,[GOLD,NAVY],lambda v:f'{v:.2f}%')]
    for si,(label,values,colors,formatter) in enumerate(sections):
        y0=125+si*175; d.text((65,y0),label,font=font(21,True),fill='#'+NAVY); maxval=max(values); scale=770/maxval
        for j,(name,val) in enumerate(zip(['Night','Day'],values)):
            yy=y0+42+j*48; d.text((95,yy+5),name,font=font(16,True),fill='#'+INK); width=max(3,val*scale)
            d.rounded_rectangle((250,yy,250+width,yy+30),radius=5,fill='#'+colors[j]); d.text((min(1090,265+width),yy+5),formatter(val),font=font(16,True),fill='#'+INK)
    return save(im,'performance.png')

def setup_doc():
    doc=Document(); sec=doc.sections[0]; sec.top_margin=Inches(.65); sec.bottom_margin=Inches(.62); sec.left_margin=Inches(.78); sec.right_margin=Inches(.78)
    normal=doc.styles['Normal']; normal.font.name='Arial'; normal.font.size=Pt(10); normal.font.color.rgb=RGBColor.from_string(INK); normal.paragraph_format.space_after=Pt(5)
    for sty,size,col in [('Title',36,NAVY),('Heading 1',23,NAVY),('Heading 2',14,GREEN),('Heading 3',11,NAVY)]:
        s=doc.styles[sty]; s.font.name='Arial'; s.font.size=Pt(size); s.font.bold=True; s.font.color.rgb=RGBColor.from_string(col)
    header=sec.header.paragraphs[0]; header.text='ZIPTTO  /  NIGHT OPERATIONS                                      CFO ANALYTICS  •  DECEMBER 2026'; header.style='Caption'; header.runs[0].font.color.rgb=RGBColor.from_string(GRAY)
    footer=sec.footer.paragraphs[0]; footer.alignment=WD_ALIGN_PARAGRAPH.RIGHT; footer.add_run('CONFIDENTIAL  •  AGGREGATE ANALYSIS     |     ')
    fld=OxmlElement('w:fldSimple'); fld.set(qn('w:instr'),'PAGE'); footer._p.append(fld)
    doc.core_properties.author=''; doc.core_properties.last_modified_by=''; doc.core_properties.title='Zippto Night Owl Analytics — CFO Report'; doc.core_properties.subject='Night operations growth and profitability'; doc.core_properties.comments='';
    return doc
def shade(cell,color):
    pr=cell._tc.get_or_add_tcPr(); sh=OxmlElement('w:shd'); sh.set(qn('w:fill'),color); pr.append(sh)
def table(doc, headers, data, widths=None, fs=8.5):
    t=doc.add_table(rows=1,cols=len(headers)); t.alignment=WD_TABLE_ALIGNMENT.CENTER; t.style='Light Shading Accent 1'
    for j,h in enumerate(headers):
        c=t.rows[0].cells[j]; c.text=str(h); shade(c,NAVY); c.vertical_alignment=WD_CELL_VERTICAL_ALIGNMENT.CENTER
        for r in c.paragraphs[0].runs:r.font.bold=True;r.font.color.rgb=RGBColor(255,255,255);r.font.size=Pt(fs)
    for i,row in enumerate(data):
        cs=t.add_row().cells
        for j,v in enumerate(row):
            cs[j].text=str(v); cs[j].vertical_alignment=WD_CELL_VERTICAL_ALIGNMENT.CENTER
            if i%2==1:shade(cs[j],'F2F5F7')
            for p in cs[j].paragraphs:
                p.paragraph_format.space_after=Pt(1)
                for rr in p.runs:rr.font.name='Arial';rr.font.size=Pt(fs);rr.font.color.rgb=RGBColor.from_string(INK)
    doc.add_paragraph().paragraph_format.space_after=Pt(0)
    return t
def title(doc,n,name,kicker):
    p=doc.add_paragraph(); p.paragraph_format.space_after=Pt(3); r=p.add_run(f'{n:02d}  /  {kicker.upper()}');r.bold=True;r.font.size=Pt(9);r.font.color.rgb=RGBColor.from_string(GREEN)
    doc.add_heading(name,level=1)
def bullet(doc,text): doc.add_paragraph(text,style='List Bullet')
def callout(doc,label,text,color=GREEN):
    t=doc.add_table(rows=1,cols=1); c=t.cell(0,0); shade(c,'EAF2EF' if color==GREEN else 'F8ECEB'); c.text=''; p=c.paragraphs[0]; r=p.add_run(label+'  ');r.bold=True;r.font.color.rgb=RGBColor.from_string(color);p.add_run(text)
    doc.add_paragraph().paragraph_format.space_after=Pt(0)
def image(doc,p,width=6.8): doc.add_picture(str(p),width=Inches(width)); doc.paragraphs[-1].alignment=WD_ALIGN_PARAGRAPH.CENTER

def main():
    doc=setup_doc()
    # Cover
    p=doc.add_paragraph();p.paragraph_format.space_before=Pt(68);r=p.add_run('ZIPTTO NIGHT OWL\nANALYTICS');r.bold=True;r.font.name='Arial';r.font.size=Pt(37);r.font.color.rgb=RGBColor.from_string(NAVY)
    p=doc.add_paragraph('Night Operations: Growth vs Profitability');p.paragraph_format.space_before=Pt(8);p.runs[0].font.size=Pt(20);p.runs[0].font.color.rgb=RGBColor.from_string(GREEN)
    doc.add_paragraph('EXECUTIVE FINANCIAL ASSESSMENT',style='Subtitle')
    doc.add_paragraph('\nReporting period  |  3 August–23 November 2026\nSince-launch analysis  |  28 September–23 November 2026\nPrepared for  |  Chief Financial Officer\nDecember 2026')
    doc.add_paragraph('\nDemand is established. Night contribution remains negative.\n');callout(doc,'MANAGEMENT QUESTION','How can Zippto preserve repeat night demand while changing the operating model so each city and store-night clears an explicit contribution hurdle?',NAVY)
    doc.add_page_break()
    title(doc,1,'Executive summary','Decision brief')
    doc.add_paragraph('Zippto’s night service attracted repeat use, but the validated economics do not support scaling the current network or extending free delivery as a default growth lever. The evidence favors a targeted operating redesign with city- and store-night gates, followed by a measured review.')
    table(doc,['Signal','Validated result','CFO read-through'],[
        ('Delivered orders','316,981','Full 16-week reporting window'),('Net GMV','₹95.12m','Since launch; net of linked refund GMV'),('Night share','16.89%','29,343 of 173,726 since-launch delivered orders'),('Night contribution','−₹24.36 / order','₹−714,893 total after full fixed store-night cost'),('Day contribution','₹94.88 / order','₹13.70m total'),('Night repeat','85.72%','7,687 repeat customers among 8,968 night-active customers')],fs=8.8)
    callout(doc,'RECOMMENDATION','Do not expand the current night footprint or continue free delivery unchanged. Protect demand while testing density, rider-cost and store-night changes; retain city-level options because unit economics vary materially.')
    doc.add_paragraph('Why night operations were launched is not documented in the supplied analytical outputs. This report therefore assesses observed demand and economics; it does not infer the original strategic rationale.')
    doc.add_page_break()
    title(doc,2,'Data and methodology','Scope and controls')
    doc.add_paragraph('The analysis reuses the validated cleaned order, refund, store-night and experiment outputs. The source figures are checked against answer_table.csv, city_economics.csv, experiment_metrics.csv and experiment_weekly.csv; customer aggregates were checked against the existing dashboard customer-behaviour query on the validated order-economics view. No customer-level rows or personal identifiers are included. The source window is 16 weeks: [3 Aug 2026 00:00 IST, 23 Nov 2026 00:00 IST). Since-launch reporting uses [28 Sep 2026 00:00 IST, 23 Nov 2026 00:00 IST).')
    table(doc,['Row disposition','Rows','Treatment'],[('Raw order rows','340,249','Original source count'),('Included clean rows','335,647','Post-cleaning included rows'),('Test rows excluded','917','is_test = true'),('Duplicate copies removed','3,685','One valid canonical record retained for each removed copy')])
    bullet(doc,'Refund linkage: 10,128 refund rows link to delivered parent IDs after removing the -R suffix. Repeated copies are not double-counted; unresolved financial conflicts were not guessed.')
    bullet(doc,'Timezone: timezone-naive app timestamps are interpreted as Asia/Kolkata based on cross-source duplicate matching; strings ending in Z are UTC. Original strings and provenance are retained; timestamps are converted to IST before date and night classification.')
    bullet(doc,'Night is 00:00 to before 04:00 IST. Day is all other hours. Only cleaned delivered orders qualify for operating metrics.')
    bullet(doc,'Approved city spelling mappings are applied while original city values are preserved. Blank promo codes mean no promo; discount is the authoritative discount field.')
    callout(doc,'RECONCILIATION','340,249 raw = 335,647 included + 917 test rows + 3,685 duplicate copies.')
    doc.add_page_break()
    title(doc,3,'Overall business performance','Demand and service')
    doc.add_paragraph('The business recorded 316,981 cleaned delivered orders across the full 16-week window. The since-launch cohort contributed ₹95.12m net GMV across 173,726 delivered orders. Night ordering is meaningful but remains a minority of delivered volume.')
    image(doc,performance_chart(),6.6)
    table(doc,['KPI','Value','Scope'],[('Delivered orders','316,981','Full 16 weeks'),('Net GMV','₹95,121,024','Since launch'),('Gross GMV per delivered order','₹558.37','Since launch'),('Night-order share','16.89%','29,343 / 173,726 since launch'),('Overall on-time delivery','68.9%','Since launch'),('Night / day on-time','80.31% / 66.58%','Since launch')])
    doc.add_paragraph('Night deliveries had higher on-time performance in this cohort, while the much larger daytime cohort had lower on-time performance. These are descriptive rates and do not establish that time of day caused the difference.')
    doc.add_page_break()
    title(doc,4,'Night versus day unit economics','Contribution')
    doc.add_paragraph('Gross GMV is the sum of delivered-order GMV before linked refunds. Net GMV adds the signed linked refund GMV once: ₹97,003,805.44 gross delivered GMV − ₹1,882,781.03 linked refunds = ₹95,121,024.41 net GMV since launch. Gross GMV per delivered order (the metric previously labelled AOV) is gross delivered GMV divided by delivered orders; ₹558.37 is not net GMV per order.')
    doc.add_paragraph('Recognised net revenue equals 22% × (delivered GMV − discount + signed linked refund GMV − refund discount) + delivered delivery fees + refund delivery fees. Rider cost is assigned by order hour; packaging is ₹7 per delivered order. The complete enabled-store × night-start calendar contributes ₹2,300 per store-night, including zero-order nights, to night costs.')
    doc.add_paragraph('Refunds and related discount/fee adjustments are included once in recognised net revenue because the documented financial definition links their signed value to the parent order. Refund rows are not treated as additional delivered orders. Refund GMV is also shown net of the linked refund adjustment for net GMV reporting; it is not separately subtracted a second time from contribution.')
    image(doc,economics_chart(),6.7)
    table(doc,['Since-launch economics','Night','Day'],[('Delivered orders','29,343','144,383'),('Recognised net revenue','₹3,253,202','₹19,736,433'),('Rider costs','₹1,701,894','₹5,026,270'),('Packaging','₹205,401','₹1,010,681'),('Fixed store-night costs','₹2,060,800','₹0'),('Total contribution','−₹714,893.05','₹13,699,481.55'),('Contribution / order','−₹24.36','₹94.88')],fs=8.1)
    callout(doc,'READ-THROUGH','Night demand and repeat behavior do not, by themselves, cover rider, packaging and fixed store-night costs. Fixed cost allocation is based on the full calendar, not only store-nights with orders.',RED)
    doc.add_page_break()
    title(doc,5,'City-level performance','Where economics differ')
    table(doc,['City','Net GMV','Night orders','Night CM','CM / night order','Store-night cost'],[[x['city'],f"₹{float(x['net_gmv_since_launch_inr']):,.0f}",f"{int(x['night_orders_since_launch']):,}",f"₹{float(x['night_contribution_inr']):,.0f}",f"₹{float(x['night_contribution_per_order_inr']):.2f}",f"₹{float(x['night_fixed_store_cost_inr']):,.0f}"] for x in CITIES])
    im=city_margin_chart()
    image(doc,im,6.5)
    bullet(doc,'Bengaluru is closest to night contribution break-even at −₹4.69 per night order; it is the strongest candidate for a tightly controlled density and cost pilot.')
    bullet(doc,'Hyderabad (−₹54.67/order) and Gurugram (−₹53.49/order) have the weakest per-order results. Investigate low density, rider cost and fixed capacity before retaining the same footprint.')
    bullet(doc,'Mumbai is intermediate (−₹12.34/order). Test incremental adjustments against store-night level economics rather than applying one national shutdown or expansion decision.')
    doc.add_paragraph('Each city incurred ₹515,200 fixed store-night cost over the observed 56-night since-launch calendar. No zero-order store-nights were present in the validated calendar; all 896 records are still included in cost reconciliation.')
    doc.add_page_break()
    title(doc,6,'Free-delivery experiment','Observed group comparison')
    doc.add_paragraph('All 42,000 assigned users are in the denominators, including users with zero orders. Results compare assignment groups during 28 Sep–22 Nov 2026. The allocation protocol, offer exposure/adherence and possible customer interference were not provided; interpret these as assignment-group contrasts, not proven causal effects.')
    table(doc,['Metric','Free delivery (n=21,098)','Control (n=20,902)','Difference / inference'],[
      ('Night orders / user','0.7467','0.6501','+0.0966; +14.85% lift; 95% CI +10.17% to +19.76%; p<0.0001, Holm 0.0010'),
      ('Night conversion','21.53%','21.18%','+0.35 pp; 95% CI −0.43 to +1.14 pp; p=0.3773, Holm 1.0000'),
      ('Total orders / user','4.2006','4.0714','+0.1292; 95% CI +0.0640 to +0.1953; p=0.0003; Holm 0.0015'),
      ('Gross GMV / order','₹558.59','₹558.15','+₹0.44; 95% CI −₹2.13 to +₹2.97; p=0.7339; Holm 1.0000'),
      ('GMV / assigned user','₹2,346.43','₹2,272.46','+₹73.97; 95% CI +₹36.36 to +₹112.42; p=0.0002; Holm 0.0012'),
      ('Contribution / assigned user','₹301.97','₹316.41','−₹14.45; 95% CI −₹20.47 to −₹8.32; p<0.0001; Holm 0.0010'),
      ('Contribution / order','₹71.89','₹77.72','−₹5.83; 95% CI −₹6.80 to −₹4.87; p<0.0001; Holm 0.0010'),
      ('Night repeat rate','88.11%','83.26%','+4.85 pp; 95% CI +3.41 to +6.31 pp; p<0.0001; Holm 0.0010')],fs=7.0)
    callout(doc,'COMMERCIAL RESULT','The night-order frequency contrast is higher in treatment, while contribution per assigned user is lower. Estimated total contribution difference is −₹304,789.75 (95% CI −₹431,968.82 to −₹175,568.95). Statistical significance does not make the contrast causal.',RED)
    doc.add_paragraph('Binary conversion used a two-proportion test and Newcombe-Wilson interval. Customer-level bootstrap used 10,000 resamples with fixed seed for order frequency and monetary metrics. Holm adjustment covers the 10 declared primary metrics; the night contribution secondary metric is not in that family.')
    doc.add_page_break()
    title(doc,6,'Weekly experiment pattern','Persistence and novelty')
    image(doc,weekly_chart(),6.7)
    doc.add_paragraph('Weekly treatment lift in night orders per assigned user was +36.57%, +27.19%, +12.05%, +14.42%, +10.19%, +12.51%, +7.47%, and −0.03%. The observed contrast is largest in the first week and smaller thereafter, consistent with a possible novelty pattern. It is not a causal or formal novelty-effect finding: week-by-week contrasts remain subject to the same assignment, exposure and interference limitations.')
    table(doc,['Week','Treatment night orders / user','Control','Lift'],[[f"{x['week_number']} · {x['week_start_ist']}",f"{float(x['treatment_night_orders_per_assigned_user']):.4f}",f"{float(x['control_night_orders_per_assigned_user']):.4f}",f"{float(x['weekly_treatment_lift_pct']):+.2f}%"] for x in WEEKS],fs=8)
    doc.add_paragraph('The weekly cohort boundary is seven days from 28 September through the final interval ending 23 November 00:00 IST. Weekly denominators remain all assigned users in their respective groups.')
    doc.add_page_break()
    title(doc,7,'Customer behaviour','Repeat and crossover')
    im=bar_chart('customer_crossover.png','Night-active customer behaviour','Since-launch customer cohort; each customer counted once in cohort size',['Repeat night orders','Also ordered by day'],[85.72,86.31],[GREEN,NAVY],lambda x:f'{x:.2f}%')
    image(doc,im,6.5)
    table(doc,['Customer measure','Validated result','Interpretation'],[('Night-active customers','8,968','At least one since-launch night delivered order'),('Night repeat rate','85.72%','7,687 customers had at least two night orders'),('Also ordered in daytime','86.31%','7,740 of 8,968 night-active customers'),('Day orders per night-active customer','3.44','Daytime crossover count per night-active customer')])
    doc.add_paragraph('Night customers are not exclusively night shoppers in this cohort: most also placed daytime orders. This supports evaluating cross-day customer value, but does not prove that night service caused daytime retention or incremental value. No unsupported cohort-retention curve or forecast is inferred.')
    doc.add_page_break()
    title(doc,8,'Strategic recommendations','Actions for finance and operations')
    table(doc,['Priority','Action','Evidence / control'],[
      ('1 · Protect capital','Do not scale the current night footprint or extend free delivery unchanged.','Night CM −₹24.36/order; treatment CM/user −₹14.45 vs control.'),
      ('2 · Target cities','Run a bounded Bengaluru density/cost pilot; review Mumbai separately; reset Hyderabad and Gurugram operating plans.','City night CM/order: BLR −₹4.69; Mumbai −₹12.34; Gurugram −₹53.49; Hyderabad −₹54.67.'),
      ('3 · Manage store-nights','Review each enabled store-night’s demand and fixed cost; test fewer/changed hours where economics fail.','₹2,060,800 fixed cost over 896 store-nights; retain full calendar in evaluation.'),
      ('4 · Rework offer','Test narrower eligibility or price/fee alternatives against a no-offer holdout with verified exposure.','Higher order frequency coexists with lower contribution/user; conversion difference is not significant.'),
      ('5 · Reduce variable cost','Measure rider cost and delivery density by hour and city; quantify operational changes before rollout.','Rider costs account for ₹1,701,894 in the night cohort.'),
      ('6 · Scale gates','Require positive fully loaded night contribution, repeatable demand and reliable randomized exposure measurement before expansion.','Use pre-registered thresholds, holdout, customer-level inference and store-night reconciliation.')],fs=8.2)
    doc.add_paragraph('The evidence supports differentiated optimization, not an automatic closure of all night service. Establish a review cadence and require city-level economics to clear explicit thresholds before capacity is restored or expanded.')
    callout(doc,'OPERATING SCORECARD','Track contribution after the full store-night allocation, orders and repeat demand by city, rider cost per completed order, delivery performance, and verified offer exposure before changing capacity.',NAVY)
    doc.add_page_break()
    title(doc,9,'Risks and limitations','Interpretation boundaries')
    bullet(doc,'Experiment randomization protocol, treatment exposure and adherence are unavailable. Assignment-group differences must not be presented as established causal impact.')
    bullet(doc,'Potential interference between customers and operational spillovers were not measured. User-level assignment may not isolate all marketplace effects.')
    bullet(doc,'Geographic coordinates and route geometries are unavailable for the analytics used here. City results are aggregated and do not establish precise spatial demand or route efficiency.')
    bullet(doc,'The data are historical (Aug–Nov 2026). They do not establish current demand, costs, seasonality or future performance. No forecast is included.')
    bullet(doc,'Night economics allocate fixed store-night cost across the complete enabled-store calendar. This is a full-cost operating view; changing capacity may alter costs and demand, so the current figures do not directly predict savings from closure.')
    bullet(doc,'Timezone-naive app timestamps are treated as IST based on cross-source matching evidence. This is documented as an evidence-based assumption rather than source-provided timezone metadata.')
    bullet(doc,'The stated rationale for launching night delivery is absent. Customer crossover and repeat rates are descriptive, with no counterfactual retention measure.')
    callout(doc,'INTERPRETATION GUARDRAIL','Treat the results as historical aggregate evidence. The experiment does not establish causal impact, and the observed economics are not a forecast of savings from capacity changes.',NAVY)
    doc.add_page_break()
    title(doc,10,'Final CFO decision memo','Decision')
    callout(doc,'DECISION','Maintain only a controlled, city-specific night programme while redesigning economics. Do not expand the current footprint or continue blanket free delivery until fully loaded contribution improves.',NAVY)
    doc.add_heading('Financial evidence',level=2)
    doc.add_paragraph('Since launch, night operations generated 29,343 delivered orders and 16.89% of volume, but total night contribution was −₹714,893.05 (−₹24.36/order), after ₹2,060,800 in fixed store-night costs. Day contribution was ₹13,699,481.55 (₹94.88/order).')
    doc.add_heading('Experiment evidence',level=2)
    doc.add_paragraph('Free-delivery assignment was associated with +14.85% night orders per assigned user, but night conversion differed by only +0.35 pp (not statistically significant). Contribution per assigned user was ₹301.97 versus ₹316.41, a −₹14.45 contrast; estimated total contribution difference was −₹304,789.75. These are not proven causal effects.')
    doc.add_heading('Operational priorities and success conditions',level=2)
    doc.add_paragraph('Prioritize a bounded Bengaluru pilot, separate Mumbai optimization, and deeper cost/capacity review in Hyderabad and Gurugram. Before expansion, require positive fully loaded contribution at store-night and city levels, stable demand across multiple weeks, verified offer exposure, and an adequately designed experiment with pre-specified primary metrics and interference controls.')
    doc.add_heading('Next review',level=2)
    doc.add_paragraph('Return with store-night level demand and cost, rider cost per completed order by hour, treatment compliance, customer-level assignment diagnostics, confidence intervals, and an auditable reconciliation against the complete enabled-store calendar. Revisit scale only when these data support a repeatable contribution improvement.')
    doc.add_paragraph('\nPrepared from validated Zippto Night Owl analytical outputs. All currency values are Indian rupees; aggregate data only.')
    out=R/'Zippto_Night_Owl_CFO_Report.docx'; doc.save(out)
    print(f'created {out}')
if __name__=='__main__': main()

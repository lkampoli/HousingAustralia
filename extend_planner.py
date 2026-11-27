#!/usr/bin/env python3
"""Audit + extend the HousingAustralia Brisbane First Home Planner.
Run:  python extend_planner.py [source.xlsx] [--april-plan]
Out:  Brisbane_First_Home_Planner_v2.xlsx
Needs: pip install openpyxl
"""
import argparse, math, json, base64, urllib.request, re
from os import replace
from pathlib import Path
from tempfile import NamedTemporaryFile
from datetime import date
import openpyxl
from openpyxl.chart import BarChart, LineChart, Reference
from openpyxl.worksheet.datavalidation import DataValidation
from openpyxl.styles import Font, PatternFill, Alignment

args = argparse.ArgumentParser(description=__doc__)
args.add_argument("source", nargs="?", default="Brisbane_First_Home_Planner.xlsx")
args.add_argument("--april-plan", action="store_true", help="Apply the November household brief and project cash to April 2027.")
options = args.parse_args()
SRC = options.source
OUT = "Brisbane_First_Home_Planner_v2.xlsx"

def load(path):
    try:
        return openpyxl.load_workbook(path)
    except FileNotFoundError:
        u = ("https://api.github.com/repos/lkampoli/HousingAustralia/contents/"
             "Brisbane_First_Home_Planner.xlsx")
        req = urllib.request.Request(u, headers={"User-Agent": "Mozilla/5.0",
                                                 "Accept": "application/vnd.github+json"})
        data = base64.b64decode(json.loads(urllib.request.urlopen(req, timeout=30).read())["content"])
        open(path, "wb").write(data)
        return openpyxl.load_workbook(path)

wb = load(SRC)
S, SV, OF = wb["Setup"], wb["Savings"], wb["Offers"]
g = lambda ws, c: ws[c].value
num = lambda x: x if isinstance(x, (int, float)) else 0.0

if options.april_plan:
    S["B33"], S["B34"] = 142000, 82500
    S["B37"], S["B38"] = 0, 0
    # Illustrative split of the combined $1,000. Only the totals drive the comparison.
    S["B39"], S["B40"], S["B42"] = 500, 500, 500
    S["C39"] = "Illustrative $500 everyday spending within the $1,000 household total. Enter your actual breakdown."
    S["C40"] = "Owner running costs within the $1,000 pre-mortgage total. Test $850 here for the higher-cost case."
    S["C42"] = "Illustrative rent component of the $1,000 all-in budget while renting. Stops at move-in."
    S["C36"] = "1% illustration without eligible hospital cover at $224,500 combined salaries. Use your effective rate."
    S["B43"] = 1
    S["C43"] = "Additional whole months after the planned purchase date. One month compares 27 April with 27 May 2027. Refresh fees for a later financial year."
    wb["Start"]["A2"] = "Owner-occupied from settlement for at least one year  •  Earliest purchase April 2027  •  Australian dollars"
    wb["Start"]["C37"] = "Compare the planned purchase on PurchasePlan with a later purchase of the same home."
    repay = wb["Repayments"]
    for addr in ("H6","I6","H7","I7","F11"):
        original = repay[addr].value
        if "PurchasePlan!" not in original:
            repay[addr] = re.sub(r"Setup!B4[56]",r"(\g<0>+PurchasePlan!$B$4/12)",original)
    repay["A9"] = "Offset coverage is the first month that offset cash covers principal. Loan closure preserves that cash. Ages allow for the months from the balance date to purchase."
    wb["FHSS"]["A24"] = "Check each spouse's prior Australian property interests. Employer super is excluded from the releasable contributions. April and May 2027 fall within FY 2026–27."
    wb["Benefits"]["C14"] = wb["Benefits"]["C14"].value.replace("$220,000", "$224,500")
    wb["Wait"]["A1"] = '="Buy in "&TEXT(PurchasePlan!A9,"mmmm yyyy")&" or wait longer?"'
    wb["Wait"]["A2"] = "Compare the projected purchase date with delaying from that date. Positive amounts favour waiting."
    wb["Wait"]["C6"] = "Only the rent component. Everyday spending is common to both paths."
    wb["Wait"]["C12"] = "Above this whole-dollar threshold the earlier purchase costs less."
    for row in range(16, 22):
        cell = wb["Wait"][f"I{row}"]
        cell.value = cell.value.replace('"Buy now"', '"Buy in "&TEXT(PurchasePlan!$A$9,"mmmm")')

april_projection = options.april_plan or S["B23"].value == "=PurchasePlan!E9"

price=num(g(S,"B6")); dep=num(g(S,"B15")); term=int(num(g(S,"B16"))); extra=num(g(S,"B17"))
oid=int(num(g(S,"B18"))); oshare=num(g(S,"B19")); floor=num(g(S,"B20")); stress=num(g(S,"B21"))
sal_y=num(g(S,"B33")); sal_s=num(g(S,"B34")); med=num(g(S,"B35")); mls=num(g(S,"B36"))
living=num(g(S,"B39")); owner=num(g(S,"B40")); debt=num(g(S,"B41")); rent=num(g(S,"B42"))
wait_m=int(num(g(S,"B43"))); age_y=num(g(S,"B45"))
htype=g(S,"B7"); dtreat=g(S,"B8"); gelig=g(S,"B9")
common=sum(num(g(S,c)) for c in ("B24","B25","B26","B27"))
banks=[dict(bal=num(SV.cell(r,2).value),rate=num(SV.cell(r,3).value),own=num(SV.cell(r,4).value),
            share=num(SV.cell(r,7).value),ra=num(SV.cell(r,8).value)) for r in range(8,12)]
offers=[dict(id=OF.cell(r,1).value,name=OF.cell(r,2).value,r70=OF.cell(r,3).value,r80=OF.cell(r,4).value,
             up=OF.cell(r,5).value,ann=OF.cell(r,6).value,off=num(OF.cell(r,7).value),
             minloan=num(OF.cell(r,8).value),loy=num(OF.cell(r,9).value),minyr=num(OF.cell(r,10).value)) for r in range(8,18)]

def tax(x): return .15*max(0,x-18200)+.15*max(0,x-45000)+.07*max(0,x-135000)+.08*max(0,x-190000)
def marg(s): return (.45 if s>=190000 else .37 if s>=135000 else .30 if s>=45000 else .15 if s>=18200 else 0)+med+mls
def netpay(s,ov): return ov if num(ov)>0 else (s-tax(s)-s*(med+mls))/12
my,ms=marg(sal_y),marg(sal_s); ny,ns=netpay(sal_y,g(S,"B37")),netpay(sal_s,g(S,"B38")); hh=ny+ns
ru=lambda x: math.ceil(x-1e-9)
def duty(v,treat=None,new=None):
    treat=treat or dtreat
    if new is None: new = htype == "New"
    gen=0 if v<=5000 else 1.5*ru((v-5000)/100) if v<=75000 else 1050+3.5*ru((v-75000)/100) if v<=540000 else 17325+4.5*ru((v-540000)/100) if v<=1000000 else 38025+5.75*ru((v-1000000)/100)
    home=ru(v/100) if v<=350000 else 3500+3.5*ru((v-350000)/100) if v<=540000 else 10150+4.5*ru((v-540000)/100) if v<=1000000 else 30850+5.75*ru((v-1000000)/100)
    if treat=="General": return gen
    if treat=="Home only": return home
    if new: return 0
    return max(0,home-max(0,17350-1735*max(0,int((v-700000)/10000))))
def reg(v): return num(g(S,"B28"))+num(g(S,"B29"))*ru(max(0,v-180000)/10000)+num(g(S,"B30"))
def grant(v): return 30000 if (htype=="New" and gelig=="Yes" and v<750000) else 0
Dvalue=max(price,num(S["B12"].value)); Gvalue=max(price,num(S["B13"].value))
D=duty(Dvalue); R=reg(price); costs=common+D+R
opening_savings=sum(b["bal"] for b in banks)
sr_after=sum(b["share"]*b["ra"]*(1-b["own"]*my-(1-b["own"])*ms) for b in banks)
months_to_purchase = 5
if april_projection and "PurchasePlan" in wb and not options.april_plan:
    months_to_purchase = int(wb["PurchasePlan"]["B4"].value)
if SV["B23"].value == "Named products":
    period = months_to_purchase if april_projection else wait_m
    for row, bank in enumerate(banks,26):
        terms = [SV.cell(row,col).value for col in range(2,7)]
        if bank["bal"] and all(isinstance(v,(float,int)) for v in terms):
            intro, cap, months, fallback, above = terms
            covered = min(bank["bal"], cap) if cap else bank["bal"]
            rate = fallback + (intro-fallback)*min(months,period)/period
            bank["rate"] = (covered*rate+(bank["bal"]-covered)*above)/bank["bal"]
sr_before=sum(b["bal"]*b["rate"]*(1-b["own"]*my-(1-b["own"])*ms) for b in banks)/max(1,opening_savings)
saved_monthly = hh-living-rent-debt
build_up = months_to_purchase*(saved_monthly+opening_savings*sr_before/12)
cash_at_purchase = opening_savings + (build_up if april_projection else num(S["B23"].value))
cash0 = cash_at_purchase + (grant(Gvalue) if S["B10"].value == "Yes" else 0)
deposit=price*dep; loan=price-deposit; cash=cash0-costs-deposit
def pmt(r,n,pv): return pv/n if r==0 else pv*(r/12)/(1-(1+r/12)**(-n))
def mkcase(o,d,os):
    L=price-d; valuation=num(S["B11"].value) or price; lvr=L/min(price,valuation)
    if lvr>0.8+1e-10 or o["r70"] is None or o["up"] is None or o["ann"] is None: return None
    r=o["r70"] if lvr<=0.7+1e-10 else o["r80"]
    if r is None or L<o["minloan"] or term<o["minyr"]: return None
    F=cash0-costs-o["up"]-o["ann"]-d
    if F<floor-0.005: return None
    off=max(0,min(F*os,L/o["off"])) if o["off"]>0 else 0
    return dict(o=o,L=L,r=r,F=F,off=off,sav=max(0,F-off),mn=pmt(r,12*term,L),lvr=lvr)
cases=[mkcase(o,deposit,oshare) for o in offers]
if not (1 <= oid <= len(cases)) or cases[oid-1] is None:
    raise ValueError("Selected offer cannot fund this case. Check rate, fees, valuation and cash floor on Setup/Offers.")
sel=cases[oid-1]
DAYS=[31,28,31,30,31,30,31,31,30,31,30,31]
def engine(c,pay,months=60,daily=False):
    bal=c["L"]; off=c["off"]; sav=c["sav"]; ti=tf=ts=0; hist=[]
    for m in range(1,months+1):
        r=max(0,c["r"]-c["o"]["loy"]*min(29,(m-1)//12))
        i=max(0,bal-off*c["o"]["off"])*r*(DAYS[(m-1)%12]/365 if daily else 1/12)
        p=min(bal+i,pay); bal=max(0,bal+i-p)
        fee=(c["o"]["up"]+c["o"]["ann"]) if m==1 else (c["o"]["ann"] if (m-1)%12==0 and bal>0.005 else 0)
        si=sav*sr_after/12; ti+=i; tf+=fee; ts+=si; sav+=si
        hist.append((m,i,bal,ti,off+sav))
    return dict(net=ti+tf-ts,int=ti,fee=tf,savint=ts,bal=bal,hist=hist)
def lifetime(c,pay):
    if pay < c["mn"]-0.005:
        return None,None
    bal=c["L"]; off=c["off"]; ti=0
    for m in range(1,361):
        r=max(0,c["r"]-c["o"]["loy"]*min(29,(m-1)//12)); i=max(0,bal-off*c["o"]["off"])*r/12
        p=min(bal+i,pay); bal=max(0,bal+i-p); ti+=i
        if bal<=0.005: return m,ti
    return None,None
spare=hh-living-owner-debt-sel["o"]["ann"]/12
base_m,base_i=lifetime(sel,sel["mn"]); sw_m,sw_i=lifetime(sel,spare)
def wait_adv(chg,drate=0.0):
    c=dict(sel); c["r"]=sel["r"]+drate
    c["mn"]=pmt(c["r"],12*term,c["L"])
    iw=engine(c,c["mn"]+extra,wait_m)["hist"][-1][3]
    B8=iw+(owner+sel["o"]["ann"]/12)*wait_m-sel["sav"]*sr_after*wait_m/12
    B9=B8-rent*wait_m+cash_at_purchase*sr_before*wait_m/12
    lp=round(price*(1+chg))
    return B9-((lp-price)+(duty(Dvalue*lp/price)-D)-(grant(Gvalue*lp/price)-grant(Gvalue))+(reg(lp)-R))
low_price, high_price = 1, round(price*2)
while low_price < high_price:
    middle = (low_price+high_price+1)//2
    if wait_adv(middle/price-1)>=0: low_price=middle
    else: high_price=middle-1
be=low_price/price-1
def longrun(years,gp,rent0,g_rent=.03,g_wage=.03,inv=.055,sell=.025,maint=0.0):
    bal, offset, invest = sel["L"], sel["off"], sel["sav"]
    port, value = cash_at_purchase, price
    if years == 0:
        return value-bal+offset+invest, port
    monthly_return = (1+inv)**(1/12)-1
    for month in range(years*12):
        yr = month/12
        income = hh*(1+g_wage)**yr
        common_spend = living*1.03**yr + debt
        port = port*(1+monthly_return) + income-common_spend-rent0*(1+g_rent)**yr
        rate = max(0,sel["r"]-sel["o"]["loy"]*min(29,month//12))
        interest = max(0,bal-offset*sel["o"]["off"])*rate/12
        fee = sel["o"]["ann"] if bal>0 and month>0 and month%12==0 else 0
        payment = min(bal+interest,sel["mn"])
        bal += interest-payment
        left = income-common_spend-owner*1.03**yr-value*maint/12-fee-payment
        # Leave the offset accessible until it covers the loan, then use it to clear the loan.
        if bal>0 and sel["o"]["off"]>0:
            offset += left
            left = min(0,offset)
            offset = max(0,offset)
            if offset >= bal:
                left += offset-bal
                offset = bal = 0
        invest = invest*(1+monthly_return)+left
        value *= (1+gp)**(1/12)
    later_grant = grant(Gvalue) if S["B10"].value != "Yes" else 0
    return value*(1-sell)-bal+offset+invest+later_grant, port
def cross(years,rent0):
    lo,hi=-0.10,0.20
    for _ in range(60):
        mid=(lo+hi)/2; b,p=longrun(years,mid,rent0)
        if b<p: lo=mid
        else: hi=mid
    return hi

print("=== AUDIT (independent replica) ===")
audit_checks = [("Opening loan + deposit",loan+deposit,price),
                ("Settlement cash reconciliation",sel["F"]+deposit+costs+sel["o"]["up"]+sel["o"]["ann"],cash0),
                ("QRO established duty @ $730k",duty(730000,"First home",False),6555)]
for lbl,got,exp in audit_checks:
    print(f"  {lbl:28s} {got:>12,.2f}  expected {exp:>10,.2f}  {'OK' if abs(got-exp)<1 else 'CHECK'}")
print(f"  Available for mortgage and offset ${spare:,.0f}/mo. Direct repayment months: {sw_m if sw_m is not None else 'unfunded'}.")
print(f"  Wait break-even price change {be:+.2%} over {wait_m} mo; flat-price waiting advantage ${wait_adv(0):,.0f}")
print(f"  Rent-vs-buy crossover: your rent 10y {cross(10,rent):.1%}/30y {cross(30,rent):.1%}; market $2,600 10y {cross(10,2600):.1%}/30y {cross(30,2600):.1%}")

# ---- fixes ----
if isinstance(SV["B29"].value,(int,float)) and SV["B29"].value>1:
    SV["C29"]=SV["B29"].value; SV["B29"]=None; SV["D29"]=0
    SV["A34"]="Rabobank row corrected: $250k cap moved to column C. Enter intro rate (B), remaining months (D), fallback rates (E/F); until then C11 applies."
EN=wb["Engine"]
for row in EN.iter_rows(min_row=8,max_row=EN.max_row,min_col=4,max_col=4):
    c=row[0]
    if isinstance(c.value,str) and "INT((" in c.value and "MIN(29" not in c.value:
        c.value=re.sub(r"\*INT\(\((B\d+)-1\)/12\)", r"*MIN(29,INT((\1-1)/12))", c.value)
def dv_list(ws,cell,opts):
    if any(cell in rule for rule in ws.data_validations.dataValidation): return
    dv=DataValidation(type="list",formula1='"'+",".join(opts)+'"',allow_blank=True); ws.add_data_validation(dv); dv.add(ws[cell])
def dv_dec(ws,cell,lo,hi):
    if any(cell in rule for rule in ws.data_validations.dataValidation): return
    dv=DataValidation(type="decimal",operator="between",formula1=str(lo),formula2=str(hi),allow_blank=True); ws.add_data_validation(dv); dv.add(ws[cell])
dv_list(S,"B7",["Established","New"]); dv_list(S,"B8",["First home","Home only","General"])
dv_list(S,"B9",["Yes","No"]); dv_list(S,"B10",["Yes","No"])
dv_dec(S,"B15",0,1); dv_dec(S,"B16",5,30); dv_dec(S,"B19",0,1); dv_dec(S,"B21",0,0.1); dv_dec(S,"B43",1,6)
dv_list(SV,"B23",["Your estimates","Named products"])

HDR=Font(bold=True,color="FFFFFF"); FILL=PatternFill("solid",fgColor="1F4E78")
GREEN=PatternFill("solid",fgColor="C6EFCE"); BLUE=PatternFill("solid",fgColor="DDEBF7"); RED=PatternFill("solid",fgColor="FFC7CE")
def newsheet(name,title,note):
    if name in wb.sheetnames: del wb[name]
    ws=wb.create_sheet(name); ws["A1"]=title; ws["A1"].font=Font(bold=True,size=14)
    ws["A2"]=note; ws["A2"].alignment=Alignment(wrap_text=True); ws.column_dimensions["A"].width=36
    for col in "BCDEFGHIJ": ws.column_dimensions[col].width=15
    return ws
def header(ws,row,labels):
    for j,l in enumerate(labels,1):
        c=ws.cell(row,j,l); c.font=HDR; c.fill=FILL

if april_projection:
    plan = newsheet("PurchasePlan","Available cash at the planned purchase date",
                    "Owner-occupy from settlement for at least 12 months. Save each month's take-home less all household spending. Interest on the starting deposits only.")
    plan.merge_cells("A2:F2")
    plan.row_dimensions[2].height = 34
    plan["A3"], plan["B3"] = "Starting balance date", date(2026,11,27)
    plan["A4"], plan["B4"] = "Months to planned purchase", months_to_purchase
    plan["B3"].number_format = "dd mmm yyyy"
    plan["B4"].fill = BLUE
    date_check=DataValidation(type="whole",operator="greaterThanOrEqual",formula1="5",showErrorMessage=True)
    date_check.error="Use five or more whole months from 27 November, for April 2027 or later."
    plan.add_data_validation(date_check)
    date_check.add(plan["B4"])
    plan["A5"], plan["B5"] = "Monthly spending while renting", "=Setup!B39+Setup!B41+Setup!B42"
    plan["A6"], plan["B6"] = "Monthly spending after move, before loan", "=SUM(Setup!B39:B41)"
    header(plan,7,["Projected date","Months saved","Salary saved","Net interest","Additional cash","Cash before costs"])
    for row,months in [(8,"=B4-1"),(9,"=B4"),(10,"=B4+Setup!B43")]:
        plan[f"A{row}"] = f"=DATE(YEAR(B3),MONTH(B3)+B{row},DAY(B3))"
        plan[f"A{row}"].number_format = "dd mmm yyyy"
        plan[f"B{row}"] = months
        plan[f"C{row}"] = f"=B{row}*(Setup!B60-$B$5)"
        plan[f"D{row}"] = f"=B{row}*Savings!B12*Savings!E12/12"
        plan[f"E{row}"] = f"=C{row}+D{row}"
        plan[f"F{row}"] = f"=Savings!B12+E{row}"
        for col in "CDEF": plan[f"{col}{row}"].number_format = '"$"#,##0'
    plan["D10"] = "=D9+Wait!B7"
    for col in "BCDEF": plan.column_dimensions[col].width = 20
    plan["A12"] = "Settlement funding"
    plan["A13"] = "Setup B23 uses the middle row's additional cash once. Replace the projection with cleared additional cash at exchange or settlement. Enter zero to use only the original balances."
    plan.merge_cells("A13:F13")
    plan["A13"].alignment=Alignment(wrap_text=True)
    plan.row_dimensions[13].height=34
    S["B23"] = "=PurchasePlan!E9"
    S["C23"] = "Projected salary savings and after-tax interest to the planned purchase from PurchasePlan. Replace with cleared additional funds when known."
    wb["Wait"]["B7"] = "=(Savings!B12+Setup!B23)*Savings!E12*B5/12"
    wb["Wait"]["C7"] = "Simple after-tax interest on cash at the planned purchase date. Extra cash uses the blended account rate."
    wb["Wait"]["B10"] = "=Savings!B12+Setup!B23+B7+B5*(Setup!B60-Setup!B39-Setup!B41-Setup!B42)"
    wb["Wait"]["C10"] = "Cash at later settlement if salary surplus is saved. Interest on new contributions during the additional wait is excluded."
    SV["A20"]="PurchasePlan projects the existing balances to settlement. Setup B23 adds only the salary savings and interest earned before purchase."
    # Product bonus months are assessed over the lead-up to the planned purchase.
    for row in range(26,30):
        cell=SV[f"G{row}"]
        cell.value=cell.value.replace("Setup!$B$43","PurchasePlan!$B$4")

ws=newsheet("Sweep","Mortgage payments and offset milestones","Each payment strategy starts with the same cash. The last two milestones show when the offset covers the balance and when closing the loan would leave the required cash reserve.")
ws["A4"]="Household net pay / mo"; ws["B4"]=round(hh,2)
ws["A5"]="Living + owner + other debt / mo"; ws["B5"]=round(living+owner+debt,2)
ws["A6"]="Available for mortgage and offset / mo"; ws["B6"]=round(spare,2)
ws["A7"]="Selected loan"; ws["B7"]=sel["o"]["name"]; ws["A8"]="Rate"; ws["B8"]=sel["r"]; ws["B8"].number_format="0.00%"
header(ws,10,["Strategy","Payment / mo","Payoff (months)","Payoff (years)","Your age at payoff","Lifetime interest","Interest saved vs min"])
for i,(lbl,pay) in enumerate([("Minimum only",sel["mn"]),("Minimum + Setup extra",sel["mn"]+extra),("Sweep full surplus",spare)]):
    m,ti=lifetime(sel,pay); r=11+i
    age_at_purchase = age_y+(months_to_purchase/12 if april_projection else 0)
    results = [m,round(m/12,1),round(age_at_purchase+m/12,1),round(ti,0),round(base_i-ti,0)] if m is not None else ["Unfunded",None,None,None,None]
    for j,v in enumerate([lbl,round(pay,2),*results],1): ws.cell(r,j,v)
    if i==2:
        for j in range(1,8): ws.cell(r,j).fill=GREEN
ws["A15"]="Payoff above uses the entire stated monthly payment against the loan and retains the opening offset. The milestones below instead pay the minimum and bank all spare cash."
ws["A15"].alignment=Alignment(wrap_text=True)
if sel["o"]["off"] == 1 and spare>=sel["mn"]:
    gross, offset, total_interest = sel["L"], sel["off"], 0
    milestones = {}
    for month in range(1,12*term+1):
        rate = max(0,sel["r"]-sel["o"]["loy"]*min(29,(month-1)//12))
        interest = max(0,gross-offset)*rate/12
        payment = min(gross+interest,sel["mn"])
        gross += interest-payment
        offset += spare-payment
        total_interest += interest
        if month==12:
            first_year = (gross,offset,total_interest)
        if offset>=gross: milestones.setdefault("Full offset",month)
        if offset-gross>=floor: milestones.setdefault("Clear loan and retain cash floor",month)
    header(ws,17,["Sweep milestone","Months from purchase"])
    for row,(label,month) in enumerate(milestones.items(),18):
        ws.cell(row,1,label); ws.cell(row,2,month)
    for row,(label,value) in enumerate(zip(["Year 1 gross loan","Year 1 accessible offset","Year 1 interest"],first_year),22):
        ws.cell(row,1,label); ws.cell(row,2,round(value,2))

ws=newsheet("Sensitivity","What moves the 5-year cost?","One-at-a-time swings around the selected case (own minimum + extra). Deposit below 20% is unavailable in the base model (stops at 80% LVR, no LMI).")
def net5(rate=None,ex=None,dpx=None,osx=None,srx=None):
    case = mkcase(sel["o"],price*(dep if dpx is None else dpx),oshare if osx is None else osx)
    if case is None: return None
    if rate is not None: case["r"] = rate
    pay = pmt(case["r"],12*term,case["L"])+(extra if ex is None else ex)
    result = engine(case,pay)
    if srx is None: return result["net"]
    return result["int"]+result["fee"]-case["sav"]*((1+srx/12)**60-1)
base5=net5(); taxmix=1-0.5*(my+ms)
header(ws,4,["Driver","5yr cost (low)","5yr cost (high)","Swing"])
rows=[("Loan rate -1% / +1%",net5(rate=sel["r"]-.01),net5(rate=sel["r"]+.01)),
      ("Extra $0 / $2,000",net5(ex=0),net5(ex=2000)),
      ("Deposit 20% / 30%",net5(dpx=0.20),net5(dpx=0.30)),
      ("Offset 0% / 100%",net5(osx=0),net5(osx=1)),
      ("Savings rate -1% / +1%",net5(srx=sr_after-.01*taxmix),net5(srx=sr_after+.01*taxmix))]
rows=[(l,a,b) for l,a,b in rows if a is not None and b is not None]
rows.sort(key=lambda t:abs(t[2]-t[1]),reverse=True)
for i,(l,a,b) in enumerate(rows):
    r=5+i; ws.cell(r,1,l); ws.cell(r,2,round(a,0)); ws.cell(r,3,round(b,0)); ws.cell(r,4,round(abs(b-a),0))
ws["A11"]=f"Base 5-year net cost: ${base5:,.0f}"
ch=BarChart(); ch.type="bar"; ch.title="5-year net cost swing"; ch.height=8; ch.width=18
data=Reference(ws,min_col=4,min_row=4,max_row=4+len(rows)); cats=Reference(ws,min_col=1,min_row=5,max_row=4+len(rows))
ch.add_data(data,titles_from_data=True); ch.set_categories(cats); ch.legend=None; ws.add_chart(ch,"A13")

ws=newsheet("Scenarios","Wait: rate shock x price growth","Waiting advantage ($) at the later purchase date; positive = waiting cheaper. Includes duty/grant cliffs. Green = wait, red = buy now.")
growths=[-0.02,-0.01,0,0.005,0.01,0.02,0.05]; rates=[-0.01,-0.005,0,0.005,0.01,0.02]
header(ws,4,["Rate shift / price change"]+[f"{100*g:+g}%" for g in growths])
for i,dr in enumerate(rates):
    r=5+i; ws.cell(r,1,f"{dr:+.1%}")
    for j,gc in enumerate(growths):
        v=wait_adv(gc,dr); c=ws.cell(r,2+j,round(v,0)); c.fill=GREEN if v>0 else RED
ws["A13"]="Break-even price change (today's rate)"; ws["B13"]=be; ws["B13"].number_format="+0.00%;-0.00%"
ws["C13"]=f"~{((1+be)**(12/wait_m)-1):+.1%} annualised"

ws=newsheet("RentVsBuy","Owner-occupy or keep renting and investing","Both start with the same purchase-date cash. Owner occupies throughout the chosen horizon and sells at the end. Renter invests the cash and monthly surplus. Annual returns are effective rates and contributions arrive at month end.")
for cell,lbl,val,fmt in [("B4","Chart price growth p.a.",0.05,"0.0%"),("B5","Rent and running cost growth p.a.",0.03,"0.0%"),("B6","Net wage growth p.a.",0.03,"0.0%"),("B7","Investment return (after tax)",0.055,"0.0%"),("B8","Selling cost",0.025,"0.0%"),("B9","Alternative rent component / mo",rent,"$#,##0"),("B10","Extra maintenance above budget p.a.",0.0,"0.0%")]:
    ws["A"+cell[1:]]=lbl; ws[cell]=val; ws[cell].number_format=fmt
header(ws,12,["Years","Buy @0%","Rent+inv @0%","Buy @3%","Rent+inv @3%","Buy @5%","Rent+inv @5%","Buy @7%","Rent+inv @7%"])
for i,yrs in enumerate([1,5,10,20,30]):
    r=13+i; ws.cell(r,1,yrs); col=2
    for gp in [0,.03,.05,.07]:
        b,p=longrun(yrs,gp,rent); ws.cell(r,col,round(b,0)); ws.cell(r,col+1,round(p,0)); col+=2
ws["A18"]="Crossover price growth (buy = rent+invest)"
ws["D19"]="1 year, current rent"; ws["E19"]=cross(1,rent); ws["E19"].number_format="0.0%"
for r,(lbl,val) in enumerate([("10y, current budget",cross(10,rent)),("30y, current budget",cross(30,rent)),("10y, illustrative rent $2,600",cross(10,2600)),("30y, illustrative rent $2,600",cross(30,2600))],19):
    ws.cell(r,1,lbl); ws.cell(r,2,val); ws.cell(r,2).number_format="0.0%"
header(ws,24,["Year","Buy g=5%","Rent+invest g=5%","Buy g=3%","Rent+invest g=3%"])
for i,yrs in enumerate(range(0,31)):
    r=25+i; ws.cell(r,1,yrs); b5,p5=longrun(yrs,0.05,rent); b3,p3=longrun(yrs,0.03,rent)
    ws.cell(r,2,round(b5,0)); ws.cell(r,3,round(p5,0)); ws.cell(r,4,round(b3,0)); ws.cell(r,5,round(p3,0))
lc=LineChart(); lc.title="Net wealth: buy vs rent+invest (your rent)"; lc.height=9; lc.width=20
data=Reference(ws,min_col=2,max_col=5,min_row=24,max_row=55); cats=Reference(ws,min_col=1,min_row=25,max_row=55)
lc.add_data(data,titles_from_data=True); lc.set_categories(cats); ws.add_chart(lc,"K12")

earnings = [0,0]
if "FHSSplus" in wb and wb["FHSSplus"]["A4"].value == "Associated earnings from your determination":
    earnings = [num(wb["FHSSplus"][addr].value) for addr in ("E8","E9")]
ws=newsheet("FHSSplus","First Home Super Saver estimate","Enter associated earnings from each ATO determination. The FHSS sheet supplies contributions, cap limits and estimated release tax. Both calculations omit MLS changes and assume contribution and release in the same tax year.")
ws["A4"]="Associated earnings from your determination"
header(ws,7,["Person","Contribution","Take-home given up","85% principal","Associated earnings","Net released","Advantage vs cash"])
for i,(person,col) in enumerate([("You","B"),("Spouse","C")]):
    r=8+i
    ws[f"A{r}"]=person
    for target,source in [("B",14),("C",16),("D",17)]:
        ws[f"{target}{r}"]=f"=FHSS!{col}{source}"
    ws[f"E{r}"]=earnings[i]
    ws[f"E{r}"].fill=BLUE
    # Reuse the base sheet's bracket-by-bracket tax calculation on the whole release.
    tax_formula=wb["FHSS"][f"{col}18"].value[1:]
    tax_formula=re.sub(rf"\b{col}(6|14|17)\b",lambda m: f"(D{r}+E{r})" if m[1]=="17" else f"FHSS!{m[0]}",tax_formula)
    ws[f"F{r}"]=f"=D{r}+E{r}-({tax_formula})"
    ws[f"G{r}"]=f"=F{r}-C{r}"
ws["A11"]="Combined advantage before earnings"; ws["B11"]="=FHSS!B22"
ws["A12"]="Combined advantage with entered earnings"; ws["B12"]="=SUM(G8:G9)"
ws["A14"]="Request the ATO determination before transfer; release can precede signing (12-month window). Contributions must be received before release. Verify caps and prior ownership per person."
ws["A14"].alignment=Alignment(wrap_text=True)

ws=newsheet("Runway","Stress & resilience dashboard","APRA-style +3% stress on the minimum payment (extras paused). Runway = accessible cash / monthly deficit. Zero deficit = self-funding.")
sp=pmt(sel["r"]+stress,12*term,sel["L"]); cashacc=sel["off"]+sel["sav"]; gross_m=(sal_y+sal_s)/12
header(ws,4,["Case","Net income / mo","Stressed outgo / mo","Surplus / (deficit)","Runway (months)","DSR"])
for i,(lbl,inc) in enumerate([("Both incomes",hh),("You only",ny),("Spouse only",ns)]):
    out=living+owner+debt+sp+sel["o"]["ann"]/12; sur=inc-out; r=5+i
    ws.cell(r,1,lbl); ws.cell(r,2,round(inc,0)); ws.cell(r,3,round(out,0)); ws.cell(r,4,round(sur,0))
    ws.cell(r,5,"self-funding" if sur>=0 else round(cashacc/-sur,1))
    case_gross = [gross_m,sal_y/12,sal_s/12][i]
    ws.cell(r,6,sp/case_gross if case_gross else None); ws.cell(r,6).number_format="0.0%"
    ws.cell(r,4).fill=GREEN if sur>=0 else RED
ws["A9"]=f"Stressed minimum (+{stress:.0%}): ${sp:,.0f}/mo. Accessible cash: ${cashacc:,.0f}."
ws["A10"]=f"Housing share of net income: {(sel['mn']+extra+owner)/hh:.0%}."
ws["A12"]="6-month single-income stress buffer"; ws["B12"]=round(max(0,(living+owner+debt+sp+sel["o"]["ann"]/12)-min(ny,ns))*6,0)

ws=newsheet("Audit","Audit & verified rules (27 Nov 2026)","Independent replica cross-checked against primary sources. Computed values; re-run the script after changing inputs.")
header(ws,4,["Check","Model","Expected","Status"])
for i,(lbl,got,exp) in enumerate(audit_checks):
    r=5+i; ws.cell(r,1,lbl); ws.cell(r,2,round(got,2)); ws.cell(r,3,exp); ws.cell(r,4,"OK" if abs(got-exp)<1 else "CHECK")
rules=[("First-home duty $700k-$800k floor bands","Matches QRO $730k -> $6,555","QRO first-home concession"),
       ("$30k FHOG new homes <$750k","Continues from 1 Jul 2026","qld.gov.au / QRO"),
       ("New-home duty concession","Full, no value cap","QRO concession rates"),
       ("Concessional super cap FY26-27","$32,500","ATO"),
       ("Resident tax FY26-27","15% on $18.2k-$45k","ATO / Moneysmart"),
       ("Boost to Buy","$232k couple / $155k single; $1m; 2%","QLD Treasury"),
       ("Help to Buy","$165k joint FY26-27; citizens only","Housing Australia"),
       ("Titles QLD transfer fee","$248.04 + $46.56/$10k >$180k","Titles Queensland"),
       ("APRA buffer","3 percentage points","APRA Nov 2026"),
       ("5% Deposit Scheme","No income cap; Brisbane $1m; >20% savings ineligible","Housing Australia")]
header(ws,10,["Rule","Workbook treatment","Primary source"])
for i,(a,b,c) in enumerate(rules):
    r=11+i; ws.cell(r,1,a); ws.cell(r,2,b); ws.cell(r,3,c)
ws["A23"]="Rabobank cap belongs in Savings C29. Engine loyalty is capped at 29 annual steps. The $730,000 duty check uses the QRO established-home example."
ws["A24"]="Mortgage interest uses annual rate divided by 12. Engine and Repayments hold cash static. Sweep shows monthly saving. Variable rates, spending and tax settings are scenario assumptions."
for r in (23,24): ws.cell(r,1).alignment=Alignment(wrap_text=True)

for sheet_name in ("Sweep","Sensitivity","Scenarios","RentVsBuy","FHSSplus","Runway","Audit"):
    sheet = wb[sheet_name]
    sheet.merge_cells("A2:I2")
    sheet.row_dimensions[2].height = 40
    sheet["A3"] = "Calculated snapshot. To refresh after editing Setup or Offers, save a copy and pass that file to extend_planner.py."
    if sheet_name=="FHSSplus": sheet["A3"]="Live calculation. Enter associated earnings in E8 and E9, or leave zero for a principal-only estimate."
    sheet.merge_cells("A3:I3")
    sheet.column_dimensions["A"].width = 40
    for col in "BCDEFGHI": sheet.column_dimensions[col].width = 22
    sheet.freeze_panes = "B4"
for sheet_name,rows in {"Sweep":[15],"FHSSplus":[14],"Audit":[23,24]}.items():
    for row in rows:
        sheet=wb[sheet_name]
        sheet.merge_cells(start_row=row,start_column=1,end_row=row,end_column=8)
        sheet.row_dimensions[row].height=32
with NamedTemporaryFile(dir=Path(OUT).parent,suffix=".xlsx",delete=False) as pending:
    staging=Path(pending.name)
try:
    wb.save(staging)
    replace(staging,OUT)
finally:
    staging.unlink(missing_ok=True)
print(f"\nSaved {OUT}: added Sweep, Sensitivity, Scenarios, RentVsBuy, FHSSplus, Runway, Audit.")

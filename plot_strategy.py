"""Render the household strategy plots from a recalculated April planner."""
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.backends.backend_pdf import PdfPages
from matplotlib import font_manager
from matplotlib.ticker import FuncFormatter
from openpyxl import load_workbook


ROOT = Path(__file__).resolve().parent
BOOK = ROOT / "Brisbane_First_Home_Planner_v2.xlsx"
OUTPUT = ROOT / "figures"
INK, MUTED, GRID = "#172F39", "#4D626A", "#DAE1DF"
TEAL, GOLD, SLATE = "#007A6D", "#AF541E", "#526B90"
BG = "#FCFCF9"
plt.rcParams.update({
    "font.family": "Inter" if "Inter" in font_manager.get_font_names() else "DejaVu Sans", "font.size": 11,
    "text.color": INK, "axes.labelcolor": MUTED, "xtick.color": MUTED,
    "ytick.color": MUTED, "text.parse_math": False, "pdf.fonttype": 42,
    "axes.facecolor": BG, "figure.facecolor": BG, "savefig.facecolor": BG,
})


def page(title, subtitle):
    fig = plt.figure(figsize=(13.2, 7.6))
    fig.text(.065,.91,title,fontsize=25,weight="bold")
    fig.text(.067,.854,subtitle,fontsize=13,color=MUTED)
    return fig


def panel(fig, x, width, heading):
    ax = fig.add_axes([x,.30,width,.405])
    ax.set_title(heading,loc="left",fontsize=15,weight="bold",pad=17)
    ax.tick_params(length=0,pad=6)
    for edge in ax.spines.values():
        edge.set_visible(False)
    ax.set_axisbelow(True)
    return ax


def mortgage(book):
    setup, sweep, repay = (book[s] for s in ("Setup","Sweep","Repayments"))
    minimum = repay["B6"].value
    monthly = sweep["B6"].value
    if minimum is None:
        raise ValueError("Open and recalculate the April workbook in Excel or LibreOffice, save it, then run the plot script.")
    if sweep["A18"].value != "Full offset" or sweep["A19"].value != "Clear loan and retain cash floor":
        raise ValueError("The offset figure needs a feasible full-offset loan and both sweep milestones.")
    full, reserve_month = sweep["B18"].value, sweep["B19"].value
    offer = 7+setup["B18"].value
    loan = book["Strategies"][f"C{offer}"].value
    opening = book["Strategies"][f"G{offer}"].value
    rate = book["Strategies"][f"E{offer}"].value
    first_year = book["PurchasePlan"]["A9"].value.strftime("%B %Y")
    fig = page(f"Your offset can cover the mortgage in {full} months",
               f"{first_year} purchase    ·    ${loan:,.0f} loan at {rate:.2%}    ·    ${opening:,.0f} in offset at settlement")
    ax = panel(fig,.085,.49,"Balance exposed to mortgage interest")
    right = panel(fig,.69,.24,"Total mortgage interest")
    ax.grid(axis="y",color=GRID)
    horizon = min(max(60,full+6),360)
    months = list(range(horizon+1))
    paths = [[loan-opening] for _ in range(3)]
    # Read the two static-offset principal paths, then apply the same monthly
    # rate schedule to the minimum-payment path with monthly offset deposits.
    balance, offset = loan, opening
    for m in months[1:]:
        r = 19+m
        paths[0].append(max(0,repay[f"K{r}"].value-opening))
        paths[1].append(max(0,repay[f"F{r}"].value-opening))
        interest = max(0,balance-offset)*repay[f"B{r}"].value/12
        paid = min(minimum,balance+interest)
        balance += interest-paid
        offset += monthly-paid
        paths[2].append(max(0,balance-offset))
    extra = setup["B17"].value
    labels = ["Minimum only",f"Minimum + ${extra:,.0f}", "Full sweep"]
    colors = [SLATE,GOLD,TEAL]
    for i,(values,style) in enumerate(zip(paths,["--","-.", "-"])):
        ax.plot(months,values,linestyle=style,color=colors[i],lw=3 if i==2 else 2.2,label=labels[i])
    assert next(m for m,v in enumerate(paths[2]) if v <= .005)==full
    ax.scatter(full,0,s=58,color=TEAL,clip_on=False,zorder=4)
    ax.annotate(f"Fully offset\nMonth {full}",(full,0),(full+3,loan*.10),
                fontsize=11,weight="bold",color=TEAL,arrowprops=dict(arrowstyle="-",color=TEAL))
    ax.set(xlim=(0,horizon),ylim=(-loan*.018,paths[0][0]*1.07),xlabel="Months since settlement")
    ax.yaxis.set_major_formatter(FuncFormatter(lambda v,_: f"${v/1000:,.0f}k" if v else "$0"))
    ax.legend(loc="upper center",bbox_to_anchor=(.5,-.21),ncol=3,frameon=False,fontsize=10,
              handlelength=2.1,columnspacing=1.3)
    totals = [sweep[f"F{r}"].value for r in (11,12,13)]
    for y,(label,value,color) in enumerate(zip(labels,totals,colors)):
        right.barh(y,value,height=.23,color=color)
        right.text(0,y-.22,label,fontsize=11)
        right.text(value+max(totals)*.035,y,f"${value:,.0f}",va="center",fontsize=11,weight="bold",color=color)
    right.set(xlim=(0,max(totals)*1.42),ylim=(2.48,-.55),xticks=[],yticks=[])
    fig.text(.067,.112,f"Pay the ${minimum:,.0f} minimum and move the remaining ${monthly-minimum:,.0f} into offset each month.",
             fontsize=14,weight="bold",color=TEAL)
    fig.text(.067,.060,f"In month {reserve_month}, you could clear the loan and keep ${setup['B20'].value:,.0f} cash. The interest comparison assumes a constant rate and excludes returns on cash held elsewhere.",
             fontsize=10.5,color=MUTED)
    return fig


def timing(book):
    wait, scenarios, rentbuy = (book[s] for s in ("Wait","Scenarios","RentVsBuy"))
    price = book["Setup"]["B6"].value
    start = book["PurchasePlan"]["A9"].value.strftime("%B")
    end = book["PurchasePlan"]["A10"].value.strftime("%B")
    threshold=wait["B11"].value
    spending = book["PurchasePlan"]["B5"].value
    fig=page(f"Buy in {start} or keep renting?",
             f"Same ${price:,.0f} established home. The renting option starts with ${spending:,.0f} in total monthly expenses.")
    left=panel(fig,.13,.35,f"Result by {end} purchase price")
    right=panel(fig,.64,.28,"What if you sell after your stay?")
    changes=[-.01,0,.005,.01]
    columns={float(scenarios.cell(4,col).value.strip("%"))/100:col for col in range(2,9)}
    row=next(r for r in range(5,11) if float(scenarios.cell(r,1).value.strip("%"))==0)
    advantages=[scenarios.cell(row,columns[g]).value for g in changes]
    span=max(abs(v) for v in advantages)
    left.axvline(0,color=MUTED,lw=1)
    for y,value in enumerate(advantages):
        color=TEAL if value>=0 else GOLD
        left.barh(y,value,color=color,height=.34)
        left.text(value+(span*.035 if value>=0 else -span*.035),y,f"${abs(value):,.0f}",
                  va="center",ha="left" if value>=0 else "right",fontsize=11,weight="bold",color=color)
    left.set(yticks=range(len(changes)),yticklabels=[f"${price*(1+g):,.0f}" for g in changes],
             xlim=(-span*.82,span*1.4),ylim=(3.65,-.65),xticks=[])
    left.text(0,-.15,f"← {start} ahead",transform=left.transAxes,color=GOLD,fontsize=11,weight="bold")
    left.text(1,-.15,f"{end} ahead →",transform=left.transAxes,ha="right",color=TEAL,fontsize=11,weight="bold")

    years=[1,5,10,30]
    selling=rentbuy["B8"].value
    annual=[]
    for year in years:
        r=next(r for r in range(13,18) if rentbuy.cell(r,1).value==year)
        # At zero additional value-linked maintenance, home appreciation changes
        # only the sale proceeds in this model. Solve directly for the crossover.
        buy, tenant=rentbuy.cell(r,2).value,rentbuy.cell(r,3).value
        annual.append(((1+(tenant-buy)/(price*(1-selling)))**(1/year)-1)*100)
    assert abs(annual[2]-100*rentbuy["B19"].value)<.001
    for y,val in enumerate(annual):
        right.hlines(y,0,val,color="#A8C7C0",lw=3)
        right.scatter(val,y,s=84,color=TEAL,zorder=3)
        right.text(val+max(annual)*.07,y,f"{val:.1f}%",va="center",weight="bold",color=TEAL)
    right.set(yticks=range(4),yticklabels=["1 year","5 years","10 years","30 years"],
              ylim=(3.65,-.65),xlim=(0,max(annual)*1.3),xticks=[])
    right.text(0,-.15,"Annual home growth needed to match renting + investing",transform=right.transAxes,fontsize=10,color=MUTED)
    fig.text(.067,.112,f"Waiting until {end} pays off up to ${threshold:,.0f} for the same home.",fontsize=15,weight="bold",color=TEAL)
    fig.text(.067,.060,"Left includes the change in duty and registration. Right assumes owner-occupation, a 5.5% after-tax investment return and 2.5% selling costs.",
             fontsize=10.5,color=MUTED)
    return fig


def main():
    book=load_workbook(BOOK,data_only=True)
    OUTPUT.mkdir(exist_ok=True)
    with PdfPages(OUTPUT/"brisbane_strategy.pdf") as pdf:
        for stem, render in [("mortgage_offset",mortgage),("purchase_timing",timing)]:
            fig=render(book)
            fig.savefig(OUTPUT/f"{stem}.png",dpi=160)
            pdf.savefig(fig)
            plt.close(fig)


if __name__ == "__main__":
    main()

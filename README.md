# HousingAustralia

A Brisbane first-home planner for an owner-occupied purchase from **April 2027**. The household scenario uses gross salaries of **$142,000 and $82,500**, combined monthly spending of **$1,000** before the mortgage, and at least a year living in the home.

| Start here | What it contains |
|---|---|
| [Interactive planner (version 4)](app/planner.html) | Open in a browser to compare homes, loans and risks live. See [its guide](app/README.md) for what changed and why. |
| [Illustrated summary (PDF)](figures/brisbane_strategy.pdf) | Two pages comparing mortgage strategies, April versus May, and the effect of length of stay. |
| [Plain-language guide](INFO.md) | How to read the deposit, offset, payoff and stress-test figures. |
| [Detailed analysis](tmp1.md) | Cash at settlement, price thresholds, one-income cases, assumptions and official sources. |
| [Editable April planner](Brisbane_First_Home_Planner_v2.xlsx) | The figures behind the report. Begin on **Start** and use **PurchasePlan** to see the cash available on each date. |

For the $750,000 established-home example, five months of saving gives a projected **$369,734** on 27 April. After the 20% deposit and purchase costs, that leaves **$198,959** for the offset.

## Interactive planner app

Download or clone this repository, then open [`app/planner.html`](app/planner.html) in any browser. It works offline with nothing to install. (GitHub shows the file's code rather than running it.)

- Change your income, savings, loan, timing and growth assumptions, and their likely ranges. Every plot updates as you move a slider.
- Compare homes, or add your own, and see the best deposit and loan for each.
- Get a walk-away price, cash needed at settlement, a mortgage-free date and a comparison with renting.
- Test the plan against pay cuts, rate rises and 400 simulated futures.
- Save scenarios, export a CSV or print a report.

![Homes compared by payoff time, interest, cash left and wealth against renting](app/outputs/1_homes_compared.png)

To regenerate the CSV files and figures in `app/outputs/` (needs Python with `matplotlib`):

```
python3 app/first_home_pareto.py
```

See the [app guide](app/README.md) for the assumptions, tests and what changed from version 3.

## Using and rebuilding the planner

Open the April workbook in Excel or LibreOffice to change **Setup**, **Savings** or **Offers** and recalculate the formula sheets. **Sweep**, **Sensitivity**, **Scenarios**, **RentVsBuy**, **Runway** and **Audit** are snapshots. Regenerate them when their inputs change.

1. From the repository directory, run `python3 extend_planner.py --april-plan` to reproduce the supplied April scenario. To use your own inputs, save your edited April workbook under a separate name such as `my_plan.xlsx`, then run `python3 extend_planner.py my_plan.xlsx`. Both commands write `Brisbane_First_Home_Planner_v2.xlsx` and use `openpyxl`.
2. Open the generated workbook in Excel or LibreOffice, recalculate the formulas and save it as an XLSX file. The plotting script reads the saved formula results.
3. Run `python3 plot_strategy.py` with `matplotlib` and `openpyxl` installed. It writes both PNG charts and the two-page PDF in `figures/`.

## Original template

The original workbook compares Queensland first-home concessions, mortgage quotes, deposit sizes, offset and savings allocations, repayments, and purchase timing. Its $129,225 remaining cash uses the $300,000 starting balance before any additional savings to April. Blue cells are inputs. [Download the original template](Brisbane_First_Home_Planner.xlsx)

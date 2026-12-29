# First-home planner, version 4

**Open `planner.html` in any browser.** It works offline, with nothing to
install. Move a slider and every figure and plan updates at once. Your changes
stay in that browser

**Reset all** brings back the starting numbers

## Using it

1. **What matters to you** (left): choose a priority or set the four weights.
2. **Your money** and the other groups: set each number. Uncertain ones also have a "Could be" range, which drives the risk tests. Type a bigger number to stretch a slider.
3. **Compare homes**: correct the prices, rate each home from 1 to 5, add new ones.
4. **Your plan**: your walk-away price, cash needed, loan and monthly steps.
5. **Compare from here** marks a reference point, so the top band shows what each change does. **Save scenario** keeps versions side by side.

## Files

| File | What it is |
|---|---|
| `planner.html`, `planner.js` | The page |
| `engine.js` | The model used by the page |
| `defaults.js` | Every starting number, range and home. Edit here to change the starting point |
| `first_home_pareto.py` | Command-line version. Writes CSV files and eight figures to `outputs/`. Needs `matplotlib` |
| `test_model.py` | Checks both versions against official examples, the v2 workbook and each other. Needs Node |
| `v3/` | The previous version, unchanged |

```
python3 app/first_home_pareto.py --home kingston --set living=3000 varRate=6.6
python3 app/test_model.py
```

## What was wrong in version 3

| Problem | Effect | Evidence |
|---|---|---|
| Top picks assumed 30/18 Magellan Rd is new | They counted a $30,000 grant it very likely cannot get. v3 also modelled it as established, and said to check | Property history sites show a 2006 sale and a 1990 build year in the complex. Confirm with the agent or a title search |
| Boost to Buy buyback spent the offset cash twice | Full ownership far too early: Kingston in month 31, not about 50 | `simulate()`, buyback phase never subtracts the loan |
| Duty bands rounded down instead of up | $1,735 too much for any price from $700,001 to $799,999 that is not an exact multiple of $10,000 | QRO table: $775,000 pays $15,520, v3 gave $17,255 |
| New-home duty concession treated as capped at $38,025 | Duty charged on new homes above $1m. No effect on your list | QRO: no value cap. v3 misread a mixed-use land example |
| Fixed loans: opening cash earned 0%, savings did not compound, one month's interest used an old balance | Made fixing look far worse | About $35,000 of after-tax interest ignored for Magellan |
| Fixed loans: rate scenarios restarted when the fixed term ended | Rate-rise test started three years late | `var_rate(t - pr["fixed_months"], scen)` |
| House and land: grant paid 14 months after completion | Interest about $2,100 too high | The build time was added twice |
| Negative cash set to zero | A home you cannot fund still got a payoff date | `max(o0, 0)` |
| Price trend left out Marsden as well as Cornwall | Slope based on fewer homes than stated | `Cs_ < 900_000` |
| Variable rate 6.0%, low mortgage insurance and registration fees | Costs understated | December 2026 offers near 6.4 to 6.6%; published premium card; Titles Queensland 2026-27 fees |
| Living costs never rose with inflation | Payoff slightly too early | |
| Only payoff time and interest were ranked | The cheapest home always won | Now also wealth, safety and how much you like the home |

## Broader options now covered

Deposits from 5% to 60%, split loans, investing part of your spare cash, negotiating above or below the guide, waiting up to two years, renting instead, any home you add, and 400 random futures drawn from your ranges.

## Assumptions to replace with real quotes

- Council rates, insurance, body corporate and maintenance for each home (carried over from v3).
- Rate differences by deposit size: 0.1 points less at 30%, 0.2 more under 20%, 0.4 more under 10%.
- 11/133 Chatswood Rd at $790,000. Older ads showed $845,000 to $889,000.
- The two "What if" homes are not listings.

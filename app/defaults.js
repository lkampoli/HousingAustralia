// Shared inputs. Read by the planner page, engine.js and first_home_pareto.py.
// Everything between the braces is plain JSON: change numbers here to change the starting point.
const DEFAULTS =
{
  "asOf": "2026-12",
  "groups": [
    ["money", "Your money"],
    ["offer", "Timing and offer"],
    ["loan", "The loan"],
    ["habits", "What you do with spare cash"],
    ["future", "What the future might bring"],
    ["stress", "Bad-luck test"],
    ["fine", "Fine print"]
  ],
  "params": {
    "salary1": {"group": "money", "label": "Your salary", "unit": "$", "value": 142000, "min": 0, "max": 300000, "step": 500, "help": "Gross a year, before tax, without employer super."},
    "salary2": {"group": "money", "label": "Partner's salary", "unit": "$", "value": 82500, "min": 0, "max": 300000, "step": 500, "help": "Gross a year, before tax, without employer super."},
    "cover": {"group": "money", "label": "Private hospital cover", "unit": "bool", "value": true, "help": "Without cover, the Medicare levy surcharge applies to both of you above $210,000 combined."},
    "savings": {"group": "money", "label": "Savings today", "unit": "$", "value": 300000, "min": 0, "max": 800000, "step": 5000, "help": "Cash you could use for the purchase."},
    "living": {"group": "money", "label": "Living costs a month", "unit": "$", "value": 2500, "min": 500, "max": 8000, "step": 100, "lo": 1500, "hi": 4000, "help": "Household spending without rent, mortgage or the costs of owning a home. Your v2 workbook used about $500, v3 used $2,500."},
    "rentWk": {"group": "money", "label": "Rent a week", "unit": "$", "value": 480, "min": 0, "max": 1200, "step": 10, "help": "What you pay now, and would keep paying if you did not buy."},
    "reserve": {"group": "money", "label": "Cash you always keep", "unit": "$", "value": 50000, "min": 0, "max": 200000, "step": 5000, "help": "A plan only passes if at least this much is left right after settlement."},
    "fhss": {"group": "money", "label": "Use First Home Super Saver", "unit": "bool", "value": false, "help": "$15,000 each through super before 30 June, worth about $4,748 combined after tax."},

    "wait": {"group": "offer", "label": "Months until settlement", "unit": "mo", "value": 4, "min": 0, "max": 24, "step": 1, "help": "4 months from December 2026 is late April 2027, the earliest date in your README."},
    "offerAdj": {"group": "offer", "label": "Pay above or below the guide", "unit": "%", "value": 0, "min": -15, "max": 15, "step": 0.5, "lo": -5, "hi": 5, "help": "Applies to every home. -3 means you negotiate 3% off the guide."},
    "targetYears": {"group": "offer", "label": "Mortgage-free within", "unit": "yr", "value": 6, "min": 1, "max": 30, "step": 0.5, "help": "Your own goal, counted from today. Used to work out your walk-away price."},
    "horizon": {"group": "offer", "label": "Years you expect to stay", "unit": "yr", "value": 10, "min": 1, "max": 25, "step": 1, "help": "Wealth and rent comparisons are measured after this many years."},

    "varRate": {"group": "loan", "label": "Variable rate", "unit": "%", "value": 6.45, "min": 3, "max": 10, "step": 0.05, "help": "Owner-occupier, principal and interest, full offset, 80% loan. December 2026 offers sit around 6.4 to 6.6%."},
    "fixRate": {"group": "loan", "label": "Fixed rate", "unit": "%", "value": 6.29, "min": 3, "max": 10, "step": 0.05, "help": "Lowest widely available 3-year fixed rate in December 2026."},
    "fixYears": {"group": "loan", "label": "Fixed for", "unit": "yr", "value": 3, "min": 1, "max": 5, "step": 1, "help": "After this the fixed part joins the variable loan."},
    "splitShare": {"group": "loan", "label": "Fixed share of a split loan", "unit": "%", "value": 40, "min": 10, "max": 90, "step": 5, "help": "Only used for the split loan option."},
    "term": {"group": "loan", "label": "Loan term", "unit": "yr", "value": 30, "min": 10, "max": 30, "step": 1, "help": "A longer term lowers the required payment. With an offset it does not slow you down."},

    "sweep": {"group": "habits", "label": "Spare cash you save", "unit": "%", "value": 100, "min": 0, "max": 100, "step": 5, "lo": 70, "hi": 100, "help": "Spare cash is what is left after living costs, home costs and the loan payment. The rest is spent."},
    "investShare": {"group": "habits", "label": "Of that, invested in shares", "unit": "%", "value": 0, "min": 0, "max": 100, "step": 5, "help": "The remainder goes into the offset account."},

    "rateMove": {"group": "future", "label": "Rate change over 2 years", "unit": "pp", "value": 0, "min": -3, "max": 4, "step": 0.25, "lo": -1, "hi": 1.5, "help": "Phased in evenly over 24 months, then held."},
    "growth": {"group": "future", "label": "Home price growth", "unit": "%", "value": 3, "min": -5, "max": 10, "step": 0.25, "lo": -1, "hi": 6, "help": "A year, over the whole stay."},
    "investReturn": {"group": "future", "label": "Investment return after tax", "unit": "%", "value": 5.5, "min": 0, "max": 10, "step": 0.25, "lo": 3.5, "hi": 7.5, "help": "What a diversified share fund might earn a year."},
    "savRate": {"group": "future", "label": "Savings account rate", "unit": "%", "value": 5.5, "min": 0, "max": 8, "step": 0.05, "help": "Before tax. Your marginal tax is taken off."},
    "incomeGrowth": {"group": "future", "label": "Pay growth", "unit": "%", "value": 2, "min": -2, "max": 8, "step": 0.25, "lo": 0, "hi": 4, "help": "After tax, a year."},
    "cpi": {"group": "future", "label": "Cost inflation", "unit": "%", "value": 3, "min": 0, "max": 8, "step": 0.25, "lo": 2, "hi": 4.5, "help": "Living costs and the costs of owning, a year."},
    "rentGrowth": {"group": "future", "label": "Rent growth", "unit": "%", "value": 4, "min": 0, "max": 10, "step": 0.25, "lo": 2, "hi": 7, "help": "A year."},
    "ownAdj": {"group": "future", "label": "Home running costs vs estimate", "unit": "%", "value": 100, "min": 50, "max": 250, "step": 5, "lo": 80, "hi": 160, "help": "Rates, insurance, body corporate and maintenance are estimates. 120 means 20% dearer."},

    "shockMonths": {"group": "stress", "label": "Months of reduced pay", "unit": "mo", "value": 6, "min": 0, "max": 24, "step": 1, "help": "Starts the month you move in, which is the worst moment."},
    "shockLoss": {"group": "stress", "label": "Pay lost during that time", "unit": "%", "value": 60, "min": 0, "max": 100, "step": 5, "help": "60% is about the larger salary stopping."},
    "stressRate": {"group": "stress", "label": "Rate rise to survive", "unit": "pp", "value": 3, "min": 0, "max": 5, "step": 0.25, "help": "Checked against your real budget."},

    "hem": {"group": "fine", "label": "Living costs the bank assumes", "unit": "$", "value": 3500, "min": 1500, "max": 7000, "step": 100, "help": "Banks use this floor even if you spend less."},
    "buffer": {"group": "fine", "label": "Bank safety margin on rates", "unit": "pp", "value": 3, "min": 0, "max": 5, "step": 0.25, "help": "APRA kept this at 3 points in November 2026."},
    "taxable": {"group": "fine", "label": "Taxable income for scheme caps", "unit": "$", "value": 227000, "min": 0, "max": 500000, "step": 1000, "help": "Combined, financial year 2026, including bank interest."},
    "load70": {"group": "fine", "label": "Rate discount, 30%+ deposit", "unit": "pp", "value": 0.1, "min": 0, "max": 0.6, "step": 0.05, "help": "Assumption. Replace it with a written quote."},
    "load90": {"group": "fine", "label": "Rate extra, 10-19% deposit", "unit": "pp", "value": 0.2, "min": 0, "max": 1.5, "step": 0.05, "help": "Assumption. Replace it with a written quote."},
    "load95": {"group": "fine", "label": "Rate extra, under 10% deposit", "unit": "pp", "value": 0.4, "min": 0, "max": 2, "step": 0.05, "help": "Assumption. Replace it with a written quote."},
    "fhssBenefit": {"group": "fine", "label": "Super Saver gain", "unit": "$", "value": 4748, "min": 0, "max": 15000, "step": 100, "help": "Your v2 estimate for $15,000 each. Counts only when the scheme is switched on."},
    "legal": {"group": "fine", "label": "Conveyancing and searches", "unit": "$", "value": 2500, "min": 0, "max": 10000, "step": 100, "help": ""},
    "inspect": {"group": "fine", "label": "Building and pest inspections", "unit": "$", "value": 1200, "min": 0, "max": 5000, "step": 100, "help": ""},
    "moving": {"group": "fine", "label": "Moving and first repairs", "unit": "$", "value": 3000, "min": 0, "max": 30000, "step": 500, "help": ""},
    "sellCost": {"group": "fine", "label": "Cost of selling", "unit": "%", "value": 2.5, "min": 0, "max": 6, "step": 0.25, "help": "Agent, marketing and legal, taken off your wealth at the end of the stay."}
  },
  "options": {"own": true, "fhbg": true, "btb": false, "var": true, "split": true, "fix": true, "depMin": 5, "depMax": 40},
  "weights": {"speed": 4, "wealth": 2, "safety": 2, "love": 2},
  "homes": [
    {"id": "magellan", "name": "30/18 Magellan Rd, Springwood", "url": "https://www.domain.com.au/30-18-magellan-road-springwood-qld-4127-2021285523", "price": 575000, "kind": "Townhouse, 3 bed 1 bath", "isNew": false, "buildMonths": 0, "landShare": 1, "rates": 4000, "bodyCorp": 2500, "insurance": 700, "maint": 800, "growthAdj": 0, "love": 3, "on": true, "note": "Established: this unit last sold in 2006 and the complex dates from about 1990. No new-home grant. Ask for the body corporate levy and sinking fund balance."},
    {"id": "kingston", "name": "3 Brisbane St, Kingston", "url": "https://www.domain.com.au/3-brisbane-street-kingston-qld-4114-2021256016", "price": 775000, "kind": "House, 3 bed 2 bath, 405 m²", "isNew": false, "buildMonths": 0, "landShare": 1, "rates": 5200, "bodyCorp": 0, "insurance": 3200, "maint": 4650, "growthAdj": 0, "love": 3, "on": true, "note": "Guide seen between mid $700,000s and $790,000. Parts of Kingston flood: get a flood search and a real insurance quote."},
    {"id": "chatswood", "name": "11/133 Chatswood Rd, Daisy Hill", "url": "https://www.domain.com.au/11-133-chatswood-road-daisy-hill-qld-4127-2021142742", "price": 790000, "kind": "House in gated estate, 3 bed 1 bath", "isNew": false, "buildMonths": 0, "landShare": 1, "rates": 5200, "bodyCorp": 2920, "insurance": 2200, "maint": 4700, "growthAdj": 0, "love": 3, "on": true, "note": "Price unconfirmed. $790,000 is from v3; older ads showed $845,000 to $889,000. Check before relying on it."},
    {"id": "marsden", "name": "31 Brandon St, Marsden", "url": "https://www.domain.com.au/31-brandon-street-marsden-qld-4132-2021250706", "price": 810000, "kind": "House, 3 bed 2 bath, 913 m²", "isNew": false, "buildMonths": 0, "landShare": 1, "rates": 5200, "bodyCorp": 0, "insurance": 2600, "maint": 4900, "growthAdj": 0, "love": 3, "on": true, "note": "Guide: early $800,000s. Just past the $800,000 line where the first-home duty discount ends. Largest block of the affordable homes."},
    {"id": "cornwall", "name": "1 Cornwall Cl, Springwood", "url": "https://www.domain.com.au/1-cornwall-close-springwood-qld-4127-2021271971", "price": 1750000, "kind": "House, 5 bed 2 bath, 2,004 m²", "isNew": false, "buildMonths": 0, "landShare": 1, "rates": 6500, "bodyCorp": 0, "insurance": 3500, "maint": 7000, "growthAdj": 0, "love": 3, "on": true, "note": "Listed between $1.75m and $1.8m."},
    {"id": "newtown", "name": "What if: a new townhouse", "url": "", "price": 680000, "kind": "Never lived in, no build wait", "isNew": true, "buildMonths": 0, "landShare": 1, "rates": 4000, "bodyCorp": 3600, "insurance": 700, "maint": 400, "growthAdj": 0, "love": 3, "on": true, "note": "Not a listing, and the price is a placeholder. Shows what $0 duty plus the $30,000 grant is worth under $750,000."},
    {"id": "houseland", "name": "What if: house and land package", "url": "", "price": 745000, "kind": "New build, about 11 months", "isNew": true, "buildMonths": 11, "landShare": 0.45, "rates": 4200, "bodyCorp": 0, "insurance": 2000, "maint": 500, "growthAdj": 0, "love": 3, "on": true, "note": "Not a listing. Advertised packages in Logan mostly start above $750,000, where the grant disappears."}
  ]
};
if (typeof module !== "undefined") module.exports = DEFAULTS;

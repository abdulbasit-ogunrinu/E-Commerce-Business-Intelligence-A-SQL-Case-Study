# Findings

**Olist Brazilian E-Commerce — SQL Business Intelligence Case Study**
Analysis period: **1 January 2017 → 31 August 2018** (20 complete months)
Database: `data/olist.db` · 99,441 orders · 97,910 valid orders in scope
All figures are in Brazilian reais (R$) and come from the queries in `sql/queries/`;
each result set is saved as a CSV in `docs/query_results/`.

---

## Executive summary

1. **Revenue is R$ 15.68 million over 20 months, and the business is growing by
   volume, not by basket size.** Monthly revenue rose from R$ 137k in January 2017
   to R$ 997k in August 2018, but average order value has been flat at ~R$ 160
   the whole time. Growth came from more orders (787 → 6,421 per month).
2. **The assortment is diversified but not fragmented.** The top five of the 73
   named categories produce 39.9% of merchandise revenue, the top fifteen 76.3%.
   Health & beauty, watches & gifts and bed/bath/table lead, and no category
   exceeds 9.3%.
3. **Retention is the weak point.** Only **3.04%** of the 94,707 customers place a
   second order, and repeat buyers account for just 5.65% of revenue. When
   customers do return, they return quickly — median 29 days — so the 30-day
   window after a first purchase is where retention is won or lost.
4. **8.13% of delivered orders arrive after the promised date**, and that promise
   is already generous: orders arrive **11.1 days earlier than estimated** on
   average. Late delivery is the clearest satisfaction driver in the data —
   average review score falls from **4.27 to 1.73** once an order is 8+ days late.
5. **1.2% of orders are cancelled or unavailable**, worth at least R$ 102k
   (0.65% of revenue). The number understates the real loss, because the 602
   "unavailable" orders carry no item records at all.

---

## 1. Revenue and sales performance

### Q1 · Total revenue — R$ 15,683,706.74

| Scope | Orders | Valid orders | Item revenue | Freight | Total revenue | AOV |
|---|---:|---:|---:|---:|---:|---:|
| Analysis window (2017-01 → 2018-08) | 99,092 | 97,910 | 13,449,529.68 | 2,234,177.06 | **15,683,706.74** | 160.18 |
| Pre-window (2016 partial) | 329 | 296 | 44,726.06 | 6,927.77 | 51,653.83 | 174.51 |
| Post-window (Sep–Oct 2018 partial) | 20 | 1 | 145.00 | 21.46 | 166.46 | 166.46 |

Merchandise is 85.7% of revenue and freight 14.3%. The 2016 and Sep/Oct-2018
edges are partial months in the extract, so they are reported for reconciliation
but excluded from trends — otherwise the first and last months would rank
artificially low.

### Q2 · Category revenue — top five categories = 39.9% of merchandise revenue

| Rank | Category | Orders | Item revenue | Share | Cumulative |
|---:|---|---:|---:|---:|---:|
| 1 | health_beauty | 8,757 | 1,251,145.54 | 9.30% | 9.30% |
| 2 | watches_gifts | 5,599 | 1,194,824.97 | 8.88% | 18.19% |
| 3 | bed_bath_table | 9,394 | 1,035,485.07 | 7.70% | 25.89% |
| 4 | sports_leisure | 7,656 | 977,728.77 | 7.27% | 33.15% |
| 5 | computers_accessories | 6,636 | 902,922.70 | 6.71% | 39.87% |

**Reading it:** revenue is spread across a broad assortment, which lowers
single-category risk but also means no category is big enough to optimise its
way to a step change. Watches & gifts earns the highest average item price among
the leaders (R$ 200 vs R$ 93 for bed/bath/table), which is why it ranks second
on 40% fewer orders.

### Q3 · Seasonality — November 2017 is the peak, and December gives it back

| Month | Orders | Revenue | MoM | Rank (high) |
|---|---:|---:|---:|---:|
| 2017-01 | 787 | 136,943.46 | — | 20 |
| 2017-11 | 7,423 | **1,172,191.68** | +53.3% | **1** |
| 2017-12 | 5,620 | 861,526.77 | −26.5% | 10 |
| 2018-03 | 7,168 | 1,152,656.99 | +17.7% | 3 |
| 2018-04 | 6,919 | **1,156,248.89** | +0.3% | 2 |
| 2018-08 | 6,421 | 996,973.51 | −4.1% | 8 |

The trend is a staircase: 2017 averages **R$ 590.9k per month**, 2018 averages
**R$ 1,074.1k per month** (+81.8%). The single highest month is November 2017
(Black Friday, +53.3% MoM, 7.5% of all period revenue) and the lowest is January
2017, the first month of ramp-up. The month after Black Friday drops 26.5% —
the classic pull-forward effect — which matters for inventory and cash planning.

### Q4 · Average order value — R$ 160.18, median R$ 105.28

| Orders | Total revenue | AOV | Median order | Items/order | Single-item orders | Freight share |
|---:|---:|---:|---:|---:|---:|---:|
| 97,910 | 15,683,706.74 | 160.18 | 105.28 | 1.14 | 90.1% | 14.2% |

The mean sits 52% above the median because a small number of large orders pull it
up. **Nine in ten orders contain a single item**, so cross-sell is largely
unexploited: bundling is the most obvious AOV lever in this data.
Average payment value reconciles with order value to within R$ 0.04, confirming
that freight and vouchers are recorded consistently.

### Q5 · Sellers — no single seller is critical

The top seller generates **1.70%** of item revenue; the top five generate
**7.68%** and the top twenty **21.2%**. 3,095 sellers recorded at least one sale.
This is unusually flat and is good news operationally: no seller exit can move
the revenue line by more than ~2%, so seller management can be run on service
quality (see Q13) rather than on dependency.

---

## 2. Customer behaviour and retention

### Q6 · 94,707 unique customers behind 97,910 orders

`COUNT(DISTINCT customer_id)` returns 97,910 — the number of orders — because
Olist issues a new `customer_id` per order. The person-level key
`customer_unique_id` gives **94,707** customers, i.e. 3.27% of orders are repeat
orders. Maximum orders by one customer: 16.

### Q7 · Repeat purchase rate — 3.04%

| Customers | Repeat | Repeat rate | Repeat ≤ 90 days | Revenue from repeaters | ARPC repeat | ARPC one-time |
|---:|---:|---:|---:|---:|---:|---:|
| 94,707 | 2,875 | **3.04%** | 1,710 (1.81%) | **5.65%** | 308.27 | 161.14 |

Repeat customers spend **1.9×** as much as one-time customers, yet they are only
3% of the base. Even a small improvement in this rate moves revenue
meaningfully: converting 1 point of the one-time base into repeaters adds roughly
R$ 140k at current averages.

### Q8 · Top customers — revenue is not concentrated

The highest-value customer generated R$ 13,664 (0.087% of revenue); the top 20
customers together account for **0.71%**. Customer concentration risk is
negligible — the business does not depend on whales — but it also means there is
no small VIP list to protect; retention has to work at scale.

### Q9 · Time between purchases — median 29 days

| Repeat pairs | Mean | Median | P25 | P75 | ≤ 30 d | ≤ 90 d | ≤ 180 d |
|---:|---:|---:|---:|---:|---:|---:|---:|
| 3,203 | 78.0 d | **29.0 d** | 0 d | 120 d | 50.5% | 69.1% | 83.8% |

Half of all repeat purchases happen within a month of the previous one, and 69%
within 90 days. The mean (78 days) is nearly three times the median because a
long tail reaches 583 days — a reminder to report the distribution, not just the
average. **Practical implication:** a 30-day post-purchase win-back trigger
addresses the largest single block of repeat demand; anything after 90 days is
already a recovery play, not a retention play.

### Q10 · Segments — 87% of customers are one-time buyers who have stopped buying

| Segment | Customers | % customers | Revenue | % revenue | Avg recency | Avg review |
|---|---:|---:|---:|---:|---:|---:|
| Lapsing one-time (91–365 d) | 55,732 | 58.85% | 8,958,115.49 | 57.12% | 228 d | 4.04 |
| Dormant one-time (> 365 d) | 26,859 | 28.36% | 4,365,079.69 | 27.83% | 481 d | 4.16 |
| New / one-time (≤ 90 d) | 9,241 | 9.76% | 1,474,240.25 | 9.40% | 72 d | 4.28 |
| Lapsing repeat | 1,833 | 1.94% | 568,457.72 | 3.62% | 224 d | 4.12 |
| Dormant repeat | 728 | 0.77% | 217,147.24 | 1.38% | 469 d | 4.12 |
| Active twice-buyer | 279 | 0.29% | 78,280.66 | 0.50% | 73 d | 4.30 |
| Active repeat (3+ orders) | 35 | 0.04% | 22,385.69 | 0.14% | 69 d | 4.50 |

The revenue picture is almost a mirror of the customer picture: 97% of customers
are one-time and they carry 94% of revenue. The **35 active repeat buyers (3+
orders) spend 4× the average** (R$ 639.59 vs R$ 160.18 per customer) and review
best (4.50). The wider active cohort — those 35 plus 279 active twice-buyers —
is 314 customers averaging R$ 320.59, about twice the overall average. This is
the segment worth investing in — it is small now because the dataset ends, not
because the customers failed.

---

## 3. Delivery and operations

### Q11 · Late delivery — 8.13% of delivered orders

| Segment | Delivered | Late | Late % | Avg delivery | Avg promise | Avg vs promise |
|---|---:|---:|---:|---:|---:|---:|
| All delivered | 96,204 | 7,823 | **8.13%** | 12.5 d | 23.6 d | −11.1 d |
| Purchased in 2017 | 43,426 | 2,878 | 6.63% | 13.0 d | 24.7 d | −11.7 d |
| Purchased in 2018 | 52,778 | 4,945 | **9.37%** | 12.1 d | 22.8 d | −10.7 d |

Late delivery got **41% worse year on year** even though delivery itself got
faster (13.0 → 12.1 days). The cause is the promise: the estimated window was
compressed by 1.9 days. When a promise is tightened faster than the operation
improves, the late rate rises. The buffer is still large — deliveries beat the
estimate by 11 days on average — so the estimate is conservative in aggregate
while failing 8% of the time.

### Q12 · Slowest categories — office furniture averages 20.8 days

| Rank | Category | Delivered orders | Avg delivery | Avg promise | Late % |
|---:|---|---:|---:|---:|---:|
| 1 | office_furniture | 1,248 | **20.8 d** | 31.9 d | 9.13% |
| 2 | christmas_supplies | 125 | 15.7 d | 27.1 d | 9.60% |
| 3 | fashion_shoes | 234 | 15.5 d | 29.5 d | 6.41% |
| 4 | home_appliances_2 | 227 | 13.9 d | 25.7 d | 7.05% |
| 5 | furniture_living_room | 414 | 13.8 d | 24.9 d | 8.45% |
| 7 | garden_tools | 3,443 | 13.7 d | 25.0 d | 7.96% |
| 12 | computers_accessories | 6,517 | 13.2 d | 24.9 d | 7.70% |

Slow categories are heavy or made-to-order (furniture) and their promises are
correspondingly long. The risk is not their raw speed — it is the categories that
are both slow **and** high-volume: `computers_accessories` and `garden_tools`
each ship 3–6.5k orders at ~13 days. A one-day improvement there outperforms any
intervention in a 125-order niche like `christmas_supplies`.

### Q13 · Sellers with the worst late rates

| Rank | Seller | Delivered | Late % | Shipped after limit | Handling | Transit |
|---:|---|---:|---:|---:|---:|---:|
| 1 | 54965bbe… | 73 | **30.14%** | 53.42% | 15.3 d | 10.9 d |
| 2 | a49928bc… | 96 | 26.04% | 55.21% | 7.2 d | 9.7 d |
| 5 | 06a2c3af… | 389 | 23.14% | 31.11% | 4.8 d | 12.9 d |
| 10 | d13e50ea… | 66 | 21.21% | 13.64% | 1.5 d | 3.5 d |

Seller #10 is the instructive case: its own handling and transit are the fastest
in the table (1.5 + 3.5 days) yet 21% of its orders arrive late. That is a
**promise-setting problem**, not a logistics problem — the estimate is tighter
than the corridor can reliably deliver. Seller #1 is the opposite: 53% of items
leave after the shipping limit, so the contract date is being missed outright.
The two failure modes need different remedies (recalibrate estimates vs enforce
dispatch SLAs).

### Q14 · Delay and review scores — the cliff is at one week

| Delay bucket | Orders | Avg review | 1–2 star | 5 star |
|---|---:|---:|---:|---:|
| 15+ days early | 29,349 | 4.31 | 9.3% | 64.1% |
| On time (early to 0) | 59,032 | 4.27 | 9.6% | 61.3% |
| 1–7 days late | 4,479 | **3.16** | 36.7% | 32.7% |
| 8–15 days late | 1,961 | **1.73** | 78.7% | 7.5% |
| 15+ days late | 1,382 | 1.72 | 78.5% | 7.1% |
| Never delivered | 1,707 | 1.81 | 75.8% | 9.4% |

Pearson correlation between days late and review score: **r = −0.272**
(96,203 reviewed delivered orders).

Arriving earlier than promised adds almost nothing (4.31 vs 4.27), but missing
the promise is close to binary: once an order is more than a week late, the
average score halves and four out of five customers leave 1–2 stars. Delivering
15 days early and delivering exactly on time are commercially the same outcome.
This is an **association**, not proof of causation — late orders are
disproportionately bulky, remote and multi-seller — but the size and monotonicity
of the effect make delivery reliability the first operational lever to pull for
satisfaction.

### Q15 · Cancellations and unavailability — 1.2% of orders

| Status | Orders | Share | Revenue | Share of value | Treatment |
|---|---:|---:|---:|---:|---|
| delivered | 96,211 | 97.09% | 15,373,120.01 | 97.38% | included |
| shipped | 1,097 | 1.11% | 175,657.63 | 1.11% | included |
| unavailable | 602 | 0.61% | 0.00 | 0.00% | excluded |
| canceled | 580 | 0.59% | 102,496.83 | 0.65% | excluded |
| processing | 299 | 0.30% | 68,981.49 | 0.44% | included |
| invoiced | 296 | 0.30% | 65,706.53 | 0.42% | included |
| created | 5 | 0.01% | 0.00 | 0.00% | included |
| approved | 2 | 0.00% | 241.08 | 0.00% | included |
| **canceled + unavailable** | **1,182** | **1.20%** | **102,496.83** | **0.65%** | excluded |

Revenue leakage is small but not zero. Note the asymmetry: the 602 unavailable
orders have **no item rows at all** in the source, so their lost merchandise value
is invisible to a revenue calculation and the 0.65% is a floor, not the true cost.

---

## 4. What management should do

1. **Fix the promise before fixing the truck.** Deliveries beat the estimate by
   11 days on average, yet 8% miss it. Re-estimating the slow, high-volume lanes
   (computers_accessories, garden_tools) and the fast-but-late sellers (Q13 #10)
   buys satisfaction without any logistics capex.
2. **Treat one week late as the warning line.** At 1–7 days late the average
   review score has already fallen from 4.27 to 3.16 and 1–2 star reviews rise
   from 10% to 37%. Beyond seven days it falls to 1.73 and 79% of reviews are
   1–2 stars. Alert on orders approaching the estimate, not after they pass it.
3. **Run seller scorecards on ship-on-time, not just on-time delivery.** Eight of
   the fifteen sellers on the Q13 watchlist hand items to the carrier after the
   shipping limit on more than a quarter of their orders (up to 55%), which is
   fully within their control.
4. **Build a 30-day post-purchase retention trigger.** The median repeat gap is
   29 days and 50.5% of repeats happen within 30 — this is the highest-yield
   moment to re-engage, and repeat customers spend 1.9× more.
5. **Protect and grow the active repeat segment (314 customers, 0.3% of base,
   4.3 avg review).** The 35 customers with 3+ orders spend 4× the average and
   review best (4.50); they are the clearest retention signal in the data.
6. **Attack the single-item basket.** 90.1% of orders contain one item and AOV has
   been flat at ~R$ 160 for 20 months: bundling and shipping-threshold design are
   the only levers that move revenue per order.
7. **Investigate the 602 unavailable orders.** They are 0.6% of orders and carry
   no item records; if that is a data-capture gap it also hides the true lost
   sales value.

---

## 5. Limitations

- **Observation window.** 2016-09 → 2016-12 and Sep–Oct 2018 are partial in the
  extract and are excluded from trends. Customers whose first order falls near
  the end of the window cannot yet demonstrate a repeat purchase, so the 3.04%
  repeat rate is a **lower bound**.
- **No acquisition or traffic data.** Conversion, CAC and channel performance
  cannot be computed from this dataset; all conclusions are about customers who
  already bought.
- **Revenue definition.** Revenue = item price + freight on non-cancelled,
  non-unavailable orders. Payment records are used only for reconciliation
  (98,285 of 98,665 orders match within R$ 0.01). Refunds are not modelled.
- **Customer identity.** `customer_unique_id` is Olist's person key; a customer
  using different accounts would be counted twice.
- **Reviews.** Review scores are ordinal and self-selected; the delay/review
  relationship is correlational. Delivery delay itself is measured against
  Olist's estimate, which may vary by lane.
- **Category attribution.** Category-level delivery metrics are computed at item
  grain, so a multi-category order contributes to more than one category; order
  counts use `COUNT(DISTINCT order_id)` to avoid double counting.

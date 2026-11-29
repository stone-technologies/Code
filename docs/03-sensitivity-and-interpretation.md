# Sensitivity and interpretation

A shock size alone does not describe network vulnerability. The same direct loss can be absorbed in one network and cause shortages in another, depending on reserve supply, bilateral access, and the importers competing for replacements. The Observatory measures these differences by repeatedly solving the same capacity model under explicitly varied assumptions.

This document defines the output metrics before using them, explains the severity curves and headroom grid, and shows how to read flow changes in map, network, and matrix form. All formulas refer to one commodity and one annual panel. The underlying constraints and allocation priorities are defined in [Model and algorithms](01-model-and-algorithms.md).

## 1. The quantities behind the headline results

Let $B_{ij}$ be the numerical baseline flow, $D_j=\sum_iB_{ij}$ the importer target, and $Y=\sum_jD_j$ the measured panel total. Let $x^*_{ij}$ be the selected scenario allocation and $F^*=\sum_{ij}x^*_{ij}$ its aggregate service. Define

$$
y_j=\sum_ix^*_{ij},\qquad
\ell_j=\max\{0,D_j-y_j\},\qquad
L=\max\{0,Y-F^*\}.
$$

The maximum with zero removes very small negative values caused by floating-point arithmetic. In the exact model, demand caps already imply nonnegative losses.

| Metric | Definition | Interpretation |
| --- | --- | --- |
| Import service | $100F^*/Y$ | Percentage of measured baseline imports that the model can serve |
| Lost imports | $L$ | Million barrels of the baseline target left unserved |
| Loss percentage | $100L/Y$ | Aggregate shortfall as a percentage of the selected panel |
| Country shortfall | $100\ell_j/D_j$ | Percentage of importer $j$'s own baseline target left unserved |
| Direct exposure | $A_{\mathrm{direct}}$ | Baseline volume directly restricted before adjustment |
| Direct exposure percentage | $100A_{\mathrm{direct}}/Y$ | Direct exposure as a percentage of the panel |
| Recovery of direct loss | $100(A_{\mathrm{direct}}-L)/A_{\mathrm{direct}}$ | Share of direct exposure absorbed by reallocation |
| No-adjustment service | $Y-A_{\mathrm{direct}}$ | Service retained if affected baseline flows are cut proportionally and nothing else changes |
| Minimum service fraction | $\alpha^*$ | Best proportional floor across importers at maximum aggregate service |
| Worst-buyer loss | $100(1-\alpha^*)$ | Loss corresponding to that optimized minimum service fraction |

Recovery is defined only when direct exposure is positive above the solver's residual tolerance. The interface shows an unavailable value when the denominator is effectively zero. The numerical output clamps recovery to the range 0% to 100% to suppress roundoff beyond those limits.

Recovery means that the model finds replacement or redirected volume. It does not mean that the supply disruption itself disappears, that the selected exporter resumes production, or that the replacement has no economic cost.

### Direct exposure at country level

For selected supplier cuts $H$,

$$
a_j=\sum_{i\in H}q_iB_{ij}.
$$

For a corridor from $k$ to destinations $T$,

$$
a_j=\begin{cases}qB_{kj},&j\in T,\\0,&j\notin T.\end{cases}
$$

Country direct exposure is $100a_j/D_j$. Country final shortfall is $100\ell_j/D_j$. These are different quantities. An exposed importer may replace much of its direct loss. An importer with little direct exposure may face a shortfall because it competes for replacement supply with others.

The website counts a buyer as affected when

$$
\ell_j>\max\{10^{-7},D_j\times10^{-8}\}
$$

in million barrels. This threshold keeps numerical dust from increasing the displayed country count.

## 2. Separating supply shortage from route restrictions

Let $\bar S_i$ be each exporter's scenario capacity. Ignoring the distribution of that supply, aggregate capacity alone implies the lower bound

$$
L_{\mathrm{supply}}=\max\left\{0,Y-\sum_i\bar S_i\right\}.
$$

The output field `supplyFloor` is this quantity. It is a lower bound on unavoidable loss from insufficient total volume.

The field `additionalNetworkLoss` is

$$
L_{\mathrm{network}}=\max\{0,L-L_{\mathrm{supply}}\}.
$$

It captures loss above the aggregate supply floor under the chosen arc constraints. This residual can include limited bilateral access, corridor restrictions, and the exclusion of domestic self-pairs. It should not be attributed to one physical shipping bottleneck without additional evidence.

The main interface also compares existing routes with complete candidates. Let $L_E$ and $L_C$ be their respective aggregate losses. The routing penalty is

$$
P_{\mathrm{routing}}=100\frac{L_E-L_C}{Y}.
$$

Its unit is percentage points. If the existing network loses 4% of the baseline and complete candidates lose 2.5%, the routing penalty is 1.5 percentage points. It is not 1.5% of the existing-network loss.

The complete-route calculation preserves the scenario's supply limits, importer caps, self-pair exclusion, and selected corridor restrictions. Therefore $L_C$ can exceed the aggregate supply floor. The routing penalty isolates the cost of retaining existing bilateral support and its expansion limits relative to that particular complete-candidate benchmark.

For the supported scenarios, the following bounds provide a useful interpretation:

$$
L_{\mathrm{supply}}\leq L_C\leq L_E\leq A_{\mathrm{direct}}.
$$

The last inequality follows from the feasible no-adjustment allocation. The ordering of $L_C$ and $L_E$ follows from inclusion of the existing feasible set in the complete feasible set. These are model bounds, subject to numerical tolerance.

## 3. Reading the severity curve

The horizontal axis is a cut fraction $q\in[0,1]$. The vertical axis is

$$
\lambda(q)=100\frac{L(q)}{Y}.
$$

The curve keeps the selected product, year, reserve allowance, route expansion, and selected identities fixed. It changes the cut from no reduction to full outage. Existing and complete-route curves are shown together.

For a single supplier, $q$ reduces that supplier's availability. For a corridor, $q$ reduces the selected route capacities. For a joint supplier scenario, the curve applies the same $q$ to every selected supplier. It traces a common-cut path through a multidimensional scenario space.

If the main scenario uses unequal supplier cuts, such as 50% and 25%, its result is not a point on the common-cut curve. The interface omits the current-scenario marker in that case. The main allocation still uses the distinct entered cuts.

### Monotonicity and kinks

As $q$ increases, every affected capacity weakly decreases. No capacity increases. Consequently $F^*(q)$ cannot rise and $L(q)$ cannot fall.

For a fixed network, each cut capacity is an affine function of $q$. Maximum flow is the minimum of those cut capacities. Thus $F^*(q)$ is piecewise linear and concave, while $L(q)=Y-F^*(q)$ is piecewise linear and convex. A kink marks a change in the minimum cut that limits service. It does not by itself identify an event date, a price jump, or a change in political behavior.

### Exact single-supplier formula

A single supplier shock changes only one source arc, with capacity $(1-q)S_k$. Every cut either contains that varying arc or does not. Cuts that contain it all have the same slope $-S_k$. The demand cut has capacity $Y$, and the baseline is feasible at $q=0$.

If $L_1=L(1)$ is the loss at a full outage, the entire single-supplier loss curve is

$$
L(q)=\max\{0,L_1-(1-q)S_k\}.
$$

The solver obtains $L_1$ from a full-outage maximum-flow calculation and evaluates this formula for the displayed points. It does this separately for existing and complete routes. The exact curve is a hinge: an initial region of full service followed, if necessary, by a linear increase in loss.

The absorption threshold is

$$
q_0=\max\left\{0,\min\left\{1,1-\frac{L_1}{S_k}\right\}\right\}.
$$

For cuts up to $q_0$, the allowed adjustments can preserve every import target. Beyond it, each additional unit of removed supplier availability causes an equal unit of aggregate service loss in this specific single-source model. If the full outage is absorbable, $L_1=0$ and $q_0=1$.

This formula relies on fixed routes and other capacities along the curve. It does not apply unchanged to a model that opens terminals at a threshold, increases spare capacity in response to higher prices, or changes demand as the shock grows.

### Joint suppliers and corridors

A joint shock changes several source arcs. A corridor shock changes several bilateral arcs, or one bilateral arc in a pair scenario. Different cuts can contain different subsets of those arcs, so the curve can have multiple slopes and kinks.

The implementation solves the primary maximum-flow problem at the requested severity points. The default grid has 40 intervals. The selected cut values and the separately computed absorption thresholds are added to the grid. The public solver accepts 10 to 200 curve intervals.

When full-outage loss exceeds $Y\times10^{-11}$, the threshold is located using 38 bisection steps with full service defined by a loss no greater than that same numerical tolerance. If the full outage has no material loss, the threshold is one. These are numerical threshold calculations, not estimates of a physical failure probability.

## 4. Three summary shock metrics

### 4.1 Absorption threshold

The absorption threshold is

$$
q_0=\sup\{q\in[0,1]:L(q)=0\}.
$$

A larger $q_0$ means the stated flexibility can absorb a larger cut before any baseline import target is left unserved. The threshold depends on the chosen product, panel, identities, support mode, and headroom assumptions. It is not a permanent attribute of a country.

A threshold of 40% means the model can preserve the panel's baseline import targets through a 40% cut along the stated severity path. It does not say that a 40% disruption would have no price, welfare, inventory, or transport-cost effect.

### 4.2 Full-outage loss

The full-outage loss is

$$
\lambda(1)=100\frac{L(1)}{Y}.
$$

It measures the service loss after fully removing the selected supplier availability or closing the selected corridor. The denominator is the whole measured import panel, not the selected exporter's volume or the affected buyer's imports.

For a bilateral closure, a small panel-wide loss can coexist with a large shortfall for the selected importer. Both denominators should be reported when the country-level consequence matters.

### 4.3 Integrated stress

Integrated stress is the area under the percentage-loss curve over the unit severity interval:

$$
\mathcal I=\int_0^1\lambda(q)\,dq.
$$

Because $q$ is a fraction, the numerical value is an average percentage loss across uniformly weighted severity levels. The application does not assign probabilities to those severities. Calling $\mathcal I$ an expected loss would require a separate probability model.

For a single supplier, the exact hinge gives

$$
\mathcal I=\frac{50L_1(1-q_0)}{Y}.
$$

This is the area of the triangular loss region. A late threshold and a moderate full-outage loss produce a smaller integrated stress than an early threshold with the same terminal loss.

For joint suppliers and corridors, the implementation uses trapezoidal integration:

$$
\widehat{\mathcal I}=\sum_{a=1}^{M}(q_a-q_{a-1})
\frac{\lambda(q_a)+\lambda(q_{a-1})}{2}.
$$

The numerical integration uses all displayed points, including inserted thresholds. If every kink is represented, it is exact. Otherwise, linear interpolation across a convex kink lies above the true curve, so the trapezoidal value can slightly overstate the integral, apart from numerical solve error. Increasing the grid density can assess the size of this approximation. The output records the integration method.

## 5. Replacement supply and route expansion

The headroom grid varies two assumptions while retaining the selected shock:

$$
(h,r)\longmapsto100\frac{L(h,r)}{Y}.
$$

The displayed rows use replacement supply allowances of 0%, 5%, 10%, and 20%. Columns use link expansion allowances of 0%, 25%, 50%, and 100%.

Increasing $h$ relaxes capacities of exporters eligible for headroom. Increasing $r$ relaxes unrestricted existing bilateral capacities. Both changes weakly enlarge the feasible set, so neither should increase aggregate loss. Plateaus are meaningful: a lever may have no benefit until another constraint is relaxed, or the existing bottleneck may already lie elsewhere.

Under complete routes, $r$ is absent from the capacity definition. All grid columns are therefore identical. This is a direct consequence of the benchmark, not an indication that the slider failed.

The grid keeps the actual entered shock magnitudes. For a joint scenario with unequal cuts, it retains both distinct cuts. This differs from the common-cut severity curve.

### Interpreting improvements

For two scenarios differing only in headroom, the improvement in service is

$$
\Delta F=F^*(h_2,r_2)-F^*(h_1,r_1).
$$

An associated loss reduction in percentage points is $100\Delta F/Y$. Comparing this benefit with a cost of reserve supply, terminal capacity, or contracts would require an external cost model. The app does not estimate those costs.

A sensitivity exercise should vary assumptions that are uncertain, rather than selecting only the values that produce a preferred result. If a conclusion changes substantially between 5% and 10% reserve supply, that dependence is part of the finding.

## 6. Exporter rankings

The ranking applies a separate 50% cut to each active exporter, one at a time, while retaining the current product, year, reserve allowance, expansion allowance, and route mode. It ranks by aggregate loss percentage, using direct loss as a secondary ordering when losses tie. The interface shows up to seven exporters with positive material loss.

The ranking is not a list of the largest exporters. Size affects direct exposure, while substitutability and network access affect how much of that exposure remains unserved.

It is also not the ranking of countries most likely to experience a disruption. The application has no event-probability model. The ranking answers a controlled comparison: which single 50% supplier reductions create the largest service losses under the same specified flexibility?

When the current main scenario is a corridor restriction, the ranking still uses individual supplier cuts. The ranking caption identifies this separate experiment.

## 7. Bilateral flow changes

For a known baseline pair, define

$$
\Delta_{ij}=x^*_{ij}-B_{ij}.
$$

A positive value is an increase in allocated flow. A negative value is a decrease. The quantity is in million barrels of the selected product.

The flow table reports baseline, allocated flow, and change. It is ordered by the magnitude of change. Selecting a country restricts the view to its connected links. This is a view restriction, not an additional optimization constraint.

On an unknown-baseline candidate, the numerical solver still uses its reference value in the optimization, but the interface displays the baseline as unknown and describes the result as a hypothetical allocation. Its observed change is not estimated.

### Gross additions, reductions, and net loss

The output includes gross positive reallocation

$$
R^+=\sum_{ij}\max\{\Delta_{ij},0\}
$$

and total absolute change

$$
C=\sum_{ij}|\Delta_{ij}|.
$$

If $R^-=\sum_{ij}\max\{-\Delta_{ij},0\}$, then

$$
R^- - R^+=L,\qquad C=L+2R^+.
$$

The distinction matters. Gross bilateral movement can be large even when aggregate loss is small. A network may preserve almost all imports only by making substantial changes to counterparties.

These flows are country-to-country annual allocations. A reduction from one pair and an increase on another do not identify the same physical cargo changing destination. No vessel-level tracking or transshipment inference is present.

## 8. Map, network, and complete matrix

The three views represent the same selected allocation or observed comparison.

| View | What it shows | What to watch |
| --- | --- | --- |
| Map | Directed links anchored at country label points | The curves are schematic country connections, not shipping lanes |
| Circular network | The same active links without geographic overlap | Every statistical area can appear, including areas without map coordinates |
| Complete pair matrix | Every source-by-buyer combination in the selected panel | Rows export and columns import, with separate styles for unknown and self-pairs |

For known quantities, green marks increases, rust dashed lines mark decreases, and a muted line marks negligible change. The matrix uses green and rust for signed changes, gray for unknown or incomparable entries, pale cells for no recorded change, and ink for excluded self-pairs. Hovering or selecting an item gives the underlying values.

Line width and matrix color intensity use nonlinear display scaling to keep very different volumes visible together. They are not proportional measurement scales. Use the table or exported data for exact comparisons.

The default link limit emphasizes the largest changes. Choosing all links retains every active link in that view. Display filters do not alter the model, its sensitivity calculations, or the full exports.

### Three meanings of complete

The word complete has different meanings in different parts of the app:

1. **All active links** means the network drawing includes every link with baseline or allocated flow above the display tolerance. It is still a sparse graph when many possible pairs have no active flow.
2. **Complete pair matrix** means every exporter-importer combination in the selected panel is represented, including zero, unknown, and excluded entries.
3. **Complete candidate routes** means the optimization permits every non-self exporter-importer candidate in the selected roles, subject to supply, demand, and corridor capacities.

The full country directory is broader than all three. It includes every ordered country and statistical-area pair in the catalog, while recording which roles and quantities are actually supported by a selected panel. Catalog coverage does not imply that every listed pair has sufficient data for a direct shock estimate.

A country shown as both an exporter and an importer is one visual node but has two separate roles in the optimization. Apparent paths through that visual node do not establish a physically feasible transit route.

## 9. Country ranges and concentration of loss

The country inspector shows the selected allocation and a separate interval of possible shortfalls at the same maximum aggregate service. The interval is calculated before the proportional fairness rule. It demonstrates how much of a country's outcome is determined by capacities and how much depends on allocation priorities.

A narrow interval means the aggregate optimum leaves little scope to change that country's service. A wide interval means the country result depends materially on how scarce volume is assigned. The stage-2 and stage-3 rules select one point inside those structural possibilities.

The interval endpoints are not jointly attainable across all countries in general. Giving every importer its favorable endpoint can exceed available supply. The intervals also do not account for errors in trade quantities, uncertainty about spare capacity, or unknown physical restrictions.

For reviewing an exported scenario, a useful additional statistic is each importer's contribution to aggregate loss:

$$
\pi_j=\frac{\ell_j}{L},\qquad L>0.
$$

This separates proportional country severity from system contribution. A small importer can have a high own-country shortfall percentage and still account for a small share of total unserved volume. The app displays the underlying quantities, but $\pi_j$ is an additional calculation rather than a separate headline card.

## 10. Sensitivity from cuts and flow graphs

The returned minimum cut provides a direct link between network structure and marginal service. If one cut remains uniquely limiting over a small capacity change, then

$$
\frac{dF^*}{d\theta}=\sum_{a\in\delta^+(W^*)}\frac{dc_a}{d\theta}.
$$

Only capacities crossing the active cut contribute to this local derivative. At a kink, more than one cut can be active and a single derivative may not exist.

For one supplier, this produces the exact hinge behavior. Before the absorption threshold, increasing the cut can leave service unchanged. After the threshold, loss rises with slope $S_k$ in volume per unit cut fraction. For several suppliers or corridor arcs, the local slope is the sum of the affected capacities crossing the active cut, with the appropriate baseline coefficients.

A marginal service value has units of barrels served per barrel of added capacity. It is not a monetary shadow price. Converting it into an investment value requires prices, costs, duration, and an economic objective outside this demo.

### A practical graph-based review

A useful sequence is to read the cut alongside the flow changes:

1. Identify the arcs crossing the minimum cut and their types.
2. Inspect which candidate replacements gain volume in the selected allocation.
3. Check whether relevant exporter capacities or route capacities remain binding.
4. Increase one capacity assumption and resolve the scenario.
5. Confirm whether service improves and whether the limiting cut changes.

A visually prominent edge need not be the best place to add capacity. A small route can be decisive if it crosses the active cut, while adding capacity to a large nonlimiting route can leave aggregate service unchanged. Conversely, membership in one returned cut is not proof that a single arc expansion will improve service if another equally small cut remains limiting.

The interface exposes a global $h$ and $r$, rather than a separate capacity slider for every edge. Fine-grained investments therefore require an extension to the model inputs. The current cut and flow exports can guide which extensions deserve examination.

## 11. Joint shocks and interaction

Joint supplier losses can be more damaging than a naive sum of separate losses because both suppliers may draw on the same substitutes. However, the selected-supplier set also determines eligibility for reserve headroom. A selected supplier at a zero cut receives capacity $S_i$, while an unselected supplier receives $(1+h)S_i$.

To isolate a joint interaction cleanly, retain the same selected set $H=\{a,b\}$ and evaluate four cases:

$$
\mathcal J=L(q_a,q_b)-L(q_a,0)-L(0,q_b)+L(0,0).
$$

All four cases must use the same panel, route assumptions, and headroom convention. Positive $\mathcal J$ means the joint scenario adds loss beyond the two separate increments relative to that matched reference. This four-case statistic is not currently a displayed card, but it can be calculated from four scenario exports using the two-supplier controls.

Simply subtracting two single-supplier runs from a joint run can mix interaction with the change in which countries are eligible for reserve supply. Reporting the reference construction avoids that ambiguity.

The app's common-cut curve provides another useful comparison, $L(q,q)$, but it does not represent all asymmetric combinations. A joint surface over $(q_a,q_b)$ would be an additional sensitivity calculation.

## 12. Observed changes are a separate calculation

Observed mode compares two annual UN Comtrade matrices. It does not show the optimization result, and it does not assign the observed change to a particular shock.

Let $Q^a_{ij}$ and $Q^b_{ij}$ be quantities in the two years. The comparison includes only pairs whose quantities and reporter scope are usable in both years. Call that matched set $M$. Then

$$
V_a=\sum_{(i,j)\in M}Q^a_{ij},\qquad
V_b=\sum_{(i,j)\in M}Q^b_{ij},
$$

$$
\Delta^{\mathrm{obs}}_{ij}=Q^b_{ij}-Q^a_{ij},\qquad (i,j)\in M.
$$

A missing or rejected quantity remains unknown. If only one year has a usable quantity, that year's value is retained in the exported pair record, but the difference is not calculated and the pair does not enter matched totals.

### Share turnover

For positive matched totals, define normalized pair shares

$$
p^a_{ij}=\frac{Q^a_{ij}}{V_a},\qquad
p^b_{ij}=\frac{Q^b_{ij}}{V_b}.
$$

Share turnover is

$$
T=\frac{100}{2}\sum_{(i,j)\in M}|p^b_{ij}-p^a_{ij}|.
$$

It measures the change in bilateral composition after normalizing away the difference in aggregate volume. Its range is 0% to 100% when both share vectors are defined. Zero means unchanged composition, while 100% means disjoint positive support.

The implementation includes a division-by-zero guard for empty totals. The probability-share interpretation requires positive totals in both years. An empty matched period should be treated as a coverage limitation rather than a meaningful turnover comparison.

### Volume change intensity

Volume change intensity is

$$
V=100\frac{\sum_{(i,j)\in M}|Q^b_{ij}-Q^a_{ij}|}{V_a+V_b}.
$$

It differs from share turnover because it retains changes in total volume. It is bounded between 0% and 100% for nonnegative quantities and positive combined volume. If every route doubles, share turnover is zero while volume change intensity is positive.

### Newly recorded and closed links

A newly recorded link has a known zero in the earlier year and a positive quantity in the later year. A closed link has a positive earlier quantity and a known zero later quantity. These labels apply within the matched reporting scope. Unknown earlier trade is not relabeled as a newly created route.

Changes between two annual observations combine all events that affected trade during that interval. They can reflect demand growth, prices, contracts, policy, reporting revisions, and supply changes. They are not a causal estimate of the Russia-Ukraine shock or of any single policy intervention.

## 13. Uncertainty, fit, and model scope

The sensitivity curves answer what happens when assumptions change. They are not a statistical goodness-of-fit measure. Country allocation ranges answer how service can vary among aggregate-optimal allocations. They are not an uncertainty distribution over future trade.

The current browser model uses fixed annual import targets. It cannot allocate an importer more than its baseline $D_j$. If actual imports rise above that target, their growth is outside the feasible set by construction. Comparing such an observation directly with the scenario allocation mixes a change in demand targets with a test of reallocation capacity.

A careful historical evaluation should state the comparison target first. Possible targets include aggregate loss relative to a fixed baseline, importer shares within a fixed cohort, changes in bilateral quantities, or shortages under an independently estimated demand scenario. They are different evaluation problems.

For any chosen target, retain a clear separation between parameters estimated using the disruption episode and outcomes used to evaluate it. Revising $h$, $r$, or a behavioral extension until it matches one episode is calibration. Evidence of predictive value requires evaluation on observations not used to choose those adjustments.

### Conversion sensitivity

If every volume in one commodity panel is multiplied by the same positive factor $c$, then its supply, demand, route capacities, feasible flows, and loss volumes all scale by $c$. Percentage loss, recovery, routing penalty, country service fractions, and the absorption threshold remain unchanged in exact arithmetic.

This explains why a uniform alternative density conversion changes the barrel totals but does not change the normalized network results. Pair-specific density or quality changes can alter the relative baseline structure and therefore can affect normalized results. The application does not estimate such pair-specific conversion factors.

### Questions to ask when reporting a scenario

A useful scenario statement gives the product and baseline year, the reporting scope, the exact supplier or corridor cut, the replacement supply and route expansion assumptions, and the route support mode. It then reports aggregate loss and the countries bearing that loss, followed by the sensitivity of the conclusion to the uncertain assumptions.

The resulting statement is conditional: under this measured baseline and these capacities, this amount of service remains feasible. That wording preserves the distinction between a transparent capacity calculation and a forecast of how the market will actually respond.

## Implementation map

| Output | Implementation |
| --- | --- |
| Aggregate loss, direct exposure, and recovery | `summary` in [solver.js](../dist/solver.js) |
| Routing penalty and country results | `solveScenario` in [solver.js](../dist/solver.js) |
| Severity points, thresholds, and integrated stress | `sensitivityCurve` |
| Headroom grid | `sensitivityGrid` |
| Controlled exporter ranking | `rankSuppliers` |
| Separate country allocation bounds | `countryEnvelopes` |
| Observed turnover and volume change intensity | `historical` in [app.js](../dist/app.js) |
| Map, circular network, and matrix | `renderNetwork`, `renderMatrix`, and `matrixData` |
| Country and flow exports | `countryCSV`, `flowCSV`, and `exportJSON` |

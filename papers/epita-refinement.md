# Research proposal: combining MPC and RL for energy communities providing French FCR

## Summary

The proposal follows five steps: **make a commitment the day before delivery → respond to changes in grid frequency → measure delivery → restore the equipment’s ability to respond → calculate payments and charges**. OEL already provides tools for scenarios, batteries, solar generation, demand, market data, reserve planning under uncertainty, delivery simulation, and settlement. Combining participants into a community and building the proposed MPC–RL controller are still to be done.

The proposed role for RL is to choose **how much estimated reserve capacity to hold back**, based on the community’s expected condition. The main comparison is MPC that always holds back the same percentage.

Here, **FCR** means Frequency Containment Reserve: capacity that responds automatically to changes in grid frequency. **MPC** means Model Predictive Control: it uses a model and forecasts to plan equipment operation while respecting specified limits. **RL** means reinforcement learning: a method that learns decisions from their outcomes. **D-1** means the day before delivery. **Self-consumption** means using locally generated electricity within the community. **Robust MPC** plans for a specified range of uncertainty. A **margin** is the capacity held back to allow for that uncertainty; a **baseline method** is a method used for comparison. **PV** means solar photovoltaic generation. **Settlement** is the calculation of payments and charges after delivery. [^original-proposal]

The main research question should be:

> **Can RL choose how much FCR capacity to hold back for each four-hour period, so that a community earns more at the same measured rate of delivery failures as MPC using a fixed percentage? MPC would still check what is feasible, divide the commitment among participants, keep enough capacity available for the frequency response, and manage recovery and participant needs.**

The proposal should follow the French FCR arrangements described in the report as of **19 October 2026**. RTE buys FCR through the cross-border FCR Cooperation on D-1. There are six four-hour products per day. Offers must provide the same capacity in both directions and meet the 1 MW market minimum. Bids close before 08:00 on D-1, and results are available at 08:30. Accepted capacity is paid at the auction’s marginal price. Delivery responds automatically to changes in Continental Europe’s grid frequency. RTE values the energy delivered or absorbed at the spot price in 15-minute intervals. ([RTE: frequency ancillary services](https://services-rte.fr/fr/decouvrez-nos-offres-de-services/fournir-des-services-systeme-frequence.html); [RTE: rules effective 1 January 2026](https://www.services-rte.com/en/news/new-versions-of-the-market-rules.html))

The main recommendations are:

| Open decision | Recommended choice |
|---|---|
| **Related research / contribution** | Previous papers already combine many of these ideas. Focus on **RL choosing how much reserve capacity to hold back before the day-ahead bid, with MPC accounting for each participant’s limits**. Test delivery, recovery, and payments on new scenarios, and compare methods at the same measured failure rate. |
| **French FCR rules** | Base the experiment on **RM-4-SERVICES SYSTEME FREQUENCE-V02-20260101**, then check for changes before the December 2026 visit. Include the six four-hour products, equal capacity in both directions, 1 MW minimum offer, 08:00 D-1 deadline, 08:30 results, automatic frequency response, certification requirements, marginal-price payment for capacity, and 15-minute energy payments. ([RTE: frequency ancillary services](https://services-rte.fr/fr/decouvrez-nos-offres-de-services/fournir-des-services-systeme-frequence.html); [RTE: rules effective 1 January 2026](https://www.services-rte.com/en/news/new-versions-of-the-market-rules.html)) |
| **What RL learns** | Start by letting RL choose **one percentage of estimated FCR capacity to hold back for each four-hour period**, within predefined limits. Keep fast frequency response under the local controller. Also compare against a statistical method that changes the percentage with expected conditions. This tests whether RL adds anything beyond adapting to those conditions. |
| **Community and aggregator roles** | Treat the community as **one group of resources pooled by a certified reserve provider**. The provider makes the market offer. This separates the community’s legal role and size from the FCR market’s 1 MW minimum bid. ([RTE: frequency ancillary services](https://services-rte.fr/fr/decouvrez-nos-offres-de-services/fournir-des-services-systeme-frequence.html); [French collective self-consumption order](https://www.legifrance.gouv.fr/loda/id/JORFTEXT000039417566/2026-02-16)) |
| **Experimental design** | Compare self-consumption only; MPC with a fixed capacity reduction; MPC with a statistically chosen reduction; MPC with an RL-chosen reduction; and MPC with perfect future knowledge as a hindsight benchmark. Also test no extra reduction to expose forecast risk. Test centralized MPC on small cases if studying the cost of local control. Use the same scenarios and plot **value against measured delivery-failure rate**. |
| **Available data** | Use **historical data where available and clearly labeled simulated data for the gaps**. Real FCR auction prices/results, day-ahead prices, French consumption/community statistics, and weather/PV data are available. The reviewed public sources do not provide clear records of individual providers’ delivery failures or individual French resources’ FCR response. Calculate activation from reliable, frequent measurements of Continental Europe’s grid frequency if available. Otherwise simulate it and label it as simulated. ([FCR Cooperation Data Center](https://www.regelleistung.net/apps/datacenter/tenders/?productTypes=PRL); [ENTSO-E Transparency Platform](https://transparency.entsoe.eu/); [Enedis: active collective self-consumption operations](https://opendata.enedis.fr/datasets/autoconsommation-collective-maille-enedis); [JRC PVGIS: hourly radiation and PV](https://joint-research-centre.ec.europa.eu/photovoltaic-geographical-information-system-pvgis/using-pvgis-5/pvgis-5-tools/hourly-radiation_en?prefLang=bg)) |

Two points are essential to the experiment.

First, **FCR responds automatically to grid frequency**. It does not follow an RTE dispatch instruction in the same way as aFRR or mFRR, which are other balancing services. The fast response should be represented by a local controller that is certified, or modeled against certification requirements. MPC and RL should plan the spare power and energy capacity, divide the work among participants, and manage recovery. ([RTE: frequency ancillary services](https://services-rte.fr/fr/decouvrez-nos-offres-de-services/fournir-des-services-systeme-frequence.html))

Second, the FCR decision must use **only information available by 08:00 on D-1**. The controller cannot use the auction price that will be announced later, future grid frequency, future equipment outages, or later energy-market information. Actual prices can be used afterwards to calculate payments. Before bidding, use forecasts or possible price scenarios. Otherwise the experiment would measure performance with hindsight rather than performance that could have been achieved at the time. ([RTE: frequency ancillary services](https://services-rte.fr/fr/decouvrez-nos-offres-de-services/fournir-des-services-systeme-frequence.html))


## Related research and the proposed contribution

The literature review correctly recognizes that combining MPC and RL for energy is not new. Nor is pooling electricity users and producers to provide grid services. Several papers already cover much of the proposed approach. [^original-proposal]

**Closest prior work.**

| Work | What is already covered | Remaining gap relative to the proposed paper |
|---|---|---|
| **Iria & Soares, Applied Energy, 2019, “Real-time provision of multiple electricity market products by an aggregator of prosumers”** | MPC at several control levels, an aggregator, and different electricity users and producers delivering energy and reserve services. This is the closest comparison for coordinating different resources with MPC to deliver market products. ([Iria & Soares](https://www.sciencedirect.com/science/article/pii/S0306261919314795)) | The reported market service is secondary reserve rather than the current French FCR contract; it does not learn how much reserve capacity to hold back as conditions change. |
| **Engels, Claessens & Deconinck, IEEE Transactions on Smart Grid, 2019** | Joint self-consumption and primary-frequency control for a battery; probability limits on constraint violations, approximated with robust optimization, balance reserve capacity against the risk of exceeding equipment limits; evaluated using real frequency measurements. ([Engels et al.](https://arxiv.org/abs/1710.08331)) | Single battery rather than a varied community; no distributed allocation; no RL; no French D-1 four-hour market contract; no learned capacity reduction that changes with conditions. This is the closest conceptual predecessor to the proposed **trade-off between delivery reliability and value**. |
| **Thrän et al., IEEE Transactions on Power Systems, 2025** | Combines electric vehicles (EVs) into a fleet, forecasts its power and energy limits, and plans **day-ahead reserves** with two-stage MPC. It uses uncertainty scenarios and CVaR, a measure focused on unusually bad outcomes. It also studies how aggregation size changes predictability and economics using 1.2 million EV charging records. ([Thrän et al.](https://arxiv.org/abs/2406.07454)) | The flexible population is an EV fleet rather than a varied self-consumption community; uncertainty is handled with stochastic optimization/CVaR rather than a learned rule for choosing the capacity reduction; internal community value and French FCR settlement are not the paper's focus. |
| **Hajialigol et al., Energy and Buildings, 2026** | A hierarchical **RL–MPC building-cluster architecture**: local predictive building control combined with shared-resource coordination using the Soft Actor-Critic (SAC) RL algorithm, evaluated for self-consumption, cost, peaks and thermal resilience. ([Hajialigol et al.](https://www.sciencedirect.com/science/article/pii/S0378778825016093)) | No D-1 ancillary-service contract, FCR prequalification/delivery logic, external commitment that accounts for delivery risk, or simulation of payments and charges. It is the closest recent energy paper to the proposed architectural label “hierarchical MPC–RL community.” |
| **Crowley, Kazempour & Mitridati, Applied Energy, 2025** | Explicitly asks how an energy community can provide grid services, with a community manager, distributed prosumers, rules that make participation worthwhile, keep payments balanced, and divide benefits among members. ([Crowley et al.](https://arxiv.org/abs/2309.05363)) | The service limits demand for the distribution system operator (DSO). It links pricing decisions to participant responses, rather than controlling FCR with MPC–RL. It is a useful reference for comparing benefits to community members with the demands of a grid service. |

These papers make a broad claim about combining existing methods too weak. Iria and Soares coordinate different resources with MPC. Engels et al. combine self-consumption and primary-frequency control while limiting the probability of violating equipment constraints. Thrän et al. plan day-ahead reserves under uncertainty. Hajialigol et al. combine RL and MPC across buildings. Crowley et al. study how an energy community can provide grid services while accounting for its members’ interests. ([Iria & Soares](https://www.sciencedirect.com/science/article/pii/S0306261919314795); [Engels et al.](https://arxiv.org/abs/1710.08331); [Thrän et al.](https://arxiv.org/abs/2406.07454); [Hajialigol et al.](https://www.sciencedirect.com/science/article/pii/S0378778825016093); [Crowley et al.](https://arxiv.org/abs/2309.05363))

**Suggested contribution statement.**

> *We test whether RL can choose how much estimated FCR capacity a community should hold back before making its day-ahead commitment. The aim is to improve value compared with MPC using a fixed reduction, while respecting the physical limits represented in the model. We simulate previously unseen frequency changes, delivery by each participant, recovery, and payments under French rules. We compare RL with both a fixed reduction and a reduction chosen by a statistical model, at the same measured rate of delivery failures.*

This gives the study four specific features to test: exactly what RL chooses; a decision made at the real market deadline; a community whose participants have different equipment and limits; and an evaluation that follows the commitment through delivery, recovery, and payment. It avoids claiming to be the first study to combine MPC and RL in an energy community.

Describe distributed MPC–RL as the method. The contribution must come from what the experiment tests and shows. CommonPower already provides tools for modeling and comparing MPC, RL with safety checks, and control by multiple agents. OEL should therefore be explained through the experiment it supports, rather than a claim that reusable control tools do not exist. ([CommonPower](https://arxiv.org/abs/2406.03231))

**Main comparison.** Measure the difference in value at the same delivery-failure limit:

$$
\Delta V(\varepsilon)
=
V_{\text{learned-margin}}(\varepsilon)
-
V_{\text{fixed-margin}}(\varepsilon),
$$

Here, $V(\varepsilon)$ is net value on data kept out of training and tuning, subject to a measured delivery-failure rate no greater than $\varepsilon$. Accepted or delivered FCR capacity can be compared in the same way. Use **1% of four-hour periods with a modeled delivery failure** as the main research target, chosen before testing. Also show results at 0.5%, 1%, 2%, and 5%. These are research targets, not RTE contractual limits.

Also measure what the community gives up by reserving capacity for FCR:

$$
OC_{\mathrm{FCR}}
=
V_{\text{self-consumption only}}
-
V_{\text{internal community operation while reserving FCR}}.
$$

This checks whether FCR revenue comes at the expense of using local generation, limiting peak demand, or meeting participant needs.

**Data needed.** Use historical French or European FCR auction prices and results, French day-ahead electricity prices, and demand and solar scenarios based on French data. Frequency changes should be measured or clearly labeled as simulated. RTE directs providers to the FCR Cooperation platform for auction results. ENTSO-E provides market and contracted-reserve data. Enedis provides collective self-consumption statistics and consumption profiles. ([RTE: frequency ancillary services](https://services-rte.fr/fr/decouvrez-nos-offres-de-services/fournir-des-services-systeme-frequence.html); [FCR Cooperation Data Center](https://www.regelleistung.net/apps/datacenter/tenders/?productTypes=PRL); [ENTSO-E Transparency Platform](https://transparency.entsoe.eu/); [Enedis: active collective self-consumption operations](https://opendata.enedis.fr/datasets/autoconsommation-collective-maille-enedis); [Enedis: profile coefficients](https://opendata.enedis.fr/datasets/coefficients-des-profils))

**Main risk and response.** A reviewer may see only a combination of existing ideas. Keep the paper focused on one number learned by RL, one market product, and one main comparison. If the statistical method performs almost as well as RL, report that result. It would suggest that changing the reduction with conditions explains most of the gain. Design the experiment to test this possibility.


## French FCR rules, certification, and payments

The report uses the French frequency-service rules that took effect on 1 January 2026, including **RM-4-SERVICES SYSTEME FREQUENCE-V02-20260101**. RTE states that these replaced the previous versions. Save a copy and its file hash so the experiment records exactly which rules it uses. Check for changes before the planned December 2026 visit and before finalizing the paper. ([RTE: rules effective 1 January 2026](https://www.services-rte.com/en/news/new-versions-of-the-market-rules.html))

Represent the FCR product as follows.

| Element | French FCR requirements | What OEL must represent |
|---|---|---|
| **Procurement** | RTE contracts primary reserve through the cross-border **FCR Cooperation on D-1**. ([RTE: frequency ancillary services](https://services-rte.fr/fr/decouvrez-nos-offres-de-services/fournir-des-services-systeme-frequence.html)) | Represent the reserve provider and its market commitment. |
| **Direction** | Offers are **symmetric**: capacity must be available upward and downward. ([RTE: frequency ancillary services](https://services-rte.fr/fr/decouvrez-nos-offres-de-services/fournir-des-services-systeme-frequence.html)) | The offered $R_b$ must be achievable by the community in both directions while respecting each participant’s power and energy limits; if more capacity is available in one direction, limit the offer to the amount available in both directions. |
| **Product duration** | Six products per day: 00–04, 04–08, 08–12, 12–16, 16–20 and 20–24. ([RTE: frequency ancillary services](https://services-rte.fr/fr/decouvrez-nos-offres-de-services/fournir-des-services-systeme-frequence.html)) | Choose the RL percentage and reserve commitment for each four-hour period. Keep this planning decision separate from the fast response. |
| **Minimum / resolution** | Minimum market offer is **1 MW**; the FCR procurement proposal specifies 1 MW bid resolution. ([RTE: frequency ancillary services](https://services-rte.fr/fr/decouvrez-nos-offres-de-services/fournir-des-services-systeme-frequence.html); [CRE Decision 2025-174](https://www.cre.fr/fileadmin/Documents/Deliberations/2025/250703_2025-174_Reserve_Primaire.pdf)) | Pool a community contributing less than 1 MW with other resources; do not round its capacity up to 1 MW. |
| **Large indivisible bids** | An indivisible offer must be below the current 25 MW threshold. ([RTE: frequency ancillary services](https://services-rte.fr/fr/decouvrez-nos-offres-de-services/fournir-des-services-systeme-frequence.html)) | Include this rule in the bidding checks, even though the proposed community is much smaller. |
| **Timing** | Capacity bids must be submitted before **08:00 D-1** and results are available at **08:30**. ([RTE: frequency ancillary services](https://services-rte.fr/fr/decouvrez-nos-offres-de-services/fournir-des-services-systeme-frequence.html)) | Use only information available at 08:00. Do not give the bidding controller later prices or frequency changes. |
| **Activation** | Primary reserve is activated **automatically from Continental Europe frequency deviation from 50 Hz**. ([RTE: frequency ancillary services](https://services-rte.fr/fr/decouvrez-nos-offres-de-services/fournir-des-services-systeme-frequence.html)) | Do not feed RTE aFRR/mFRR observations into the simulator as if they were FCR commands. Use frequency-driven activation. |
| **Eligibility / certification** | Frequency services are open to previously certified capacities in mainland France, independently of technology/connection level. A reserve provider must execute a participation agreement, satisfy reliability requirements, obtain an Energy Identification Code (EIC) if needed, connect to RTE’s remote monitoring and control system, have capacity certified under Article 4.G / Annexes 4.A12–4.A13, and declare its set of resources providing reserve. ([RTE: frequency ancillary services](https://services-rte.fr/fr/decouvrez-nos-offres-de-services/fournir-des-services-systeme-frequence.html)) | Describe the work as **simulation against certification requirements**. It does not provide RTE certification. |
| **Resources with limited stored energy** | CRE's approval of the current rule evolution includes a minimum-duration parameter $T_{\text{minLER}}$ for limited-energy FCR resources, currently set to **15 minutes**. ([CRE Decision 2025-266](https://www.cre.fr/fileadmin/Documents/Deliberations/2025/251202_2025-266_Regles_de_marche_et_derogation_produit_specifiques.pdf)) | Implement the rules for limited-energy resources (LER) exactly. Do **not** simplify this into the statement “FCR only has to last 15 minutes”; that is not what the parameter alone establishes. |
| **Payment for capacity** | Accepted FCR capacity is paid at the auction **marginal price**. ([RTE: frequency ancillary services](https://services-rte.fr/fr/decouvrez-nos-offres-de-services/fournir-des-services-systeme-frequence.html)) | Use actual auction results after bidding to calculate payments; do not reveal them to the controller beforehand. |
| **Activated energy** | RTE says activated regulating energy is valued at **spot price at 15-minute intervals**; monthly flows account for regulating energy supplied and energy “saved.” ([RTE: frequency ancillary services](https://services-rte.fr/fr/decouvrez-nos-offres-de-services/fournir-des-services-systeme-frequence.html)) | Simulate the fast response, then add up energy over each 15-minute payment interval. |
| **Delivery failures / payment reductions** | The 2026 regulated capacity price $PFC_{2026}$ is €5.625/MW per quarter-hour and enters RTE formulas for negative reserve balances, abatements and penalties. ([RTE: frequency ancillary services](https://services-rte.fr/fr/decouvrez-nos-offres-de-services/fournir-des-services-systeme-frequence.html)) | Use Chapter 4 payment formulas only when every input can be clearly calculated from the simulation. Otherwise report delivery failures separately and show how different assumed penalties change the results. |

RTE also lists **€119.72/hMW for 2026**. This is compensation for a system-services deficit caused by an adjustment through the balancing mechanism. Do not use it as a general penalty for failing to deliver FCR. ([RTE: frequency ancillary services](https://services-rte.fr/fr/decouvrez-nos-offres-de-services/fournir-des-services-systeme-frequence.html))

**Official sources and supporting research.**

| Source or work | Why it matters | How to use it |
|---|---|---|
| **RTE, “Fournir des services système fréquence”** | Current operational summary of French FCR product, activation, market timing, payments and participation requirements. ([RTE: frequency ancillary services](https://services-rte.fr/fr/decouvrez-nos-offres-de-services/fournir-des-services-systeme-frequence.html)) | Treat as the first source for implementation checks. |
| **RTE RM-4 V02, effective 1 January 2026** | Current binding rule version identified by RTE. ([RTE: rules effective 1 January 2026](https://www.services-rte.com/en/news/new-versions-of-the-market-rules.html)) | Record the exact version used by OEL and implement its formulas and annex tests. |
| **CRE Decision 2025-174** | Regulator approval of the FCR capacity acquisition/exchange proposal used by the Cooperation, including the D-1 product design. ([CRE Decision 2025-174](https://www.cre.fr/fileadmin/Documents/Deliberations/2025/250703_2025-174_Reserve_Primaire.pdf)) | Check against the regulations for gate closure, product size and auction design. |
| **CRE Decision 2025-266 / current rule evolution** | Regulatory approval supporting the 2026 rules and changes including limited-energy-resource treatment. ([CRE Decision 2025-266](https://www.cre.fr/fileadmin/Documents/Deliberations/2025/251202_2025-266_Regles_de_marche_et_derogation_produit_specifiques.pdf)) | Source for the changes in French rules, including treatment of resources with limited energy. |
| **Engels et al., IEEE TSG** | Shows why both available power and stored energy matter when assessing delivery risk. ([Engels et al.](https://arxiv.org/abs/1710.08331)) | Use for the control method; use RTE rules for contractual requirements. |

**Order of decisions.** The simulation must not give the day-ahead controller knowledge of later market outcomes. Use this sequence:

1. At 08:00 on D-1, estimate each community’s available power and energy. Choose the reserve quantities and capacity reductions for all six periods using only information available then.
2. At 08:30, record accepted capacity and auction prices.
3. Make later energy schedules while keeping enough capacity for the accepted FCR commitment. Use only information available at each later decision.
4. During delivery, the local frequency-response controller reacts quickly. MPC manages slower changes, battery charge, comfort, and recovery without changing the accepted commitment.
5. Add up delivered energy over the settlement intervals. Calculate payments and charges separately from the measurements used to assess delivery.

OEL’s transfer of the accepted plan from bidding to delivery is useful here. It prevents the simulation from changing its original bid after seeing the frequency changes it must respond to. [^original-proposal]

**Data needed.** Use the FCR Cooperation platform as the main source of capacity prices and accepted bids. Cross-check against ENTSO-E contracted-reserve data where appropriate. Its XML examples distinguish FCR from other reserve products. Use ENTSO-E day-ahead prices at their original time resolution; do not automatically convert them to hourly data. ([FCR Cooperation Data Center](https://www.regelleistung.net/apps/datacenter/tenders/?productTypes=PRL); [RTE: frequency ancillary services](https://services-rte.fr/fr/decouvrez-nos-offres-de-services/fournir-des-services-systeme-frequence.html); [ENTSO-E: contracted-reserve XML example](https://gitlab.entsoe.eu/transparency/xml-examples/-/blob/8de976072ad70c5621e460a112fa5d2227235d77/Balancing/Amount%20and%20Prices%20Paid%20of%20Balancing%20Reserves%20Under%20Contract%20%5B17.1.B%26C%5D%20-%20XSD4%3A4.xml)) ([ENTSO-E Transparency Platform](https://transparency.entsoe.eu/))

**Main risks and responses.** Rules may change. Other balancing-service data may be mistaken for FCR, and the 15-minute limited-energy rule may be misread. Simulation results may also be mistaken for certification. Save the complete Chapter 4 rule version. Check symmetry, product times, and bid sizes automatically. Keep simulated certification checks separate from actual certification. Label data as historical, calculated from historical data, or simulated.


## What RL should choose

MPC should remain responsible for operating the equipment within the limits in the model. The proposed role for RL is narrower: choose how much of the estimated reserve capacity to hold back before bidding. That choice addresses uncertainty about what the community will actually be able to deliver.

Related papers suggest several ways learning could help MPC.

| Work | What learning changes | Implication for this project |
|---|---|---|
| **Gros & Zanon, IEEE Transactions on Automatic Control, 2020** | Uses RL to adjust nonlinear MPC parameters for economic performance, even when the model does not exactly match the system. ([Gros & Zanon](https://arxiv.org/abs/1904.04152)) | Supports learning selected MPC parameters instead of replacing the optimizer. |
| **Kordabad et al., ACC 2021** | Combines Q-learning with MPC that considers branching uncertainty scenarios. RL adjusts **how far the operating limits are tightened** and changes cost parameters. ([Kordabad et al.](https://arxiv.org/abs/2103.11949)) | This is the closest example of learning how much capacity to hold back. |
| **Locher, Stai & Hug, IEEE Transactions on Smart Grid, 2026** | Adds an RL estimate of future value to battery MPC that must meet future constraints. It improves costs and constraint performance in the reported comparisons. ([Locher, Stai & Hug](https://www.research-collection.ethz.ch/items/66488aac-7a8b-415c-a8c3-16b5b8b3b3af)) | An alternative is to learn the **value of operation beyond MPC’s planning horizon**. Its connection to FCR delivery risk would be less direct. |
| **Arroyo et al., Applied Energy, 2022** | Combines and benchmarks MPC, RL and RL–MPC for constrained building management; pure RL has difficulty with constraints relative to MPC-based schemes. ([Arroyo et al.](https://www.sciencedirect.com/science/article/pii/S0306261921015932)) | Supports keeping an optimizer that explicitly checks operating limits. |
| **Pfrommer et al., L4DC 2022** | Uses MPC with probability limits on constraint violations to check RL actions. ([Pfrommer et al.](https://proceedings.mlr.press/v168/pfrommer22a.html)) | Relevant if RL later proposes equipment actions that MPC checks before use. |

For the two-month study, focus on **choosing the percentage of estimated reserve capacity to hold back**. This directly tests the main research question. Other possibilities—learning the value of later operation, learning the equipment model, correcting a controller’s actions, or dividing work among participants—would make the first study harder to interpret.

Write the choice as:

$$
\delta_b = \pi_\theta(z_b), \qquad \delta_b\in[0,\delta_{\max}],
$$

For each four-hour period $b$, $\delta_b$ is the fraction of estimated capacity held back. The learned decision rule $\pi_\theta$ uses $z_b$, a short summary of forecasts and expected equipment conditions available at the decision time. The choice must stay between zero and the chosen maximum $\delta_{\max}$. It is **not a probability of failure**. MPC can then use the reduced capacity:

$$
\widetilde R_b=(1-\delta_b)\widehat R_b,
$$

Here, $\widehat R_b$ is the estimated capacity available in both directions, calculated from the participants’ equipment and limits. For example, a 20% reduction of an estimated 1 MW leaves 0.8 MW. This is a community contribution that could be pooled by an aggregator; it is below the 1 MW minimum for a standalone market offer. The reduction does not imply a 20% failure risk. The experiment must measure that risk. An implementation could instead tighten power or energy limits directly, but it should explain exactly how the chosen percentage changes the MPC problem.

**Information given to RL, $z_b$.** Keep the input list short. Include the predicted spread of battery charge levels at the start of the period; spare capacity to increase or decrease power; the spread of available energy; expected demand and solar forecast errors; expected equipment availability; energy used in recent frequency responses and recovery; the time of day and season; and forecast market value. Use forecasts, not later observed prices. If MPC already summarizes what participants can do, RL need not receive every participant’s full time series.

**Available choices.** Start with a short list of percentages:

$$
\delta_b\in\{0,\;0.05,\;0.10,\;0.15,\;0.20,\;0.30\}.
$$

Test the same percentages with fixed-margin MPC. Both methods then have the same choices. The difference is that RL can select a different percentage when conditions change.

If this list is too restrictive, later allow any percentage within the chosen limits. Another follow-up test could use separate reductions for **power** and **energy**, $(\delta_b^P,\delta_b^E)$. Equipment outages mainly reduce available power. Sustained frequency changes and uncertain battery charge can exhaust available energy. Begin with one percentage and add complexity only if needed.

**Test whether RL is needed.** If each four-hour decision is independent once its starting conditions are known, simpler methods may be enough. Quantile regression estimates a chosen percentile of possible shortfalls. Conformal calibration adjusts predictions using separate data. A contextual bandit learns which choice works best in the current conditions without modeling its effect on later states. RL is more relevant when today’s choice changes later battery charge, recovery needs, wear, or reserve availability. Explain which of these effects the study captures.

Include this additional comparison:

> **MPC with a statistically chosen reduction:** use $z_b$ to predict a high percentile of possible reserve shortfall or the reduction needed to cover it. Adjust the prediction using validation data, then give the resulting reduction to the same MPC used by the other methods.

Without this comparison, better results than a fixed reduction would show only that adapting to conditions helps. They would not establish that RL is needed.

**Learning objective.** Aim to maximize expected value while limiting the probability of failing to deliver:

$$
\max_\theta\; \mathbb E[V]
\quad
\text{s.t.}\quad
\Pr(\text{non-delivery})\le\varepsilon,
$$

If this is too difficult to solve directly, use a Lagrangian method, which introduces an adjustable penalty for exceeding the limit, or a CVaR-based approximation, which focuses on bad outcomes in the tail of the distribution. These are approximations and must be checked against measured failure rates. Avoid an unexplained reward with a very large failure penalty. Related reserve-planning studies already compare value against risk. ([Thrän et al.](https://arxiv.org/abs/2406.07454); [Engels et al.](https://arxiv.org/abs/1710.08331))

MPC should remain responsible for the operating schedule, reserve quantity, division of work, equipment and comfort limits, and recovery:

$$
\text{baseline} + \text{symmetric reserve quantity}
+\text{participant allocation}
+\text{power/SOC/comfort constraints}
+\text{recovery}.
$$

RL should not directly control the fast FCR response. That response follows grid frequency. Keeping RL responsible for planning, rather than the sub-minute response, also makes it easier to relate the model to certification requirements. ([RTE: frequency ancillary services](https://services-rte.fr/fr/decouvrez-nos-offres-de-services/fournir-des-services-systeme-frequence.html))

**Data needed.** Training needs many combinations of forecast errors, battery charge levels, equipment availability, and frequency histories. These can be simulated. Test on separate market, weather, and demand periods, with measured frequency where available. Actual prices determine economic outcomes after delivery. They can influence earlier decisions only through information available at that time. ([FCR Cooperation Data Center](https://www.regelleistung.net/apps/datacenter/tenders/?productTypes=PRL); [ENTSO-E Transparency Platform](https://transparency.entsoe.eu/))

**Main risks and responses.** RL may add little beyond a simpler statistical predictor. Compare both and test whether effects on later periods matter. Train in OEL simulation, not by experimenting on operating equipment. Repeated MPC calculations may also be expensive. Calculate and reuse outcomes for the small list of allowed percentages, use the same scenarios, and train a small decision or value model on those saved transitions. Then test the complete controller in simulation.


## How communities connect to an aggregator, and how large the study should be

French **autoconsommation collective (ACC)** means collective self-consumption. Organizing an ACC operation and participating in FCR are separate legal and operational roles, even when they are connected in the study.

Participants in French collective self-consumption are linked through a legal entity. For an extended operation, the normal maximum distance between the furthest participants is 2 km. The mainland generation limit was raised to **5 MW**. The order allows larger distances in qualifying rural or peri-urban cases. These rules govern the self-consumption operation. They do not automatically make it an RTE-certified reserve provider. ([French collective self-consumption order](https://www.legifrance.gouv.fr/loda/id/JORFTEXT000039417566/2026-02-16))

FCR participation requires a **Responsable de Réserve**, the party responsible for providing the reserve service to RTE. It must declare its participating resources and meet certification and remote-monitoring/control requirements. The market offer must be at least 1 MW. RTE’s planned market arrangements also allow multiple underlying entities to be combined into mixed reserve entities. The model should therefore include an aggregator above the individual community resources. ([RTE: frequency ancillary services](https://services-rte.fr/fr/decouvrez-nos-offres-de-services/fournir-des-services-systeme-frequence.html)) ([RTE: market mechanisms and developments](https://www.services-rte.com/fr/decouvrez-nos-offres-de-service/panorama-des-mecanismes-de-marche-geres-par-rte.html))

Use the following arrangement:

```mermaid
flowchart LR
    subgraph ACC["Collective self-consumption operation"]
        H["Residential sites"]
        C["Commercial / public sites"]
        B["Individual and shared battery storage"]
        LC["Local MPC + fast FCR response"]
        CC["Community coordinator"]
        H --> LC
        C --> LC
        B --> LC
        LC -->|"available capacity / equipment condition"| CC
        CC -->|"reserve capability"| LC
    end

    OTHER["Other certified resources\nor other communities"]
    RR["Certified Responsable de Réserve\nshared MPC + RL capacity reduction"]
    FCR["FCR Cooperation\nD-1 capacity auction"]
    RTE["RTE\ntelemetry, metering, settlement"]
    FREQ["Continental Europe\nfrequency"]
    BRP["Energy market /\nbalance-responsibility layer"]
    GRID["Public distribution /\ntransmission system"]

    CC -->|"community capacity limits"| RR
    OTHER -->|"additional reserve"| RR
    RR -->|"symmetric 4 h bids"| FCR
    FCR -->|"acceptance + clearing result"| RR
    RR -->|"accepted reserve allocation"| CC
    FREQ -->|"automatic activation"| LC
    LC -->|"physical response"| GRID
    GRID -->|"metered delivery"| RTE
    RR <-->|"programs / settlement"| RTE
    RR <-->|"energy schedule"| BRP
```

As in Figure 1 of the original proposal, the diagram separates electricity flows from control and market messages. The fast FCR response is triggered by grid frequency, rather than an activation message from the aggregator. [^original-proposal] ([RTE: frequency ancillary services](https://services-rte.fr/fr/decouvrez-nos-offres-de-services/fournir-des-services-systeme-frequence.html))

**Closest prior work.**

| Work | What the control arrangement shows | Remaining gap |
|---|---|---|
| **Iria & Soares, Applied Energy, 2019** | An aggregator coordinates different electricity users and producers through several control levels. ([Iria & Soares](https://www.sciencedirect.com/science/article/pii/S0306261919314795)) | No RL-chosen capacity reduction and not current French FCR. |
| **Bay et al., Applied Energy, 2022** | Local MPC controllers exchange limited information to make different buildings meet a combined grid target while maintaining comfort. ([Bay et al.](https://research-hub.nlr.gov/en/publications/distributed-model-predictive-control-for-coordinated-grid-interac-2/)) | Follows a grid target; does not model a paid day-ahead reserve commitment and settlement. |
| **Crowley et al., Applied Energy, 2025** | Connects the community manager to a grid service and accounts for participants’ financial interests. ([Crowley et al.](https://arxiv.org/abs/2309.05363)) | No FCR fast response or MPC–RL. |
| **Thrän et al., IEEE TPWRS, 2025** | Combining devices can improve predictability. Combined power and energy limits let the controller plan reserves without forecasting each device separately. ([Thrän et al.](https://arxiv.org/abs/2406.07454)) | Studies an EV fleet rather than benefits within a mixed energy community. |
| **RTE market-evolution framework** | Plans to combine several underlying entities into one reserve entity. ([RTE: market mechanisms and developments](https://www.services-rte.com/fr/decouvrez-nos-offres-de-service/panorama-des-mecanismes-de-marche-geres-par-rte.html)) | Describes regulatory arrangements. The simulation must represent them without claiming that its model meets all contractual requirements. |

**Community sizes.** The proposal does not specify participant numbers or the mix of local equipment. Do not present assumed sizes as typical French communities. Enedis publishes quarterly counts of active ACC operations, generation capacity, and participants. The proposed size targets are: ([Enedis: active collective self-consumption operations](https://opendata.enedis.fr/datasets/autoconsommation-collective-maille-enedis))

- a **small** case around the current median ACC size,
- a **primary** case around the 75th percentile,
- a **large** case around the 95th percentile.

Calculate these percentiles from suitable data before fixing the experiment. The available data must describe individual operation sizes to support this calculation; national totals alone are not enough.

Until that calibration is possible, use **20, 50, and 100 participants**, with 50 as the main case. These are provisional study sizes, not estimates of the French average. Include households, small businesses, and public buildings so the tests examine whether the controller works for different community compositions.

For a first paper completed in two months, limit the equipment to:

**Demand that cannot be shifted, solar PV, and batteries at participant sites; optionally one shared battery and one slower flexible demand type, such as heating, ventilation, and air conditioning (HVAC).**

Batteries should provide the fast frequency response. HVAC can help adjust normal demand and restore reserve capacity after a response. Do not describe HVAC as FCR-certified unless its behavior and certification requirements are explicitly represented.

In a separate simulated test, create communities able to provide about **0.25, 0.5, and 1 MW in both directions**. Let the reserve provider combine $K$ communities or other resources until it can make an offer of at least 1 MW. This separates two questions:

$$
\text{Can one community expose dependable flexibility?}
$$

from

$$
\text{Can the reserve provider form a valid FCR market offer?}
$$

This also tests whether combining more varied resources reduces the capacity reduction needed to meet a chosen failure-rate limit. Thrän et al. provide a related example of studying how fleet size affects predictability. ([Thrän et al.](https://arxiv.org/abs/2406.07454))

**Local and shared control.** Each local controller should send a short forecast of what it can deliver, rather than all household measurements and forecasts. For example:

$$
\mathcal F_i =
\left(
P^{\uparrow}_{i,t},
P^{\downarrow}_{i,t},
E^{\uparrow}_{i,t},
E^{\downarrow}_{i,t},
q_i
\right),
$$

The power and energy terms describe how much participant $i$ can increase or decrease delivery at time $t$. The term $q_i$ describes uncertainty and availability. The community coordinator or reserve provider combines these limits, assigns each participant a share of the reserve, and sends back operating targets. This keeps local decisions local and is more practical for the two-month study than training several interacting RL agents. ([Thrän et al.](https://arxiv.org/abs/2406.07454); [Bay et al.](https://research-hub.nlr.gov/en/publications/distributed-model-predictive-control-for-coordinated-grid-interac-2/))

**Data needed.** Use Enedis data to inform participant numbers, generation capacity, and demand profiles. Its experimental artificial load curves can help create simulated participants. Use location-specific PVGIS data for solar generation. Battery ownership, equipment ratings, HVAC ownership, and availability still need explicit assumptions unless private or stakeholder data are obtained. ([Enedis: active collective self-consumption operations](https://opendata.enedis.fr/datasets/autoconsommation-collective-maille-enedis); [Enedis: profile coefficients](https://opendata.enedis.fr/datasets/coefficients-des-profils); [Enedis: half-hour consumption aggregates](https://opendata.enedis.fr/datasets/conso-inf36/); [Enedis: experimental fictitious load curves](https://opendata.enedis.fr/datasets/courbes-de-charges-fictives-caracteristiques/)) ([JRC PVGIS: hourly radiation and PV](https://joint-research-centre.ec.europa.eu/photovoltaic-geographical-information-system-pvgis/using-pvgis-5/pvgis-5-tools/hourly-radiation_en?prefLang=bg); [JRC PVGIS API](https://joint-research-centre.ec.europa.eu/photovoltaic-geographical-information-system-pvgis/using-pvgis-5/api-non-interactive-service_en?prefLang=hu))

**Main risks and responses.** Keep the community and reserve provider as separate entities in the model. Pool small communities through the provider instead of forcing each to bid 1 MW. Share summaries of available capacity rather than household histories. Keep the first equipment model small; add electric vehicles, water heating, or other cooling equipment only if a concrete study case needs them.


## Comparisons, measurements, and statistical analysis

The proposal already compares self-consumption only, MPC with a fixed reduction, MPC assisted by learning, and optionally MPC with perfect knowledge of future conditions. Add **MPC with a reduction chosen by a statistical method without RL**. This is needed to test whether RL adds value beyond adjusting the reduction to current conditions. [^original-proposal]

Use the same scenarios and operating limits across methods. Arroyo et al. compare MPC, RL, and their combination on the same building task. CommonPower provides shared comparison tools. Bay et al. examine total grid response and local goals. Thrän et al. examine reserve earnings and severe outcomes. Locher et al. compare MPC–RL with MPC and other RL methods while checking constraint violations. ([Arroyo et al.](https://www.sciencedirect.com/science/article/pii/S0306261921015932); [CommonPower](https://arxiv.org/abs/2406.03231); [Bay et al.](https://research-hub.nlr.gov/en/publications/distributed-model-predictive-control-for-coordinated-grid-interac-2/); [Thrän et al.](https://arxiv.org/abs/2406.07454); [Locher, Stai & Hug](https://www.research-collection.ethz.ch/items/66488aac-7a8b-415c-a8c3-16b5b8b3b3af))

**Methods to compare.**

| ID | Controller | Why include it | Core or optional |
|---|---|---|---|
| **SC** | Self-consumption-only local/community MPC, no FCR reservation | Shows how the community would operate without FCR, so the cost of reserving capacity can be measured. | Core |
| **NOM** | FCR MPC with zero additional capacity reduction for uncertainty | Shows the delivery risk of trusting forecasts without an extra reduction; not expected to be safe | Diagnostic |
| **FIX** | Robust MPC with one fixed capacity reduction $\delta$; test each percentage in the list available to RL | **Main comparison**; shows value and failure rates for fixed reductions | Core |
| **STAT** | A statistical model based on quantiles or conformal calibration chooses $\delta_b$, with the same MPC as the other methods | Tests whether changing the percentage with conditions explains the gain | Core |
| **RL** | RL chooses the percentage from expected conditions: $\delta_b=\pi_\theta(z_b)$, with the same MPC as the other methods | Proposed method | Core |
| **PI** | MPC given the future demand, equipment disturbances, and activation in advance | Hindsight benchmark for the best achievable result under the model; cannot be deployed with future knowledge | Core if computationally inexpensive |
| **CENT** | Fully centralized robust MPC on a small subset | Measures the effect of splitting control among local controllers, if the paper makes a claim about that effect | Optional |
| **PURE-RL** | RL directly choosing equipment actions | Only useful if inexpensive and well safeguarded; not needed to answer the primary hypothesis | Optional |

FIX, STAT, and RL must use the **same MPC problem and the same allowed percentages**. The comparison then isolates how the percentage is chosen: fixed in advance, predicted from conditions by a statistical method, or learned from decisions and their later effects.

**Main result: value at different failure rates.** For each method, plot:

$$
\bigl(
\widehat p_{\mathrm{ND}}(\delta),
\quad
\overline V(\delta)
\bigr),
$$

Here, $\widehat p_{\mathrm{ND}}$ is the measured fraction of test periods with a delivery failure, and $V$ is net value calculated from actual test outcomes. Plot the best value achieved at each failure-rate limit. This curve is often called a **reliability–value frontier**. The main number to report is:

$$
\Delta V(1\%)
=
V_{\mathrm{RL}}(p_{\mathrm{ND}}\le1\%)
-
V_{\mathrm{FIX}}(p_{\mathrm{ND}}\le1\%).
$$

The 1% limit is a research choice. It is not an RTE contractual tolerance.

Also measure the size of delivery errors, even if the exact contractual pass/fail rule cannot be implemented:

$$
e^{P}_{b}
=
\max_{t\in b}
\frac{|P^{\mathrm{del}}_t-P^{\mathrm{req}}_t|}
     {\max(R_b,\epsilon)}
$$

and

$$
e^{E}_{b}
=
\frac{
\sum_{t\in b}
|P^{\mathrm{del}}_t-P^{\mathrm{req}}_t|\Delta t
}
{R_bT_b}.
$$

In these formulas, $P^{\mathrm{del}}_t$ is delivered power and $P^{\mathrm{req}}_t$ is requested power. $R_b$ is the reserve commitment, $T_b$ is the period length, and $\Delta t$ is the simulation time step. The small positive $\epsilon$ prevents division by zero in the first formula. The first measure is the largest relative power error. The second adds up absolute errors over the period and divides by committed capacity times period length; as written, it requires a positive $R_b$.

If the current Chapter 4 test and tolerance have been implemented exactly, report whether the simulation passes that test. Passing in simulation does not mean the equipment has been certified by RTE. ([RTE: frequency ancillary services](https://services-rte.fr/fr/decouvrez-nos-offres-de-services/fournir-des-services-systeme-frequence.html))

**Measurements to report.**

| Dimension | Primary metrics | Secondary diagnostics |
|---|---|---|
| **Reliability** | Fraction of four-hour periods with delivery failures; undelivered energy relative to committed capacity and period length; largest delivery error relative to committed capacity; accepted-versus-delivered MW | Percentiles of the worst outcomes, duration of shortfall, modeled certification-test pass rate |
| **Economic** | FCR capacity revenue; payment or charge for energy delivered or absorbed; total net value; $\Delta V(\varepsilon)$; community FCR opportunity cost | Revenue/MW, estimate of equipment wear, simulated payment reductions and penalties |
| **Community** | Self-consumption ratio; grid-energy cost; peak import; failures to meet participant needs | Self-sufficiency, energy charged and discharged by each participant’s battery, how reserve benefits and costs are divided |
| **Recovery** | Time to restore target battery charge and spare capacity; next-period reserve availability | Peak demand during recovery and energy needed for recovery |
| **Method** | Cases where MPC finds no feasible plan; median and 95th-percentile calculation time; controller failures | Data exchanged, calculation iterations, and training data required |
| **Performance on new cases** | Performance on unseen community compositions and unavailability levels | Difference between predicted and measured risk or required reduction |

Keep fairness as a secondary question unless the paper explicitly studies it. Report how reserve energy, battery use, and financial benefit are spread among participants. Crowley et al. can support a later study of how to divide benefits and costs. ([Crowley et al.](https://arxiv.org/abs/2309.05363))

**Suggested sample sizes for the two-month study.**

- **Training:** simulated runs only, with enough runs to cover seasons, different battery charge conditions, past frequency responses and equipment availability. Because there are few allowed percentages, calculate and reuse their outcomes instead of repeating the same MPC calculations during training.
- **Validation:** at least **180 days × 3 separately generated communities**, used to select fixed percentages, fit STAT, tune RL, and choose settings for the 1% failure-rate target before testing.
- **Main test:** **365 consecutive unseen days × 5 independently generated community populations**. At six FCR blocks/day, this produces 10,950 four-hour outcomes per method, but the analysis must account for periods sharing the same day or frequency history.
- **Variation between training runs:** minimum **5 training runs with different random seeds**, preferably 10 if training is inexpensive. Report every run, not just the best one.
- **Stress test:** 90 test days selected across seasons × three forecast-error levels × three participant-unavailability levels × five populations = **4,050 controller-days per method**.
- For claims about extremely rare failure probabilities below roughly 0.5%, extend the separate test period to two or more years or report confidence bounds rather than extrapolating from too few independent days.

Use **the same random scenarios for every method**: the same actual demand and solar generation, forecast errors, frequency changes, equipment failures, and starting conditions.

Treat days as the main units for statistical analysis, or account for four-hour periods being grouped within days. Measurements a few seconds or minutes apart are related. Treating them as independent would make uncertainty look too small and produce misleadingly small $p$-values.

Estimate uncertainty in $\Delta V(\varepsilon)$ by repeatedly resampling both calendar days and simulated community identities, keeping the methods paired on the same cases. Use 10,000 repetitions. This is a **paired two-way cluster bootstrap**. Also report a binomial/Wilson confidence interval for the failure rate, but do not rely on it alone: the six periods in a day are not independent. As a secondary check, compare daily net values with a paired permutation test or Wilcoxon signed-rank test. If testing several secondary results, apply Holm’s correction to limit false positives. Keep the confidence interval for the main value difference as the central result.

The evaluation should follow this sequence and use only information available at each decision:

```mermaid
flowchart TD
    A["Official historical inputs\nFCR prices, DA prices, French profiles, weather"]
    B["Synthetic community populations\nassets, availability, forecast errors"]
    C["Use only information available by\n08:00 D-1 for FCR commitment"]

    A --> C
    B --> C

    C --> T["Training set"]
    C --> V["Validation set"]
    C --> H["Held-out test set"]

    T --> RL["Train RL to choose the reduction"]
    V --> FIX["Test fixed capacity reductions"]
    V --> STAT["Fit the statistical reduction model"]
    V --> FREEZE["Fix controller settings + measurements"]

    RL --> FREEZE
    FIX --> FREEZE
    STAT --> FREEZE

    FREEZE --> H

    H --> SC["Self-consumption"]
    H --> RMPC["Fixed-margin MPC"]
    H --> SMPC["Statistical-margin MPC"]
    H --> HMPC["Learned-margin MPC"]
    H --> ORACLE["Perfect-future-knowledge benchmark"]

    SC --> REPLAY["Same unseen activation,\nfailures and delivery simulation"]
    RMPC --> REPLAY
    SMPC --> REPLAY
    HMPC --> REPLAY
    ORACLE --> REPLAY

    REPLAY --> SETTLE["Recovery + settlement"]
    SETTLE --> EVAL["Reliability, value,\ncommunity and computation metrics"]
    EVAL --> BOOT["Paired clustered bootstrap"]
    BOOT --> FRONTIER["Value at different failure rates\nand analysis of delivery failures"]
```

**Time steps.** Plan community operation every 15 minutes or more often. Simulate the fast frequency response at about **1–5-second intervals**. Add up energy for settlement every 15 minutes. These are proposed simulation settings, not claims about RTE’s required measurement frequency. A model updated only every 15 minutes cannot represent the fast FCR response.

**Data needed.** Give all methods the same market outcomes, demand and solar generation, forecasts, frequency data, equipment availability, and payment assumptions. No method should receive better forecasts or later information. Use OEL’s records of decision times and accepted commitments as part of the experiment’s checks. [^original-proposal]

**Main risks and responses.** Avoid treating related observations as independent, tuning on test data, giving one method more tuning effort, or drawing strong conclusions from very few failures. Choose settings on validation data, resample by day, use identical scenarios, and report every RL training run. A few hundred days cannot support a precise claim about a 0.1% reliability difference. Start stress tests with forecast errors and equipment unavailability. Adding communication failures, network changes, cyberattacks, EV uncertainty, and extreme weather all at once would make the study too broad.


## Available French data and how to fill the gaps with simulation

**Market prices and auction outcomes can largely come from historical records. Equipment-level FCR delivery cannot be reconstructed entirely from the public French sources reviewed.** Use a mixture of historical and simulated data, and record which is which.

The proposal already separates market data, frequency response and delivery simulation, payments, and data sources. Make that separation explicit in the following table. [^original-proposal]

| Data needed | Best source | What it provides | Recommendation |
|---|---|---|---|
| **FCR D-1 auction demand, results and capacity prices** | FCR Cooperation data platform / Data Center, the platform to which RTE directs reserve providers. ([RTE: frequency ancillary services](https://services-rte.fr/fr/decouvrez-nos-offres-de-services/fournir-des-services-systeme-frequence.html); [FCR Cooperation Data Center](https://www.regelleistung.net/apps/datacenter/tenders/?productTypes=PRL)) | Historical auction information, including the relevant four-hour products. | **Primary source** for historical FCR capacity payments. Store original auction files and consistently formatted records for France. |
| **Contracted FCR volume/price cross-check** | ENTSO-E Transparency Platform contracted-reserve data; current XML examples encode A81 contracted reserve and identify FCR as process A52. ([ENTSO-E: contracted-reserve XML example](https://gitlab.entsoe.eu/transparency/xml-examples/-/blob/8de976072ad70c5621e460a112fa5d2227235d77/Balancing/Amount%20and%20Prices%20Paid%20of%20Balancing%20Reserves%20Under%20Contract%20%5B17.1.B%26C%5D%20-%20XSD4%3A4.xml)) | Official European transparency record; check that field definitions match the auction data before comparing them. | Use to **cross-check** auction data. Keep sources separate if definitions or totals differ. |
| **French day-ahead electricity price** | ENTSO-E Transparency Platform. ([ENTSO-E Transparency Platform](https://transparency.entsoe.eu/)) | Official European market data. OEL already has an A44 French adapter according to the proposal. [^original-proposal] | Keep the original timestamps and time intervals. Use actual prices to calculate outcomes after delivery, and forecasts available at the time for earlier decisions. |
| **French imbalance/balancing context** | RTE imbalance-settlement and balancing datasets; ENTSO-E also provides activated-balancing-energy and imbalance-price objects. ([RTE: imbalance settlement data](https://www.services-rte.com/fr/visualisez-les-donnees-publiees-par-rte/dispositif-responsable-d-equilibre.html); [ENTSO-E: balancing-data XML examples](https://gitlab.entsoe.eu/transparency/xml-examples/-/tree/9da24345f85f3b06ae959121a818163e52fbbae1/Balancing)) | Useful for later cost analysis and studies of aFRR or mFRR. | **Do not treat as FCR activation.** |
| **aFRR/mFRR observations** | RTE Balancing Energy API, already integrated in OEL according to the proposal. [^original-proposal] | Real French balancing context. | Keep these services separate from FCR. They can test OEL’s market-data tools but should not generate FCR response instructions. |
| **FCR activation command** | There is no central command in the RTE formulation: primary reserve responds automatically to frequency. ([RTE: frequency ancillary services](https://services-rte.fr/fr/decouvrez-nos-offres-de-services/fournir-des-services-systeme-frequence.html)) | Therefore a historical “FCR dispatch” series should not be expected to look like aFRR activation. | Calculate the requested fraction of reserve from **frequent Continental Europe frequency measurements and the response rule**. |
| **High-resolution Continental Europe frequency** | No authoritative, easily reusable historical French/RTE dataset was identified in the public sources reviewed. | **Critical gap.** | Obtain a reliable grid-operator or research frequency record sampled often enough, with clear sharing rights. If unavailable, document simulated activation and do not call it a replay of historical activation. |
| **Provider-level FCR failure / non-delivery** | RTE settlement/private reserve-provider information. RTE distinguishes public and participant services and provides formulas/rules but public aggregate datasets are not equivalent to a provider's measured failure record. ([RTE: frequency ancillary services](https://services-rte.fr/fr/decouvrez-nos-offres-de-services/fournir-des-services-systeme-frequence.html)) | **Missing data for checking penalties against actual failures.** | Measure failures in simulation. Apply only Chapter 4 formulas whose inputs can be reproduced. Otherwise show the effect of different assumed penalties separately. |
| **ACC scale and adoption** | Enedis active collective-self-consumption dataset. ([Enedis: active collective self-consumption operations](https://opendata.enedis.fr/datasets/autoconsommation-collective-maille-enedis)) | Quarterly counts of operations, production capacity and participants. | Use to inform small, medium, and large community sizes. |
| **French consumption shape** | Enedis market profiles and aggregated half-hour consumption datasets. ([Enedis: profile coefficients](https://opendata.enedis.fr/datasets/coefficients-des-profils); [Enedis: half-hour consumption aggregates](https://opendata.enedis.fr/datasets/conso-inf36/)) | Quarter-hour profile coefficients and aggregated consumption by customer class/area. | Use to define representative participant types and seasonal test demand. |
| **Synthetic French customer load curves** | Enedis experimental fictitious load-curve datasets. ([Enedis: experimental fictitious load curves](https://opendata.enedis.fr/datasets/courbes-de-charges-fictives-caracteristiques/); [Enedis: experimental fictitious load curves by NAF](https://opendata.enedis.fr/datasets/courbes-de-charges-fictives-naf-caracteristiques)) | Artificial data based on defined French customer-profile categories. | Useful starting data for simulated participants. Keep Enedis’s “experimental” label. |
| **PV production / irradiance** | European Commission JRC PVGIS. ([JRC PVGIS: hourly radiation and PV](https://joint-research-centre.ec.europa.eu/photovoltaic-geographical-information-system-pvgis/using-pvgis-5/pvgis-5-tools/hourly-radiation_en?prefLang=bg); [JRC PVGIS API](https://joint-research-centre.ec.europa.eu/photovoltaic-geographical-information-system-pvgis/using-pvgis-5/api-non-interactive-service_en?prefLang=hu)) | Hourly historical sunlight and solar-generation estimates, typical meteorological years (TMY), and data-access interfaces. | Preferred transparent PV source for French locations. |
| **Weather** | Copernicus/ECMWF ERA5; PVGIS also provides meteorological/PV-oriented series. ERA5 offers hourly reanalysis back to 1940 for relevant products. ([Copernicus ERA5 hourly data](https://cds.climate.copernicus.eu/datasets/reanalysis-era5-single-levels?tab=documentation)) | Long weather history. | Use weather to shape demand and solar training data, and test unusually difficult years. |
| **Battery/asset telemetry** | No public French ACC-level battery telemetry source identified. | Requires assumptions or private data. | Choose equipment ranges from published research or manufacturers and test different values. Do not describe these assumptions as measured French distributions. |

**Capacity auction records and activation records answer different questions.** ENTSO-E contracted-reserve data show how much reserve was bought. RTE’s aFRR and mFRR data describe other balancing services. Neither provides the historical frequency-driven response of an individual FCR resource. ([ENTSO-E: contracted-reserve XML example](https://gitlab.entsoe.eu/transparency/xml-examples/-/blob/8de976072ad70c5621e460a112fa5d2227235d77/Balancing/Amount%20and%20Prices%20Paid%20of%20Balancing%20Reserves%20Under%20Contract%20%5B17.1.B%26C%5D%20-%20XSD4%3A4.xml); [RTE: frequency ancillary services](https://services-rte.fr/fr/decouvrez-nos-offres-de-services/fournir-des-services-systeme-frequence.html))

Calculate the requested response in these steps:

$$
f_t
\longrightarrow
a_t=g_{\mathrm{FCR}}(f_t)
\longrightarrow
P^{\mathrm{req}}_t
=
P^{\mathrm{base}}_t
+
R_b a_t,
$$

The function $g_{\mathrm{FCR}}$ converts grid frequency into the required response under the applicable technical rules. Use those rules for the frequency range with no response, the points where maximum response is reached, and certification behavior. Do not assume a generic response curve. The resulting $a_t$ is calculated activation. Save the original frequency measurements and the version of the calculation used.

**Related examples.**

| Precedent | Relevant lesson |
|---|---|
| **Engels et al.** use real frequency measurements to test primary-frequency-control plus self-consumption, demonstrating that unseen frequency replay is an established way to evaluate limited-energy reserve control. ([Engels et al.](https://arxiv.org/abs/1710.08331)) |
| **Thrän et al.** use 1.2 million real EV charging records to learn combined limits on available power and energy and evaluate day-ahead reserve planning under uncertainty, showing the value of separating measured device behavior from decisions for the whole fleet. ([Thrän et al.](https://arxiv.org/abs/2406.07454)) |
| **Enedis fictitious-load datasets** offer a French-origin synthetic base rather than arbitrary household curves. ([Enedis: experimental fictitious load curves](https://opendata.enedis.fr/datasets/courbes-de-charges-fictives-caracteristiques/)) |
| **PVGIS** supplies reproducible hourly PV/irradiance histories and APIs rather than bespoke solar generation. ([JRC PVGIS: hourly radiation and PV](https://joint-research-centre.ec.europa.eu/photovoltaic-geographical-information-system-pvgis/using-pvgis-5/pvgis-5-tools/hourly-radiation_en?prefLang=bg); [JRC PVGIS API](https://joint-research-centre.ec.europa.eu/photovoltaic-geographical-information-system-pvgis/using-pvgis-5/api-non-interactive-service_en?prefLang=hu)) |
| **ENTSO-E / FCR Cooperation** provide separate market datasets that can be compared to check consistency. ([ENTSO-E Transparency Platform](https://transparency.entsoe.eu/); [FCR Cooperation Data Center](https://www.regelleistung.net/apps/datacenter/tenders/?productTypes=PRL)) |

**How to generate the missing data.**

| Quantity to simulate | Suggested method | Why this method |
|---|---|---|
| **Participant demand** | Start with Enedis customer profiles. Give each participant an annual consumption level. Resample daily deviations from the profiles for similar weather, and vary consumption levels between households. | Preserves French demand patterns over time while making participants different. |
| **Related demand across participants** | Generate shared weather and day-type effects, then individual deviations. A Gaussian copula can model dependence between those deviations. | Avoids the unrealistic assumption that every household error is independent. |
| **PV** | Use PVGIS with varied panel direction, tilt, and capacity. Add forecast errors sampled from historical or validation errors under similar weather. | Keeps generation consistent with weather and records where the data came from. |
| **Load/PV forecast errors** | Advance the forecast date step by step, using only earlier data. Save prediction errors and resample consecutive blocks by season and time of day. | Ensures the controller sees realistic forecast errors that persist over time, without revealing future observations. |
| **Participant unavailability** | Model each device as available or unavailable, with its next state depending on its current state (a two-state Markov model). Add shared outages using a beta-binomial or common-shock model. | Allows outages to last and affect several devices together, rather than assuming every failure is independent. |
| **Community composition** | Choose community size and participant types using Enedis-informed assumptions, then generate a full community before each simulation run. | Lets testing use communities that were not used in training. |
| **Frequency/FCR activation with measured frequency available** | Convert measured Continental Europe frequency with the applicable FCR response function; use complete consecutive periods not used in training for testing. | Strongest physical evidence. |
| **Frequency/FCR activation without sufficient measured data** | For training, resample consecutive blocks from any reliable frequency measurements available. Add labeled stress cases with prolonged response in one direction and extreme frequency changes. | Makes rare stress events explicit instead of assuming a neural generator will reproduce them. |
| **Synthetic FCR prices** | Prefer observed auctions for testing; for RL training, resample intact weeks or months, or fit a time-series model using only earlier information. | Preserves seasonality and price clustering. |
| **Synthetic day-ahead prices** | Same principle: actual prices from the test period for settlement/evaluation; only forecasts available at decision time; resample consecutive periods for training. | Prevents perfect-price foresight. |
| **Battery uncertainty** | Vary efficiency, available energy, starting battery charge, and wear parameters over explicitly stated ranges. | Tests whether RL adjusts the reduction when equipment differs from the assumed model. |

Do not use TimeGAN, diffusion models, or another hard-to-inspect generator as the main source of frequency data for rare-failure testing. Such models can reproduce ordinary behavior while missing the extreme events that cause delivery failures. Consider them only after checking time dependence, activation energy, extreme changes, event duration, and rare outcomes against measured frequency.

Keep related daily data together. Weather, demand, solar generation, prices, forecasts, and starting conditions should remain linked wherever possible. Shuffling them independently can produce unrealistic days and make the control problem artificially easy or difficult.

Label each experiment file with its data source, using tags such as:

`observed`, `observed-derived`, `synthetic-calibrated`, `synthetic-stress`, or `private/anonymized`.

These labels distinguish measured data, calculations based on measurements, simulations fitted to data, simulated stress cases, and private or anonymized data. They let readers see which conclusions depend on observed markets and which depend on physical simulation or assumed activation and payment rules.

The proposed study can use historical FCR auctions, historical French day-ahead prices, community demand and solar scenarios based on French data, new simulated or frequency-derived activation sequences, delivery simulation for each participant, and clearly specified payment calculations. Without more data or a reserve-provider partner, do not claim to measure real French providers’ delivery failures, obtain formal RTE prequalification, or reproduce the actual historical profit of a real community. ([RTE: frequency ancillary services](https://services-rte.fr/fr/decouvrez-nos-offres-de-services/fournir-des-services-systeme-frequence.html); [FCR Cooperation Data Center](https://www.regelleistung.net/apps/datacenter/tenders/?productTypes=PRL); [ENTSO-E Transparency Platform](https://transparency.entsoe.eu/); [Enedis: active collective self-consumption operations](https://opendata.enedis.fr/datasets/autoconsommation-collective-maille-enedis))

[^original-proposal]: Original working proposal cited by the recovered report. This underlying attachment was not available in the recovered conversation/project files; its original file citation cannot be resolved.

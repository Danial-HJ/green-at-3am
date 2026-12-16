# What does it cost to keep hydrogen green at 3 a.m.?

![tests](https://github.com/Danial-HJ/green-at-3am/actions/workflows/tests.yml/badge.svg)

*Today, a sunny noon can make up for grid power used at night. From 2030, every hour has to be green on its own.*

**27% more per kilogram, because the plant needs a bigger electrolyzer and a real hydrogen tank to get through dark, calm nights.** That is about 1.5 EUR. The power itself does not get pricier. With a salt cavern instead of a steel tank, the extra cost drops by more than half.

![Eight December days: the wind stops and the hydrogen tank takes over](figures/a_dark_week.gif)

*Eight December days in 2024, hour by hour. The wind stops, the tank takes over, and it runs empty just as the wind comes back.*

## The question

Green hydrogen is made with wind and solar power. At 3 a.m. there is no sun, and on a calm night there is no wind either. The customer still wants hydrogen.

Until the end of 2029, EU rules are relaxed about this. A plant may run on grid power at night, as long as its own wind and solar farms make the same amount at any other time of that month. From 2030, the two must match in the same hour. [Industry is asking Brussels](https://www.bdew.de/media/documents/E20260921_Letter_Hydrogen_Alliance_DA_RFNBO_1.pdf) to soften that step, and it is worth knowing what it costs.

## The answer

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="figures/who_powers_3am_dark.png">
  <img alt="Two year-long heatmaps: grid power fills the nights under the monthly rule, the storage tank fills them under the hourly rule" src="figures/who_powers_3am_light.png">
</picture>

Under today's rule, the cheapest plant spends 3 a.m. on grid power in 274 of 366 nights and matches it with its own green power at another time of the month. The hydrogen still counts as green. Under the hourly rule, that number is zero, and the tank takes the night shift.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="figures/price_of_being_strict_dark.png">
  <img alt="Cost per kilogram for five matching rules, and what drives the step from monthly to hourly" src="figures/price_of_being_strict_light.png">
</picture>

| Mean of 2023 to 2025 | Match every month (today) | Match every hour (from 2030) |
|---|---|---|
| Cost with a steel tank | 5.5 EUR/kg | 7.0 EUR/kg |
| Cost with a salt cavern | 5.3 EUR/kg | 6.0 EUR/kg |
| Electrolyzer (steel tank case) | 29 MW | 45 MW |
| Hydrogen in the tank, at most | 6 t | 64 t |

## How it works

The setting is Bad Lauchstädt in Saxony-Anhalt, where a real 30 MW electrolyzer stands next to a wind farm. The customer gets 10 tonnes of hydrogen a day, the same amount every hour.

A small linear model ([model.py](model.py)) looks at every hour of a real year, with its real wind, sun and power prices. It picks the cheapest mix of wind power, solar power, electrolyzer and storage. Then it does the same again with a stricter matching rule. Nothing else changes between the runs. We repeat this for 2023, 2024 and 2025 and show the mean cost.

The rule itself is one line in the model. Within each period, the plant may not take more from the grid than its own farms have given to the grid. The EU rule has one exception, and the model includes it. Grid power always counts in hours when the market price is very low (at most 20 EUR/MWh, or below 0.36 times the CO<sub>2</sub> price).

| What goes in | Value | Where it comes from |
|---|---|---|
| Wind power | 70 EUR/MWh | [German auction, November 2025](https://www.bundesnetzagentur.de/SharedDocs/Pressemitteilungen/DE/2026/20260108_WindLand.html): 6.1 ct/kWh for a reference site, about 7 ct at a site with 80% of that yield |
| Solar power | 50 EUR/MWh | [German auction, December 2025](https://bundesnetzagentur.de/SharedDocs/Pressemitteilungen/DE/2026/20260213_Solar1.html): 5.0 ct/kWh |
| Grid power | hourly market price + 5 EUR/MWh for levies and trading | [SMARD](https://www.smard.de), the 5 EUR are an assumption |
| Power sales | market price, net sales up to 20% of the power used | same limit as the [EWI study](https://www.ewi.uni-koeln.de/cms/wp-content/uploads/2025/10/20251028_EWI_GreenHydrogenProduktionUnderRFNBOCriteria.pdf) |
| Electrolyzer | 2,000 EUR/kW, 55 kWh per kg | [IEA](https://www.iea.org/commentaries/what-explains-the-cost-advantage-of-chinese-electrolysers): 1,900 to 2,500 USD/kW outside China in 2025 |
| Steel tank, salt cavern | 600 and 40 EUR per kg of storage | [Papadias and Ahluwalia 2021](https://doi.org/10.1016/j.ijhydene.2021.08.028), adjusted to today's prices |
| Interest, lifetime, upkeep | 7%, 20 years, 3% a year (storage 30 years, 1%) | assumption |
| CO<sub>2</sub> price | 84, 65 and 74 EUR/t (2023 to 2025) | yearly mean of the German auctions |
| The rule | Articles 5 and 6, member states may switch to the hour from July 2027 | [Regulation (EU) 2023/1184](https://eur-lex.europa.eu/eli/reg_del/2023/1184/oj) |

## Does the answer hold up?

- **Other weather years:** the extra cost is 1.0 EUR/kg in 2025, 1.5 in 2023 and 2.0 in 2024. Under today's rule, the nights on grid power are 274 in 2023 and 175 in 2025.
- **A published study:** the [EWI in Cologne](https://www.ewi.uni-koeln.de/cms/wp-content/uploads/2025/10/20251028_EWI_GreenHydrogenProduktionUnderRFNBOCriteria.pdf) finds 14% more for a plant with batteries that delivers half of its hydrogen flexibly. With a cavern, this model finds 12%. For constant delivery with underground storage under the hourly rule, EWI gets 5.6 EUR/kg in 2024 and this model 6.3.
- **Cheaper or pricier electrolyzers:** at 1,000 EUR/kW the extra cost in 2025 shrinks from 16% to 8%, at 2,500 EUR/kW it grows to 20%.

## What is left out

- The model knows the weather of the whole year in advance. A real plant does not, and would need a larger tank.
- Batteries are not included. In a test at 250 EUR/kWh, the model bought almost none.
- Start-up losses, minimum load and grid fees are ignored, and one plant does not move the market price.

## Run it yourself

```
pip install -r requirements.txt
python run.py
```

This redraws the figures from the saved results. To try your own numbers, change a value at the top of [model.py](model.py), set `SOLVE_AGAIN = True` in [run.py](run.py) and run it again. All software is free, including the solver (HiGHS).

## Data and license

Weather data by [Open-Meteo.com](https://open-meteo.com) (a blend of ECMWF IFS and ERA5), CC BY 4.0. Power prices by Bundesnetzagentur | [SMARD.de](https://www.smard.de), CC BY 4.0. Both were put on one hourly time axis (winter time all year). The code is under the MIT license.

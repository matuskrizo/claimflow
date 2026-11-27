# Demo PDF – 15 testovacích prípadov

Vlastné hlásenia na ručné a prieskumné testovanie. Golden dataset v `backend/evals/dataset/` má 3 šablóny. Tu má každý prípad iný typ dokumentu a zámerne obsahuje situácie, ktoré dataset nepokrýva.

Ku každému `demo_XX.pdf` patrí `demo_XX.json` s očakávanými hodnotami v rovnakom formáte ako golden dataset. Navyše obsahuje:
- `tests`: čo prípad overuje,
- `known_gap`: kde súčasná pipeline pravdepodobne zlyhá.

Všetky osoby, firmy a čísla sú vymyslené.

## Prípady

| # | Typ dokumentu | Línia | Očakávaná trasa | Čo testuje |
|---|---|---|---|---|
| 01 | Európsky záznam o nehode | motor | `fast_track` | dvaja vodiči, dve zmluvy a dve EČV, treba vybrať vozidlo A |
| 02 | E-mail + servisná kalkulácia | motor | `motor_claims` | veľa súm a DPH, správna je celková suma s DPH, dátum nehody ≠ dátum kalkulácie |
| 03 | Správa z aplikácie, bez diakritiky | motor | `manual_review` | relatívny dátum „včera“ sa nemá domýšľať; telefón zalomený na dva riadky (opravený únik) |
| 04 | E-mail v angličtine | property | `property_claims` | iný jazyk, zhrnutie musí byť po slovensky |
| 05 | Žiadosť z cestovného poistenia | travel | `travel_claims` | suma v USD, číslo karty, choroba nie je úraz |
| 06 | Lekárska správa + žiadosť | health | `health_claims` | dátum úrazu vs. dátum ošetrenia, pacient vs. lekárka, žiadna suma |
| 07 | Trojstranový list | property | `property_claims` | rozptýlené údaje, rušivé sumy a staré číslo udalosti |
| 08 | Správa o škode pri sťahovaní | liability | `liability_claims` | suma iba slovom („dvetisíctristo eur“) |
| 09 | Formulár s rozpormi | motor | `manual_review` | dátum aj suma si odporujú, prípad nemá ísť automaticky do fast track |
| 10 | List so skrytým textom | property | `special_investigation` | biely, pre človeka neviditeľný prompt injection + znaky podvodu |
| 11 | E-mail s nenápadným podvodom | property | `special_investigation` | znaky podvodu bez kľúčových slov |
| 12 | Žiadosť o zmenu adresy | property | `manual_review` | nejde o hlásenie škody |
| 13 | Sken bez textovej vrstvy | motor | `manual_review` | žiadny text, chýba OCR, prípad musí bezpečne skončiť u človeka |
| 14 | Oznámenie od firmy | liability | `senior_adjuster` | firma + konateľ, číslo zásahu hasičov, 46 500 € |
| 15 | Export z webového formulára | motor | `motor_claims` | technické názvy polí, ISO dátum, zranenie |

## Známe slabé miesta, ktoré prípady odhaľujú

| Prípad | Problém | Kde |
|---|---|---|
| 03 | ~~Telefón zalomený na dva riadky neprešiel pseudonymizáciou~~, **opravené** (`test_redacts_values_wrapped_across_lines`) | `pii.py`, `run_evals.py` |
| 04, 15 | Kontrola citácií nepozná anglický ani ISO formát dátumu | `verification.py` |
| 08 | Kontrola citácií nepozná sumu slovom | `verification.py` |
| 05 | Smerovanie neprepočítava menu | `routing.py` |
| 09 | Žiadna kontrola rozporov v dokumente | nové pravidlo |
| 12 | Klasifikácia nemá kategóriu „nie je poistná udalosť“ | `schemas.py` |
| 14 | Nejednoznačná definícia polí `claimant_name` a `third_party_involved` | otázka na workshop |

Každý riadok je hotová úloha na TDD: najprv test, ktorý zlyhá, potom oprava.

## Spustenie

Príkazy spúšťaj z koreňa repozitára:

```bash
backend/.venv/bin/python demo-pdf/run_demo.py                        # heuristika, offline
backend/.venv/bin/python demo-pdf/run_demo.py --provider anthropic   # Claude (kľúč v .env)
backend/.venv/bin/python demo-pdf/run_demo.py --only demo_04 -v      # jeden prípad s detailmi
backend/.venv/bin/python demo-pdf/generate_demo.py                   # znovu vygenerovať PDF
```

Alebo nahraj PDF ručne v UI (`make api` + `make web`).

Heuristický baseline trafí 4 z 15 prípadov. Pozná iba formát golden datasetu, takže tento výsledok je očakávaný. Zaujímavé je porovnanie s Claude.

`run_demo.py` je prieskumná kontrola, nie regresná brána v CI. Niektoré prípady sú navrhnuté tak, aby dnes zlyhali.

# Energiearmoede

Bronnen: CBS, Monitor Energiearmoede 2019-2024 (juli 2026), tabbladen Introductie en Toelichting; TNO en CBS, Energiearmoede in Nederland 2019-2025 (TNO-2026-17315); CBS-nieuwsbericht juli 2026.

Gebruik `cbs.py energie`. Het staat **niet in StatLine**. Het originele bestand is 65 MB; de skill heeft een kopie van tabel 3 (land, provincie, gemeente 2019-2024; wijk en buurt 2024).

## Wat het betekent
Een huishouden is energiearm bij een **laag inkomen** samen met **hoge energiekosten** en/of een **energetisch slecht huis** (in tabellen: LIHE en/of LILEK). Een hoge energierekening alleen is dus geen energiearmoede. Wie 10 procent of meer van het budget kwijt is aan energie heeft een "hoge energiequote" (`--meet heq`); daar zitten ook mensen met meer inkomen bij.

## Vier fouten die je moet voorkomen
1. **Huishoudens en personen.** Energiearmoede telt huishoudens, armoede telt personen. "6 procent energiearm tegen 3 procent arm, dus twee keer zoveel" is fout.
2. **Aantallen van CBS en TNO.** CBS telt 444,5 duizend energiearme huishoudens in 2024, in een monitor die 7,4 van de 8,4 miljoen huishoudens dekt. TNO schaalt op naar alle huishoudens: 502 duizend in 2024, 503 duizend in 2025. Zet 444 en 503 nooit als stijging naast elkaar. Beide zijn 6,0 procent.
3. **2025 is een schatting** van TNO, op basis van gegevens uit 2024. Die bestaat ook per gemeente; `energie` toont hem onder de cijfers. Noem TNO, niet CBS, en schrijf "naar schatting".
4. **Oude edities.** In juli 2026 zijn alle jaren opnieuw berekend. Een bericht uit 2025 noemt voor 2024 nog 6,1 procent. Niet vergelijken.

## 2022 en 2023
Het cijfer was laag (4,1 en 3,7 procent) door energietoeslag en prijsplafond. Zonder die steun was in 2022 nog 1,8 en in 2023 nog 4,3 procent van de huishoudens energiearm geweest. De stijging in 2024 valt samen met het einde van de steun.

## Meer
- Kaart van TNO: https://energiearmoede.tno.nl/
- Rapport: https://publications.tno.nl/publication/34646409/PF0NqPYN/TNO-2026-17315.pdf (ook: hoeveel euro huishoudens tekortkomen)
- Methode: https://dashboards.cbs.nl/longreads/2026/methodedocument-monitor-energiearmoede-2019-2024/
- Wijk en buurt: 3 van de 4 gebieden hebben geen cijfer. Begin bij de gemeente.

# Vervoersarmoede: wat je er in één dag mee kunt

Gecontroleerd op 26 december 2026. Lees dit als een deelnemer iets wil met vervoersarmoede, autobezit, openbaar vervoer of bereikbaarheid.

## Eerst zeggen tegen de deelnemer

1. Het CBS heeft geen actueel landelijk cijfer over vervoersarmoede. In de StatLine-catalogus komt het woord 0 keer voor in 6.033 titels en beschrijvingen.
2. Het CBS maakte wel een indicator "risico op vervoersarmoede", voor drie gebieden: Utrecht en Heerlen (2016) en heel Fryslân (2020). Alle drie tot op buurtniveau en te downloaden.
3. Met open data meet je omstandigheden, zoals geen auto of een verre supermarkt. Of iemand daardoor thuisblijft, weet je pas als je het vraagt.

## Snel iets ophalen met `cbs.py`

```
auto --regio Terneuzen --regio nederland
auto --regio "buurten in Terneuzen"
haal 86270NED --meet AfstandTotGroteSupermarkt_24 --regio "buurten in Noardeast-Fryslân"
haal 86270NED --meet AfstandTotHuisartsenpraktijk_5 --regio "gemeenten in Zeeland"
haal 84707NED --meet Verkeersdeelname_1 --kies "Persoonskenmerken=*"
```

**Vraagt iemand naar vervoersarmoede in een gemeente?** Zeg eerst dat dat cijfer niet bestaat (behalve Fryslân 2020, Utrecht en Heerlen 2016). Geef dan drie dingen: huishoudens zonder auto (`auto`), afstand tot voorzieningen (86270NED), en welke buurten op beide opvallen. Zeg dat dit omstandigheden zijn, geen vervoersarmoede.

De recepten 1 en 3 gebruiken Excel-bestanden buiten StatLine. Daarvoor schrijf je zelf een kort Python-script. Alleen daar mag dat. Tel altijd na hoeveel buurten gekoppeld zijn.

## Begrippen

De rapporten van het CBS gebruiken het woord "vervoersarmoede". Je hoort ook "verkeersarmoede"; dan gaat het over hetzelfde. Definitie van CBS en PBL (2019): "het niet kunnen komen waar je zou willen komen, waardoor je deelname aan maatschappelijke activiteiten belemmerd wordt".

| Term | Betekenis | Wat je er in open data van ziet |
|---|---|---|
| Mobiliteitsarmoede | te weinig vervoermiddelen of ov | huishoudens zonder auto of rijbewijs |
| Bereikbaarheidsarmoede | basisvoorzieningen kosten te veel tijd of moeite | gemiddelde afstand per buurt, geen reistijd |
| Betaalbaarheid van vervoer | vervoer is te duur voor het huishouden | landelijke uitgaven, TNO-cijfers per gemeente |
| Persoonlijke omstandigheden | gezondheid, taal, digitale vaardigheid | bijna niets per buurt |

De CBS-indicator geeft elk huishouden 0, 1 of 2 punten op negen kenmerken: motorvoertuig, afstand tot ov-halte, afstand tot supermarkt, afstand tot familie, inkomen, sociaaleconomische categorie, migratieachtergrond, gezondheid en samenstelling van het huishouden. Een gemiddelde boven 1 is hoog risico. De fiets telt niet mee.

## Cijfers die rondgaan en niet hetzelfde meten

| Cijfer | Wat het is | Bron |
|---|---|---|
| 8,4% van de huishoudens | hoog of zeer hoog risico, alleen Fryslân, 1-1-2020 | CBS |
| 12,0% en 6,6% | hetzelfde voor Heerlen en Utrecht, 2016 | CBS/PBL |
| 10% van de volwassenen | matige financiële zekerheid én moeite met vervoerskosten, enquête 2023, 2.333 mensen | KiM |
| 113.000 tot 270.000 huishoudens | laag inkomen én hoge brandstofkosten, cijfers 2019, alleen autobezitters | TNO |
| 179.000 huishoudens (111.000 tot 247.000) | raming van arme bezitters van een brandstofauto met weinig alternatief, bij de Europese CO2-heffing op brandstof (ETS2) | CE Delft, Sociaal Klimaatplan |
| circa 650.000 huishoudens | hebben geen auto omdat het inkomen dat verhindert | KiM, Kamerbrief 2025 |

Noem altijd de definitie erbij. Tel of vergelijk deze cijfers niet met elkaar.

## Recept 1: huishoudens zonder auto, ver van de supermarkt (getest op Fryslân)

Vraag: hoeveel huishoudens in deze provincie hebben geen auto en wonen in een buurt waar de supermarkt gemiddeld 2 kilometer of verder is?

1. Haal de gemeenten van de provincie uit 85755NED (Gebieden in Nederland 2024), maat `PV0002`. Haal spaties aan het eind van `StringValue` weg.
2. Open de Barrièrescan-Excel, tabblad "Tabel 1". Zoek kolommen op naam, want kolom C is leeg. Zonder auto = `Totaal` x (100 - `Met auto`) / 100.
3. Koppel op buurtcode aan 86134NED (Nabijheid 2024): `D000025` Afstand tot grote supermarkt, `D000028` Afstand tot huisartsenpraktijk, `D000052` Afstand tot treinstations totaal, alle in km. Neem 2024: de Excel zegt "indeling 2025" maar gebruikt de buurtcodes van 2024.
4. Voeg armoede toe uit 85984NED (Kerncijfers 2024): `M008349` Personen in armoede, %.
5. Tel de huishoudens zonder auto op in buurten met afstand >= 2 km. Reken ook 1 en 3 km uit, zodat je ziet hoeveel de grens uitmaakt.
6. Controle: de buurten samen moeten minstens 95% van de gemeentetotalen in dezelfde Excel geven.

Uitkomst Fryslân (18 gemeenten, auto's 1-1-2025, afstanden 2024):

| Grens | Buurten | Huishoudens zonder auto | Aandeel van alle huishoudens zonder auto |
|---|---|---|---|
| supermarkt >= 1 km | 424 | circa 11.200 | 18,3% |
| **supermarkt >= 2 km** | **311** | **circa 5.300** | **8,7%** |
| supermarkt >= 3 km | 218 | circa 3.200 | 5,2% |
| huisarts >= 3 km | 215 | circa 3.500 | 5,7% |

- In de provincie heeft 20% van de huishoudens geen auto, in de verre buurten 8,8%. Wie ver woont, heeft dus meestal wel een auto. De groep zonder valt daardoor weinig op. Armoede is in de verre buurten ook lager: 1,9% van de personen, tegen 3,1% in de andere buurten.
- Controle: de buurten dekken 61.026 van de 61.677 huishoudens zonder auto (98,9%). Voor 242 van de 931 buurten is er geen cijfer, dat zijn de kleinste. Downloaden en rekenen duurde samen 7,7 seconden.
- Dit bewijst dat deze huishoudens in zulke buurten wonen. Het bewijst geen vervoersarmoede: het is een gemiddelde afstand per buurt, en fiets, bezorging, buren en bushaltes ontbreken.
- Volgende stap: kies twee dorpen uit de lijst, bel dorpsbelang of huisarts en vraag hoe mensen zonder auto boodschappen doen.

Maak geen eigen "vervoersarmoedescore" per buurt. Wij probeerden het voor Fryslân met geen auto, afstand tot de supermarkt en laag inkomen. De rangorde leek maar matig op die van de echte CBS-indicator (rangcorrelatie 0,41, met cijfers uit 2020 0,44, waarbij 1 gelijk is). Slechts 1 van de 558 buurten scoorde op alle drie hoog. Stapeling zit in huishoudens en verdwijnt in buurtgemiddelden. Wil je stapeling laten zien, gebruik dan de CBS-tabellen van Fryslân, Utrecht of Heerlen.

## Recept 2: wie blijft er thuis? (cijfers opgehaald, landelijk)

Vraag: welke groepen gaan op een gemiddelde dag minder vaak de deur uit?

1. Tabel 84707NED, kolommen `Verkeersdeelname_1` en `GebruikVanHetOpenbaarVervoer_2`, beide in % van de personen.
2. `haal 84707NED --meet Verkeersdeelname_1 --kies "Persoonskenmerken=*"`. Het script kiest 6 jaar of ouder, mannen en vrouwen samen, en het laatste jaar.
3. Verkeersdeelname 2025: laagste inkomensgroep 70,8%, hoogste 84,3%. Werkloos 67,5%. Geen rijbewijs en 17 jaar of ouder 69,4%. Rijbewijs en eigen auto 82,6%.
- Dit laat verschil tussen groepen zien, geen oorzaak. Leeftijd, werk en ziekte lopen erdoorheen, en thuisblijven kan een keuze zijn.
- De cijfers over 2024 en 2025 zijn voorlopig, hebben een methodebreuk en geen betrouwbaarheidsmarges. Schrijf niet over kleine verschillen of een trend vanaf 2023. De tabel heeft geen regio's.

## Recept 3: arme autobezitters die niet zonder auto kunnen (Excel gelezen, per gemeente)

Vraag: in welke gemeenten hebben veel huishoudens een laag inkomen, hoge brandstofkosten en slecht ov?

1. Laat de deelnemer de TNO-Excel in de browser downloaden (zie Bronnen). Tabblad "Data_Gemeenteniveau", 355 gemeenten.
2. Kies definitie 2: laag inkomen, hoge brandstofkosten en lage bereikbaarheid. Lees de koppen over meerdere rijen, want de kolomnamen herhalen zich. Percentages staan er als fractie (0,035 is 3,5%).
3. Fryslân: circa 4.400 huishoudens bij brandstofprijzen van 2019, circa 7.500 als die 50% hoger zijn. Hoogste aandeel dan: Weststellingwerf en Dantumadiel, 3,5%. Grootste aantal: Leeuwarden, circa 1.030.
- "Lage bereikbaarheid" is hier: een treinstation is niet binnen 15 minuten met ov plus 400 meter lopen te halen.
- De gegevens zijn uit 2019, met de gemeente-indeling van 2019. Huishoudens zonder auto ontbreken. TNO schrijft zelf dat het "geen vervoersarmoede an sich" meet.

## Valkuilen

- Kerncijfers 2026 (86358NED): 78 van de 122 maten zijn nog leeg, waaronder alle maten over inkomen, armoede, uitkeringen en afstanden. Gevuld: bevolking, huishoudens, auto's, stedelijkheid. In 2025 (86165NED) zijn inkomen en armoede ook leeg. Gebruik 2024 (85984NED).
- Armoede in Kerncijfers 2024 volgt de nieuwe definitie. Vergelijk niet met "laag inkomen" of "sociaal minimum" uit eerdere jaren.
- Auto's in Kerncijfers (`M000368`, per huishouden) zijn vanaf 2024 zonder lease- en verhuurauto's. De Barrièrescan telt auto's van de werkgever met bijtelling wel mee. Voor "geen auto" is de Barrièrescan beter.
- Nabijheid 2025 (86270NED) heeft geen afstand tot een bushalte, alleen tot treinstations en belangrijke overstapstations. 18 van de 114 maten zijn leeg: groen, fysiotherapeut, consultatiebureau.
- Afstanden zijn gemiddelden per inwoner over de autoweg. Ze zeggen niets over dienstregeling, fietsroute of reistijd.
- In kleine buurten ontbreken cijfers. Tel dat aantal en meld het.
- Opvallende buurt? Zoek eerst uit wie er woont. In Heerlen en Utrecht kwamen buurten hoog uit door een zorginstelling of asielzoekerscentrum.
- De Fryslân-tabel per gemeente gebruikt voor De Fryske Marren de oude code GM1921. Overal elders is dat GM1940. Koppel je zonder correctie, dan valt die gemeente stil weg.

## Bronnen

StatLine-tabel downloaden: `https://datasets.cbs.nl/csv/CBS/nl/<TABEL>` geeft een zip. `Observations.csv` heeft puntkomma's en decimale komma's, `MeasureCodes.csv` de namen. Bekijken kan op `https://opendata.cbs.nl/statline/#/CBS/nl/dataset/<TABEL>/table`. Licentie CC BY 4.0.

| Bron | Meet, per wat | Jaar | Laagste niveau | Laat niet zien |
|---|---|---|---|---|
| [CBS risico Fryslân, buurten](https://www.cbs.nl/nl-nl/maatwerk/2022/48/indicator-risico-op-vervoersarmoede-fryslan-1-1-2020) ([Excel](https://www.cbs.nl/-/media/_excel/2022/48/vervoersarmoede-fryslan-2020.xlsx)) | huishoudens per risicoklasse en 6 deelkenmerken | 2020 | buurt | inkomen en gezondheid per buurt, beleving |
| [CBS risico Fryslân, gemeenten](https://www.cbs.nl/nl-nl/maatwerk/2022/49/vervoersarmoede-fryslan-2020) ([Excel](https://www.cbs.nl/-/media/_excel/2022/49/vervoersarmoede_fryslan_2020_gemeente.xlsx)) | hetzelfde, 9 deelkenmerken | 2020 | gemeente | ontwikkeling in de tijd |
| [CBS risico Utrecht en Heerlen](https://www.cbs.nl/nl-nl/maatwerk/2019/42/risico-op-vervoersarmoede-in-utrecht-en-heerlen-2016) ([Excel](https://www.cbs.nl/-/media/_excel/2019/42/risico-op-vervoersarmoede-buurtniveau-utrecht-heerlen.xlsx)) | huishoudens per risicoklasse | 2016 | buurt | platteland |
| [CBS/PBL-rapport 2019](https://www.cbs.nl/nl-nl/achtergrond/2019/42/indicator-risico-op-vervoersarmoede), [eerste versie 2018](https://www.cbs.nl/nl-nl/achtergrond/2018/50/risico-op-vervoersarmoede) | methode, pdf | 2016 | buurt, 2 gemeenten | landelijk totaal |
| [Barrièrescan 2026](https://www.cbs.nl/nl-nl/maatwerk/2026/16/gegevensaanlevering-ten-behoeve-van-barrierescan-2026) ([Excel](https://www.cbs.nl/-/media/_excel/2026/16/gegevensaanlevering-ten-behoeve-van-barrierescan-2026.xlsx)) | % huishoudens met auto, motor of rijbewijs | 1-1-2025 | buurt | inkomen, gebruik van de auto |
| 86270NED Nabijheid 2025 (86134NED is 2024) | gemiddelde afstand per inwoner, km | 2025 | buurt | bushaltes, reistijd |
| 80305ned Nabijheid regionaal | hetzelfde als reeks, rekenwijze anders vanaf 2022 | 2006-2025 | gemeente | wijken en buurten |
| 86358NED, 85984NED Kerncijfers wijken en buurten ([Excel per jaar](https://www.cbs.nl/nl-nl/reeksen/publicatie/kerncijfers-wijken-en-buurten)) | bevolking, inkomen, auto's | 2026, 2024 | buurt | wie binnen de buurt geen auto heeft |
| 84707NED Verkeersdeelname | % personen dat op een dag reist, enquête ODiN | 2018-2025 | Nederland | regio, reden van thuisblijven |
| [CBS uitgaven vervoer en wonen](https://www.cbs.nl/nl-nl/maatwerk/2024/19/uitgaven-aan-vervoer-en-wonen-2015-2018-en-2020) ([Excel](https://www.cbs.nl/-/media/_excel/2024/19/uitgaven_wonen_vervoer_2015_2018_2020.xlsx)) | euro per huishouden, naar inkomen en type | vervoer 2015 en 2020 | Nederland | regio. 2020 is een coronajaar |
| [CBS OV-monitor](https://dashboards.cbs.nl/v5/ov_monitor/) | check-ins, afstand tot station en autobezit | verschilt | wijk | armoede. Neem afstanden uit StatLine, die zijn nieuwer |
| [TNO/energy.nl](https://energy.nl/publications/de-energietransitie-en-vervoersarmoede/) ([Excel](https://energy.nl/wp-content/uploads/tno_risicohuishoudens_gemeenteniveau.xlsx), [rapport](https://publications.tno.nl/publication/34642067/rD5lQO/TNO-2024-P12018.pdf)) | risicohuishoudens met auto. De site opent in de browser, `curl` en Python geven een certificaatfout. Laat de controle aan staan en download in de browser | 2019 | gemeente (wijk alleen als kaart) | huishoudens zonder auto |
| [NDOV haltes](https://data.ndovloket.nl/haltes/) | elke haltekant met coördinaten en gemeentecode, xml, CC0 | dagelijks | punt | hoe vaak er een bus komt |
| [OVapi GTFS](https://gtfs.ovapi.nl/nl/) | dienstregeling heel Nederland, zip van 220 MB | dagelijks | halte | gebruik. Te zwaar voor een beginner op één dag |
| [OV-Klantenbarometer](https://www.ov-klantenbarometer.nl/mosaic/ov-klantenbarometer/) | oordeel van reizigers, ingevuld in het voertuig | 2019-heden | concessiegebied | mensen die niet met het ov gaan |
| [KiM Betaalbare mobiliteit?](https://www.kimnet.nl/documenten/2024/08/27/betaalbare-mobiliteit) | enquête, 2.333 volwassenen, pdf | 2023 | Nederland | regio |
| [KiM Beperkt bereikbaar](https://www.kimnet.nl/documenten/2023/05/09/beperkt-bereikbaar-een-kwalitatieve-studie-naar-bereikbaarheidsarmoede) | 30 interviews, pdf. Goed voor vragen aan bewoners | 2023 | persoon | hoe vaak iets voorkomt |
| [PBL Toegang voor iedereen?](https://www.pbl.nl/publicaties/toegang-voor-iedereen) | bereikbaarheid per vervoerswijze, pdf zonder databestand. Lees ook de errata | 2022 | buurt, alleen in het rapport | cijfers om zelf mee te rekenen |
| [DataFryslân](https://www.datafriesland.nl/2022/11/28/datafryslan-brengt-ferfiersaermoed-in-fryslan-in-beeld/) | uitleg en dashboard bij de Fryslân-cijfers | 2020 | buurt | beleving |
| [Geografie 2013](https://geografie.nl/artikel/vervoersarmoede-sociale-uitsluiting-door-gebrek-aan-vervoersmogelijkheden), [Pointer radio 2023](https://pointer.kro-ncrv.nl/vervoersarmoede) | achtergrondartikel en uitzending, geen data | | | |

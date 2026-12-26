# Armoede: wat het cijfer wel en niet zegt

Bronnen: CBS, begrip Armoede; CBS, SCP en Nibud, "De nieuwe methode om armoede in Nederland te meten" (2024); toelichting bij 86453NED; CBS-nieuwsbericht november 2026; bronnenlijst van CBS voor deze hackathon (december 2026).

## Wat arm betekent
Een huishouden is arm als er na de vaste lasten voor wonen, energie en zorg te weinig overblijft voor de andere basisbehoeften, **en** er te weinig spaargeld is om een jaar op te teren. Iedereen in dat huishouden telt als arm. De grens verschilt per huishouden. In 2024: alleenwonende 1.600 euro per maand, paar 2.145, paar met twee kinderen tot 13 jaar 2.625, eenoudergezin met twee kinderen tot 13 jaar 2.215 (CBS, Leven in Armoede 2025).

- **Bijna-arm**: inkomen tot 25 procent boven de grens en te weinig spaargeld. Gebruik `--meet bijna-arm`. Pas op: in 86453NED telt de kolom "tot 125% armoedegrens" armen **en** bijna-armen; in 85984NED (wijken) telt "tot 25% boven armoedegrens" de armen **niet** mee. Voorbeeld Heerlen: 16,8 procent in de kolom, 12,1 procent bijna-arm.
- **Langdurig arm**: minstens 3 jaar op rij.
- **Inkomenstekort**: hoe ver het inkomen onder de grens ligt. Zegt hoe diep, niet hoe vaak.
- **Studentenhuishoudens** staan apart. CBS weet niet wat ouders bijdragen. Ze tellen niet als arm en niet als niet-arm.
- **Niet in de cijfers**: mensen in instellingen. Regelingen van gemeenten zelf zijn niet verwerkt.

## Oud en nieuw: nooit in een reeks
| | Nieuwe maat (sinds oktober 2024) | Oude maat (lage-inkomensgrens) |
|---|---|---|
| Tabellen | 86453NED, 86454NED, 86127NED t/m 86130NED | 86202NED, 83841NED t/m 83843NED: stopgezet |
| Grens | wat je minimaal nodig hebt | koopkracht van een bijstandsuitkering uit 1979 |
| Spaargeld | telt mee | telt niet mee |
| Langdurig | minstens 3 jaar | 4 jaar of langer |
| Jaren | 2018-2025 | 2011-2024 |

"Risico op armoede" in oudere artikelen is meestal de oude maat of de Europese grens (60 procent van het mediane inkomen). Op die Europese grens zat Nederland in 2024 op 12 procent; dat is geen 12 procent armen.

**Reeks van voor 2018?** Die bestaat niet voor de nieuwe maat. Zeg dat.

## Cijfers veranderen achteraf
Over 2024 schreef CBS eerst 3,1 procent en 551 duizend mensen (Leven in Armoede 2025). In november 2026 is dat 3,0 procent geworden. Wie het oude rapport naast het nieuwe bericht legt, ziet een daling die er niet is. Per gemeente is het verschil groter: 277 van de 342 gemeenten kregen een ander percentage voor 2024, Urk ging van 2,1 naar 1,2. Alleen 85984NED (wijken en buurten) heeft nog de oude cijfers over 2024.

Gebruik een tabel voor alle jaren.

## Waarom het cijfer beweegt, volgens CBS
Daling 2018-2023: loonstijging, coronasteun, energietoeslag, hoger minimumloon, huurverlaging. Stijging in 2024: de energietoeslag viel weg. Dit is de uitleg van CBS zelf; noem CBS als bron. Voor een gemeente bestaat zo'n verklaring niet: vraag de gemeente.

## Wat niet kan met open data
- Armoede van een beroep, een school, een straat of een persoon.
- Werkende armen naar bedrijfstak per gemeente (alleen landelijk). Wel per gemeente: "SEC: werknemer" en "SEC: zelfstandige" in 86453NED.
- Armoede per buurt over 2025. Nieuwste is 2024, in 85984NED.
- Of gemeentelijk beleid werkt. Een daling na een maatregel bewijst dat niet.
- Voedselbanken, dakloosheid en schulden zijn andere cijfers. Niet gelijkstellen aan armoede.

## Vragen die vaak komen
- **"Hoeveel armen zijn er nu, deze maand?"** Armoede is een jaarcijfer. Het nieuwste is 2025, voorlopig. Nieuwe cijfers komen naar verwachting in december 2027.
- **"1 op de 9 kinderen groeit op in armoede."** Verouderd. Het komt van het SCP, gaat over 2014 (378 duizend kinderen) en gebruikt een andere maat (SER, Opgroeien zonder armoede, 2017). In 2025* is het 2,6 procent. Schrijf niet dat het daalde van 1 op 9 naar 2,6 procent: de maat is veranderd.
- **"De armste buurt van Nederland."** Draai de ranglijst en dan `profiel` op nummer 1. Bovenaan staan kleine gebieden met een opvanglocatie of instelling. Geef liever het hoogste percentage onder grotere buurten (`--min-inwoners 5000`), met de grens erbij.
- **"Komt het door X?"** (aardbevingen, een fabriek, beleid). Deze cijfers tonen geen oorzaak. Je kunt laten zien of een gebied afwijkt van vergelijkbare gebieden, en wie je moet bellen.
- **"Zijn sociale huurders arm?"** Een cijfer voor sociale huurders is er niet. Wel voor huurders met en zonder huurtoeslag: 86127NED, `--kies "Woningbezit: huurwoning met huurtoeslag"`.

## Kleine gemeenten
Percentages zijn op een decimaal afgerond en aantallen op 100. In een gemeente met 10.000 inwoners is 0,1 procentpunt tien mensen. Noem een sprong van jaar op jaar in een kleine gemeente geen trend; kijk naar minstens drie jaren en naar vergelijkbare gemeenten.

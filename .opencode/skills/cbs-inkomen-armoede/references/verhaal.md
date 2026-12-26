# Van cijfer naar verhaal

De hackathon duurt een dag en eindigt met een demo van drie minuten: een scherpe vraag, een eerste analyse, en wat er nog uitgezocht moet worden.

## Vraag scherp maken
Vul in: **wie** (kinderen, zzp'ers, huurders), **waar**, **sinds wanneer**, **vergeleken met wat**. "Iets met armoede in Limburg" wordt: "In welke Limburgse gemeenten daalde de armoede sinds 2018 minder dan landelijk?"

Gebruiker heeft nog geen idee? Geef er drie, elk met: de vraag in een zin, de tabel, waarom het nieuws kan zijn, wat het kan ontkrachten. Haal voor elk idee **eerst een cijfer op** zodat je weet dat het kan.

## Recepten (alle uitvoerbaar met `cbs.py`)
1. **Mijn provincie in de verkiezingstijd.** Provinciale Staten: 17 maart 2027. `haal 86453NED --meet 22 --regio "gemeenten in <provincie>" --periode 2018-2025`. Welke gemeente wijkt af van buren? Bel de wethouder. Pas op: armoedebeleid is vooral van Rijk en gemeente, niet van de provincie.
2. **Minder armen, diepere armoede.** `haal 86130NED --meet 2 --periode alles` naast `haal 86127NED --meet 22 --periode alles`. CBS geeft zelf de uitleg: de groep armen is veranderd.
3. **Werken en toch arm.** `haal 86129NED --meet 4 --kies "Arbeidskenmerken=*"`. Welke bedrijfstak springt eruit? Zoek een zzp'er uit die bedrijfstak.
4. **Net niet arm.** `haal 86453NED --meet bijna-arm --regio gemeenten`. Wie valt om bij een hogere huur? Volgens CBS is het aandeel bijna-armen het hoogst in Heerlen (2024).
5. **Rijk op papier.** Vermogen van kopers en huurders: `haal 83834NED --meet 4 --kies "eigen woning" --periode 2011-2025`; neem de precieze naam van het kenmerk over uit `codes`.
6. **Twee straten verder.** `haal 85984NED --meet 81 --regio "buurten in <gemeente>"`. Draai `profiel` op de buurt die eruit springt. Ga kijken.
7. **Kou of schulden.** `energie --regio "gemeenten in <provincie>"` en `koppel` met het inkomen per gemeente. De uitzonderingen zijn het verhaal.

## Weerleg jezelf
Voor je iets nieuws noemt:
- Is het verschil groter dan de afronding (0,1)?
- Staat het er ook in een ander jaar?
- Is het gewoon een grote stad, een studentenstad of een heel klein gebied?
- Heeft CBS dit al gemeld? Kijk op https://www.cbs.nl/nl-nl/nieuws. Dan is het geen primeur.
- Wat zou de verantwoordelijke zeggen?

## Zo schrijf je het op
| Niet | Wel |
|---|---|
| Armoede steeg met 11 procent (2,7 naar 3,0) | Armoede steeg van 2,7 naar 3,0 procent van de inwoners |
| Vaals is de armste gemeente | Vaals heeft het hoogste percentage inwoners in armoede |
| Door de energietoeslag daalde de armoede in X | De armoede in X daalde in dezelfde periode. Landelijk noemt CBS de energietoeslag als een van de oorzaken |
| 7 procent van de huishoudens in Vaals | 7 procent van de inwoners van Vaals |
| In buurt Y is niemand arm | Voor buurt Y geeft CBS geen cijfer |
| 1 op de 14 werkt niet | (staat niet in de cijfers) |

## Pitch van drie minuten
1. De vondst in een zin. 2. De grafiek of kaart. 3. Voor wie dit iets betekent. 4. Wat we nog niet weten en wie we gaan bellen. 5. De bron en het jaar.

`onderzoek/logboek.md` bevat elke stap. Geef dat mee aan de CBS-expert of de eindredacteur.

# CBS-cijfers over inkomen, armoede en welvaart: starterspakket

Voor deelnemers aan de workshop (20 januari 2027) en [hackathon 2, Inkomen & welvaart](https://dataexpedities.nl/hackathon-2/) (3 februari 2027). Je stelt gewone vragen in het Nederlands. De AI-agent haalt de cijfers op bij het CBS, zegt wat ze wel en niet betekenen, en bewaart elke stap zodat een ander het kan narekenen.

Je hoeft niet te kunnen programmeren.

## Klaarzetten

**Doe dit thuis, niet in de zaal.** Bij de eerste start haalt OpenCode een modellenlijst van 7 MB op. Lukt dat niet, dan zie je alleen "Unexpected server error".

1. **OpenCode** installeren (versie 2): https://opencode.ai/download
2. **uv** installeren (regelt Python voor je): https://docs.astral.sh/uv/getting-started/installation/
3. Dit pakket downloaden: [klik hier voor de zip](https://github.com/linksmith/cbs-inkomen-armoede/archive/refs/heads/main.zip). Pak hem uit, bijvoorbeeld in Documenten. De map heet dan `cbs-inkomen-armoede-main`.
4. Open een terminal **in die map**:
   - Mac: klik met rechts op de map, kies *Nieuwe terminal bij map*.
   - Windows: open de map, typ `powershell` in de adresbalk, druk op Enter.
5. Typ `opencode` en druk op Enter.
6. Typ `/connect`, kies **OpenRouter** en plak de sleutel die je van de organisatie krijgt. Zet die sleutel nergens anders neer.
7. Rechtsonder staat het model: **GLM-5.4**. Staat er iets anders, typ dan `/models` en kies GLM-5.4.

Test het met: **"Test of alles werkt en vertel me hoe hoog de armoede is in Vaals."** Het antwoord moet 7,0 procent van de inwoners in 2025 zijn, met de opmerking dat het een voorlopig cijfer is.

Vraagt OpenCode of het iets mag uitvoeren? Lees de regel. Staat er `cbs.py` in, dan hoort het bij dit pakket.

## Goede eerste vragen

- "Ik werk voor een krant in Drenthe. Welke drie verhalen zitten er in de armoedecijfers?"
- "In welke Limburgse gemeenten daalde de armoede minder dan in de rest van het land?"
- "Een wethouder zegt dat 1 op de 10 kinderen in Rotterdam in armoede leeft. Klopt dat?"
- "Hoeveel zzp'ers zijn arm, en in welke bedrijfstak het vaakst?"
- "Maak een kaart van energiearmoede per gemeente."

Een goede vraag noemt **wie**, **waar**, **sinds wanneer** en **vergeleken met wat**. Weet je dat nog niet? Vraag om drie ideeën.

## Zo houd je de agent scherp

- Vraag: "Waar komt dit cijfer vandaan?" Er hoort een tabelnummer, een jaar en een link bij.
- Vraag: "Wat zou een CBS-onderzoeker hierop aan te merken hebben?"
- Vraag: "Controleer alle cijfers in deze tekst." Plak je tekst erachter.
- Een cijfer zonder bron gebruik je niet, ook niet als het overtuigend klinkt.
- De agent kan zich vergissen in de uitleg. Het cijfer zelf kun je altijd openen via de link in de bronregel.

## Waar staat mijn werk?

In de map `onderzoek`:

- `*.csv`: de cijfers, te openen in Excel
- `*-kaart.html`, `*-grafiek.html`: dubbelklik om te openen
- `logboek.md`: elke stap met bron en datum. Neem dit mee naar de CBS-expert of je eindredacteur.

## Voordat je publiceert

Laat de cijfers en de zinnen eromheen nalezen door het [CBS](https://www.cbs.nl/nl-nl/over-ons/contact/infoservice). Zet er `*` of "voorlopig" bij als het cijfer dat is.

## Het werkt niet

| Wat je ziet | Wat je doet |
|---|---|
| `STOP: ...` | Dat is geen storing. Het pakket weigert iets dat een fout cijfer zou geven. Lees de zin erachter. |
| Geen verbinding met CBS | Controleer de wifi. Wat je al ophaalde blijft werken. |
| De agent geeft een cijfer zonder bron | Typ: "Gebruik de skill cbs-inkomen-armoede en haal het cijfer op." |
| `python3` niet gevonden | Typ: "Gebruik uv run." |
| `Unexpected server error` bij de eerste vraag | De modellenlijst is niet binnen. Sluit OpenCode, controleer de wifi en start opnieuw. |
| De agent loopt vast of dwaalt af | Typ `/new` en stel je vraag opnieuw, korter. |

## Voor de technische deelnemer

```
S=.opencode/skills/cbs-inkomen-armoede
python3 $S/scripts/cbs.py help
python3 $S/tests/test_cbs.py              # zonder internet
CBS_LIVE=1 python3 $S/tests/test_cbs.py   # tegen de echte CBS-cijfers
```

Getest met GLM 5.4 in OpenCode 1.19.6 (24 vragen) en 2.6.7 (3 vragen) op Linux, Python 3.9, 3.12 en 3.13. Nog niet getest op een Mac of Windows-laptop.

Het script gebruikt alleen de standaardbibliotheek van Python (3.9 of nieuwer). `kennis/tabellen.json` bevat de waarschuwingen per tabel, `references/` de achtergrond. Meegeleverd zijn kopieën van de CBS-monitor energiearmoede (tabel 3), de TNO-schatting voor 2025 per gemeente, het autobezit per buurt (CBS, Barrierescan 2026) en de gemeentegrenzen van 2026 (CBS en Kadaster, via PDOK).

Bronnen van de cijfers: CBS, en TNO voor de schatting van energiearmoede in 2025. Dit is geen product van het CBS. Het CBS heeft de uitleg en de waarschuwingen nog niet nagelezen.

## Licentie

Het script en de teksten mag je gebruiken, aanpassen en delen onder de [MIT-licentie](LICENSE). De meegeleverde cijfers en gemeentegrenzen in de map `data` vallen onder [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/deed.nl): hergebruik mag, als je [het CBS als bron noemt](https://www.cbs.nl/nl-nl/over-ons/website/copyright).

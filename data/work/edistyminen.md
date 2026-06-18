# Digitoinnin eteneminen — ✅ VALMIS

## Tulos
- **Kaikki 78 korttia** transkriboitu: `data/cards/*.json` (22 suurta + 14×4 pikku arkaani).
- **`data/cards.json`** koottu (215 KB): kentät `maat` (4 maajohdantoa) + `kortit` (78, järjestyksessä).
- Kaikki JSON validia, ei tyhjiä kenttiä.
- Skeema/kortti: id, numero, nimi, kategoria, avainsanat[], yhteys_tyyppi, yhteys, kuvaus, neuvo, johtopaatokset, kaanteinen_merkitys, kysymys, meditaatio, kuvatiedosto, kirjan_sivut, lahde.

## Ratkaistut ongelmat
- **Sivu 153** ei ollut kateissa: skannattu väärään järjestykseen b2:n loppuun (p131). Miekkojen Seitsikko täydennetty.
- **Duplikaattiskannaukset deduplikoitu** (b1: 6 paria, b2: p054, p074-75, p125-126, p129-130). Aina luettu kirjan sivunumero, ei skannausjärjestystä.
- b1/b2 overlap (sivut 66–73) tehty b1:stä.

## Käyttäjän tarkistettava (kevyt oikoluku)
- `13-kuolema.json` kuvaus, 2. kpl 1. virke (rekonstruoitu epäselvästä painojäljestä).
- Muutamia yksittäisiä virkkeitä normalisoitu selkeämmäksi (mm. Sauvat Viitonen, Aikakausi-neuvo). Kokonaisuus erittäin tarkka.

## ✅ VALMIS: Korttikuvien kartoitus (2026-06-17) — 78/78
- 86 skannausta kartoitettu → **kaikki 78 korttia** sai kuvan `data/images/<id>.webp` (oikein käännetyt + rajatut, 1000 px).
- `kuvatiedosto`-kentät täytetty cards.json + cards/*.json. Kartoitus: `card_image_map.json`. Skriptit: `make_images.py`, `fill_kuvatiedosto.py`, `contact_sheet.py`.
- 86 = 77 korttia + 4 duplikaattia + 5 ei-korttia (pöytä/kirjan sivu/puhelin).
- `miekat-8-hairinta` puuttui alkuperäisistä, käyttäjä toimitti erikseen (`Kortit5-miekat-8-hairinta.pdf`) → lisätty.

## Seuraavat vaiheet
- Sovellusputki: projektin runko (frontend/backend/ml) → augmentointi → koulutus (RTX 3080) → ONNX → FastAPI-inferenssi → Svelte-PWA.

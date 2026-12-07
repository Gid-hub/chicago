# FULAST I FINSPÅNG (1925)

Ett svartvitt **1925 film noir**-arkadspel i Python och Pygame, förpackat för att köras direkt på Raspberry Pi med 6-knappars keypad.

## Katalogstruktur

```text
chicago/
├── main.sh                                 # Startskript (startar med --keypad6)
├── requirements.txt                        # Externa beroenden (pygame)
├── README.md
├── src/
│   └── chicago_1925.py                     # Spelets källkod
├── settings/
│   ├── settings.json                       # Sparade inställningar (musik, SFX, filmkorn, skalning, svårighet)
│   └── controls.keypad6.example.json       # Exempel på anpassad keypad6-konfiguration
├── sound/
│   └── README.txt                          # Lägg scream.mp3 här för eget dödsskrik
├── data/
│   └── highscores.json                     # Poänglista (Topp 5)
├── logs/
│   └── .gitkeep                            # Plats för eventuella crash.log
└── assets/
    └── .gitkeep                            # Plats för t.ex. Limelight-Regular.ttf
```

## Installation på Raspberry Pi

```bash
# Alternativ A: Via Raspberry Pi OS apt (snabbast på Pi)
sudo apt update && sudo apt install -y python3-pygame

# Alternativ B: Via Python virtualenv + pip
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

Gör `main.sh` körbar första gången om filrättigheterna inte följde med vid kopiering:

```bash
chmod +x main.sh
```

## Starta spelet

```bash
./main.sh
```

Du kan skicka med extra flaggor direkt till `./main.sh`:

```bash
./main.sh --resolution 1024x576
./main.sh --windowed --resolution 1024x576
./main.sh --boss
```

### Tillgängliga startflaggor

| Flagga | Beskrivning |
| :--- | :--- |
| `--windowed` | Kör i skalbart fönsterläge istället för helskärm |
| `--resolution WxH` | Ange fysisk skärm-/fönsterupplösning (t.ex. `1024x576`, `1920x1080`) |
| `--keypad6` | Aktiverar 6-knappars keypad-läge (slås på automatiskt via `main.sh`) |
| `--controls <fil>` | Läser in en anpassad JSON-fil för knappar (annars `settings/controls.json` om den finns) |
| `--boss` | Hoppar direkt till bossfajten mot **BARON BRÄNNVIN** |

## Eget dödsskrik (`sound/scream.mp3`)

Om du placerar en egen ljudfil i `sound/scream.mp3` (eller `.ogg`/`.wav`) används den automatiskt som dödsskrik istället för det inbyggda syntetiserade skriket. Byt bara fil för att ändra skriket.

## Spelmekanik i korthet

- **Smuggelsprit / Whisky (från Kvarter 4):** Flaskor märkta `XXX` dyker upp mellan nyckel och utgångsdörr utöver kaffet. Plockar du upp en flaska stjäl den **45 liv** och vänder om styrningen (`BERUSAD`) under 2 sekunder (justerbart i Det Slutna Sällskapet). Skjuter du sönder flaskan antänds en svartvit 2×2-eldflamma på golvet i några sekunder som skadar både dig och banditer.
- **Kaffe & Runda 2+:** Runda 1 har kvar alla sina ursprungliga kaffekoppar (2 st per bana). Från **Runda 2** flyttas alla föremål om förutsägbart varje runda (nyckeln långt från utgången och whisky däremellan), bara **1 kaffekopp** finns kvar, och från **Runda 3 och framåt** finns **0 kaffe** på vanliga banor (varje borttagen kaffekopp ersätts av en extra dollarsedel; bossarenan har fortfarande kaffe).
- **BARON BRÄNNVIN (Boss efter Kvarter 10):** `64×64`-boss med egen livmätare som kastar molotovcocktails med splash damage och brinnande eldpölar. Vid 75 %, 50 %, 25 % och 10 % HP visslar han in förstärkning med allt tåligare banditer — lockar du in dem i hans eld saktas de ner och tar skada. När baronen faller flyr alla kvarvarande banditer och spelet loopar tillbaka till Kvarter 1 med ökad svårighetsgrad.

## Kontroller

### 6-knappars Keypad (`main.sh` / `--keypad6`)

```text
| 1 | 2 | 3 |
| 4 | 5 | 6 |
```

- `2` = Upp · `4` = Vänster · `5` = Ner · `6` = Höger · `1` eller `3` = Skjut / Bekräfta

Standardtangentbord (`Piltangenter` / `W A S D`, `SPACE` / `ENTER`, `M` för musik, `CTRL + Q` för att avsluta) fungerar alltid samtidigt i bakgrunden för felsökning.

## Inställningar & Det Slutna Sällskapet

Välj **INSTÄLLNINGAR** i huvudmenyn (sparas i `settings/settings.json`):

- **MUSIK:** `AV` / `LÅG` / `NORMAL` / `HÖG`
- **LJUDEFFEKTER:** `AV` / `LÅG` / `NORMAL` / `HÖG`
- **FILMKORN:** `PÅ` / `AV`
- **SKALNING:** `ANPASSA`, `FYLL SKÄRM` eller `HELTAL`
- **VISA KONTROLLER:** Visar aktiv styrning
- **DET SLUTNA SÄLLSKAPET:** Kodskyddad operatörsmeny där du kan justera **SVÅRIGHETSSKALA** (`0.75x–1.5x`), **STARTLIV** (`300–750`), **TIDPRESS** (`AV` / `LÅG` / `NORMAL` / `HÖG`), **LOOP-UPPTRAPPNING** (`+10%–+30%`) och **WHISKY-YRSEL** (`0s–4s`), samt köra **ÅTERSTÄLL STANDARDVÄRDEN** eller **ÅTERSTÄLL ORDNINGEN I FINSPÅNG** (återställer `data/highscores.json`).

### Hemlig knackning till Det Slutna Sällskapet

**`UPP → UPP → NER → NER → VÄNSTER → HÖGER → SKJUT`**

- **6-knappars keypad:** `2` `2` `5` `5` `4` `6` `1` (eller `3` som sista knapp)
- **Standardtangentbord:** `↑` `↑` `↓` `↓` `←` `→` `SPACE` (eller `ENTER` / `W A S D`)

## Felsökning

Vid oväntade fel sparas en fullständig rapport i `logs/crash.log`.

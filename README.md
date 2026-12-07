# FINSPÅNG - 1925 (Raspberry Pi-paket)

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
│   ├── settings.json                       # Sparade inställningar (musik, SFX, filmkorn, skalning)
│   └── controls.keypad6.example.json       # Exempel på anpassad keypad6-konfiguration
├── sound/
│   └── README.txt                          # Reserverad för framtida ljudfiler (ljud syntetiseras i kod)
├── data/
│   └── highscores.json                     # Poänglista (Topp 5)
├── logs/
│   └── .gitkeep                            # Plats för eventuella crash.log
└── assets/
    └── .gitkeep                            # Plats för t.ex. Limelight-Regular.ttf
```

## Installation på Raspberry Pi

Med Raspberry Pi OS (rekommenderas med systempaket eller `.venv`):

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

`main.sh` startar `src/chicago_1925.py --keypad6` (och använder automatiskt `.venv/bin/python3` om du skapat en `.venv`, annars `python3`). Du kan skicka med extra flaggor direkt till `./main.sh`:

```bash
./main.sh --resolution 1024x576
./main.sh --windowed --resolution 1024x576
```

### Tillgängliga startflaggor

| Flagga | Beskrivning |
| :--- | :--- |
| `--windowed` | Kör i skalbart fönsterläge istället för helskärm |
| `--resolution WxH` | Ange fysisk skärm-/fönsterupplösning (t.ex. `1024x576`, `1920x1080`) |
| `--keypad6` | Aktiverar 6-knappars keypad-läge (slås på automatiskt via `main.sh`) |
| `--controls <fil>` | Läser in en anpassad JSON-fil för knappar (annars `settings/controls.json` om den finns) |

## Kontroller

### 6-knappars Keypad (`main.sh` / `--keypad6`)

```text
| 1 | 2 | 3 |
| 4 | 5 | 6 |
```

- `2` = Upp
- `4` = Vänster
- `5` = Ner
- `6` = Höger
- `1` eller `3` = Skjut / Bekräfta

Standardtangentbord (`Piltangenter` / `W A S D`, `SPACE` / `ENTER`, `M` för musik, `CTRL + Q` för att avsluta) fungerar alltid samtidigt i bakgrunden för felsökning.

## Inställningsmenyn

Välj **INSTÄLLNINGAR** i huvudmenyn (sparas i `settings/settings.json`):

- **MUSIK:** `PÅ` / `AV`
- **LJUDEFFEKTER:** Volymsteg `AV` / `LÅG` / `NORMAL` / `HÖG`
- **FILMKORN:** `PÅ` / `AV` (stänger av/på korn och vertikala filmrepor för extra prestandamarginal)
- **SKALNING:** `ANPASSA` (proportionerlig med svarta kanter), `FYLL SKÄRM` eller `HELTAL`
- **VISA KONTROLLER:** Visar aktiv styrning
- **ÅTERSTÄLL ORDNINGEN I FINSPÅNG:** Kodskyddad återställning av `data/highscores.json`

## Återställa ordningen i Finspång (hemlig kod)

För att förhindra oavsiktlig radering av high score krävs följande 7-stegskod:

**`UPP → UPP → NER → NER → VÄNSTER → HÖGER → SKJUT`**

- **6-knappars keypad:** `2` `2` `5` `5` `4` `6` `1` (eller `3` som sista knapp)
- **Standardtangentbord:** `↑` `↑` `↓` `↓` `←` `→` `SPACE` (eller `ENTER` / `W A S D`)

Fel knapptryckning avbryter inmatningen direkt utan att ändra poänglistan.

## Felsökning

Vid oväntade fel sparas en fullständig rapport i `logs/crash.log`.

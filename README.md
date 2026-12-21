# FULAST I FINSPÅNG (1925)

Ett svartvitt **1925 film noir**-arkadspel i Python och Pygame, primärt byggt för att köras på **arkadmaskin (Raspberry Pi)** med dubbla **DragonRise "Zero Delay" USB-kontroller** för 1–2 spelare — med 6-knappars keypad och tangentbord som redundans/felsökningsläge.

## Katalogstruktur

```text
chicago/
├── LICENSE                                 # MIT-licens
├── main.sh                                 # Startskript (stöder --arcade och --keypad6)
├── requirements.txt                        # Externa beroenden (pygame)
├── README.md
├── src/
│   └── chicago_1925.py                     # Spelets källkod
├── settings/
│   ├── settings.json                       # Sparade inställningar (musik, SFX, filmkorn, skalning, operatör)
│   ├── controls.json                       # Sparad arkadkonfiguration (spakordning, axlar, K1–K6)
│   └── controls.keypad6.example.json       # Exempel på anpassad keypad6-konfiguration
├── sound/
│   └── README.txt                          # Lägg scream.mp3 här för eget dödsskrik
├── data/
│   └── highscores.json                     # Dubbla topplistor (SOLO & CO-OP, Topp 5 vardera)
├── logs/
│   └── .gitkeep                            # Plats för eventuella crash.log
└── assets/
    └── .gitkeep                            # Plats för t.ex. Limelight-Regular.ttf
```

## Installation & Start på Raspberry Pi

```bash
# Alternativ A: Via Raspberry Pi OS apt (snabbast på Pi)
sudo apt update && sudo apt install -y python3-pygame

# Alternativ B: Via Python virtualenv + pip
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

Gör `main.sh` körbar första gången:

```bash
chmod +x main.sh
```

Starta spelet i **arkadläge** (rekommenderat på arkadkabinettet):

```bash
./main.sh --arcade
```

Du kan kombinera med extra flaggor direkt till `./main.sh`:

```bash
./main.sh --arcade --resolution 1024x576
./main.sh --windowed --resolution 1024x576
./main.sh --boss
```

### Tillgängliga startflaggor

| Flagga | Beskrivning |
| :--- | :--- |
| `--arcade` | Aktiverar arkadkabinettsläge (standard via `./main.sh`: dubbla DragonRise-spakar, Hot-Join för Spelare 2 och menyn `ARKADKONTROLLER`) |
| `--keypad6` | Redundansläge för 6-knappars keypad (skickas explicit vid behov, t.ex. `./main.sh --keypad6`) |
| `--windowed` | Kör i skalbart fönsterläge istället för helskärm |
| `--resolution WxH` | Ange fysisk skärm-/fönsterupplösning (t.ex. `1024x576`, `1920x1080`) |
| `--controls <fil>` | Läser in en anpassad JSON-fil för knappar (annars `settings/controls.json`) |
| `--boss` | Hoppar direkt till bossfajten mot **BARON BRÄNNVIN** |

### Autostart på Raspberry Pi (Desktop)

1. Slå på **Desktop Autologin** i `sudo raspi-config` (**System Options → Boot / Auto Login → Desktop Autologin**).
2. Skapa `~/.config/autostart/chicago.desktop`:

```ini
[Desktop Entry]
Type=Application
Name=Fulast i Finspang 1925
Exec=/bin/bash -c "sleep 2 && /home/pi/chicago/main.sh --arcade"
Path=/home/pi/chicago
Terminal=false
X-GNOME-Autostart-enabled=true
```

*(För Raspberry Pi OS Lite utan skrivbord kan man istället slå på **Console Autologin** och lägga `sleep 2 && /home/pi/chicago/main.sh --arcade` under `if [ "$(tty)" = "/dev/tty1" ]; then ... fi` i `~/.bash_profile`.)*

## Kontroller

### Primärt: Arkadkabinett (`--arcade` • DragonRise K1–K8)

Spelet är byggt för två DragonRise "Zero Delay" USB Arcade Encoders (**Spak 1** och **Spak 2**) med 6 knappar på ovansidan (`K1–K6`) och 2 fasta mode-knappar på framsidan (`K7–K8`):

- **Spak 1 / Spak 2:** Rörelse i 8 riktningar (navigering i menyer sker med Spak 1, samt Spak 2 när Spelare 2 matar in sina initialer).
- **Fritt mappbara knappar på ovansidan (`K1–K6`):**
  - `K1` (standard): **Skjut / Bekräfta** (stegar även till nästa ruta vid initialinmatning)
  - `K3` (standard): **Tillbaka i meny**
  - `K6` (standard): **Musik på / av**
- **Fasta framsideknappar (`K7–K8`, kan inte konfigureras bort):**
  - `K7`: **Start / Bekräfta** — på Spak 2 fungerar `K7` (eller Skjut) även som **Hot-Join** mitt under aktivt spel!
  - `K8`: **Tillbaka i meny** / **Musik på / av** i spel
  - `K7 + K8` samtidigt i spel: **Återgå till huvudmenyn**

Under **INSTÄLLNINGAR → ARKADKONTROLLER** (synligt med `--arcade` när minst en kontroll är inkopplad) kan du:
- **Identifiera Spak 1 & 2** och **byta plats** på dem.
- **Invertera X / Y** eller **rotera 90° (`X <-> Y`)** per spak med live-testare.
- **Mappa om `K1–K6`** fritt per spak.

### Alternativ / Redundans: 6-knappars Keypad & Tangentbord

Om arkadspakar inte är inkopplade fungerar spelet även som redundans med:

- **6-knappars Keypad (`--keypad6`):** `2` = Upp · `4` = Vänster · `5` = Ner · `6` = Höger · `1` eller `3` = Skjut / Bekräfta.
- **Standardtangentbord:** `Piltangenter` / `W A S D` för rörelse, `SPACE` / `ENTER` för Skjut / Bekräfta, `M` för musik, `ESC` för tillbaka och `CTRL + Q` för att avsluta.

## 2-spelare Co-op, Highscore & Spelmekanik

- **Hot-Join & Co-op-balans:** Spelare 2 kan hoppa in när som helst under en runda genom att trycka `K7` (eller Skjut) på Spak 2. Båda spelarna får tydliga **`P1` / `P2`**-brickor ovanför huvudet och egen status i topplisten. Banditdörrarna spawnar snabbare och Baron Brännvin får `+50 %` HP när två spelare är aktiva. Om ena spelaren stupar fortsätter rundan och den fallne återupplivas med 50 % liv vid nästa kvarter.
- **LAN-spel över Wi-Fi (`GÅ MED I SPEL` utan `--arcade`):** Enheter på samma nätverk hittar värden automatiskt via UDP (port `47777`/`47778`) med full synk av boss, molotovs, eldpölar, rullande ekfat, lådor/fat, spritfläckar och whisky. Lobbyn visar varje värds **SemVer**-version (`vMAJOR.MINOR.PATCH`) och markerar inkompatibla versioner (annan `MAJOR`) som utgråade.
- **Dubbla rullande highscore-tavlor (`SOLO` & `CO-OP`):** Startskärmen rullar automatiskt mellan **SOLO** och **CO-OP** var 5:e sekund (kan även bläddras med vänster/höger). Så fort Spelare 2 ansluter räknas rundan som Co-op. Vid Co-op-rekord matar Spelare 1 och Spelare 2 in sina egna 3 initialer i tur och ordning (`ABC / DEF`). Vid inmatning stegar Skjut-knappen fram fält för fält och sparar först på tredje bokstaven.
- **Smuggelsprit / Whisky (från Kvarter 4):** Flaskor märkta `XXX` stjäl **45 liv** och ger `BERUSAD` (omvänd styrning) om du plockar upp dem. Skjuter du sönder flaskor eller ekfat bildas spritfläckar som kan antändas till eld.
- **Kaffe & Runda 2+:** Runda 1 har upp till 2 kaffekoppar per bana. Från **Runda 2** flyttas nyckel/föremål om och bara **1 kaffekopp** finns kvar; från **Runda 3** finns **0 kaffe** på vanliga banor.
- **BARON BRÄNNVIN (Boss efter Kvarter 10):** `48×48`-boss med egen livmätare, molotovcocktails i färg, rullande ekfat som knuffar både spelare och banditer, samt förstärkningsvågor vid 75 %, 50 %, 25 % och 10 % HP.

## Inställningar & Det Slutna Sällskapet

Under **INSTÄLLNINGAR** i huvudmenyn (sparas i `settings/settings.json`):

- **MUSIK / LJUDEFFEKTER:** `AV` / `LÅG` / `NORMAL` / `HÖG`
- **FILMKORN:** `PÅ` / `AV`
- **SKALNING:** `ANPASSA`, `FYLL SKÄRM` eller `HELTAL`
- **VISA KONTROLLER:** Visar aktiv styrning
- **ARKADKONTROLLER:** Konfiguration av Spak 1 & 2 (endast med `--arcade`; utgråat om ingen enhet är ansluten)
- **DET SLUTNA SÄLLSKAPET:** Kodskyddad operatörsmeny för **SVÅRIGHETSSKALA** (`0.75x–2.0x`; på `2.0x` kräver vanliga banditer 2 träffar), **STARTLIV** (`300–750`), **TIDPRESS**, **LOOP-UPPTRAPPNING**, **WHISKY-YRSEL**, samt återställning av standardvärden och båda highscore-tavlorna.

### Hemlig knackning till Det Slutna Sällskapet

**`UPP → UPP → NER → NER → VÄNSTER → HÖGER → SKJUT`**

- **Arkadspak:** `↑` `↑` `↓` `↓` `←` `→` `K1` (eller konfigurerad Skjut-knapp)
- **6-knappars keypad:** `2` `2` `5` `5` `4` `6` `1` (eller `3`)
- **Standardtangentbord:** `↑` `↑` `↓` `↓` `←` `→` `SPACE` (eller `ENTER` / `W A S D`)

## Eget dödsskrik (`sound/scream.mp3`)

Om du placerar en egen ljudfil i `sound/scream.mp3` (eller `.ogg`/`.wav`) används den automatiskt som dödsskrik istället för det inbyggda syntetiserade skriket.

## Felsökning & Licens

- Vid oväntade fel sparas en fullständig rapport i `logs/crash.log`.
- Projektet är licensierat under [MIT License](LICENSE).

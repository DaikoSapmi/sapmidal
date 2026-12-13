# Sápmi dál

Samisk nyhetsoversikt som henter ferske RSS-strømmer fra samiske redaksjoner og genererer en lettvekts statisk forside (index.html) og JSON-strøm (nyheter.json).

![Skjermdump av Sápmi dál](docs/screenshot.jpg)

## Installer Docker

**Mac**
1. Last ned Docker Desktop fra https://www.docker.com/products/docker-desktop/ (velg Apple Silicon eller Intel).
2. Åpne `.dmg`-filen og dra Docker-ikonet til Programmer.
3. Åpne Docker Desktop og vent til hvalikonet i menylinjen slutter å bevege seg – så viser ikonet at Docker kjører.

**PC (Windows)**
1. Last ned Docker Desktop fra https://www.docker.com/products/docker-desktop/.
2. Kjør installasjonsfilen og følg veiledningen (krever WSL 2 – installøren setter dette opp).
3. Start Docker Desktop. Du trenger ikke å logge inn – velg «Continue without signing in» for å kjøre lokalt.

**PC (Linux)**
1. Følg offisiell instruks: https://docs.docker.com/engine/install/

## Last ned prosjektet

Hent prosjektmappen i terminalen:

    git clone https://github.com/DaikoSapmi/sapmidal.git && cd sapmidal

Alternativt kan du klikke på den grønne **Code**-knappen på GitHub-siden og velge **Download ZIP**, og pakke ut zip-filen.

## Kjør lokalt med Docker

Åpne et terminalvindu i mappen med prosjektet og kjør:

    docker compose up -d --build

Når containeren har startet, åpner du nettsiden i nettleseren på:

**http://localhost:8000**

Første oppstart tar 5–10 sekunder mens nyhetene hentes. For å stoppe containeren igjen kjører du:

    docker compose down

## Kiosk-visning

`kiosk.html` er en fullskjerm-visning bygget for skjermer og tabletter: de 20 siste nyhetene vises én og én, hver i 20 sekunder, med stor og godt lesbar tekst. Åpne `http://<server>:8000/kiosk.html` og trykk F11 for fullskjerm. Klikk eller piltastene hopper til forrige/neste nyhet, og visningen loader seg på nytt hver time.

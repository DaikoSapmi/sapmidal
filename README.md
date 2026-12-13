# Sápmi dál

Samisk nyhetsoversikt som henter ferske RSS-strømmer fra samiske redaksjoner og genererer en lettvekts statisk forside (index.html) og JSON-strøm (nyheter.json).

![Skjermdump av Sápmi dál](docs/screenshot.jpg)

## Installer Docker

**Mac**
1. Last ned Docker Desktop fra https://www.docker.com/products/docker-desktop/ (velg Apple Silicon eller Intel).
2. Åpne `.dmg`-filen og dra Docker-ikonet til Programmer.
3. Åpne Docker Desktop og vent til hvalikonet i menylinjen slutter å animate.

**PC (Windows)**
1. Last ned Docker Desktop fra https://www.docker.com/products/docker-desktop/.
2. Kjør installfilen og følg veiledningen (krever WSL 2 – installøren setter dette opp).
3. Start Docker Desktop og logg inn.

**PC (Linux)**
1. Følg offisiell instruks: https://docs.docker.com/engine/install/

## Kjør lokalt med Docker

Åpne et terminalvindu i mappen med prosjektet og kjør:

    docker compose up -d --build

Når containeren har startet, åpner du nettsiden i nettleseren på:

**http://localhost:8000**

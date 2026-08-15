# Gratis automatische agenda voor FC Winterswijk 1

Deze repository maakt dagelijks een iCalendar-feed (`.ics`) van het openbare programma van FC Winterswijk 1 op Voetbal.nl. GitHub Actions draait gratis voor een kleine publieke repository en GitHub Pages publiceert de kalender als vaste URL.

## Eenmalige installatie

1. Maak op GitHub een **publieke repository**, bijvoorbeeld `fcw-calendar`.
2. Upload de inhoud van deze map naar de repository, inclusief `.github/workflows/update-calendar.yml`.
3. Open op Voetbal.nl de pagina **FC Winterswijk 1 > Programma** en kopieer de volledige URL uit je browser.
4. Ga in GitHub naar **Settings > Secrets and variables > Actions > Variables > New repository variable**.
5. Naam: `SOURCE_URL`. Waarde: de volledige Voetbal.nl-programma-URL uit stap 3.
6. Ga naar **Actions > Update FC Winterswijk 1 calendar > Run workflow** en start hem eenmaal handmatig.
7. Controleer dat `docs/fc-winterswijk-1.ics` is aangemaakt.
8. Ga naar **Settings > Pages**. Kies **Deploy from a branch**, branch `main`, folder `/docs`.

Je agenda-URL wordt daarna normaal gesproken:

`https://JOUW-GITHUB-NAAM.github.io/fcw-calendar/fc-winterswijk-1.ics`

De workflow controleert Voetbal.nl iedere nacht. Als datum/tijd wijzigt, wordt dezelfde kalenderfeed bijgewerkt. Het daadwerkelijke moment waarop je telefoon die verandering toont hangt ook af van de verversfrequentie van Apple/Google/Outlook.

## Toevoegen aan agenda

### iPhone / Apple Agenda
Open **Instellingen > Apps > Agenda > Agenda-accounts > Voeg account toe > Andere > Voeg agenda-abonnement toe** en plak de `.ics`-URL.

### Google Calendar
Gebruik op desktop **Andere agenda's > + > Via URL** en plak de `.ics`-URL. Google bepaalt zelf wanneer externe agenda-abonnementen opnieuw worden opgehaald.

### Outlook
Kies **Agenda toevoegen > Abonneren via internet/web** en plak de `.ics`-URL.

## Waarom de URL nog één keer handmatig nodig is

Voetbal.nl toont het programma openbaar, maar de directe teampagina is dynamisch en de unieke teamroute is niet betrouwbaar via zoekmachines te achterhalen. De generator gebruikt daarom exact de openbare pagina die jij zelf in Voetbal.nl opent. Er zijn geen Voetbal.nl-inloggegevens of betaalde kalender-token nodig.

## Veiligheidsmechanisme

Als Voetbal.nl de pagina-opmaak verandert en het script geen wedstrijden meer kan herkennen, **overschrijft het niet stilletjes je agenda met een lege kalender**. De GitHub Action faalt dan zichtbaar. Het script probeert eerst openbare JSON-antwoorden van de pagina te herkennen en valt daarna terug op de zichtbare paginatekst.

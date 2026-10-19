# 🐱 De Schaal van M • Interactief Mediawijs Leerplatform

Welkom bij het interactieve webplatform van **De Schaal van M**, ontworpen voor het basisonderwijs in Vlaanderen en Nederland. Het platform bevat speelse en educatieve minigames, missies, kluiskrakers en quizzen, opgedeeld per graad.

---

## 🌟 Overzicht van de Graden

De website is opgedeeld in drie afzonderlijke, leeftijdsgerichte leerwerelden:

| Graad | Doelgroep | Mascotte / Thema | Kenmerken | Bestand |
|---|---|---|---|---|
| **1e Graad** | 1e & 2e leerjaar (6-8j) | 🐱 **Kritikat** Speuravontuur | Ingebouwde voorleesstem (Web Speech API), extra grote knoppen, 7 vrolijke missies, printklaar diploma | [`1e-graad.html`](1e-graad.html) |
| **2e Graad** | 3e & 4e leerjaar (8-10j) | 🚀 **Cyberdetective** Expeditie | Factcheck Lab (nepnieuws), Wachtwoord kluiskraker, Stop cyberpesten, Boss Battle tegen de Chat-Trol | [`2e-graad.html`](2e-graad.html) |
| **3e Graad** | 5e & 6e leerjaar (10-12j) | ⚡ **Mediawijs Master** Expert | AI & Deepfakes, Algoritmes & filterbubbels, Phishing & 2FA, Dark Patterns, Battle tegen de Data-Titan | [`3e-graad.html`](3e-graad.html) |

Het centrale startpunt voor kinderen en leerkrachten is het portaal: **[`index.html`](index.html)**.

---

## 🚀 Snelstart: Lokaal Uitproberen

Je hebt alleen Node.js of een gewone webbrowser nodig:

### Optie A: Met de ingebouwde npm scripts (Aanbevolen)
```bash
# Start de lokale testserver op http://localhost:5000
npm start
```

### Optie B: Met de Firebase Emulator
```bash
npm run serve
# of: npx firebase-tools emulators:start --only hosting
```

### Optie C: Direct in de browser
Dubbelklik simpelweg op `index.html` in Windows Verkenner om de site te openen.

---

## 🔥 Hosten via Firebase Hosting

Het project is volledig geconfigureerd voor **Firebase Hosting** via `firebase.json` en `.firebaserc`.

### Stap 1: Eenmalig inloggen bij Firebase
Open PowerShell in deze map en voer uit:
```bash
npx firebase-tools login
```
*(Er opent een browservenster waarin je inlogt met je Google/Firebase-account).*

### Stap 2: Koppel je Firebase-project
Als je al een project hebt aangemaakt in de [Firebase Console](https://console.firebase.google.com/):
```bash
npx firebase-tools use <jouw-project-id>
```
*Tip: Heb je nog geen project? Maak er gratis een aan op [console.firebase.google.com](https://console.firebase.google.com) en activeer 'Hosting'.*

### Stap 3: Live zetten op het internet!
```bash
npm run deploy
# of: npx firebase-tools deploy --only hosting
```
Na enkele seconden krijg je de publieke URL (bijvoorbeeld `https://jouw-project-id.web.app`).

---

## 🐙 Synchroniseren via GitHub

De Git repository is lokaal geïnitialiseerd. Volg deze stappen om je project aan GitHub te koppelen:

### Stap 1: Maak een lege repository aan op GitHub
1. Ga naar [github.com/new](https://github.com/new)
2. Geef de repository een naam (bijvoorbeeld `schaal-van-m`)
3. Kies **Public** of **Private**
4. Laat "Add README" en ".gitignore" **uitgevinkt** (deze bestaan al lokaal)
5. Klik op **Create repository**

### Stap 2: Koppel je lokale repository en push
Voer de volgende commando's uit in PowerShell (vervang `JOUW_GEBRUIKERSNAAM` door jouw GitHub naam):

```bash
git branch -M main
git remote add origin https://github.com/JOUW_GEBRUIKERSNAAM/schaal-van-m.git
git push -u origin main
```

### Automatische Deploy via GitHub Actions
Er is al een workflow klaargezet in `.github/workflows/firebase-hosting-merge.yml`. Zodra je een Firebase Service Account token toevoegt aan je GitHub Secrets (`FIREBASE_SERVICE_ACCOUNT`), wordt elke `git push` naar `main` automatisch live gezet op Firebase Hosting!

---

## 📁 Bestandsstructuur

```text
SchaalvanM/
├── index.html                   # Het interactieve hoofdplatform & graadkiezer
├── 1e-graad.html                # 1e graad interactief speuravontuur (met voorleesstem)
├── 2e-graad.html                # 2e graad expeditie met Trol Boss Battle
├── 3e-graad.html                # 3e graad expert challenge (AI, algoritmes, Data-Titan)
├── firebase.json                # Firebase Hosting configuratie (routes, cache, cleanUrls)
├── .firebaserc                  # Firebase projectinstellingen
├── .gitignore                   # Uitgesloten bestanden voor Git
├── package.json                 # Handige scripts (serve, deploy, login)
├── .github/
│   └── workflows/
│       └── firebase-hosting-merge.yml  # Automatische GitHub Actions deployment
└── README.md                    # Deze handleiding
```

---

## 👩‍🏫 Didactische Tips voor de Klas

1. **Digibord of Individueel:** De spellen werken uitstekend als klassikaal spel op het digibord of individueel op tablets/Chromebooks.
2. **Kringgesprek:** Na elk spel kunnen de vragen uit de leerkrachtenhandleiding in de klas besproken worden.
3. **Diploma:** Aan het einde kunnen leerlingen hun naam invoeren en direct een diploma afdrukken of opslaan als PDF.


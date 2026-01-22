# LectureFlow Bot

**Nota linguistica:** UI e messaggi del bot restano in italiano. I contenuti derivati dall'audio preservano la lingua originale senza traduzione.

## Setup

1. Entra nella cartella del progetto:
   ```
   cd lectureflow-bot
   ```
2. Crea un virtual environment e attivalo:
   ```
   python -m venv .venv
   .\.venv\Scripts\Activate.ps1
   ```
3. Installa le dipendenze:
   ```
   pip install -r requirements.txt
   ```
4. Configura le variabili d'ambiente copiando `.env.example` in `.env`.
5. Crea il database PostgreSQL e applica le migrazioni:
   ```
   psql "$DATABASE_URL" -f src/db/migrations.sql
   psql "$DATABASE_URL" -f src/db/migrations_002_bilingual.sql
   psql "$DATABASE_URL" -f src/db/migrations_003_business_english.sql
   psql "$DATABASE_URL" -f src/db/migrations_004_retry.sql
   ```
6. Avvia il bot (PowerShell):
   ```
   cd "C:\Users\user\Documents\NOVETEKMOS\ELENA P\LAVORO\COMMERCIALE ESTERO\EDUSCRIBE\lectureflow-bot"
   .\.venv\Scripts\Activate.ps1
   python -m src.main
   ```

## FFMPEG
`pydub` richiede **ffmpeg** per alcune operazioni audio. Installalo separatamente e assicurati che `ffmpeg` sia nel `PATH`.

## Lingue miste
Il bot supporta lezioni miste Italiano + English senza traduzione.
Puoi impostare la modalita' con:
```
/langmode auto | it | en
```
Regole:
- Non traduce automaticamente
- Non mescola lingue nello stesso punto/elenco

## Modalita' corso
Puoi impostare il tipo di corso:
```
/coursetype
```
Tipi disponibili:
- Standard: riassunto classico
- Business English: riassunto solo della parte italiana, elenco completo della parte inglese (verbatim), e coppie EN → IT con timecode (senza traduzione automatica)

## Retry senza re-upload
Se un'elaborazione fallisce puoi riprovare senza caricare di nuovo il file:
```
/upload
```
Il bot propone di riutilizzare il file non elaborato, caricare un nuovo file o eliminare la bozza.
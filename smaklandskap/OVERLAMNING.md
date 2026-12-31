# Smaklandskapet: till grundchatten

Mappen `smaklandskap/` är en färdig sida (`vinografi.se/smaklandskap/`). Den använder index.html:s CSS och världskartans `data.js`. Formuläret för besökarnas smakbeskrivningar skickar redan till Web3Forms med samma nyckel som index.html.

Mappen läggs i repots rot. `bygg_sajt()` kopierar den till `_site/` av sig själv. Två saker återstår.

## 1. Knappen i index.html

Lägg den här raden överst i VISA SOM (`#analysSection`):

```html
<div class="layer-row">
  <button class="analys-pill active">Världskarta</button>
  <a class="analys-pill" href="/smaklandskap/">Smaklandskap</a>
</div>
```

## 2. Stegen i uppdatera.yml

Lägg in dem efter "Kör uppdateringen" och före "Spara ändringar i repot". I det steget ändras `git add -A data` till `git add -A data smaklandskap/landskap.json`.

```yaml
      - name: Besökarnas beskrivningar (varje natt)
        run: python smaklandskap/pipeline/besokare.py smaklandskap/besokare.xlsx _site/smaklandskap/besokare.json

      - name: Ska kartan byggas? (den 1:a i månaden eller manuellt)
        id: dag
        run: |
          if [ "$(date +%d)" = "01" ] || [ "${{ github.event_name }}" = "workflow_dispatch" ]; then echo "bygg=ja" >> $GITHUB_OUTPUT; fi

      - uses: actions/setup-python@v5
        if: steps.dag.outputs.bygg == 'ja'
        with:
          python-version: '3.13'

      - name: Smaklandskapets karta
        if: steps.dag.outputs.bygg == 'ja'
        run: |
          pip install -r smaklandskap/pipeline/requirements.txt
          cd smaklandskap
          sh pipeline/kor.sh "$(ls ../master/*.xlsx | tail -1)" "$(date +%F)" ../_site/data.js || echo "Bygget misslyckades, förra kartan ligger kvar"
          cp landskap.json ../_site/smaklandskap/
```

Kartan byggs bara en gång i månaden, eftersom den ritas om helt varje gång och vinerna annars skulle flytta. Versionerna i `requirements.txt` är låsta av samma skäl. Indata är masterfilen som uppdatera.py redan skriver.

Inga tankstreck (– eller —) i någon text på sajten.

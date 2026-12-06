# Begära ut uppgifter om ekonomiska intressen

Båda registren är allmänna handlingar. Du behöver inte uppge vem du är eller varför du vill ha dem (offentlighetsprincipen).
Be om dem **i elektronisk form**. Annars kan myndigheten ta betalt för papperskopior från och med sida 10.

När svaret kommer: fyll i `manuell_data/intressen.json` och kör `python build.py`.

---

## 1. Riksdagens ekonomiska register (ledamöter)

**Till:** registrator.riksdagsforvaltningen@riksdagen.se
(adressen finns på riksdagen.se/sv/kontakta-riksdagen/)

**Ämne:** Begäran om allmän handling – ekonomiska registret

> Hej,
>
> Jag begär att få ta del av Riksdagsförvaltningens register över riksdagsledamöternas åtaganden och ekonomiska intressen (lagen 1996:810) i dess aktuella lydelse, för samtliga ledamöter.
>
> Om det är möjligt vill jag gärna ha uppgifterna i elektronisk form, helst i ett maskinläsbart format (t.ex. Excel eller CSV), annars som PDF.
>
> Om ni bedömer att någon del av handlingen omfattas av sekretess ber jag om ett skriftligt, överklagbart beslut för den delen.
>
> Vänliga hälsningar
> [namn – valfritt]

---

## 2. Regeringskansliets förteckning (statsråd)

**Till:** Regeringskansliets registrator. Kontaktvägar finns på regeringen.se/kontakt/

**Ämne:** Begäran om allmän handling – statsrådens anmälda innehav och uppdrag

> Hej,
>
> Jag begär att få ta del av följande allmänna handlingar avseende statsråden i den regering som tillträdde den 4 december 2026:
>
> 1. Den aktuella förteckningen över statsrådens innehav av finansiella instrument och förändringar av dessa (enligt lagen 2018:1625 om skyldighet för vissa offentliga funktionärer att anmäla innehav av finansiella instrument).
> 2. Den sammanställning som görs av statsrådens anmälningar om tidigare anställningar, uppdrag och engagemang i företag.
>
> Jag tar gärna emot handlingarna i elektronisk form.
>
> Om ni bedömer att någon del omfattas av sekretess ber jag om ett skriftligt, överklagbart beslut för den delen.
>
> Vänliga hälsningar
> [namn – valfritt]

---

### Bra att veta

- Myndigheten ska hantera begäran **skyndsamt**, i regel inom några dagar.
- Nya statsråd har just tillträtt, så Regeringskansliets förteckning för dem kan vara ofullständig de första veckorna.
- Skriv i `kalla` och `handling_daterad` i `intressen.json` varifrån uppgifterna kommer och hur gamla de är. Sidan visar det för läsarna.

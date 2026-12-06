# Insyn – vad gör regeringen?

En statisk webbplats som samlar öppen data om regeringens statsråd och riksdagens ledamöter: vilka de är, vilka motioner de har lämnat, hur de röstat i riksdagen och vilka uppdrag och kopplingar de har haft.

## Kör

```
python build.py                                # hämtar data → site/data/
python -m http.server 8765 --directory site    # öppna http://localhost:8765
```

`build.py` cachar API-svaren i `.cache/` i 20 timmar (ändra med miljövariabeln `INSYN_CACHE_TIMMAR`, `-1` = använd alltid cachen).
Gamla riksmötens voteringspaket sparas för alltid. Regeringslistan hämtas alltid färsk.

## Publicering

Sidan publiceras på GitHub Pages av arbetsflödet `.github/workflows/publicera.yml`. Det körs vid varje push till `main`, varje natt kl. 04 UTC, och manuellt under fliken *Actions*.
Datan (`site/data/`) checkas inte in, utan byggs på nytt varje gång.

## Källor

| Data | Källa |
|---|---|
| Statsråd, titlar, departement | regeringen.se/sveriges-regering/ (skrapas) |
| Personuppgifter, biografi, uppdrag | data.riksdagen.se/personlista |
| Motioner | data.riksdagen.se/dokumentlista (doktyp=mot) |
| Voteringar | data.riksdagen.se/dataset/votering (ett CSV-paket per riksmöte, 2014/15–) + betänkandetitlar |

Riksdagens API skickar inga CORS-headers, så webbläsaren kan inte hämta datan direkt.
Därför byggs datan i förväg till statiska JSON-filer, vilket också gör sidan snabb och gratis att hosta.

## Bra att veta

- **Statsråd röstar inte.** En ersättare tar platsen i kammaren, så röstdatan visar personens tid som vanlig ledamot (från 2014).
- **Ekonomiska intressen:** Riksdagens ekonomiska register och Regeringskansliets förteckning över statsrådens innehav är allmänna handlingar, men de publiceras inte på nätet. Riksdagen röstade nej till att publicera registret i januari 2026 (bet. 2025/26:KU19 p. 10). Sidan visar därför:
  - bolag som nämns i biografierna, utplockade automatiskt
  - uppgifter som begärts ut och förts in i `manuell_data/intressen.json`. Se [BEGARAN.md](BEGARAN.md)
  - hur partierna röstade om att publicera registret

- **Röster mot partiet:** i varje votering räknas partilinjen som det vanligaste alternativet (Ja, Nej eller Avstår) bland partiets närvarande ledamöter. Är det oavgjort inom partiet räknas ingen linje.
- **Närvaro** gäller de senaste 12 månaderna.

## Idéer framåt

- Bolagsverket: slå upp organisationsnummer och nuvarande styrelse för bolagen i biografierna
- Propositioner och skriftliga frågor/interpellationer som statsrådet besvarat

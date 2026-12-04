# Design

Syfte: Beskriva gränssnittets designsystem som det är byggt: principerna, navigeringen, sidornas uppbyggnad, de delade
komponenterna, reglerna för text och tillgänglighet och måtten som sidorna ska hålla.

Läs detta när: Du bygger eller ändrar en sida i webbappen, skriver text som användarna ser eller granskar gränssnittet.

Hör ihop med: [PoC](poc.md), [Arkitektur](architecture.md), [AI-uppgifterna](ai-tasks.md),
[Beslut 0002](decisions/0002-react-and-astryx.md), [Beslut 0007](decisions/0007-poc-login-persona-picker.md),
[Målbild för gränssnittet](direction.md), [`frontend/AGENTS.md`](../frontend/AGENTS.md) (engelska)

Målbilden är ritad i Claude Design: [Anbudshjälpen – målbild](https://claude.ai/artifact/YZUesFY9gAH4MiBALTuseW), som är
privat tills den delas. Den här sidan beskriver det som är byggt i `frontend/src`. Säger sidan och koden olika har koden
rätt. Skälen bakom besluten och utgångsläget före står i [Målbild för gränssnittet](direction.md), som kodkommentarerna
hänvisar till med avsnittsnummer.

## Grunden

Gränssnittet byggs med Astryx och Eneo-temat ([beslut 0002](decisions/0002-react-and-astryx.md)). Eneo-accenten
(#004595), systemtypsnittet och tillgänglighetsöverstyrningarna i `frontend/src/theme/eneo.theme.ts` ligger fast. Det
moderna kommer från ytor, hierarki och färre men tydligare val: ingen ny färg, inga gradienter och inga illustrationer.
Temat har ett ljust och ett mörkt läge. Användaren väljer under Utseende, i kontomenyn och i foten: Ljust, Mörkt eller
Automatiskt, som följer datorns eller telefonens inställning och är förvalt. Valet sparas i webbläsaren
(`frontend/src/shell/appearance.tsx`), och `frontend/public/appearance.js` sätter det innan sidan ritas, så att en sida i
mörkt läge inte blinkar ljust.

Hur koden skrivs, till exempel Astryx-komponenter i stället för egen layout och temafixar i `eneo.theme.ts`, står i
`frontend/AGENTS.md`. Se också [Ändra designen](#ändra-designen).

## Principer

1. **Svaret först, detaljerna sedan.** Varje vy börjar med ett besked: en siffra, en status och nästa steg. Detaljerna
   ligger i hopfällbara grupper med antalet i rubriken.
2. **En väg, inte en verktygslåda.** Upphandlingens sida har två numrerade steg: 1 Krav och 2 Granska. Frågor ställs
   i panelen Fråga AI, och anbudet lämnas i e-Avrop från kortet sist i Granska
   ([beslut 0024](decisions/0024-granska-ar-sista-steget.md)). Varje steg slutar med ett kort som leder vidare.
3. **Fristen är ankaret.** Samma fristblock används i listan, i korten, i sidhuvudet, bland påminnelserna och i
   inköparens kö: datumet stort, klockslaget och "om N dagar", med varningsfärg vid 7 dagar eller färre.
4. **Förtroende genom undantag.** Ursprungsraden säger en gång per vy vem som tog fram innehållet och hur källorna höll.
   Varje rad har bara en diskret länk, "s. 5". Bara avvikelser får ord, ikon och färg.
5. **En upplysning, på rätt plats.** Demobandet är en rad. Varje annan upplysning står där användaren kan agera på den:
   "Ladda inte upp riktiga anbud" vid uppladdningen, motorn i ursprungsraden och e-legitimationen på inloggningen.
6. **Telefonen först för företagaren.** 390 × 844 är den viktigaste vyn för företagarens sidor. Stegen och fristen ska
   synas på första skärmen.
7. **Ett kort, en handling.** Det som går att agera på för sig blir ett kort. En vy har högst en primärknapp, och
   knappar som upprepas i en lista är sekundära.
8. **Klarspråk utan expertord.** Företagarens vy har inga tekniska ord och inga CPV-koder utan benämning. Fackord
   förklaras vid klick.

## Ytor och pynt

Sidan vilar på en tonad bakgrund: mjuka sken i accentfärgen uppe till vänster och i lila uppe till höger som tonar ut
i bakgrundsfärgen och står still när sidan rullar. Toppraden släpper igenom lite av skenet. Korten har en tunn rand i
samma två färger längs överkanten, och sidans h1 har en kort rand under sig. Allt är pynt: text står på temats egna
ytor och färger, så kontrasten är den temat ger i ljust och mörkt läge. I tvingade färger och vid utskrift tas pyntet
bort. Reglerna står i `frontend/src/app.css` och bygger bara på temats tokens.

## Navigering

| Vem | Huvudmeny | Kontomeny (avataren) | Landar på |
|---|---|---|---|
| Företagare | Start · Upphandlingar · Regelhjälpen | Utseende, Företagsprofil, Påminnelser, Logga ut | Start |
| Inköpare | Inköp, med antalet att granska · Upphandlingar · Regelhjälpen | Utseende, Inställningar, Drift, Logga ut | Inköp › Att granska |
| Besökare | Upphandlingar · Regelhjälpen, och knappen "Logga in" | – | Upphandlingar |

Reglerna står i `frontend/src/shell/navigation.ts`. Adressen `/` skickar var och en till sin startsida, och efter
inloggningen kommer man tillbaka till sidan som bad om den (`?till=`).

**Telefon** (smalare än 640 px): rad 1 har logomärket, ordmärket och avataren. På sidorna i huvudmenyn har rad 2 de tre
valen som flikar, och på en detaljsida en tillbakalänk ("‹ Upphandlingar"). Det finns ingen hamburgermeny, och
sidhuvudet rullar bort med sidan.

| Adress | Sida |
|---|---|
| `/start` | Start. Den gamla adressen `/bevakning` leder hit, med sina parametrar kvar |
| `/upphandlingar` | Listan över upphandlingar. Sökningen och filtren står i adressen, så att en sökning går att dela: `?q=`, `?status=planned\|alla` (utan värde visas Öppna), `?kalla=`, `?kopare=`, `?passar=1`, `?sortera=frist\|publicerad\|relevans` och `?sida=` |
| `/upphandlingar/:id?flik=checklista\|granska` | Upphandlingens sida och dess steg. Värdena är kvar från före omgörningen, så `checklista` är steget Krav. `?flik=fraga` och `?fraga=…` öppnar Fråga AI, det senare med frågan ifylld, och `?flik=inlamning`, det borttagna steget Lämna in, öppnar Granska |
| `/fraga-ai/utskrift?amne=notice:<id>\|general` | Ett samtal i Fråga AI som utskriftsvy, utanför ramen ([beslut 0014](decisions/0014-fraga-ai-panel.md)); de gamla värdena `rules` och `profile` öppnar det allmänna samtalet |
| `/upphandlingar/:id?citat=…&sida=…&pastaende=…` | Öppnar källdialogen på upphandlingens sida. `?flik=underlag` öppnar underlaget på sida 1 |
| `/regelhjalpen?fraga=…` | Regelhjälpen, som ställer frågan direkt och sedan tar bort den ur adressen |
| `/profil` och `/paminnelser` | Företagsprofil och Påminnelser. Påminnelsemejlen länkar till `/paminnelser` |
| `/logga-in?till=…` | Val av demoperson ([beslut 0007](decisions/0007-poc-login-persona-picker.md)), och med labbläget på ett eget företag ([beslut 0010](decisions/0010-labblage-egna-foretag.md)) |
| Alla adresser, med `ACCESS_CODE` satt | Sidan "Ange accesskoden" ([beslut 0010](decisions/0010-labblage-egna-foretag.md)) i ramen, tills koden är inskriven: ett fält, "Fortsätt" och raden "Ingen riktig inloggning: koden är en enkel spärr för testmiljön." |
| `/inkop?flik=granska\|insikter\|anbudsgivare` | Inköp med flikarna Att granska, Företagens frågor och Möjliga anbudsgivare. `?flik=ny` öppnar "Ny upphandling", och `?flik=jobb` leder till Drift |
| `/inkop/checklistor/:id` | Granska checklista |
| `/inkop/drift` | Drift |
| `/inkop/installningar` | Inställningar ([beslut 0011](decisions/0011-installningar-granskning-valfri.md)) |

## Ramen

Varje sida visas i ramen `AppFrame` i `frontend/src/shell/`:

- **Demobandet** (`PhaseStrip`) står överst på varje sida och går inte att stänga
  ([beslut 0007](decisions/0007-poc-login-persona-picker.md)). Det är en rad på neutral yta med en gul token "Demo",
  texten "Påhittade företag och upphandlingar är märkta Fiktiv. AI kan ha fel – kontrollera alltid mot underlaget." och
  länken "Om demon och AI". På telefon står "Fiktiva uppgifter · AI kan ha fel" och "Mer". Länken öppnar en dialog med
  operatörens demotext och AI-upplysning (`GET /api/config`), vilken motor demon använder och varför riktiga anbud inte
  ska laddas upp. Sist i dialogen står växeln "Visa hur underlaget lästes", för den som visar demon: den sparas i
  webbläsaren som utseendevalet (`frontend/src/shell/readingTrace.ts`) och lägger till "Så lästes underlaget" på varje
  upphandlings sida.
- **Toppnaven** (`FrameHeader`, `MainNav`, `AccountMenu` och `Brand`) är 64 px hög på bredare skärmar och följer
  sidbehållarens bredd. Vald menypunkt har accentfärgad text i semibold och en accentlinje på 2 px under. Logomärket är
  Toppen: två vinklar i varandra som bildar ett A och pekar uppåt, den yttre vit och den inre klarblå (#4C82FF), på en
  nästan svart ruta (#0B1220). Rutan har egen bakgrund och ser likadan ut i ljust och mörkt läge. Märkets blå finns
  bara i märket, aldrig som accent- eller statusfärg. Kommunvapnet används inte utan klartecken.
- **Märket** är filen `frontend/public/favicon.svg`, som både toppnaven och webbläsarfliken visar. Från den bygger
  `npm run icons` (från `frontend/`) reservikonen `favicon.ico`, hemskärmsikonerna och manifestets ikoner i
  `frontend/public/` och README-loggan i `docs/assets/`. Ändras märket körs skriptet igen.
- **Sidan** (`Page`) har sidans enda h1, som får fokus efter en navigering i appen. Över h1 kan brödsmulor (bara på
  bredare skärmar) och en kort rad som "Granska checklista" stå. I rubrikraden kan en knapp stå, under den en ingress,
  och bredvid innehållet en högerspalt.
- **Foten** (`SiteFooter`): "Anbudshjälpen · Sundsvalls kommun · Om demon och AI", där länken öppnar samma dialog som
  demobandet, och sist på raden valet Utseende, som även den som inte har loggat in når. Foten står efter sidans `main`, inte i den, så att den är sidans enda `contentinfo` på översta nivån:
  `ModuleShell` lägger den efter Astryx `AppShell`. Den har en linje över sig och samma innehållslinje som toppnaven,
  och på en kort sida följer den direkt efter innehållet i stället för att stå under första skärmen. Målbildens länk
  till en tillgänglighetsredogörelse kommer när den sidan är skriven.

**Ytor och bredder.** Sidan ligger på temats grå bakgrund (`--color-background-body`). Det användaren agerar på ligger
på vita kort med 1 px kant, 12 px hörn och ingen skugga. Sidbehållaren är 1 152 px. Inköparens granskning av en
checklista är en arbetsyta på 1 344 px, och på den sidan följer demobandet, toppnaven och foten med till samma bredd. En
sida med högerspalt har innehållet och en spalt på 360 px med 32 px emellan, och under 1 024 px hamnar spalten under
innehållet. Formulär och löptext hålls till 640 eller 760 px, och telefonen har 16 px marginal. `Page` tar bredderna
640, 760, 960, 1 152 och 1 344. Bredderna och barhöjderna är tokens i temat, till exempel `--layout-container`,
`--layout-workspace`, `--layout-rail` och `--height-step-bar`.

**Färg har betydelse.** Accentfärgen betyder att något går att klicka på, och den visar vald menypunkt och valt steg.
Grönt betyder bra (Verkar passa, Ser bra ut, Granskad checklista). Gult betyder uppmärksamhet (Passar delvis, Bevis
saknas, frist inom 7 dagar, Demo). Rött betyder att något saknas eller är fel (Hittades inte). Grått är beskrivande
(Fiktiv, Stängd, Verkar inte passa, Kontrollera själv). Lila, cyan, teal och orange används inte för status. En status
har alltid ikon och ord, aldrig bara färg (`frontend/src/components/tokens.tsx`).

**Typografi och rytm.** Systemtypsnittet. H1 är 28/40 (23/32 på telefon), H2 23/32, H3 19/28 och H4 16/24, alla i
semibold. Brödtext är 16/24 och stödtext 13/20. Datum i fristblocket och siffror i statistikrutor har tabellsiffror.
Avstånden följer temats skala: i regel 16 px mellan rader, 24 px mellan grupper och 40 px mellan avsnitt.

## Sidorna

### Start (företagare)

- H1 "Välkommen, Anna" och raden "Målerifirman i Matfors AB · 2 nya träffar · nästa frist om 25 dagar", som på telefon
  inte nämner företaget.
- Kortet **Nästa frist**, med accentkant (`AccentCard`): den närmaste fristen bland träffarna, vad den gäller,
  upphandlingen och "Påminn mig". På bredare skärmar står därunder "Därefter: …" med samma upphandlings nästa frist.
- **Nya träffar (n)** som kort, de som verkar passa först: passform, titel, fristblock, högst tre skäl med källa, "Visa
  alla skäl (n)", sekundärknappen "Öppna checklistan" (utan checklista "Öppna upphandlingen") och "Inte intressant", som
  döljer kortet och visar en avisering med "Ångra". Ursprungsraden står i kortets fot. Utan publicerad checklista säger
  skälen att bedömningen bara bygger på CPV-kod och ord i annonsen. Träffar som inte verkar passa ligger i en stängd
  lista under korten. Medan en språkmodell bedömer en nyss sparad profil står "Anbudshjälpen bedömer upphandlingarna
  mot er profil …" i stället för "Inga nya träffar just nu" (och "träffarna bedöms" i raden under H1), eller en rad
  ovanför de gamla korten om att träffarna bedöms på nytt; korten dyker upp av sig själva när bedömningen är klar.
- **Kommande upphandlingar** ur avtalskatalogen som en tidslinje, med valet "För er · Alla" och "Förbered er: det här
  krävdes förra gången".
- Högerspalten har tre kort: "Dina påminnelser", "Träffarna bygger på er profil" och "Frågor om upphandling?".
  Telefonen har ingen högerspalt: påminnelserna kommer efter träffarna, och profilen och Regelhjälpen sist. Kortet
  "Frågor om upphandling?" har exempelfrågan "Hur lång är avtalsspärren?", som öppnar Regelhjälpen med svaret.

### Upphandlingar

- Ingress, sökfält, "Öppna · Planerade · Alla" med antal (Öppna är förvalt) och "Fler filter" i en popover med två
  väljare, Källa och Köpare. Köpare visar varje köpare med hur många upphandlingar listan då visar, till exempel "Timrå
  kommun (3)", och får en sökruta när köparna är fler än åtta (`GET /api/notices/buyers`). Valda filter står som chips,
  till exempel "Köpare: Timrå kommun", med en knapp som tar bort filtret och lämnar fokus på "Fler filter". På telefon
  är knappen en ikon bredvid sökfältet som heter "Filter och sortering" och rymmer även sorteringen. En inloggad
  företagare får också "Visa bara det som passar er", som filtrerar på profilens CPV-koder.
- Raden "12 öppna upphandlingar · närmast sista anbudsdag först", som också nämner en vald köpare ("3 öppna
  upphandlingar från Timrå kommun") och på bredare skärmar har "Sortera" bredvid sig. Sedan raderna i ett kort. En rad
  har titeln (högst två rader), "köpare · kategori · källa", bara de tokens som säger något och fristblocket till höger.
  Är datumet sista dag för anbudsansökan (ett selektivt förfarande) står "Anbudsansökan" ovanför det.
  På telefon står tokens på en egen rad under. Hela raden är en länk. "Öppen för anbud" visas inte, eftersom det är det
  vanliga läget. Sidorna bläddras med Astryx `Pagination`.
- Högerspalten har "Passar er" för en företagare (som på Start säger att bedömningen pågår när den gör det) eller en
  uppmaning att logga in för en besökare, och "Kommande enligt avtalskatalogen".

### Upphandlingens sida

**Sidhuvudet** är gemensamt för alla steg: brödsmulor, h1 och en rad med köparen, referensnumret och källan, till
exempel "Sundsvalls kommun · DEMO-2026-0147". En påhittad upphandling visar ingen källa i raden, eftersom token Fiktiv
redan säger det. Efter raden kommer tokens i ordningen status (utom öppen), Fiktiv, passform och Granskad checklista.
Referensnumret står bara här, inte i listans rader. Sedan nyckeltalen i fyra kolumner, två gånger två på telefon: sista
anbudsdag och sista dag för frågor med "Påminn mig" (i ett selektivt förfarande "Sista dag för anbudsansökan" i
stället för sista anbudsdag, med en påminnelse om den), uppskattat värde och förfarandet i klarspråk ("Under EU:s
beloppsgränser"). Därefter de stängda knapparna "Därför verkar den passa (n skäl)" och "Om upphandlingen", och
"Underlaget · 17 sidor", som öppnar källdialogen på sida 1, med "Ladda ned". Ett skäl som gäller ett krav har länken
"Visa kravet", som öppnar steg 1 vid kravet. På telefon är knapparna rader i ett kort, och underlaget ligger under "Om
upphandlingen och underlaget". Ett dokument med sidor utan läsbar text säger det bredvid sidantalet ("3 sidor utan
läsbar text"), och filer hos köparen som inte kunde läsas in står under "Finns hos köparen men inte här" med skälet,
så att dokumenten här aldrig tas för hela underlaget ([beslut 0020](decisions/0020-checklistan-lases-ur-alla-dokument.md)).
För en tilldelad upphandling förklaras beslutet och avtalsspärren.

**Så lästes underlaget.** Med växeln "Visa hur underlaget lästes" påslagen (dialogen "Om demon och AI") står en tredje
knapp, "Så lästes underlaget", som visar steg för steg vad som hände med varje fil: "Upphandlingen" (annonsen hämtad
från e-Avrop eller TED, eller inlagd som demodata), sedan varje fil äldst först med tid, format och storlek, texten
uttagen med sidor, tecken och textuttagets version, en export ur e-Avrop igenkänd, sidor utan läsbar text, en version
som källan ersatt, om filen är huvuddokument eller bilaga och om den rymdes i en tolkning, därefter "Filer som inte
lästes in" med skälet och sist "Checklistan": tolkad till utkast (med motorn och vad tolkningen läste), hur
källhänvisningarna höll, granskad, publicerad, och inköps publicerade svar. Steg som AI:n inte såg har varningsikon,
kontroller som gick bra en bock. Allt kommer från det som redan sparas (`GET /api/notices/{id}/reading` och
upphandlingen själv), inget loggas för panelen; koden ligger i `frontend/src/pages/notice/reading/`. Panelen är en
bekvämlighet för demon och syns för alla som slår på växeln i sin webbläsare.

**Stegraden** är sticky: ① Krav · ② Granska. Valt steg har accentfylld siffra och accentlinje. På telefon står de
två korta etiketterna utan siffror i lika breda celler. Frågorna till AI-stödet, förut steg 2, ställs i panelen
"Fråga AI" ([beslut 0014](decisions/0014-fraga-ai-panel.md)), se [Fråga AI](#fråga-ai), och det tidigare sista steget
Lämna in är borttaget: anbudet lämnas i e-Avrop från kortet sist i Granska
([beslut 0024](decisions/0024-granska-ar-sista-steget.md)). När raden har fastnat visas sista anbudsdag längst till
höger på bredare skärmar. Steg 2 får en varningsikon när granskningen hittade luckor och en bock när allt ser bra ut.

| Steg | Innehåll | Högerspalt |
|---|---|---|
| 1 Krav | Ursprungsraden, till exempel "Granskad och publicerad av inköp, Sundsvalls kommun, 5 okt 2026 · Alla 86 källhänvisningar hittades i underlaget" (på telefon "Granskad av inköp 5 okt"). "Det här behöver du göra" med fyra statistikrutor som leder till sina avsnitt och på telefon bara visar siffra och ord, sedan sammanfattningen och grupperna med antal. Skallkrav, Kvalificeringskrav och Viktiga datum (med "Före anbudet") är öppna. Bilagor att lämna in, Så utvärderas anbuden, Krav på uppdraget, Avtalsvillkor, Ord och begrepp, Oklart i underlaget och "Efter anbudet och under uppdraget" är stängda. Oklart i underlaget pekar först på inköps svar när det finns några. Efter grupperna "Frågor och svar från inköp" med antal i rubriken, öppen från start, med i "På den här sidan" och bara när det finns svar: varje post med "Fråga 1 · Besvarad 6 okt", frågan i dämpad text och svaret på en egen yta med accentkant och rubriken "Svar från inköp", från sex poster ett sökfält, och sist att listan hämtas från e-Avrop en gång om dygnet med länken dit ([beslut 0013](decisions/0013-fragor-och-svar-fran-eavrop.md) och [0018](decisions/0018-publicerade-svar-i-ai-uppgifterna.md)). Ett krav som ett svar ändrar har svaret i sin rad (`PublishedAnswerQuote`). Slutar med "Nästa steg" och knappen "Granska utkastet", som leder till steg 2; frågor ställs via knappen Fråga AI, som följer med på varje sida | "På den här sidan", en innehållsförteckning som följer med och öppnar en stängd grupp, och "Något som inte stämmer?". Under 1 024 px har steget ingen högerspalt |
| 2 Granska | Ytan för utkastet ("Släpp filen här eller välj fil"), med "Utkastet sparas inte" och "Ladda inte upp riktiga anbud eller personuppgifter i demon" vid ytan. Granskningen börjar så fort filen är vald. Under tiden står ett kort i ytans ställe med filnamnet, en rörlig stapel "Läser utkastet och jämför med 24 krav" och "Tar oftast under en minut"; efter 45 sekunder säger kortet att det tar längre än vanligt. Resultatets rubrik får fokus när det kommer. Misslyckas granskningen står felet med "Försök igen" ovanför ytan. Efter granskningen en rad med filnamnet och "Granska en ny version", utlåtandet med framstegsstapel och filter, och grupperna Bör åtgärdas (öppen), Kontrollera själv, Ser bra ut, Krav på uppdraget och Avtalsvillkor. Rader att åtgärda eller kontrollera säger hur kravet visas ("Så visar du det") och har "Fråga om kravet", som öppnar Fråga AI med frågan ifylld. Sist kortet "Lämna anbudet" med sista anbudsdag och länken till e-Avrop, eller för en påhittad upphandling att den inte finns där; i ett selektivt förfarande säger kortet först att man lämnar en anbudsansökan senast annonsens datum, och sista anbudsdag tas från checklistan. Länken är primärknapp bara efter en granskning utan något att åtgärda | "Så läser du resultatet", och efter granskningen även "Utkastet sparas inte", som ytan säger innan dess |

**Utan checklista**, som de flesta annonserna från TED, har sidan inga steg. Under sidhuvudet står kortet "Ingen
granskad checklista ännu" med skälet, knappen till annonsen, knappen till underlaget där det finns när det inte är
inläst här (till exempel "Underlaget i e-Avrop") och, när det finns ett underlag, "Fråga underlaget", som öppnar Fråga
AI. Under kortet står inköps publicerade svar, när det finns några. "Påminn mig"
står vid sista anbudsdag bland nyckeltalen, så kortet upprepar den inte. En stängd eller tilldelad upphandling lovas
ingen checklista: kortet heter då "Ingen granskad checklista". Saknas underlaget kan inköparen ladda upp det där. När
inköp inte granskar checklistor står det "Ingen checklista ännu" och "Ingen checklista" ([beslut
0017](decisions/0017-granskad-bara-nar-inkop-granskar.md)), och är checklistan på väg, det vill säga underlaget väntar
på sin tolkning, heter kortet "Checklistan tas fram", säger att kraven visas så fort den är klar, och har en
statusrad med snurra som säger var tolkningen är: "Står i kö. Nästa tolkning väntas kl. 15:42", "Tolkning pågår. Tar
oftast under en minut" eller "Försök 1 av 5 misslyckades. Försöker igen tidigast kl. 16:05", med "Sidan uppdateras
automatiskt. Senast kontrollerad kl. 15:37:12" under. Sidan frågar efter upphandlingen igen var femtonde sekund tills
stegen kan visas ([beslut 0019](decisions/0019-utan-granskning-ingen-ogranskad-och-checklista-pa-vag.md)). Inköparen får i stället veta att
en checklista publiceras direkt, eller att ingen är på väg och var en ny tolkning begärs.

### Fråga AI

AI-stödet är en panel som följer läsaren ([beslut 0014](decisions/0014-fraga-ai-panel.md)): knappen "Fråga AI" sist
i vyn på varje sida bakom dörren, och panelen som en icke-modal Astryx `Popover` förankrad i knappen på bredare
skärmar och ett högt `BottomSheet` utan skärm på telefon. Sidan går att läsa och använda medan panelen är öppen, och
källdialogen öppnas ovanpå den. Panelen öppnas kompakt, 420 px bred och högst 36 rem hög, så att det mesta av sidan
syns bredvid, och knappen "Förstora panelen" gör den 720 px bred och högre för långa svar; storleken står kvar tills
sidan laddas om. Huvudet ligger på ett dämpat accentfält, som i en chattapp: Anbudshjälpens märke som avatar, en liten
rubrik "Fråga AI" (h2 i dokumentets disposition, i en panels storlek), "Redo att hjälpa dig" vid en grön punkt och en
rad under som säger var läsaren är: upphandlingens titel på dess sida, annars "Reglerna för offentlig upphandling" (för
en inloggad företagare "Reglerna för upphandling och er profil"), och tysta ikonknappar med verktygstips: "Spara som
PDF" och "Rensa samtalet" när det finns ett samtal, förstora eller förminska (inte på telefon) och "Stäng". Läsaren
väljer inget ämne ([beslut 0026](decisions/0026-fraga-ai-valjer-amne-sjalv.md)): varje fråga går till `POST /api/ask`,
och appen avgör om den gäller underlaget (bara på en upphandlings sida), reglerna eller profilen (bara för en inloggad
företagare, [beslut 0025](decisions/0025-profilen-uppdateras-via-fraga-ai.md)), på frågans ord först och med
AI-uppgiften `valj_amne` när orden inte räcker. Ett svar vars ämne inte är sidans eget har en dämpad rad över kortet:
"Allmänt om reglerna, inte om just den här upphandlingen" eller "Ändring i er profil", och det första verktyget under
varje svar säger vad som avgjorde ("Välj ämne · Reglerna, på frågans ord"). Samtalet är en `ChatMessageList`. Det
börjar med panelens välkomst i en bubbla vid märket: "Hej Anna! Jag är Anbudshjälpens AI-stöd. Jag finns alltid här i
hörnet, genom hela processen …". Frågan står i en bubbla till höger, utan namn över sig, och svaret, vid märket,
som ett kort med ursprungsrad, "Står i underlaget" (eller "Inköp har svarat" när svaret bygger på inköps publicerade
svar), en fet slutsats, inköps svar med frågan de besvarar och länken till posten, och citaten med sida, eller för reglerna
paragraferna svaret bygger på, som på Regelhjälpen. När underlaget inte svarar har svaret den tonade rutan "Ger
underlaget inget entydigt svar?" med "Påminn mig" och länken dit frågan ställs formellt, och annars raden "Oklart?
Ställ frågan i e-Avrop senast 30 okt.". Sist i varje svar verktygen som kördes (`ToolsUsed`, designsystemets
`ChatToolCalls`): ett verktyg på sin egen rad, flera hopfällda med det sista synligt och antalet, till exempel "Sök i
underlaget · 12 träffar", "Sök i LOU" eller "Spara profilen". Före den första frågan säger en andra bubbla under
välkomsten vad läsaren kan fråga om och vad svaren bygger på: på en upphandlings sida "Fråga om underlaget eller om
reglerna: svaren visar var det står" med sista dag för frågor, annars att svaren visar vilka paragrafer de bygger på,
och för en inloggad företagare också "Skriv vad som ska ändras i er profil, så sparar Anbudshjälpen det".

**Profilen** är ett av ämnena panelen leder ett meddelande till, i samma skrivfält som frågorna. Svaret (`ProfileChatCard`) är motorns svar i fetstil
och, när något sparades, den gröna tokenen "Sparat i profilen" med länken "Visa profilen", "Det här ändrades" med varje
del av profilen, orden nu och "Förut: …", och "1 upphandling verkar passa er nu" när träffarna hann bedömas före
svaret. En motfråga visar bara svaret.
Exempelfrågor ovanför skrivfältet tills den första frågan är ställd: på en upphandlings sida fyra om underlaget och
"Vad är ett kvalificeringskrav?" om reglerna, annars Regelhjälpens fyra, och för en inloggad företagare också två
ändringar ("Vi har numera tolv anställda", "Vi är också verksamma i Härnösand"). Skrivfältet är Astryx `ChatComposer`
på en rad med skicka-knappen bredvid (fältet växer uppåt med frågan), och under det raden "Svaren är ett stöd, inte
juridisk rådgivning. Det är alltid förfrågningsunderlaget och lagtexten som gäller." "Spara som PDF" öppnar
utskriftsvyn.

**Knappen** har en ljusstrimma i accentfärgen som löper ett varv runt kanten var tredje sekund medan panelen är
stängd, så att läsaren ser att AI-stödet finns. Strimman slutar efter en minut och syns inte alls för den som har valt
minskad rörelse.

**Välkomsten:** panelen öppnas av sig själv första gången någon kommer till appen i en webbläsare, och första gången
varje användare loggar in, men aldrig bakom accesskoden. Den flyttar inte fokus, och märket i huvudet vinkar en gång. Vilka som har välkomnats sparas i
webbläsarens lokala lagring, så en senare inloggning lämnar panelen stängd. Det sparas inte på användaren i databasen,
eftersom demons personor delas: då skulle bara den första deltagaren som loggar in som Anna se välkomsten. På telefon
öppnas panelen inte av sig själv, eftersom den då täcker hela sidan; välkomsten väntar i panelen.

Samtalen sparas per plats i webbläsarens sessionslagring, ett per upphandling och ett allmänt, så de finns kvar
mellan sidorna och efter en omladdning i samma flik. Ett samtal på en upphandlings sida blandar svar ur underlaget
med svar om reglerna. "Fråga om kravet" i Granska (med frågan ifylld, också via `?fraga=` i en ny flik), "Fråga underlaget"
utan checklista och den gamla adressen `?flik=fraga` öppnar panelen. Steg 1 slutade förut med "Ställ en fråga"; nu
leder dess "Nästa steg" vidare till Granska, så att läsaren inte stannar i panelen, och knappen räcker som ingång.

**Utskriftsvyn** (`/fraga-ai/utskrift?amne=…`) ligger utanför ramen: "Frågor och svar", ämnet, "Från Anbudshjälpen 5 okt
2026 kl. 10:00. Svaren är automatiskt framtagna och inte granskade av inköp. Det är alltid förfrågningsunderlaget som
gäller." och varje fråga med sitt svar, citaten med sida ("s. 6 (AI angav 5)", "hittades inte i underlaget") eller
paragraferna, och raden "Verktyg: …". Raden om vad som gäller följer ämnena i samtalet: underlaget, lagtexten och
att ändringarna är sparade i profilen. Ett meddelande till profilen skriver "Meddelande 1" i stället för "Fråga 1",
svaret och vad som ändrades. Knapparna "Tillbaka" och "Skriv ut eller spara som PDF" syns inte i utskriften, och ingen fråga delas
över en sida.

### Källdialogen

Alla "s. 5" i appen öppnar samma dialog, var användaren än klickar: 760 px bred på bredare skärmar och ett ark nerifrån
(`BottomSheet`) på telefon. Den visar påståendet och var det stod ("Från: Skallkrav"), status i ord ("Citatet står på
sida 7 och är markerat nedan", "Citatet står på sida 9 (AI angav 7)" eller "Citatet hittades inte i underlaget"),
dokumentet med "Ladda ned" och sidbläddring, och sidan som papper med citatet markerat. Foten säger "Stämmer det inte?
Det är alltid förfrågningsunderlaget som gäller. Ställ frågan i e-Avrop senast 30 okt." Fokus flyttas till rubriken och
tillbaka till länken när dialogen stängs.

### Regelhjälpen, profilen, påminnelserna och inloggningen

- **Regelhjälpen** har samma samtalsform som Fråga AI, med "Fråga" bredvid skrivfältet och, när ett samtal har börjat,
  "Börja om" under det. Ett svar har ursprungsraden, en fet slutsats när motorn skrev en, förklaringen och ett kort per
  paragraf: "LOU 20 kap. 1 § · Avtalsspärr", början av lagtexten ur Anbudshjälpens egen kopia av LOU och "Läs hela
  paragrafen". Ett avsnitt ur kommunens inköpsstrategi har samma kort, "Inköpsstrategin 5.2 · Hållbara inköp", med
  raden "Kommunens styrdokument, fastställt av kommunfullmäktige 2023-09-25." under rubriken och "Läs hela
  avsnittet", så att ingen läser det som lag ([beslut 0022](decisions/0022-kommunens-styrdokument-som-kalla.md)).
  Korten står under rubriken "Svaret bygger på", eller "Paragrafer som kan handla om din fråga" (med "och avsnitt"
  när ett styrdokument är med) när den regelbaserade motorn svarar utan slutsats. Ursprungsraden förklarar att svaret
  bygger på lagen och kommunens styrdokument, att ett styrdokument binder kommunens beställare och inte läsaren, och
  att det alltid är lagtexten som gäller. Exempelfrågorna står kvar efter svaret, utom de som redan har ställts.
- **Företagsprofil** är ett formulär på 640 px. Det börjar med ett kort som säger vad profilen styr och hur många
  träffar som verkar passa just nu, samma antal som på Start. Under "Vad ni gör (CPV-koder)" står först beskrivningen
  med egna ord, sedan sökfältet "Lägg till kod" och de valda koderna i en tabell per huvudgrupp
  med en knapp som fäller ihop gruppen ("Anläggningsarbete · 3"). Tabellen har kolumnerna Benämning och CPV-kod så att koderna står i linje,
  och en dämpad "Ta bort" i slutet. En lång benämning kortas till en rad och visas hel när man hovrar över den. På en
  telefon, som inte har hovring, står koden under benämningen och benämningen radbryts. Tabellen håller formen vid
  tjugo koder där chips inte gjorde det. "Föreslå koder" visar förslagen som rutor att kryssa i, med
  skälet under varje och en rad om hur de togs fram; fler än fem förslag skrollar i en ruta på fast höjd. Fälten har
  tips om vad kraven brukar vara. Certifieringar föreslår en egen lista med det upphandlingar brukar fråga efter (ISO
  9001, ISO 14001, Svensk Miljöbas, BF9K och liknande), med vad var och en gäller under namnet. Man kan söka på
  namnet eller på vad den gäller ("miljö"), och skriva en egen som inte finns i listan. Något öppet register över
  certifieringar finns inte att hämta från.
  Raden med "Spara profilen" blir sticky när något har ändrats. Efter sparandet får träffarna en ny bedömning, och en
  avisering säger hur många som verkar passa nu: "Profilen är sparad · 2 upphandlingar verkar passa er" med "Se
  träffarna". Med en språkmodell bedöms träffarna efter svaret, och då står det "Träffarna uppdateras om en stund".
  Verkar inget passa försvinner aviseringen av sig själv.
- **Påminnelser** har avsnitten Kommande och Skickade. Varje påminnelse är ett kort med upphandlingen och "Ta bort", och
  fristen och utskicket står som två fakta bredvid varandra, även på telefon: fristblocket, till exempel "Sista
  anbudsdag 9 nov kl. 23:59", och "Mejlas fredag 7 november kl. 08:00 · om 33 dagar", eller "Skickad 7 nov" när mejlet
  har gått. Utan påminnelser står "Inga påminnelser ännu" med de närmaste fristerna i träffar som verkar passa, var och
  en med "Påminn mig". Finns ingen frist att föreslå visar sidan i stället "Se upphandlingar". En påminnelse om sista
  dag för anbudsansökan följer annonsens datum; en om sista anbudsdag följer då bara checklistans.
- **Logga in** heter "Välj vem du är i demon", med raden "Ingen riktig inloggning. I tjänsten loggar företag in med
  e-legitimation." Två rollkort, staplade på telefon, har avatar, namn, roll, tre saker man kan göra, vart man kommer
  och "Fortsätt som Anna" eller "Fortsätt som Lars". Med labbläget på ([beslut 0010](decisions/0010-labblage-egna-foretag.md))
  följer kortet "Prova med ditt eget företag": företagets namn och "Skapa testföretag", med texten "Skriv
  inga personuppgifter och inget som är hemligt. Testföretaget raderas efter 30 dagar." Skapade testföretag listas
  under rubriken "Testföretag från träffen", som kort i rollkortens form med "Fortsätt som <företaget>". Den som
  skapar ett företag hamnar på Företagsprofil, där en blå ruta säger att det är ett testföretag, att det hittas igen
  under Logga in, och när det raderas. Hela demotexten står under korten.

### Inköp

- **Att granska** visar först en ruta om underlag som inte har tolkats än ("2 underlag kunde inte tolkas" eller "1
  underlag tolkas just nu"). Sedan "Att hantera (n) · Publicerade · Avvisade · Alla", där Att hantera omfattar utkast
  och godkända checklistor, och en tabell sorterad på sista anbudsdag: Upphandling, Sista anbudsdag, Status, Källor
  ("41/41" med bock eller "3 att kontrollera"), Krav, Tolkad och knappen "Granska". Är annonsens datum sista dag för
  anbudsansökan står "Anbudsansökan" ovanför det, och den automatiska kontrollen jämför då inte checklistans sista
  anbudsdag med annonsen utan varnar om de är samma dag. Ett äldre utkast märks "Ersatt av
  nyare tolkning". Där tabellen inte får plats, under 1 100 px, står uppgifterna under rubriken, med "Granska" bredvid.
  "Ny upphandling" står i sidhuvudet och har ett fält för referensnummer (diarienummer), som visas under upphandlingens
  rubrik, och valet "Datumet gäller: Anbud · Anbudsansökan", som ger datumfältet namnet "Sista anbudsdag" eller "Sista
  dag för anbudsansökan".
- **Företagens frågor** är en tabell per upphandling: antal frågor, hur många underlaget inte svarade på och hur många
  som hänvisades till e-Avrop. Frågorna själva visas först efter sista anbudsdag, och inget företag namnges. Under
  760 px står fristen och de andra antalen under rubriken, och bara antalet frågor har en egen kolumn.
- **Möjliga anbudsgivare** ([beslut 0023](decisions/0023-mojliga-anbudsgivare-for-inkop.md)) börjar med två stycken
  om vad listan är till för och att den inte ger någon förtur. Sedan ett formulär på ett kort: "Utgå från en kommande
  upphandling", en väljare med avtalen ur katalogen som fyller i fälten, Rubrik, Beskrivning och CPV-koder (som i "Ny
  upphandling"), och knappen "Visa möjliga anbudsgivare". Utan ord och koder säger rubrikfältet "Beskriv uppdraget
  eller ange minst en CPV-kod." Svaret är rubriken "3 företag verkar kunna svara" och en tabell: Företag (namn, Fiktiv
  eller Testföretag, "Sundsvall, Timrå · 5 anställda"), Verksamhet (CPV-kodernas benämningar) och Därför (en grön
  token "Samma kod" eller "Samma kategori", grå "Samma grupp", med kodens benämning, och "Beskrivningen nämner fasader
  och förskolor"). Under 900 px står allt under namnet. Inga träffar ger "Inga företag verkar kunna svara" med vad som
  kan prövas. Inget sparas.
- **Granska checklista** har raden "Granska checklista" över h1 med upphandlingens namn, stegen Utkast → Godkänd →
  Publicerad och fakta att jämföra med. Från 1 200 px är sidan en arbetsyta på upp till 1 344 px: de automatiska
  kontrollerna, som länkar till sina rader, och listan står i en kolumn bredvid "Källan i underlaget", och båda rullar
  för sig. Rubriken för gruppen man läser står kvar överst i listan. Under 1 200 px står kontrollerna över listan, och
  formuläret öppnas i en dialog. Saknar checklistan utvärderingskriterier säger kontrollen var underlaget beskriver
  utvärderingen ("… underlaget har kapitlet 4 Utvärdering på sida 6"), och "Lägg till" öppnar ett kriterium med den
  sidan som källa. Listan filtreras på Alla, Flaggade, Ändrade och Kontrollerade (de två sista bara medan checklistan
  går att ändra), och varje rad har en kryssruta "Kontrollerad". Ett kryss gäller radens text och källhänvisning.
  Ändras någon av dem behöver raden kontrolleras igen. Övriga kryss behålls. Ändringar sparas medan man arbetar. Beslutet står
  sist, i en rad som är sticky på bredare skärmar: "Kontrollerat x av y", "Avvisa…", "Fler val" och primärknappen
  "Godkänn och publicera" med bekräftelse. En avvisad eller tillbakadragen checklista visar motiveringen och "Öppna som
  utkast igen".
- **Drift** visar överst AI-användningen: anrop, tokens in och ut och uppskattad kostnad för 7, 30 eller 90 dagar,
  som en rad med summorna och en tabell per uppgift ([AI-användning](operations.md#ai-användning)). Sedan jobben
  grupperade som Hämta, Bearbeta och Skicka, se [Drift](operations.md#schemalagda-jobb).
- **Inställningar** (`/inkop/installningar`) har en strömbrytare per inställning med en förklaring under, och sparar
  direkt med en toast som säger vad som hände ("Inställningen är sparad. 12 checklistor som väntade på granskning
  publicerades."). Se [beslut 0011](decisions/0011-installningar-granskning-valfri.md). När granskningen är av märks
  annonser med checklista bara "Checklista" (grå), eftersom "granskad" då inte skiljer ut någon annons ([beslut
  0017](decisions/0017-granskad-bara-nar-inkop-granskar.md)), och ursprungsraderna säger bara "Automatiskt framtaget"
  med källkontrollen, utan "inte granskat av inköp" ([beslut
  0019](decisions/0019-utan-granskning-ingen-ogranskad-och-checklista-pa-vag.md)). Slås granskningen på igen märks en
  checklista som publicerades utan granskning "Checklista, inte granskad" och dess ursprungsrad "Automatiskt framtaget
  · inte granskat av inköp".

## Delade komponenter

Byggstenarna som omgörningen lade till ligger i `frontend/src/components/ui/`. Varje komponent finns en gång och används
överallt där behovet finns.

| Komponent | Till för |
|---|---|
| `AccentCard` | Ett kort med en accentkant på 4 px i startkanten, för det enda kortet i en vy som leder vidare: "Nästa steg" och Starts "Nästa frist". Tar samma props som Astryx `Card` |
| `AiProvenance` | Ursprungsraden överst i varje automatiskt block, en gång. Granskat innehåll: "Granskad av inköp 5 okt 2026 · Alla 86 källhänvisningar hittades i underlaget". Annars "Automatiskt framtaget · inte granskat av inköp", eller bara "Automatiskt framtaget" med källkontrollen medan inköp inte granskar något (beslut 0019). Popovern "Hur togs det här fram?" namnger motorn: regelbaserat, AI via Eneo eller en AI-modell. `basis` säger vad innehållet bygger på: underlaget (standard), där popovern slutar med "Det är alltid förfrågningsunderlaget som gäller", eller lagen (`basis="law"`, Regelhjälpen), där den säger att ett styrdokument binder kommunens beställare och inte läsaren, "Läs alltid hela paragrafen eller avsnittet" och "Det är alltid lagtexten som gäller". När motorn räknar tokens säger popovern också vad svaret kostade: "Språkmodellen använde 9 400 tokens för det här: 8 950 in och 450 ut. Uppskattad kostnad 0,12 kr." På telefon heter länken "Mer" |
| `CollapsibleSection` | En grupp som kort, där rubriken är knappen. Antalet står i en Badge och ingår i knappens namn ("Skallkrav, 11 krav"), med en hjälprad och ett startläge. En länk till gruppen ("#skallkrav") eller till en rad i den öppnar gruppen och rullar sedan fram till målet och ger det fokus, även när man kommer från en annan sida. Innehållet ligger kvar när gruppen är stängd, så att ankarna fungerar |
| `DeadlineBlock` | Fristblocket: "9 nov" stort i tabellsiffror, "kl. 23:59" och "om 35 dagar". Vid 7 dagar eller färre blir den relativa tiden en gul token med klocka, och ett passerat datum blir grått med "passerat". Varianterna `inline`, `stack` och `compact`. `note` sätter ett ord ovanför datumet där etiketten inte syns, till exempel "Anbudsansökan" |
| `NextStepCard` | "Nästa steg" sist i varje steg: en mening och en eller två knappar, på ett `AccentCard` |
| `ReminderState` | "Påminn mig" vid en frist, och efteråt på samma plats "Påminnelse mejlas 7 nov · Ändra". På telefon står "Påminnelse 7 nov", och skärmläsare hör ändå "mejlas". En besökare skickas till inloggningen. Inköpare och passerade datum får ingen knapp |
| `RequirementRow` | Ett krav som en kompakt rad på minst 48 px: titeln, vid behov "Bevis: …" och "s. 5". Brödtexten visas bara när den säger mer än titeln, och raden har ankaret `#krav-K12`, som granskningens "Visa kravet" länkar till. Ändrar ett publicerat svar kravet står svaret i raden |
| `PublishedAnswerQuote` | Ett citat ur inköps publicerade svar ([beslut 0018](decisions/0018-publicerade-svar-i-ai-uppgifterna.md)): frågan det besvarar i dämpad text, svaret på en egen yta med accentkant (`AnswerText`, som också listan "Frågor och svar från inköp" använder) och "Källa: Frågor och svar från inköp, fråga 3", som leder till posten (`#svar-…`). Ett citat som inte hittades bland svaren säger "Hittades inte bland inköps svar" |
| `ResultSummary` | Ett utlåtande: rubrik med siffran, framstegsstapel och statistikrutor som filtrerar raderna under |
| `StatTile` | En siffra att agera på, med etikett och stödrad. Antingen en länk (ett ankare som öppnar sitt avsnitt) eller ett filter |
| `ToolsUsed` | Verktygen som kördes bakom ett svar, under svaret, med designsystemets `ChatToolCalls` ([beslut 0025](decisions/0025-profilen-uppdateras-via-fraga-ai.md)): Eneos MCP-anrop och appens egna steg, i ordning, med en kort notis ("12 träffar"). Ingenting när inget verktyg kördes |
| `StepNav` | Upphandlingens två steg som en sticky flikrad, med steget i adressen (`?flik=`). Ett steg monteras första gången det öppnas och behålls sedan. `useStepNav().goTo` byter steg och flyttar fokus till steget |
| `icons.tsx` | Appens egna ikoner där Astryx semantiska ikoner saknar en: dokument, papperskorg, pil framåt, `DownloadIcon` ("Ladda ned"), `UploadIcon` ("Granska en ny version" och "Ladda upp") och `ExpandIcon` och `CollapseIcon` (förstora och förminska Fråga AI). De ritas med `Icon` som alla andra |
| `source/SourceLink` | Källan till ett påstående: "6.1 Upphandlingsföreskrifter.pdf, s. 5" som en diskret länk, med filnamnet där sidan känner till upphandlingens dokument (`SourceDocumentsProvider`, upphandlingens sida) och annars bara "s. 5" (Start). På upphandlingens sida står källan på en egen rad under texten, "Källa: …", i checklistans rader och under varje citat i ett svar. Bara avvikelser får en token: "…, s. 9 (AI angav 7)" i blått och "Hittades inte i underlaget" i gult. Namnet säger vad källan belägger: "Visa källan för ”Anbudet är skrivet på svenska”, 6.1 Upphandlingsföreskrifter.pdf, s. 5" |
| `source/SourceDialog` och `SourceDialogProvider` | Appens enda källdialog, se [Källdialogen](#källdialogen). Den öppnas med `useSourceDialog()`, och `useSourceDeepLink` öppnar den från adressen |
| `source/PageText` | En sida ur underlaget som papper: cirka 72 tecken per rad, numrerade avsnittsrubriker i semibold och citatet markerat och inskrollat. Används i källdialogen och i inköparens granskning |
| `source/sourceTarget.ts` | Vad källdialogen visar och adressen som öppnar den (`sourceHref`) |
| `testing.tsx` | Testhjälp: renderar en komponent med appens providers på en viss adress |

Andra delade delar ligger i `frontend/src/components/`, `frontend/src/shell/` och `frontend/src/AppProviders.tsx`:

| Del | Till för |
|---|---|
| `AppProviders.tsx` | Det varje sida behöver, en gång: data från API:t, Astryx svenska ord, temat, routerns länkar, källdialogen och den enda ytan för aviseringar (Astryx `LayerProvider`, med "Aviseringar" och "Stäng avisering"). En sida monterar ingen egen `LayerProvider` |
| `tokens.tsx` | Statusorden som tokens: `FitToken`, `StatusToken`, `FictitiousToken`, `PublishedChecklistToken`, `ClosingSoonToken`, `NoticeStatusToken` och `ChecklistStatusToken` |
| `NoticeRow` och `RowList` | En upphandling som rad, och listor med rader där hela raden är en länk |
| `TermText` | Fackord som går att trycka på för en förklaring, ur `frontend/src/lib/glossary.ts` (som bygger på [Ordlistan](glossary.md)) eller checklistans egna termer |
| `ask/` | Fråga AI ([beslut 0014](decisions/0014-fraga-ai-panel.md)): `AskAiProvider` äger panelen och samtalen (`askAiState.ts`, sessionslagringen, ett samtal per plats) och skickar varje fråga till `POST /api/ask`, som väljer ämnet ([beslut 0026](decisions/0026-fraga-ai-valjer-amne-sjalv.md)); `AskAiPanel` är panelen med knappen som följer läsaren och visar svaret med kortet för det ämne som svarade, och `ProfileChatCard` är svaret på ett meddelande till profilen ([beslut 0025](decisions/0025-profilen-uppdateras-via-fraga-ai.md)). `useAskAi().open({ question })` öppnar panelen varifrån som helst, och `useAskDeepLink` öppnar den från adressen |
| `FormalQuestionAdvice` | Rutan om likabehandling, tonad och infälld i svaret: "Ger underlaget inget entydigt svar?" Ställ frågan i e-Avrop före sista dag för frågor, med "Påminn mig" och länken dit frågan ställs, eller för en påhittad upphandling utan egen sida att den inte finns i e-Avrop |
| `states.tsx` | `Loading` och `ErrorNotice`, med vad som misslyckades och "Försök igen" när det kan hjälpa |
| `shell/` | Ramen: `AppFrame`, `ModuleShell` (Astryx `AppShell` med foten efter `main`), `PhaseStrip`, `FrameHeader`, `Brand`, `MainNav`, `AccountMenu`, `AboutDemo` (dialogen "Om demon och AI"), `readingTrace.ts` (växeln "Visa hur underlaget lästes", sparad i webbläsaren), `appearance.tsx` (temat i besökarens utseende) och `AppearanceControl` (valet Utseende), `Page`, `SiteFooter`, `RequireRole` och reglerna i `navigation.ts` och `redirects.tsx` |

Orden till statusarna och motorerna står på ett ställe, `frontend/src/lib/labels.ts`, och datum och belopp formateras i
`frontend/src/lib/format.ts`.

## Regler för text

- **Tilltal:** "du" till personen i handlingar ("Påminn mig", "ditt utkast"), och "ni" och "er" om företaget ("passar
  er", "er profil").
- **Datum:** "9 nov" i listor och "9 november 2026" i löptext. Den relativa tiden står alltid intill: "om 35 dagar", "i
  dag", "i morgon". Klockslag skrivs "kl. 23:59".
- **Belopp:** "900 000 kr" och "5 000 000 kr", i kort form "5 mnkr".
- **Knappar:** verbet först, högst tre ord, och de säger vad som händer: "Granska utkastet", "Granska en ny version",
  "Fortsätt som Anna".
- **Status** säger vad användaren ska göra, inte vad motorn gjorde.
- **Förbjudet i företagarens vy:** språkmodell, heuristik, verifierat, obevisat och styrka, en CPV-kod utan benämning
  och inledningen "Automatisk sammanställning utan språkmodell:". Motorn namnges bara i ursprungsraden.
- **Fackord** förklaras vid klick, inte i varje mening.
- **Inga emojis.** Ett enda utropstecken är tillåtet, i bekräftelsen "Klart!".
- **Likabehandling:** när underlaget inte svarar hänvisar texten till frågefunktionen i e-Avrop före sista dag för
  frågor, så att alla leverantörer får samma svar. Anbudshjälpen ger aldrig en leverantör råd som de andra inte får.

| Säg | Inte |
|---|---|
| Verkar passa · Passar delvis · Verkar inte passa | Passar · Passar inte |
| Därför verkar den passa · Det här kan stoppa er · Kontrollera själv | Styrka · Hinder · Oklart |
| Upphandlingen gäller målning – det gör ni. | Profilens CPV-kod 45442100 ligger nära annonsens 45442100 |
| s. 7 | Sida 7 · Verifierat citat |
| Alla 86 källhänvisningar hittades i underlaget | 86 av 86 citat hittades på angiven sida |
| Hittades inte · Bevis saknas · Kontrollera själv · Ser bra ut | Saknas · Obevisat · Oklart · Uppfyllt |
| Under EU:s beloppsgränser (19 kap. LOU), med förklaring vid klick | Annonserad upphandling under tröskelvärdena enligt 19 kap. LOU |
| Målning · Målning av byggnader · Ommålning | CPV-koder 45442100, 45442110, 45442180 |
| Granskad checklista | Checklista finns |
| Ingen token för en öppen upphandling. Vid 7 dagar eller färre en gul token med "om 4 dagar" | Öppen för anbud på varje rad |
| Sista anbudsdag 9 nov kl. 23:59 · Mejlas fredag 7 november kl. 08:00 | Sista anbudsdag: 7 november 2026 kl. 08:00 (påminnelsen) |
| om 33 dagar · Skickad 7 nov | Väntar · Skickad |
| Klart! Du får ett mejl 7 november kl. 08:00, två dagar före sista anbudsdag. | Påminnelse skapad till 7 november 2026 kl. 08:00 |
| Stegen 1 Krav · 2 Granska, med Fråga AI som panel och "Lämna anbudet" sist | Flikarna Checklista, Fråga underlaget, Granska utkast, Underlag och Inför inlämning |
| Är något oklart? Ställ frågan i e-Avrop senast 30 oktober, så får alla leverantörer samma svar. | Frågor som rör ditt eget anbud ställer du formellt i e-Avrop. |
| Automatiskt framtaget · inte granskat av inköp | AI-genererat svar (regelbaserad sammanställning utan språkmodell) |
| Regelbaserat · AI via Eneo | Heuristisk motor · Språkmodell |
| Fortsätt som Anna | Logga in som Anna Berg, Målerifirman i Matfors AB |
| Start | Bevakning |
| Att hantera · Publicerade · Avvisade · Alla | Visa: Att granska |

## Tillgänglighet

Webbappen ska klara WCAG 2.2 AA (DOS-lagen och EN 301 549). Beviset är `npm run gate` från `frontend/`: Playwright och
axe mot en körande stack med demodata, på telefon i 320 och 390 px, laptop i ljust och mörkt läge, 200 % zoom och
tvingade färger. Gaten stoppar på varje WCAG-fel och på allvarliga fel mot god praxis, när en sida inte har exakt en
h1, på sidledes rullning i 320 px och 200 % och på brott mot CSP. Sänk aldrig en gräns, ta aldrig bort ett läge och
lägg aldrig till ett undantag för axe för att få gaten grön.

- **Målytor:** minst 24 px med mus och 44 px med finger. Temat sätter 44 px när pekaren är grov.
- **Fokus** syns alltid. Efter en navigering i appen får sidans h1 fokus. En dialog öppnar med fokus på rubriken och
  lämnar tillbaka det till knappen som öppnade den, likadant överallt (3.2.4).
- **Sticky element** döljer aldrig fokus (2.4.11). Det som stannar kvar när sidan rullar är stegraden, knappen
  "Fråga AI", inköparens beslutsrad och profilens spara-rad, och sidan har en `scroll-padding` lika stor som
  dem. Högerspalten i steg 1 och 3 följer också med, men bredvid innehållet. I inköparens granskning från 1 200 px
  står gruppens rubrik kvar överst i listan, och listan har en egen `scroll-padding` för den. Sidhuvudet och
  demobandet är inte sticky.
- **Unika namn:** varje källänk säger vad den belägger, och en grupps antal ingår i knappens namn (2.4.4, 2.4.6).
- **Markeringen** av ett citat läses som "Markerat citat: … slut på citatet", och i tvingade färger används systemets
  färger för markering (1.3.1).
- **Färg ensam bär aldrig betydelse:** status har ikon och ord (1.4.1).
- **Knappar** är aktiva och säger vad som saknas när de trycks, i stället för att vara avstängda med låg kontrast.
- **Ombrytning:** knappar, tokens och långa ord bryts i 320 px i stället för att skäras av (1.4.10).
- **Tid:** en avisering med en handling, som "Ångra", försvinner inte av sig själv (2.2.1).
- **Rörelse:** övergångar stängs av när användaren ber om mindre rörelse.
- **Språk:** allt är på svenska, även Astryx egna ord (`@astryxdesign/core/locales/sv-SE.json`).

## Mått

Omgörningen började med att upphandlingens sida var 13 623 px hög på desktop och 20 619 px på telefon. De här måtten ska
hålla i standardläget, med demodatan:

| Vad | Gräns |
|---|---|
| Upphandlingens sida | Högst 4 000 px på desktop och 7 000 px på telefon |
| Stegraden | Börjar senast vid y = 600 på desktop och inom de första 844 px på telefon |
| Demobandet | Högst 36 px högt på desktop och 52 px på telefon |
| Listan Upphandlingar | Minst 7 rader på första skärmen vid 1440 × 900 |
| Granskningsresultatet i steg 2 | Högst 1 800 px |
| Panelens test | Anna kan på under en minut säga vilka två bilagor hon saknar och när sista dag för frågor är |

Gaten mäter inte de här måtten. De kontrolleras i webbläsaren vid 1440 × 900 och 390 × 844, och längre texter i
underlaget ger högre sidor.

## Ändra designen

- Börja i Astryx. Från `frontend/`: `npm run astryx -- build "<idé>"` och sedan `npm run astryx -- component <Namn>` för
  varje komponent. Gissa aldrig en prop.
- En brist i designsystemet rättas en gång i `frontend/src/theme/eneo.theme.ts`, och sedan körs `npm run theme:build`.
  Den genererade katalogen `frontend/src/theme/built/` ändras aldrig för hand.
- Egen CSS får bara finnas för en yta utan motsvarighet i Astryx, i en `*.module.css` bredvid komponenten och bara med
  temats tokens. Vilka ytor det gäller står i `frontend/AGENTS.md`.
- Ett behov som finns på flera sidor blir en komponent i `frontend/src/components/ui/`, med ett test bredvid.
- Ändras något som den här sidan beskriver, ändras sidan i samma commit.

# Gameplay QA — 2026-12-05

Build tested: Windows 24742677, AGS 3.6.1.25, localization commit 6fb75ca.
Approximately 21 minutes elapsed, including gameplay and technical inspection.
This is not a complete playthrough. No audio investigation. Findings below remain open;
this report does not implement fixes.

## QA-01 — Required Portuguese parser noun rejected (high)

Chapter 1, Nancy and Kimi's bedroom, after talking to Kimi.
The notebook instructs the player to open the display cabinet drawer.
Enter abrir a gaveta. Actual: "Você não pode usar 'gaveta' neste jogo."
Control: open drawer opens it and displays "Você abre."
Expected: equivalent Portuguese commands work. Inspect drawer aliases and
related object names. Reproduced in gameplay.

## QA-02 — Hint footer clipped (medium)

Exit the bedroom to the upstairs corridor for the first time.
The hint footer displays "Ou pressione Enter para" with the final word clipped.
The Fechar button remains usable. Catalog ID:
game28.dta#gTutorialScreen.Label26.
Expected: complete instruction fits the label. Reproduced in gameplay.

## QA-03 — English commands in localized notebook (medium)

After talking to Kimi, open the notebook. It displays
"***Use TALK com todos***" and "Digitar 'REVIEW' para ver seus objetivos atuais."
Existing IDs: room21.crm#room21.asc:3528:AddNote:1 and
game28.dta#SceneDoneChecks_mod.asc:429:AddNote:1.
Expected: localized command examples consistent with the parser.
Reproduced in gameplay.

## QA-04 — English graphical gameplay toolbar (medium)

Player-provided screenshot: Chapter 1 upstairs corridor, hover Inventory on
the top bar. Save Game, Load Game, Inventory, Notebook remain English.
GUI control names and native sprite pairs confirmed from extracted button records:

| Control | Normal | Mouseover |
| --- | ---: | ---: |
| bStatusSave | 7606 | 7613 |
| bStatusRestore | 7607 | 7609 |
| bInventory | 7602 | 7608 |
| bNotebook | 7604 | 7611 |
| bStatusMenu | 7603 | 7610 |

Menu is unchanged because the same word is correct in Portuguese.
The eight untranslated sprites are recorded in graphics-catalog.json.
Normal and hover states must be localized consistently and verified in-game.
These buttons have empty text properties; TRA string replacements alone cannot fix them.
No original graphics or screenshots are included in the repository.

## Catalogued missing localization

- 47 newly extracted TRA keys from cupboard description wrappers, including
  room21.crm#room21.asc:899:OpenCupboard:1, observed in English during inspection
  of the drawer.
- Chapter title, notebook cover, and lodge map observed in English; related
  original sprites inspected separately. See graphics-catalog.json for the
  resource IDs and evidence classification.
- A conditional literal WTF was found by static extraction, not observed in gameplay.
- Reading the newspaper, talking to Kimi, obtaining the brochure and walking
  into the corridor worked. No new crash observed.

## Follow-up: localized build verification

All 47 newly extracted text keys translated. The localized executable was
reconstructed by the Go launcher and compared byte-for-byte with the verified
candidate. All 21 replacement sprite payloads match the reviewed renders;
all 2,655 original parser word groups remain unchanged.
Gameplay confirmed QA-01 (abrir a gaveta), QA-02 (Enter para fechar fits),
QA-03 (FALE notebook instruction), and QA-04 (Portuguese top bar including
Inventory hover). Also verified the first chapter title, lodge map, and
localized drawer description. REVISAR note was corrected in the catalog but
not separately reproduced in gameplay. Later chapters and other hover states
were not exercised. No audio changes.

Open follow-up: olhar dentro gaveta works; olhar dentro da gaveta returns
"Isso não parece funcionar" despite both aliases existing. Investigate
multi-word parsing before promising natural-language coverage.

## Follow-up: verified full command input

On the unchanged b275d16 executable, typing each character separately and
visually checking the complete input before Enter confirmed that
"olhar dentro da gaveta" works. The earlier rejection was not reproducible;
the dictionary's native word groups already match look in / drawer.
No parser patch is needed for this expression. Also verified falar com Kimi,
the revised FALE and REVISAR notebook lines, and the revisar command with
the resulting current objectives. The hint footer fits.

A new notebook instruction still used MAP. Corrected to MAPA and adjusted
the two adjacent lines to fit. Static review also found four related
fingerprint command hints; updated to COMPARAR DIGITAIS after checking that
both aliases resolve to the native compare / fingerprints groups.
The later investigation state was not reached, so the fingerprint command
is statically verified, not yet gameplay verified. SIZE CHECK remains
in English in two hints: the native script expects size then check, and
a natural reversed Portuguese phrase needs a separately tested solution.

## Follow-up: compound commands and additional graphic localization

- SIZE CHECK and VER TAMANHOS produce the same in-game response in Chapter 1.
  Added 8 PT-BR compound variants and preserved the original phrase.
  The late-game shoe-size investigation was not reached.
- COMPARAR DIGITAIS triggered the correct Portuguese no-fingerprints message.
  Comparing actual collected evidence still needs later-chapter coverage.
- Existing Chapter 1 autosave loaded in both updated executables.
- AJUDA revealed a fully English graphical shortcuts screen, sprite 3722.
  Localized, viewed in-game from the menu, and close button verified.
- Added Portuguese lodge/direction aliases. A AB HOSPEDARIA reached the
  normal pre-conversation guard; later dialogue options remain untested.
- Intro credit "Julia Minamata presents" occurs in sprites 6117-6124.
  Localized the 8 animation frames, preserving the creator's name and
  original glyphs. Verified sprite data and preview; the new executable
  reached the main menu, but the complete intro animation was not captured.
- Total 30 catalogued graphics applied. All preexisting sprite payloads
  and dictionary groups remained identical outside the nine new sprite
  replacements and 25 dictionary entries.
- The original autosave label !:Ch1 Start! is visible in the load list.
  Kept unchanged for now because it is a persisted internal save name;
  investigate safe display-only localization separately.
- No audio changes. Full game playthrough remains unverified.

## Follow-up: progression vocabulary and complete regression gate

The exact published 888429f revision passed all 44 tests in 32.502 seconds
on Linux (CPython 3.14.4), including 500 CLI apply operations. The Windows
timeout was not a demonstrated test failure. Release CI now requires the
whole suite, not just test_release.py.

Audited representative progression objects and verbs across the chapter
walkthrough against the original native dictionary. Added 313 aliases
covering furniture, directions, kitchen utensils, fieldwork, samples,
fingerprint equipment, and common actions. Existing 3,443 dictionary
entries were preserved; unrelated assets including all 30 localized
sprites are byte-identical. Ambiguous original terms (e.g. satchel)
were not guessed. Existing pa and recolher groups were preserved;
pá and levantar are distinct alternatives.

Gameplay on the new candidate: loaded the existing Chapter 1 autosave,
crossed the upstairs hall using ww w after opening the west door, entered
the master bedroom, opened the wardrobe with abrir guarda-roupa and
examined its contents with olhar dentro do guarda roupa. The response
displayed the localized wardrobe description. Also observed the translated
opening credit behind the Windows firewall dialog; access was not granted.
No original save files were edited manually.

Remaining: native Said patterns may require English word order. For
example, abrir porta oeste returned a generic refusal, whereas abrir
oeste porta reached the door handler. Near-door abrir a porta and the
original shortcuts remain supported. Later chapters require gameplay
verification of their investigation actions; an alias match does not
prove an entire puzzle works. Autosave names are constructed dynamically
and persisted; scripts use the !: marker and manipulate the save list.
Do not rewrite old save descriptions or alter internal identifiers
without verifying save selection and autosave detection. Full playthrough
and audio are not covered by this round.

## Follow-up: natural directional door commands

The original parser compared word order literally. Added a closed set of
80 exact, case-insensitive Portuguese command variants, using the engine's
String.CompareTo function before the ordinary Parser.ParseText call.
The tutorial/test-answer entry point and all existing Said patterns remain
unchanged. English commands and nonmatching input pass through unchanged.

Real Windows gameplay on the updated candidate: loaded an existing
Chapter 1 autosave; abrir a porta opened the bedroom door; abrir a porta
oeste opened the west door; fechar a porta oeste closed it; open west door
reopened it; fechar a porta da esquerda closed it again. For the right
door, abrir a porta da direita and open right door both returned the same
unexpected "Essa porta ja esta fechada" message. Do not classify this
as fixed: it also occurs for the English command in the candidate and
requires separate baseline comparison. The structural test exercises
all 80 generated rules in three casing variants and unrelated input,
not a substitute for a complete game playthrough.

The binary comparison preserved the dictionary and every archive asset
outside game28.dta. Existing GlobalScript instructions, strings, imports,
exports and sections retain their original positions except the two-word
jump at the verified input site and appended normalization code/metadata.
The launcher reconstructed the verified target. No save-file rewrite or
audio changes. Other word-order patterns and late-game paths remain open.


## Follow-up: exploration and conversation QA

Baseline a4c9532; Windows gameplay, 2026-12-05 09:44:25-10:14:28
(local time): 30m03s elapsed, including inspection and comparative
command testing. Explored upstairs bedrooms and corridors, ground-floor
hall, bathroom and parlor; talked to Nessa and Corvus.

| Reproduced input | Baseline result | Updated candidate |
| --- | --- | --- |
| ir para o sul | Generic refusal; ww s works | Moved south |
| abrir a porta do lavabo | Unknown lavabo | Native already-open response |
| pegar sabonete | Unknown sabonete | Intended refusal to take soap |
| olhar espelho | Unknown espelho | Localized mirror description |
| olhar toalha | Unknown toalha | Localized towel description |
| perguntar sobre diamante | Unknown diamante | Both characters' localized dialogue |

English controls confirmed the intended object/dialogue responses.
Added 17 dictionary aliases for bathroom, soap, mirror, towel, toilet
and diamond; all 3,756 previous entries are preserved. Added 64 exact
directional movement phrases and 16 named bathroom-door phrases to
the existing 80 normalizations. Movement uses native WW commands, not GO.
The candidate loaded a newly created separate QA save (qa sala).
All four directions were exercised in real gameplay. No crashes observed.
Specific left-drawer commands fail in both languages in room20, where
the native pattern lacks a directional drawer handler; do not count this
as a translation defect. The previous right-door response still requires
a separate baseline comparison. Existing autosave labels remain unchanged.
No original save was overwritten; no audio or new sprite changes.
All archive assets outside game28.dta and original script metadata were
verified unchanged. The full game and every grammatical variant have
not been exercised in gameplay.

## Follow-up: bar, billiards, parlor and dining room

Baseline 8b745c0 (v1.0.8). Two consecutive QA rounds on Windows,
including manual gameplay, English control commands, binary inspection,
candidate builds and retests. Not a continuous timed playthrough.

| Previously failing Portuguese input | Verified candidate result |
| --- | --- |
| olhar garrafas | Native bottle description |
| olhar banquetas | Native stool description |
| olhar quadro | Native painting description |
| olhar balcao | Native counter description |
| olhar poltrona | Native armchair description |
| abrir as portas de vidro | Native distance prompt; opens when near door |
| olhar velas | Localized candle description |
| olhar mesa | Localized table description |
| olhar toalha de mesa | Localized tablecloth description |
| olhar plantas | Localized plant description |
| olhar aparador | Localized sideboard description |
| olhar casticais | Localized candlestick description |

Also verified fechar as portas de vidro, abrir a porta de vidro,
olhar copos, olhar tacos, olhar garrafa de cristal and olhar uisque.
Movement and listening at a door worked; observed localized conversation,
notebook notification and autosave feedback. The bar corridor right
door opened, closed and reopened. This does not resolve the earlier
right-door anomaly in a different room.

Direct inspection of the published executable counts 3,848 dictionary
records (correcting the previously reported 3,773). Added 28 lodge
aliases and 17 dining aliases, preserving all 3,848 existing records:
3,893 total. Added 16 exact glass-door normalizations (176 total).
Use native glass-paned rather than ambiguous glass, and preserve the
separate groups for towel/tablecloth and bottles/decanter. Generic
mesa uses the first native table group, verified in the dining room;
other contexts of table are not exhaustively tested.

Reconstructed the existing 160-rule script from verified ancestor
449f6da and proved byte equality with the current game28.dta before
adding the new rules. Archive members outside game28.dta were unchanged.
The final dining update changed only dictionary records. Rebuilt the
launcher and reconstructed the executable from the original and patch,
checking its SHA-256. Full Windows regression suite: 49/49, 117.151s.
The TRA, 30 localized graphics and audio assets are unchanged.

Used isolated save directories, including qa vidro and qa jantar.
No manual rewrite of the original saves. Later chapters, dynamic
autosave labels and the full set of gameplay variants remain open.

## Follow-up: introductions, brochure, storage room and right-door defect

Baseline 896574e (v1.0.9). Interactive exploration and comparative checks
were resumed over several interrupted turns. All guest introductions,
brochure pickup, localized floor plan, and the dinner invitation were
reached. No independently timed 30-minute uninterrupted active-play
interval was established; build and inspection time is not gameplay.

The pristine English executable, using an isolated copy of the same
checkpoint, reproduced the north corridor right-door anomaly: OPEN RIGHT
DOOR reported already closed while the door was open. OPEN DOOR nearby
reported already open. This is an original game defect, not a mistranslation.
In room19.crm only, redirected the SCOM string operand at word index 853
from the closed message to the existing open message (operand at 653);
the actual close handler at 1722 remains unchanged. The candidate displayed
the correct open-state message, closed the door and reopened it. No changes
to the door-state logic or other room scripts.

Added 84 exact normalizations (260 total) and 10 dictionary records
(3,903 total). The two colors and the lamp/lightbulb groups stay distinct.
The pink door is routed to the native boudoir door pattern rather than
introducing a generic pink color group. The normalization rules for
colored trunks use unaccented bau; accented dictionary aliases exist
but accented full-phrase normalization remains unverified.

Actual candidate gameplay checks:
- abrir a porta da direita / fechar a porta da direita: correct state feedback.
- abrir a porta rosa / fechar a porta rosa: door movement, reopen and entry.
- olhar bau azul: worn blue trunk with crack in the corner.
- olhar bau verde: worn green trunk in the corner.
- olhar lampada: correct storage-room lightbulb description.
- Existing notebook save displays both lines, Nessa e Corvus buscam /
  um testamento., without clipping.

The existing 176-rule generated script was reproduced from the verified
449f6da ancestor and compared byte-for-byte before extension.
Native archive comparison preserves every member except game28.dta
(dictionary and command-normalization script) and room19.crm (one
four-byte string operand). Rebuilt the launcher and reconstructed the
candidate from the verified pristine executable and delta.
Target SHA-256:
abc66fd7018e20e8b15d5447ecc9aa17233d9fac80c3d5034189cda1da9bce43
All 15,604 catalog entries remain translated; the 30 localized graphics
and audio are unchanged. Release verification and Windows doctor passed.
Full Windows regression suite: 50/50, 117.305 seconds.
No original personal saves were edited. Late chapters, autosave labels
and broader visual/grammatical coverage remain pending.

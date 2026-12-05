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

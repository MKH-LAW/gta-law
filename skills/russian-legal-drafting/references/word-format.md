# Word formatting parameters

Applies to editable Word drafts (stage 2). A template supplied by the user overrides these defaults.

| Item | Default |
|---|---|
| Font | Times New Roman 12 pt (14 pt on request) |
| Page | A4; margins: left 3 cm, right 1.5 cm, top 2 cm, bottom 2 cm |
| Body | line spacing 1.5, justified, first-line indent |
| Colour | black `000000` for **all** text: body, headings, headers/footers, hyperlinks, every Word style |
| Header block | right-aligned; court name in bold |
| Title | centred, bold |
| Running header | document title and a horizontal rule |
| Footer | «лист X из Y» |
| Attachments | numbered list with page counts, exactly matching the real package |
| Requests | Arabic numbering starting at 1 |

## Colour check (do not skip)

Making the visible body text black is not enough. Remove `themeColor`, `themeTint` and `themeShade` from font
colour definitions in `document.xml`, `styles.xml`, headers and footers, and set `w:color w:val="000000"`.
Run `python3 <skill folder>/scripts/check_docx_format.py <file.docx>` (in this repository `skills/russian-legal-drafting/scripts/`) and read its report. Check the rendered PDF's colours at
the final stage only (see the stage rules in `SKILL.md`).

## Review pass

Review Word text, particulars, styles and OOXML at the Word stage. Do a visual check in Word without exporting
to PDF when possible. Check comments and tracked changes: none may remain in a copy for filing; do not accept
disputed changes silently; do not overwrite originals or source templates. Use real Word text and styles, not
page images.

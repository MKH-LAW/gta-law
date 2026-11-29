# Word layout specification

Applies to every template that is built as a `.docx` and later exported to PDF.
It is the generalised form of the layout the owner used. The layout comes from the
owner's approved reference documents and is a house style, not a legal
requirement. If your court or practice requires something else, change it here.

For text typed into a portal field (some bailiff and prosecutor forms) there is no
layout; see the field-text notes in the relevant template and in
[`docs/playbooks/owner-examples.md`](../../docs/playbooks/owner-examples.md).

## Page and text

| Item | Value |
|---|---|
| Page | A4, one section |
| Margins | left 3 cm, right 1.5 cm, top 2 cm, bottom 2 cm (the reference files used 1701 / 850 / 1134 / 1134 twips) |
| Header and footer distance | about 0.8 cm and 0.9 cm |
| Font | Times New Roman, 12 pt (14 pt if instructed) |
| Line spacing | 1.5 |
| Alignment | justified |
| First-line indent | 1.25 cm (709 twips) |
| Colour | black, RGB 000000, for body, headings, header, footer, links and every style |

**Black means every style.** Making only the visible body text black is not enough.
Remove `themeColor`, `themeTint` and `themeShade` from font colours in all styles.
Verify in the OOXML, then in the rendered PDF.

## Structure

1. **Letterhead (шапка)**, right-aligned across the text width (no artificial
   left indent block): court or body (bold), address, then each participant in
   the order: applicant, respondent, interested persons. Real details only.
2. **Title**, centred, bold: the kind of document.
3. **Body.** For claims and substantive complaints, Roman-numbered sections with
   bold headings, adapted to the subject:
   - I. Subject of the dispute
   - II. Compliance with the term to apply (short: date of receipt or awareness,
     the norm, whether the term is met)
   - III. Facts
   - IV. Legal grounds, one subsection per subject
   - V. Demands, Arabic numbering starting at 1

   Procedural motions that are short may have no Roman sections at all; use running
   paragraphs. The reference set for procedural motions removed Roman sections in
   one revision and kept them for fee motions. Follow the template.
4. **Attachments** (приложения), numbered, with page counts, exactly matching the
   real package.
5. **Closing**: for a document signed with УКЭП, the full name and the current date.
   No lines, boxes or labels for a handwritten signature unless the owner asks.
6. **Header**: the document's title and a horizontal line. **Footer**:
   `лист X из Y` (Word fields `PAGE` and `NUMPAGES`).

## Do not include

- Tables, pictures, code, content controls, text boxes in the body.
- Vault IDs or any internal system code.
- Time of day, hours, minutes, time zones of events.
- Notes about how the text was prepared, packaged or typed into a form.

## Verification before the owner sees it

- Open in Word. Check fonts, spacing, margins, page count, numbering of pages and
  attachments, every colour.
- Extract the text (a converter such as MarkItDown, plugins off) and compare it
  with the intended text ignoring whitespace and line breaks.
- If a template file came from an approved reference, compare part hashes
  (`word/document.xml`, headers, footers, styles, settings) with the reference to
  confirm that only intended parts changed. Keep that comparison as a QA file.
- Close Word when finished. A leftover lock file blocks moving the file.

## Do not generate a PDF early

PDF only from the owner-approved Word version. See
[approval and QA](../../docs/playbooks/03-approval-and-qa.md).

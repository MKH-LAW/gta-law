# Filing profile (template)

The profile of a vault lives at `$GTA_VAULT_ROOT/config/profile.yaml`. The empty fill-in template is
`templates/vault/config/profile.yaml` in the toolkit (it ships inside the vault template); this page is a worked example
with fictional values and comments. Fill the vault's own file in and keep it up to date. Never commit it to a public repository. Skills read these parameters; they never contain your real values. All values below are
fictional placeholders.

```yaml
applicant:
  full_name: "Иванов Иван Иванович"            # as in the passport
  registration_address: "101000, г. Москва, ул. Примерная, д. 1, кв. 1"
  address_for_court_notices: same_as_registration_address
  contacts:
    email: "ivanov@example.org"
    phone: "+7 XXX XXX-XX-XX"
  residence_note: ""        # e.g. "постоянно проживает за пределами РФ с <год>: личная явка невозможна,
                            #  электронное взаимодействие - единственный канал". Empty = omit.
  income_note: ""           # e.g. employer and source of documented income for maintenance calculations
  representative: null      # name and authority document, or null

excluded_particulars:       # kept out of every court text, header, footer and attachment list
  - "place of birth of the applicant"
  - "named third party: <Фамилия И. О.>"   # example of a person the user removed from the case papers

format_order: [theses, word, pdf]          # approval stages
pdf_requires_word_approval: true           # no PDF, not even a layout check, before the final Word is approved
font_color: "000000"                       # black everywhere, no theme colours
no_clock_time_in_texts: true               # no hours/minutes/time zone in filed texts
signature_mode: ukep                       # ukep | handwritten | portal
gosuslugi_fssp_word_exception: false       # true: complaints typed directly into the ФССП form need no Word stage

portal_text_profile:                       # a RECORDED LOCAL PROFILE, not a universal rule: check the live field
  max_chars: 10000                         #   count spaces and line breaks the way the form does
  allowed_punctuation: ". , : - — /"       # example set: period, comma, colon, hyphen, dash, slash
  forbidden_characters: "№ « » \" ( ) ;"   # example set for one portal field; the live field decides

fssp_submissions:
  min_interval_minutes: 130                # minimum gap between actual submissions; empty = none
  recent_submissions_window_days: 10       # look-back for duplicate checks
  allow_validator_workaround: false        # see gosuslugi-fssp-submissions; opt-in only, per submission
  receipt_presumption: filing_date         # working assumption for computing the bailiff-complaint period

gosuslugi_collection:
  skip_notification_types: ["Госпочта", "Подписание"]
  default_destination: "~/Downloads/gosuslugi-<year>/"
```

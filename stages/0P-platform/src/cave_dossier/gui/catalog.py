"""Every action the dashboard can run — one table, the blueprint of the GUI.

The page renders its buttons from this list and the server builds argv from it,
so a button can never run anything that is not written down here. Adding a
command to the GUI is one ``Action`` entry; nothing in the HTML changes.

An action runs one of two kinds of tool:

* ``tool="cli"`` — a ``cavedossier`` subcommand, run with the same interpreter
  as the server (so the venv is always the right one).
* ``tool="<script>.py"`` — a 3N script from ``stages/3N-nacrt/production/tools``.
  3N is deliberately not part of the package (its README), so it is reached
  as a file, exactly like the Drive ``.bat`` kit does.

Argument tokens: ``{broj}`` is the current cave's Redni broj, ``{file}`` a file
picked from the cave's intake leaf (``file_kind`` says which), ``{query}`` the
free-text cave lookup some SB commands take (prefilled with the cave's name).

Writes (user decision 2026-09-24): read-only and dry-run runs go with one
click; anything that writes to Drive, to a cave's folder or to a server asks
first, and the server refuses an unconfirmed writing run. Output that only
lands in the workspace's ``runs/`` / ``sb-sync/`` does not count as a write —
every command already leaves a run dir behind.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field


@dataclass(frozen=True)
class Option:
    """One optional argument the page shows as a checkbox or input.

    ``kind``: ``flag`` (checkbox, emits ``flag``), ``int`` / ``text`` (an input,
    emits ``flag value`` when non-empty), ``choice`` (a select over ``choices``).
    ``safe``: ticking this flag makes a writing action read-only (``--dry-run``,
    ``--local`` keeps output in runs/). ``unsafe``: ticking it makes a read-only
    action write (``--apply``).
    """

    flag: str
    label: str
    kind: str = "flag"
    default: bool | str = False
    help: str = ""
    choices: tuple[str, ...] = ()
    safe: bool = False
    unsafe: bool = False


@dataclass(frozen=True)
class Action:
    id: str
    stage: str
    title: str
    help: str
    tool: str
    args: tuple[str, ...]
    options: tuple[Option, ...] = ()
    #: What the run writes, in words, for the confirm dialog. None = read-only.
    writes: str | None = None
    #: Where the write lands when ``unsafe`` flags are ticked on a read-only action.
    unsafe_writes: str | None = None
    #: Which intake-leaf files ``{file}`` may be: see ``state.FILE_KINDS``.
    file_kind: str | None = None
    #: Label of the step inside the stage tab ("KORAK 1"), for ordering/grouping.
    step: str = ""
    #: A manual step shown between runs (no command): cSurvey work etc.
    manual: str = ""
    group: str = ""
    #: An extra panel the card draws: "layouts" = KORAK 3a's sheet thumbnails.
    preview: str = ""

    @property
    def needs_cave(self) -> bool:
        return any(t in a for a in self.args for t in ("{broj}", "{file}", "{query}"))

    def to_json(self) -> dict:
        data = asdict(self)
        data["needs_cave"] = self.needs_cave
        return data


OFFLINE = Option("--offline", "Bez mreže (--offline)",
                 help="Samo lokalni podaci; ništa se ne dohvaća s interneta.")
FORCE = Option("--force", "Prepiši postojeće (--force)",
               help="Prepisuje izlaznu datoteku koja već postoji.")
LOCAL = Option("--local", "Samo lokalno (--local)", safe=True,
               help="Rezultat ostaje u runs/, ne isporučuje se u mapu objekta.")


ACTIONS: tuple[Action, ...] = (
    # ── 1T — intake ──────────────────────────────────────────────────
    Action(
        "intake-create", "1T", "Napravi mapu objekta",
        "SB_<broj>_<Ime>[_<Sinonimi>][_<Autori>] pod !Za digitalizirat – isto ime "
        "koje bi dali Pripremi OSZ ili povlačenje fotografija. Postojeća mapa se "
        "samo pokaže. Javlja ako objekt ima fotografije u redu čekanja.",
        "cli", ("intake", "create", "{broj}"),
        writes="stvara praznu mapu objekta pod !Za digitalizirat",
    ),
    Action(
        "intake-map", "1T", "Poveži mape s SB-om",
        "Za svaku mapu pod !Za digitalizirat pronađi SB red i predloži prefiks "
        "SB_<broj>_. Bez --apply ništa ne mijenja.",
        "cli", ("intake", "map"),
        options=(
            Option("--unmatched-only", "Samo nepovezane"),
            Option("--apply", "Preimenuj mape (--apply)", unsafe=True),
        ),
        unsafe_writes="preimenuje mape pod !Za digitalizirat na Driveu",
    ),
    # ── 2B — SB ──────────────────────────────────────────────────────
    Action("sb-stats", "2B", "Statistika SB-a",
           "Listovi, broj redaka, popunjenost ključnih stupaca.",
           "cli", ("sb", "stats"), group="Pregled SB-a"),
    Action("sb-columns", "2B", "Stupci SB-a",
           "Prepoznati red zaglavlja i svi nazivi stupaca.",
           "cli", ("sb", "columns"), group="Pregled SB-a"),
    Action("sb-inspect", "2B", "Red objekta u SB-u",
           "Ispis cijelog SB reda za odabrani objekt (po Rednom broju).",
           "cli", ("sb", "inspect", "--broj", "{broj}"), group="Pregled SB-a"),
    Action("sb-search", "2B", "Pretraži SB po imenu",
           "Ime, SUE broj ili broj pločice; dio imena je dovoljan.",
           "cli", ("sb", "inspect", "--cave", "{query}"), group="Pregled SB-a"),
    Action("sb-audit-authors", "2B", "Nečitljivi autori",
           "Ćelije 'Autori nacrta ili izvor' koje razdjelnik imena ne razumije.",
           "cli", ("sb", "audit-authors"),
           options=(Option("--limit", "Koliko redaka", kind="int", default="40"),),
           group="Revizije"),
    Action("sb-unclassified", "2B", "Neklasificirani redovi",
           "Imenovani redovi bez SUE broja i bez oznake u Napomeni.",
           "cli", ("sb", "unclassified"),
           options=(Option("--limit", "Koliko redaka", kind="int", default="60"),),
           group="Revizije"),
    Action("sat-sync", "2B", "Liburnija tablica vs SB",
           "Četiri liste razlika između Liburnija LiDAR tablice i SB-a.",
           "cli", ("sat", "sync"),
           options=(
               Option("--coords", "Uspoređuj i koordinate (--coords)"),
               Option("--out", "Zapiši liste u sb-sync/ (--out)"),
           ),
           group="Satelitske tablice"),
    # ── 3N — nacrt ───────────────────────────────────────────────────
    Action(
        "3n-k1", "3N", "Pripremi sirovi .csx",
        "TopoDroid izvoz → <ime>_prep.csx (simboli preimenovani da prežive uvoz).",
        "preprocess_tdx_csx.py", ("{file}",),
        options=(Option("--force", "Prepiši postojeći _prep (--force)", default=True),),
        writes="zapisuje <ime>_prep.csx u mapu objekta",
        file_kind="raw", step="KORAK 1",
    ),
    Action(
        "3n-m1", "3N", "cSurvey: otvori _prep i spremi",
        "", "manual", (), file_kind="prep", step="cSurvey",
        manual="Otvori <ime>_prep.csx u cSurveyu, pa File › Save As (isto ime).",
    ),
    Action(
        "3n-k2", "3N", "Dovrši uvoz",
        "Spremljena <ime>_prep → <ime>_postp.csx (linije u splajnove, voda, veličine znakova).",
        "fix_imported_linetypes.py", ("{file}",),
        options=(Option("--force", "Prepiši postojeći _postp (--force)", default=True),),
        writes="zapisuje <ime>_postp.csx u mapu objekta",
        file_kind="prep", step="KORAK 2",
    ),
    Action(
        "3n-m2", "3N", "cSurvey: ispravi skicu",
        "", "manual", (), file_kind="postp", step="cSurvey",
        manual="Otvori <ime>_postp.csx u cSurveyu, ispravi skicu i spremi.",
    ),
    Action(
        "3n-k3a", "3N", "Dovrši nacrt (_postp → _postp_resolved)",
        "Ulaz, dubina, mjerilo, strelica sjevera, A4 postavke ispisa. Raspored na "
        "stranici biraš klikom na list ispod (1 = prijedlog); broj ide u --layout.",
        "nacrt_finish.py", ("{file}",),
        options=(
            FORCE,
            Option("--yes", "Prihvati predloženi raspored (--yes)"),
            Option("--layout", "Raspored br.", kind="int", default="",
                   help="Broj iz izbornika rasporeda (1 = prijedlog)."),
            Option("--dry-run", "Samo pokaži (--dry-run)", safe=True),
        ),
        writes="zapisuje <ime>_postp_resolved.csx u mapu objekta",
        file_kind="postp", step="KORAK 3a", preview="layouts",

    ),
    Action(
        "3n-k3b", "3N", "Ispiši tlocrt i profil (cSurvey bez dijaloga)",
        "Pokreće instalirani cSurvey: <ime>_plan.pdf, <ime>_profile.pdf, "
        "<ime>_dimenzije.json. Treba C:\\csurvey64 i pisač Microsoft Print to PDF.",
        "csurvey_driver.py", ("finish", "{file}"),
        writes="zapisuje _plan.pdf, _profile.pdf i _dimenzije.json u mapu objekta",
        file_kind="resolved", step="KORAK 3b",
    ),
    Action(
        "3n-k3c", "3N", "Složi Nacrt na sastavnicu",
        "Tlocrt + profil na stranicu sastavnice → SB_<broj>_nacrt.pdf. Sastavnica "
        "se svaki put puni iznova iz SB-a, popunjenog OSZ-a i dimenzija, pa ovaj "
        "korak ponovi kad se OSZ promijeni. Ako crtež ne stane, javlja preklop "
        "u mm: ponovi 3a s --layout N.",
        "cli", ("nacrt", "{broj}"),
        options=(OFFLINE, LOCAL, Option("--force", "Prepiši tuđi nacrt (--force)")),
        writes="isporučuje SB_<broj>_nacrt.pdf u mapu objekta",
        step="KORAK 3c",
    ),
    Action(
        "3n-k4", "3N", "Backfill OSZ-a – upiši izmjeru",
        "Duljina, horizontalna duljina, dubina, visinska razlika te broj, širina i "
        "visina/duljina ulaza iz <ime>_dimenzije.json upisuju se u postojeći "
        "SB_<broj>_OSZ.docx u mapi objekta – u istu datoteku (Drive čuva prethodne "
        "verzije). Sve ostalo u zapisniku ostaje. Izmjera pobjeđuje drukčiji upisani broj, "
        "isti broj ostaje kako je zapisan; zapisnik ne smije biti otvoren u Wordu.",
        "cli", ("osz", "backfill", "{broj}"),
        options=(Option("--keep-old", "Sačuvaj stari OSZ kao _stari_<datum> (--keep-old)",
                        help="Novi zapisnik pokraj staroga umjesto upisa u isti dokument."),),
        writes="mijenja SB_<broj>_OSZ.docx u mapi objekta",
        step="KORAK 4",
    ),
    # Project 0008: the cave's declination setting is the 3N › Deklinacija page
    # (KORAK 2 applies it); these turn a _postp that already exists.
    Action("3n-dekl-apply", "3N", "Primijeni deklinaciju na _postp (Ng)",
           "Prebacuje _postp u geografski sjever prema postavci objekta i preračunava "
           "ga u cSurveyu (crtež se okrene s poligonom). Zatim ponovi KORAK 3a.",
           "declination.py", ("apply", "{file}"),
           writes="mijenja <ime>_postp.csx u mapi objekta (Drive čuva prethodne verzije)",
           file_kind="postp", group="Deklinacija"),
    Action("3n-dekl-off", "3N", "Vrati _postp u magnetski sjever (Nm)",
           "Isključuje korekciju deklinacije u _postp i preračunava ga u cSurveyu. "
           "Zatim ponovi KORAK 3a.",
           "declination.py", ("off", "{file}"),
           writes="mijenja <ime>_postp.csx u mapi objekta (Drive čuva prethodne verzije)",
           file_kind="postp", group="Deklinacija"),
    Action("3n-dekl-show", "3N", "Deklinacija – stanje datoteke",
           "Samo čitanje: sjever datoteke, datumi sesija, izračunata deklinacija.",
           "declination.py", ("show", "{file}"), file_kind="survey", group="Deklinacija"),
    Action("3n-inspect", "3N", "Statistika datoteke",
           "Samo čitanje: statistika bilo koje .csz/.csx datoteke.",
           "inspect_survey.py", ("{file}",), file_kind="survey",
           group="Dijagnostika"),
    Action("3n-info", "3N", "cSurvey info",
           "cSurvey bez dijaloga: osnovni podaci o datoteci.",
           "csurvey_driver.py", ("info", "{file}"), file_kind="survey",
           group="Dijagnostika"),
    Action("3n-dimensions", "3N", "cSurvey dimenzije",
           "cSurvey bez dijaloga: duljina, dubina i dimenzije ulaza.",
           "csurvey_driver.py", ("dimensions", "{file}"), file_kind="survey",
           group="Dijagnostika"),
    # The former csurvey_9 / csurvey_0 .bat files (retired from the Drive with
    # the dashboard launcher, user 2026-10-22). KORAK 0 also runs once by
    # itself in the launcher's first-run setup; these buttons are the re-run.
    Action("3n-k9", "3N", "Oporavi .csx iz TopoDroid zipa",
           "Kad TopoDroid izvoz .csx pukne (prazna datoteka, nestale skice): iz "
           "projektnog .zip-a u mapi objekta složi <ime>_recovered.csx i "
           "<ime>_recovered_prep.csx. Dalje: otvori _recovered_prep u cSurveyu, "
           "Save As, pa KORAK 2.",
           "tdx_zip_to_csx.py", ("{file}",), file_kind="zip",
           writes="zapisuje _recovered.csx i _recovered_prep.csx u mapu objekta",
           group="Popravak"),
    Action("3n-k0-local", "3N", "Kopiraj cSurvey na ovo računalo",
           "Kopija cSurveya s Drivea u %LOCALAPPDATA% i prečac „cSurvey” na radnoj "
           "površini: otvoren ručno s Drivea cSurvey se sruši. Ponovi kad netko "
           "zamijeni cSurvey na Driveu.",
           "csurvey_local.py", ("install",),
           writes="kopira cSurvey na ovo računalo i stavlja prečac na radnu površinu",
           group="cSurvey – instalacija i postavke"),
    Action("3n-k0-settings", "3N", "Postavi cSurvey na ovom računalu",
           "Upisuje postavke programa koje 3N traži (npr. bez zaglađivanja olovkom) "
           "– u Windowse, za ovog korisnika. Zatvori cSurvey prije pokretanja.",
           "csurvey_app_settings.py", ("apply",),
           writes="mijenja postavke cSurveya u Windowsima (ovaj korisnik)",
           group="cSurvey – instalacija i postavke"),
    Action("3n-k0-ngen", "3N", "Ubrzaj pokretanje cSurveya",
           "Jednom po računalu: Windows unaprijed prevede cSurvey (NGen), pa se "
           "otvara oko dvostruko brže (≈20 s → ≈10 s). Traži administratorska "
           "prava (Windows pita) i traje nekoliko minuta. Ponovi nakon "
           "„Kopiraj cSurvey na ovo računalo” kad je cSurvey na Driveu zamijenjen.",
           "csurvey_ngen.py", ("install",),
           writes="prevodi cSurvey u Windowsovu predmemoriju (administratorska prava)",
           group="cSurvey – instalacija i postavke"),
    # ── 4G — geo ─────────────────────────────────────────────────────
    Action("geo-locate", "4G", "Lokalitet iz koordinata",
           "Županija, grad/općina, najbliže mjesto i lokalitet iz X/Y reda, "
           "usporedno s onim što piše u SB-u.",
           "cli", ("geo", "locate", "{broj}"), options=(OFFLINE,)),
    Action("geo-kota", "4G", "Kota ulaza (DMV)",
           "Kota ulaza iz DGU DMV rastera nasuprot Z iz SB-a.",
           "cli", ("geo", "kota", "{broj}"), options=(OFFLINE,)),
    Action("geo-fetch", "4G", "Preuzmi geo podatke",
           "Jednom po računalu: granice (GeoPackage), RGI toponimi i DMV pločice "
           "pod svim objektima iz SB-a (≈ 650 MB) u data/geo. Poslije toga lokalitet, "
           "kota i karta rade i bez mreže.",
           "cli", ("geo", "fetch-data"),
           options=(Option("--no-inspire-au", "Preskoči INSPIRE AU (~209 MB)"),
                    Option("--no-dem", "Preskoči DMV pločice")),
           writes="preuzima velike datoteke u data/geo",
           group="Jednokratno – Preuzmi geo podatke"),
    # ── 4I — isječak ─────────────────────────────────────────────────
    Action("karta", "4I", "Isječak karte (georef.hr)",
           "Stvara točku na georef.hr i sprema isječak karte + zapis.",
           "cli", ("karta", "{broj}"),
           options=(
               Option("--force", "Osvježi postojeći (--force)"),
               Option("--debug", "Prikaži preglednik (--debug)"),
           ),
           writes="STVARA TOČKU NA georef.hr i sprema PNG u !!Isječci karte"),
    # ── 4O — OSZ ─────────────────────────────────────────────────────
    Action("osz-prefill", "4O", "Pripremi / osvježi OSZ",
           "SB + tražilice + karta (+ duljina, dubina i dimenzije ulaza iz izmjere, kad postoje) → "
           "SB_<broj>_OSZ.docx u mapi objekta, + dopune-sb.csv za ručni unos u SB. "
           "Ponovno pokretanje zadržava sve što je već upisano.",
           "cli", ("osz", "prefill", "{broj}"),
           options=(
               OFFLINE,
               Option("--force-karta", "Ponovno dohvati isječak (--force-karta)"),
               Option("--debug", "Prikaži preglednik (--debug)"),
           ),
           writes="isporučuje SB_<broj>_OSZ.docx u mapu objekta "
                  "(stari OSZ ostaje kao <ime>_stari_<datum>.docx)"),
    Action("osz-provjera", "4O", "Provjeri obvezna polja OSZ-a",
           "Samo čitanje: koja obvezna polja u zapisniku su još prazna – najprije "
           "ona koja sastavnica nacrta (3N KORAK 3c) čita iz OSZ-a, npr. Nacrt uredio, "
           "Mjerili, Crtali. Duljine i dimenzije ulaza se preskaču: njih upisuje 3N KORAK 4.",
           "cli", ("osz", "provjera", "{broj}")),
    Action("osz-dopune", "4O", "Iz popunjenog OSZ-a u SB (prijedlog)",
           "Čita popunjeni OSZ i predlaže dopune SB-a – CSV za ručni unos, "
           "SB se nikad ne mijenja.",
           "cli", ("osz", "dopune", "{broj}")),
    # ── 4F — fotografije ─────────────────────────────────────────────
    Action("photos-process", "4F", "Obradi fotografije ulaza",
           "SB_<broj>_<Ime>_<Autor>_<n>.jpg (1920 px / 1.5 MB) zamjenjuje original – "
           "original ide u smeće na Driveu (30 dana). Kvačica čuva originale pokraj kopija.",
           "cli", ("photos", "process", "{broj}"),
           options=(
               Option("--dry-run", "Samo plan (--dry-run)", safe=True),
               Option("--author", "Autor", kind="text", default="",
                      help="Kad OSZ ne navodi autora fotografije."),
               Option("--keep-originals", "Sačuvaj originale (--keep-originals)",
                      help="Obrađene kopije pokraj originala umjesto zamjene."),
               Option("--overwrite", "Ponovno izreži (--overwrite)"),
           ),
           writes="zamjenjuje fotografije u mapi objekta obrađenima (originali u smeće na Driveu)"),
    Action("photos-pull", "4F", "Povuci fotografije iz reda čekanja",
           "Fotografije iz '…za istražit' u mapu objekta. Bez --apply samo plan.",
           "cli", ("photos", "pull-staged", "{broj}"),
           options=(Option("--apply", "Premjesti (--apply)", unsafe=True),),
           unsafe_writes="PREMJEŠTA fotografije iz reda čekanja u mapu objekta"),
    Action("photos-check-flag", "4F", "Fotografije vs oznaka u SB-u",
           "Fotografije u redu čekanja nasuprot 'Fotografija ulaza = DA'.",
           "cli", ("photos", "check-flag"), group="Revizije"),
    # ── 4S — sastavnica ──────────────────────────────────────────────
    Action("sastavnica", "4S", "Sastavnica (Illustrator)",
           "Popunjena sastavnica Nacrta iz SB-a + popunjenog OSZ-a.",
           "cli", ("sastavnica", "{broj}"),
           options=(OFFLINE, LOCAL, Option("--force", "Prepiši tuđu (--force)")),
           writes="isporučuje SB_<broj>_sastavnica.pdf u mapu objekta"),
    # ── 5O — osobe ───────────────────────────────────────────────────
    Action("people-list", "5O", "Registar osoba",
           "Svaka osoba iz registra, njeni nadimci i povezane izjave.",
           "cli", ("people", "list"), group="Cijeli registar"),
    Action("people-check-cave", "5O", "Izjave za ovaj objekt",
           "Svaki autor odabranog objekta: je li u registru, ima li izjavu i "
           "pokriva li ona ovaj objekt.",
           "cli", ("people", "check", "--broj", "{broj}")),
    Action("people-check", "5O", "Provjera izjava – cijeli registar",
           "Osobe bez izjave, izjave bez osobe, SB autori koje registar ne zna.",
           "cli", ("people", "check"), group="Cijeli registar"),
    # ── 5D — dosje ───────────────────────────────────────────────────
    Action("report", "5D", "Dosje kao tekst",
           "Isti dosje kao gore, ispisan kao tekst ili JSON.",
           "cli", ("report", "--broj", "{broj}"),
           options=(Option("--json", "Kao JSON (--json)"),)),
    # ── 6P — predaja (the archivist's page draws these as its own buttons) ──
    Action("deliver", "6P", "Provjera predaje (ispis)",
           "Zadnji prag kao tekst: što nedostaje, koji bi broj objekt dobio, "
           "kamo ide svaka datoteka i što se mijenja u SB-u. Ništa ne mijenja.",
           "cli", ("deliver", "{broj}")),
    Action("deliver-apply", "6P", "Predaj objekt",
           "Upisuje katastarski broj u Nacrt, OSZ i SB, kopira ih i fotografije u "
           "arhivske mape i premješta mapu objekta u Arhivu.",
           "cli", ("deliver", "{broj}", "--apply"),
           options=(Option("--katastarski-broj", "Katastarski broj", kind="int",
                           help="Broj koji je arhivar pregledao – predaja pod drugim brojem se odbija."),),
           writes="upisuje katastarski broj u Nacrt, OSZ i SB (Excel), kopira ih u "
                  "!!Nacrti / !!Osnovni zapisnici / !!Fotografije ulaza i premješta mapu "
                  "objekta u !!!Digitalizacija/Arhiva"),
)

BY_ID: dict[str, Action] = {a.id: a for a in ACTIONS}


@dataclass(frozen=True)
class RecipeStep:
    action: str
    #: Options ticked for this step (same flags the action's card offers).
    options: tuple[tuple[str, object], ...] = ()
    #: ``always`` · ``queued`` (only when the cave has photos in the queue).
    when: str = "always"
    #: Go on to the next step even when this one fails (exit 99): a karta that
    #: georef.hr refuses must not stop the OSZ, which works without it.
    keep_going: bool = False


@dataclass(frozen=True)
class Recipe:
    """A fast action (★ Brze radnje): several catalog actions, run in order as
    one job for the current cave, with one confirmation for all their writes."""

    id: str
    title: str
    help: str
    steps: tuple[RecipeStep, ...]

    def to_json(self) -> dict:
        data = asdict(self)
        for step in data["steps"]:
            step["options"] = dict(step["options"])
        return data


RECIPES: tuple[Recipe, ...] = (
    Recipe(
        "novi-objekt", "Novi objekt u jednom potezu",
        "Mapa objekta → isječak karte → OSZ (uključuje 4G: lokalitet, najbliže "
        "mjesto i kotu ulaza iz koordinata, usporedno sa SB-om) → fotografije iz "
        "reda čekanja → obrada fotografija. Svaki korak preskače ono što već "
        "postoji, pa se smije ponoviti.",
        (
            RecipeStep("intake-create"),
            RecipeStep("karta", keep_going=True),
            RecipeStep("osz-prefill"),
            RecipeStep("photos-pull", (("--apply", True),), when="queued", keep_going=True),
            RecipeStep("photos-process", keep_going=True),
        ),
    ),
    Recipe(
        "spoji", "Spoji nakon izmjere",
        "Kad je KORAK 3b gotov: OSZ dobiva duljinu i dubinu iz izmjere, pa se "
        "Nacrt (3c) slaže iznova sa svježim OSZ-om.",
        (RecipeStep("osz-prefill"), RecipeStep("3n-k3c")),
    ),
    Recipe(
        "provjera", "Provjeri objekt",
        "Samo čitanje: red u SB-u, dosje za oba praga i izjave autora.",
        (RecipeStep("sb-inspect", keep_going=True), RecipeStep("report", keep_going=True),
         RecipeStep("people-check-cave", keep_going=True)),
    ),
)

RECIPES_BY_ID: dict[str, Recipe] = {r.id: r for r in RECIPES}


class ActionError(ValueError):
    """The page asked for something the catalog does not allow."""


def is_write(action: Action, selected: dict[str, object]) -> str | None:
    """What this run would write, or None when it is read-only as configured."""
    ticked = {o.flag for o in action.options if o.kind == "flag" and selected.get(o.flag)}
    if action.writes and not any(o.safe and o.flag in ticked for o in action.options):
        return action.writes
    if action.unsafe_writes and any(o.unsafe and o.flag in ticked for o in action.options):
        return action.unsafe_writes
    return None


def build_args(
    action: Action,
    *,
    broj: int | None = None,
    file: str | None = None,
    query: str | None = None,
    selected: dict[str, object] | None = None,
) -> list[str]:
    """argv for the tool (without the interpreter), from validated inputs only."""
    selected = selected or {}
    out: list[str] = []
    for token in action.args:
        if "{broj}" in token:
            if broj is None:
                raise ActionError("Odaberi objekt (Redni broj).")
            token = token.replace("{broj}", str(int(broj)))
        if "{file}" in token:
            if not file:
                raise ActionError("Odaberi datoteku.")
            token = token.replace("{file}", file)
        if "{query}" in token:
            if not query or not str(query).strip():
                raise ActionError("Upiši ime, SUE broj ili broj pločice.")
            token = token.replace("{query}", str(query).strip())
        out.append(token)
    for option in action.options:
        value = selected.get(option.flag)
        if option.kind == "flag":
            if value:
                out.append(option.flag)
        elif value not in (None, ""):
            text = str(value).strip()
            if option.kind == "int":
                if not text.lstrip("-").isdigit():
                    raise ActionError(f"{option.label}: očekujem broj, a ne '{text}'.")
            elif option.kind == "choice" and text not in option.choices:
                raise ActionError(f"{option.label}: '{text}' nije ponuđen.")
            if text:
                out.extend([option.flag, text])
    return out


@dataclass(frozen=True)
class Stage:
    label: str
    title: str
    subtitle: str
    readme: str
    status: str
    notes: tuple[str, ...] = field(default_factory=tuple)
    #: Nav heading. The nav follows the per-cave working order (workflow.py),
    #: not the label digits: 4O and 4I come before 3N.
    group: str = ""
    #: A sub-page of another stage: listed under it in the nav, like 3N's
    #: "Mapiranje simbola" (user, 2026-10-03: 4S lives inside 3N - the
    #: sastavnica is the Nacrt's title block, whichever route draws the map).
    parent: str = ""


#: The tabs, in working order (user, 2026-10-02). Status mirrors pipeline.yaml.
STAGES: tuple[Stage, ...] = (
    Stage("1T", "Teren", "Mape s terena pod !Za digitalizirat",
          "stages/1T-teren/README.md", "parked", group="Baza"),
    Stage("2B", "Speleo baza", "SB radna knjiga i satelitske tablice",
          "stages/2B-baza/README.md", "operational", group="Baza"),
    Stage("4G", "Geo", "Lokalitet i kota iz otvorenih DGU servisa",
          "stages/4G-geo/README.md", "operational", group="Objekt – redom rada"),
    Stage("4I", "Isječak karte", "Isječak karte s georef.hr",
          "stages/4I-isjecak/README.md", "operational", group="Objekt – redom rada"),
    Stage("4O", "OSZ", "Osnovni speleološki zapisnik (v10 predložak)",
          "stages/4O-osz/README.md", "operational", group="Objekt – redom rada"),
    Stage("3N", "Nacrt", "TopoDroid .csx → SB_<broj>_nacrt.pdf preko cSurveya",
          "stages/3N-nacrt/README.md", "operational", group="Objekt – redom rada"),
    Stage("4S", "Sastavnica", "Sastavnica Nacrta za Illustrator (ruta B)",
          "stages/4S-sastavnica/README.md", "operational", group="Objekt – redom rada", parent="3N",
          notes=("Na cSurvey ruti sastavnica se slaže sama u KORAKU 3c (3N). "
                 "Ovaj korak treba samo kad se nacrt crta u Illustratoru.",)),
    Stage("4F", "Fotografije", "Fotografije ulaza",
          "stages/4F-fotografije/README.md", "partial", group="Objekt – redom rada"),
    Stage("5O", "Osobe", "Registar osoba i izjave",
          "stages/5O-osobe/README.md", "operational", group="Provjera i predaja"),
    Stage("5D", "Dosje", "Dosje objekta i prag CroSpeleo",
          "stages/5D-dosje/README.md", "partial", group="Provjera i predaja"),
    Stage("6P", "Predaja", "Prag SUE: pregled arhivara, katastarski broj, arhiva i SB",
          "stages/6P-predaja/README.md", "partial", group="Provjera i predaja"),
)


def catalog_json() -> dict:
    return {
        "stages": [asdict(s) for s in STAGES],
        "actions": [a.to_json() for a in ACTIONS],
        "recipes": [r.to_json() for r in RECIPES],
    }

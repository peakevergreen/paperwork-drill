"""Made-up vaccine records for the laptop OCR test.

Every record here is invented: clinics, towns, people, pets, lot numbers.
Each page carries a visible "test record" footer so it can't pass as a real document.

Writes one HTML file per document plus specs.json (ground truth and bookings).
"""
import datetime as dt
import html
import json
import os
import random
import sys

OUT = sys.argv[1] if len(sys.argv) > 1 else "build"
os.makedirs(os.path.join(OUT, "html"), exist_ok=True)

FOOT = "Made-up record for software testing. Not a real veterinary document."


def d(s):
    return dt.date.fromisoformat(s)


MON = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]


def fmt(date, style):
    if date is None:
        return ""
    if style == "mdY":
        return f"{date.month:02d}/{date.day:02d}/{date.year}"
    if style == "mdy":
        return f"{date.month:02d}/{date.day:02d}/{date.year % 100:02d}"
    if style == "MondY":
        return f"{MON[date.month - 1]} {date.day}, {date.year}"
    if style == "dMonY":
        return f"{date.day:02d}-{MON[date.month - 1]}-{date.year}"
    if style == "hw":  # handwriting, no leading zeros, two-digit year
        return f"{date.month}/{date.day}/{date.year % 100:02d}"
    if style == "hwlong":
        return f"{MON[date.month - 1]} {date.day} {date.year}"
    raise ValueError(style)


CLINICS = {
    "mangrove": dict(name="Mangrove Key Animal Hospital", addr="4180 Heron Landing Rd", city="Port Calusa, FL 33900", phone="(239) 555-0114", vet="Dr. Jordan Alvarez, DVM", vshort="J. Alvarez DVM", lic="VM-TEST-0417"),
    "osprey": dict(name="Osprey Landing Veterinary Clinic", addr="77 Sawgrass Commons Blvd, Suite 3", city="Coral Hammock, FL 33900", phone="(239) 555-0162", vet="Dr. Priya Raman, DVM", vshort="P. Raman DVM", lic="VM-TEST-0288"),
    "threepalms": dict(name="Three Palms Pet Clinic", addr="910 Old Cistern Way", city="Sable Point, FL 33900", phone="(239) 555-0139", vet="Dr. Marcus Whitlow, DVM", vshort="M. Whitlow DVM", lic="VM-TEST-0931"),
    "sandbar": dict(name="Sandbar Veterinary Care", addr="2506 Tarpon Bend Pkwy", city="Port Calusa, FL 33900", phone="(239) 555-0187", vet="Dr. Elena Sokolova, DVM", vshort="E. Sokolova DVM", lic="VM-TEST-0655"),
}

OWNERS = {
    "reyes": ("Dana Reyes", "318 Limpkin Ct", "Port Calusa, FL 33900", "(239) 555-0142"),
    "okafor": ("Chidi Okafor", "6021 Spoonbill Terrace", "Coral Hammock, FL 33900", "(239) 555-0175"),
    "lindqvist": ("Maja Lindqvist", "45 Buttonwood Loop", "Sable Point, FL 33900", "(239) 555-0108"),
    "tran": ("Brandon Tran", "1290 Anhinga Ave Apt 12", "Port Calusa, FL 33900", "(239) 555-0193"),
    "castellano": ("Rosa Castellano", "88 Gumbo Limbo Ln", "Coral Hammock, FL 33900", "(239) 555-0127"),
    "abernathy": ("Tom Abernathy", "702 Sea Grape Dr", "Sable Point, FL 33900", "(239) 555-0151"),
    "haddad": ("Leila Haddad", "2334 Pinewood Flats Rd", "Port Calusa, FL 33900", "(239) 555-0166"),
    "nguyen": ("Kim Nguyen", "17 Egret Walk", "Coral Hammock, FL 33900", "(239) 555-0119"),
    "petrov": ("Alexei Petrov", "5510 Marlin Run", "Sable Point, FL 33900", "(239) 555-0133"),
    "morales": ("Sofia Morales", "64 Coquina Shell Ct", "Port Calusa, FL 33900", "(239) 555-0148"),
    "bishop": ("Grace Bishop", "930 Sandhill Crane Rd", "Coral Hammock, FL 33900", "(239) 555-0171"),
    "delgado": ("Marco Delgado", "401 Royal Poinciana St", "Sable Point, FL 33900", "(239) 555-0104"),
    "sato": ("Hana Sato", "1175 Cypress Knee Trl", "Port Calusa, FL 33900", "(239) 555-0158"),
    "walker": ("Denise Walker", "29 Ibis Hollow", "Coral Hammock, FL 33900", "(239) 555-0182"),
}

E = html.escape


def css_common():
    return """
    @page { size: 8.5in 11in; margin: 0 }
    * { box-sizing: border-box }
    html, body { margin: 0; padding: 0; background: #fff; color: #111 }
    body { width: 816px; height: 1056px; position: relative; overflow: hidden }
    .foot { position: absolute; left: 0; right: 0; bottom: 30px; text-align: center; font: 10px 'Liberation Sans', Arial, sans-serif; color: #444; letter-spacing: .02em }
    .sig { font-family: 'Reenie Beanie', 'Covered By Your Grace', cursive; font-size: 34px; line-height: 1; color: #1b2a6b }
    table { border-collapse: collapse }
    """


FONT_FACE = """
@font-face { font-family: 'Caveat'; src: url('../../fonts/Caveat[wght].ttf'); }
@font-face { font-family: 'Patrick Hand'; src: url('../../fonts/PatrickHand-Regular.ttf'); }
@font-face { font-family: 'Kalam'; src: url('../../fonts/Kalam-Regular.ttf'); }
@font-face { font-family: 'Reenie Beanie'; src: url('../../fonts/ReenieBeanie.ttf'); }
@font-face { font-family: 'Shadows Into Light'; src: url('../../fonts/ShadowsIntoLight.ttf'); }
@font-face { font-family: 'Nothing You Could Do'; src: url('../../fonts/NothingYouCouldDo.ttf'); }
@font-face { font-family: 'Indie Flower'; src: url('../../fonts/IndieFlower-Regular.ttf'); }
@font-face { font-family: 'Gochi Hand'; src: url('../../fonts/GochiHand-Regular.ttf'); }
@font-face { font-family: 'Covered By Your Grace'; src: url('../../fonts/CoveredByYourGrace.ttf'); }
"""


def page(body, css):
    return f"<!doctype html><html><head><meta charset='utf-8'><style>{FONT_FACE}{css_common()}{css}</style></head><body>{body}<div class='foot'>{FOOT}</div></body></html>"


def f(name, text):
    """A graded field: tagged so the renderer can report where it sits on the page."""
    return f"<span data-f='{name}'>{E(text)}</span>"


# ---------------------------------------------------------------- certificates
def cert(spec):
    c, o, p, v = CLINICS[spec["clinic"]], OWNERS[spec["owner"]], spec["pet"], spec["rabies"]
    st = spec["style"]
    given, due = fmt(v["given"], spec["datefmt"]), fmt(v["due"], spec["datefmt"])
    lab_given, lab_due = spec["labels"]
    yr1 = "&#9746;" if v["years"] == 1 else "&#9744;"
    yr3 = "&#9746;" if v["years"] == 3 else "&#9744;"
    if st == "formal":
        css = """
        body { font-family: 'Liberation Serif', 'Times New Roman', serif }
        .frame { position: absolute; inset: 44px 48px 64px 48px; border: 3px double #222; padding: 26px 34px }
        h1 { font-size: 27px; text-align: center; letter-spacing: .12em; margin: 4px 0 2px }
        .clinic { text-align: center; font-size: 15px; line-height: 1.35 }
        .clinic b { font-size: 21px; letter-spacing: .03em }
        .rule { border-top: 1px solid #222; margin: 14px 0 }
        .sec { font-size: 13px; font-weight: bold; letter-spacing: .14em; text-transform: uppercase; margin: 14px 0 6px }
        .grid { display: grid; grid-template-columns: 1fr 1fr; gap: 7px 28px; font-size: 16px }
        .grid div span.l { display: inline-block; min-width: 118px; color: #333; font-size: 13.5px }
        .grid div { border-bottom: 1px dotted #777; padding-bottom: 3px }
        .dates { display: grid; grid-template-columns: 1fr 1fr; gap: 16px; margin-top: 16px }
        .dates div { border: 1.5px solid #222; padding: 9px 12px }
        .dates .l { font-size: 12.5px; letter-spacing: .08em; text-transform: uppercase; display: block; margin-bottom: 4px }
        .dates .v { font-size: 23px; font-weight: bold }
        .sigrow { display: flex; justify-content: space-between; align-items: flex-end; margin-top: 30px; font-size: 14px }
        .sigrow .line { border-top: 1px solid #222; width: 300px; padding-top: 3px }
        """
        body = f"""<div class='frame'>
        <div class='clinic'><b>{E(c['name'])}</b><br>{E(c['addr'])} &middot; {E(c['city'])}<br>{E(c['phone'])}</div>
        <div class='rule'></div><h1>RABIES VACCINATION CERTIFICATE</h1><div class='rule'></div>
        <div class='sec'>Owner</div>
        <div class='grid'><div><span class='l'>Name</span>{E(o[0])}</div><div><span class='l'>Telephone</span>{E(o[3])}</div>
        <div><span class='l'>Address</span>{E(o[1])}</div><div><span class='l'>City / State</span>{E(o[2])}</div></div>
        <div class='sec'>Animal</div>
        <div class='grid'><div><span class='l'>Name</span><b>{f('pet_name', p['name'])}</b></div><div><span class='l'>Species</span>Canine</div>
        <div><span class='l'>Breed</span>{E(p['breed'])}</div><div><span class='l'>Sex</span>{E(p['sex'])}</div>
        <div><span class='l'>Age</span>{E(p['age'])}</div><div><span class='l'>Weight</span>{E(p['weight'])}</div>
        <div><span class='l'>Color</span>{E(p['color'])}</div><div><span class='l'>Rabies tag no.</span>{E(v['tag'])}</div></div>
        <div class='sec'>Vaccine</div>
        <div class='grid'><div><span class='l'>Product</span>Rabies vaccine, killed virus</div><div><span class='l'>Manufacturer</span>{E(v['mfr'])}</div>
        <div><span class='l'>Serial / lot no.</span>{E(v['lot'])}</div><div><span class='l'>Duration</span>{yr1} 1 year &nbsp; {yr3} 3 year</div></div>
        <div class='dates'><div><span class='l'>{E(lab_given)}</span><span class='v'>{f('rabies_date_given', given)}</span></div>
        <div><span class='l'>{E(lab_due)}</span><span class='v'>{f('rabies_next_due', due)}</span></div></div>
        <div class='sigrow'><div><div class='sig'>{E(c['vshort'])}</div><div class='line'>{E(c['vet'])} &nbsp; Lic. {E(c['lic'])}</div></div>
        <div style='text-align:right'>Certificate no. {E(v['certno'])}</div></div></div>"""
    elif st == "modern":
        css = """
        body { font-family: 'Inter', 'Liberation Sans', Arial, sans-serif }
        .bar { background: #1f5f5b; color: #fff; padding: 30px 52px 24px }
        .bar b { font-size: 25px } .bar div { font-size: 13px; opacity: .92; margin-top: 4px }
        .wrap { padding: 26px 52px }
        h1 { font-size: 22px; margin: 0 0 18px; color: #1f5f5b; letter-spacing: .01em }
        .cols { display: grid; grid-template-columns: 1fr 1fr; gap: 22px }
        .card { border: 1px solid #c8d3d1; border-radius: 8px; padding: 14px 16px }
        .card h2 { font-size: 11px; letter-spacing: .14em; text-transform: uppercase; color: #5a6b69; margin: 0 0 10px }
        .row { display: flex; justify-content: space-between; font-size: 14px; padding: 4px 0; border-bottom: 1px solid #eef2f1 }
        .row span:first-child { color: #5a6b69 }
        .big { margin-top: 22px; display: grid; grid-template-columns: 1fr 1fr; gap: 22px }
        .big div { background: #eef5f4; border-radius: 8px; padding: 14px 16px }
        .big .l { font-size: 11px; letter-spacing: .12em; text-transform: uppercase; color: #5a6b69 }
        .big .v { font-size: 24px; font-weight: 700; margin-top: 4px }
        .signed { margin-top: 30px; font-size: 13px; color: #333 }
        """
        body = f"""<div class='bar'><b>{E(c['name'])}</b><div>{E(c['addr'])}, {E(c['city'])} &nbsp;|&nbsp; {E(c['phone'])}</div></div>
        <div class='wrap'><h1>Certificate of Rabies Vaccination</h1>
        <div class='cols'><div class='card'><h2>Patient</h2>
        <div class='row'><span>Name</span><b>{f('pet_name', p['name'])}</b></div><div class='row'><span>Species</span><span>Dog</span></div>
        <div class='row'><span>Breed</span><span>{E(p['breed'])}</span></div><div class='row'><span>Sex</span><span>{E(p['sex'])}</span></div>
        <div class='row'><span>Age</span><span>{E(p['age'])}</span></div><div class='row'><span>Color</span><span>{E(p['color'])}</span></div></div>
        <div class='card'><h2>Client</h2>
        <div class='row'><span>Name</span><span>{E(o[0])}</span></div><div class='row'><span>Address</span><span>{E(o[1])}</span></div>
        <div class='row'><span>City</span><span>{E(o[2])}</span></div><div class='row'><span>Phone</span><span>{E(o[3])}</span></div></div></div>
        <div class='cols' style='margin-top:22px'><div class='card'><h2>Vaccine</h2>
        <div class='row'><span>Type</span><span>Rabies, killed virus, {v['years']}-year</span></div><div class='row'><span>Made by</span><span>{E(v['mfr'])}</span></div>
        <div class='row'><span>Lot</span><span>{E(v['lot'])}</span></div><div class='row'><span>Tag number</span><span>{E(v['tag'])}</span></div></div>
        <div class='card'><h2>Administered by</h2>
        <div class='row'><span>Veterinarian</span><span>{E(c['vet'])}</span></div><div class='row'><span>License</span><span>{E(c['lic'])}</span></div>
        <div class='row'><span>Route</span><span>Subcutaneous, right hind</span></div><div class='row'><span>Certificate</span><span>{E(v['certno'])}</span></div></div></div>
        <div class='big'><div><div class='l'>{E(lab_given)}</div><div class='v'>{f('rabies_date_given', given)}</div></div>
        <div><div class='l'>{E(lab_due)}</div><div class='v'>{f('rabies_next_due', due)}</div></div></div>
        <div class='signed'><div class='sig'>{E(c['vshort'])}</div>Signed electronically by {E(c['vet'])}</div></div>"""
    elif st == "form":
        css = """
        body { font-family: 'Liberation Sans', Arial, sans-serif }
        .wrap { position: absolute; inset: 40px 44px 70px 44px }
        .top { display: flex; justify-content: space-between; align-items: flex-end; border-bottom: 2px solid #111; padding-bottom: 8px }
        .top h1 { font-size: 21px; margin: 0; letter-spacing: .04em }
        .top div { font-size: 11px; text-align: right; line-height: 1.35 }
        table.f { width: 100%; margin-top: 12px; table-layout: fixed }
        table.f td { border: 1px solid #111; padding: 3px 7px 6px; vertical-align: top; height: 48px }
        table.f td small { display: block; font-size: 9.5px; letter-spacing: .04em; text-transform: uppercase; color: #222; margin-bottom: 3px }
        table.f td span.v, table.f td .v { font: 17px 'Courier 10 Pitch', 'Liberation Mono', monospace }
        .hd { background: #111; color: #fff; font-size: 11px; letter-spacing: .12em; padding: 3px 7px; margin-top: 12px }
        """
        body = f"""<div class='wrap'><div class='top'><h1>RABIES VACCINATION CERTIFICATE</h1><div>{E(c['name'])}<br>{E(c['addr'])}<br>{E(c['city'])} &nbsp; {E(c['phone'])}</div></div>
        <div class='hd'>OWNER</div>
        <table class='f'><tr><td colspan='2'><small>Last, first name</small><span class='v'>{E(o[0].split()[1])}, {E(o[0].split()[0])}</span></td><td><small>Telephone</small><span class='v'>{E(o[3])}</span></td></tr>
        <tr><td colspan='2'><small>Street address</small><span class='v'>{E(o[1])}</span></td><td><small>City, state, zip</small><span class='v'>{E(o[2])}</span></td></tr></table>
        <div class='hd'>ANIMAL</div>
        <table class='f'><tr><td><small>Name</small><span class='v'>{f('pet_name', p['name'].upper())}</span></td><td><small>Species</small><span class='v'>DOG</span></td><td><small>Sex</small><span class='v'>{E(p['sex'].upper())}</span></td></tr>
        <tr><td><small>Predominant breed</small><span class='v'>{E(p['breed'].upper())}</span></td><td><small>Colors</small><span class='v'>{E(p['color'].upper())}</span></td><td><small>Age / size</small><span class='v'>{E(p['age'].upper())} / {E(p['weight'].upper())}</span></td></tr></table>
        <div class='hd'>VACCINATION</div>
        <table class='f'><tr><td><small>{E(lab_given)}</small><span class='v'>{f('rabies_date_given', given)}</span></td><td><small>{E(lab_due)}</small><span class='v'>{f('rabies_next_due', due)}</span></td><td><small>Rabies tag number</small><span class='v'>{E(v['tag'])}</span></td></tr>
        <tr><td><small>Product name</small><span class='v'>RABIES KILLED VIRUS</span></td><td><small>Manufacturer</small><span class='v'>{E(v['mfr'].upper())}</span></td><td><small>Vaccine serial (lot) no.</small><span class='v'>{E(v['lot'])}</span></td></tr>
        <tr><td><small>Licensed duration</small><span class='v'>{yr1} 1 YR &nbsp;{yr3} 3 YR</span></td><td><small>Veterinarian's name</small><span class='v'>{E(c['vet'].upper())}</span></td><td><small>License number</small><span class='v'>{E(c['lic'])}</span></td></tr>
        <tr><td colspan='2'><small>Veterinarian's signature</small><div class='sig'>{E(c['vshort'])}</div></td><td><small>Certificate number</small><span class='v'>{E(v['certno'])}</span></td></tr></table></div>"""
    elif st == "mono":
        css = """
        body { font-family: 'Liberation Mono', 'Courier 10 Pitch', monospace; font-size: 14.5px; line-height: 1.5 }
        pre { margin: 0; position: absolute; left: 62px; top: 64px; font: inherit; white-space: pre }
        b { font-weight: bold }
        """
        w = 70
        def ln(a, b=""):
            return f"{a:<{w // 2}}{b}"
        lines = [
            f"{c['name'].upper():^{w}}", f"{c['addr'] + ', ' + c['city']:^{w}}", f"{c['phone']:^{w}}", "", "=" * w,
            f"{'RABIES VACCINATION CERTIFICATE':^{w}}", "=" * w, "",
            ln("CLIENT: " + o[0], "PHONE: " + o[3]), ln("        " + o[1]), ln("        " + o[2]), "",
            ln("PATIENT: @@PET@@", "SPECIES: CANINE"), ln("BREED:   " + p["breed"], "SEX: " + p["sex"]),
            ln("COLOR:   " + p["color"], "AGE: " + p["age"] + "  WT: " + p["weight"]), "", "-" * w,
            ln("VACCINE: RABIES (KILLED VIRUS)", f"DURATION: {v['years']} YEAR"),
            ln("MFR:     " + v["mfr"], "LOT: " + v["lot"]), ln("TAG NO:  " + v["tag"], "CERT NO: " + v["certno"]), "",
            f"{lab_given.upper() + ':':<26}@@GIVEN@@", f"{lab_due.upper() + ':':<26}@@DUE@@", "", "-" * w, "",
            "ADMINISTERED BY: " + c["vet"] + "   LIC " + c["lic"], "", "SIGNATURE: ______________________________",
        ]
        text = E("\n".join(lines))
        text = text.replace("@@PET@@", f("pet_name", p["name"].upper()) + " " * 0)
        text = text.replace("@@GIVEN@@", f("rabies_date_given", given)).replace("@@DUE@@", f("rabies_next_due", due))
        body = f"<pre>{text}</pre><div class='sig' style='position:absolute;left:190px;top:{64 + 21.75 * 28 - 12:.0f}px'>{E(c['vshort'])}</div>"
    elif st == "half":
        css = """
        body { font-family: 'Carlito', 'Liberation Sans', Arial, sans-serif }
        .slip { position: absolute; left: 60px; right: 60px; top: 56px; border: 2px solid #333; padding: 18px 22px 16px }
        .slip h1 { font-size: 19px; margin: 0 0 2px; letter-spacing: .06em }
        .slip .c { font-size: 12.5px; color: #333; margin-bottom: 12px }
        .g { display: grid; grid-template-columns: 1.1fr .9fr 1fr; gap: 6px 18px; font-size: 14.5px }
        .g small { display: block; font-size: 10px; text-transform: uppercase; letter-spacing: .08em; color: #555 }
        .g b { font-size: 16px }
        .cut { position: absolute; left: 30px; right: 30px; top: 392px; border-top: 1.5px dashed #777; font-size: 10px; color: #777; text-align: center; padding-top: 3px }
        .letter { position: absolute; left: 60px; right: 60px; top: 432px; font-size: 14.5px; line-height: 1.5; color: #222 }
        .letter h2 { font-size: 16px; margin: 0 0 8px }
        """
        body = f"""<div class='slip'><h1>RABIES CERTIFICATE &mdash; CLIENT COPY</h1><div class='c'>{E(c['name'])} &middot; {E(c['addr'])}, {E(c['city'])} &middot; {E(c['phone'])}</div>
        <div class='g'><div><small>Pet</small><b>{f('pet_name', p['name'])}</b></div><div><small>Species / breed</small>Dog / {E(p['breed'])}</div><div><small>Owner</small>{E(o[0])}</div>
        <div><small>Vaccine</small>Rabies, {v['years']} yr, killed</div><div><small>Lot</small>{E(v['lot'])}</div><div><small>Tag #</small>{E(v['tag'])}</div>
        <div><small>{E(lab_given)}</small><b>{f('rabies_date_given', given)}</b></div><div><small>{E(lab_due)}</small><b>{f('rabies_next_due', due)}</b></div><div><small>Veterinarian</small>{E(c['vet'])}<br><span class='sig' style='font-size:26px'>{E(c['vshort'])}</span></div></div></div>
        <div class='cut'>keep the top part with your pet's records</div>
        <div class='letter'><h2>Thanks for visiting {E(c['name'])}</h2>
        <p>{E(p['name'])} did great today. Mild soreness where the shot was given is normal for a day or two. Call us if you see swelling of the face, vomiting, or trouble breathing.</p>
        <p>Your county may require a license tag in addition to this certificate. Bring this slip when you register, board, or groom.</p>
        <p>Our hours: Monday to Friday 7:30 to 6:00, Saturday 8:00 to 1:00.</p></div>"""
    else:
        raise ValueError(st)
    return page(body, css)


# ---------------------------------------------------------------- vaccine history tables
def table(spec):
    c, o, p = CLINICS[spec["clinic"]], OWNERS[spec["owner"]], spec["pet"]
    st, df = spec["style"], spec["datefmt"]

    def cell(row, key, col):
        text = fmt(row[col], df) if row[col] else "&mdash;"
        if key in ("rabies", "bordetella"):
            name = f"{key}_date_given" if col == "given" else f"{key}_next_due"
            return f("%s" % name, fmt(row[col], df)) if row[col] else "&mdash;"
        return text

    rows = spec["rows"]
    if st == "zebra":
        css = """
        body { font-family: 'Inter', 'Liberation Sans', Arial, sans-serif }
        .head { display: flex; justify-content: space-between; padding: 46px 54px 0 }
        .head b { font-size: 22px; color: #23395d } .head div div { font-size: 12.5px; color: #333; line-height: 1.45 }
        h1 { font-size: 19px; margin: 26px 54px 10px; letter-spacing: .01em }
        .pt { margin: 0 54px; display: grid; grid-template-columns: repeat(4, 1fr); gap: 4px 16px; font-size: 13.5px; border: 1px solid #ccd3de; border-radius: 6px; padding: 12px 14px }
        .pt small { display: block; color: #5b6577; font-size: 10.5px; text-transform: uppercase; letter-spacing: .08em }
        table.v { margin: 22px 54px 0; width: 708px; font-size: 14px }
        table.v th { text-align: left; font-size: 11px; letter-spacing: .08em; text-transform: uppercase; color: #fff; background: #23395d; padding: 8px 10px }
        table.v td { padding: 9px 10px; border-bottom: 1px solid #dfe4ec }
        table.v tr:nth-child(even) td { background: #f3f5f9 }
        .note { margin: 22px 54px 0; font-size: 12.5px; color: #333; line-height: 1.5 }
        """
        trs = "".join(f"<tr><td>{E(r['label'])}</td><td>{cell(r, r['key'], 'given')}</td><td>{cell(r, r['key'], 'due')}</td><td>{E(r['lot'])}</td><td>{E(r['by'])}</td></tr>" for r in rows)
        body = f"""<div class='head'><div><b>{E(c['name'])}</b><div>{E(c['addr'])}<br>{E(c['city'])}<br>{E(c['phone'])}</div></div><div style='text-align:right'><div>Printed {E(fmt(spec['printed'], df))}<br>Page 1 of 1</div></div></div>
        <h1>Vaccination History</h1>
        <div class='pt'><div><small>Patient</small><b>{f('pet_name', p['name'])}</b></div><div><small>Species</small>Canine</div><div><small>Breed</small>{E(p['breed'])}</div><div><small>Sex</small>{E(p['sex'])}</div>
        <div><small>Client</small>{E(o[0])}</div><div><small>Phone</small>{E(o[3])}</div><div><small>Born</small>{E(p['born'])}</div><div><small>Weight</small>{E(p['weight'])}</div></div>
        <table class='v'><tr><th>Vaccine</th><th>Date given</th><th>Next due</th><th>Lot</th><th>By</th></tr>{trs}</table>
        <div class='note'>This summary lists vaccines given at {E(c['name'])}. Records from other clinics are not shown.<br><span class='sig' style='font-size:30px'>{E(c['vshort'])}</span></div>"""
    elif st == "report":
        css = """
        body { font-family: 'Liberation Mono', 'Courier 10 Pitch', monospace; font-size: 13.6px; line-height: 1.55 }
        pre { margin: 0; position: absolute; left: 52px; top: 58px; font: inherit; white-space: pre }
        """
        w = 78
        lines = [f"{c['name'].upper()}", f"{c['addr']}, {c['city']}   {c['phone']}", "=" * w,
                 f"PATIENT VACCINE SUMMARY{'':>26}PRINTED: {fmt(spec['printed'], df)}", "=" * w, "",
                 f"CLIENT : {o[0]:<32}PHONE : {o[3]}", f"PATIENT: @@PET@@{'':<{max(0, 32 - len(p['name']))}}SPECIES: CANINE",
                 f"BREED  : {p['breed']:<32}SEX   : {p['sex']}", f"DOB    : {p['born']:<32}WEIGHT: {p['weight']}", "",
                 "-" * w, f"{'VACCINE':<30}{'GIVEN':<14}{'DUE':<14}{'LOT':<12}{'BY'}", "-" * w]
        marks = {}
        for i, r in enumerate(rows):
            g = fmt(r["given"], df) if r["given"] else "--"
            du = fmt(r["due"], df) if r["due"] else "--"
            if r["key"] in ("rabies", "bordetella"):
                gk, dk = f"@@G{i}@@", f"@@D{i}@@"
                marks[gk] = (f"{r['key']}_date_given", g)
                marks[dk] = (f"{r['key']}_next_due", du)
                lines.append(f"{r['label'].upper():<30}{gk}{'':<{14 - len(g)}}{dk}{'':<{14 - len(du)}}{r['lot']:<12}{r['by']}")
            else:
                lines.append(f"{r['label'].upper():<30}{g:<14}{du:<14}{r['lot']:<12}{r['by']}")
        lines += ["-" * w, "", "** = OVERDUE AS OF PRINT DATE" if spec.get("overdue_note") else "", "",
                  f"REVIEWED BY: {c['vet']}  LIC {c['lic']}"]
        text = E("\n".join(lines)).replace("@@PET@@", f("pet_name", p["name"].upper()))
        for k, (name, val) in marks.items():
            text = text.replace(k, f(name, val))
        body = f"<pre>{text}</pre>"
    elif st == "letter":
        css = """
        body { font-family: 'Liberation Serif', 'Times New Roman', serif; font-size: 15.5px; line-height: 1.5 }
        .lh { text-align: center; padding-top: 50px } .lh b { font-size: 24px; letter-spacing: .04em } .lh div { font-size: 13px }
        .b { margin: 26px 70px 0 }
        table.v { width: 100%; margin: 14px 0; font-size: 15px }
        table.v th { text-align: left; border-bottom: 2px solid #222; padding: 5px 8px; font-size: 13px }
        table.v td { padding: 6px 8px; border-bottom: 1px solid #999 }
        """
        trs = "".join(f"<tr><td>{E(r['label'])}</td><td>{cell(r, r['key'], 'given')}</td><td>{cell(r, r['key'], 'due')}</td></tr>" for r in rows)
        body = f"""<div class='lh'><b>{E(c['name'])}</b><div>{E(c['addr'])} &middot; {E(c['city'])} &middot; {E(c['phone'])}</div></div>
        <div class='b'><p>{E(fmt(spec['printed'], 'MondY'))}</p><p>To whom it may concern,</p>
        <p>This letter confirms the vaccination status of our patient <b>{f('pet_name', p['name'])}</b>, a {E(p['age'])} {E(p['sex'].lower())} {E(p['breed'])} owned by {E(o[0])}.</p>
        <table class='v'><tr><th>Vaccine</th><th>Most recent date</th><th>Due again</th></tr>{trs}</table>
        <p>{E(p['name'])} was examined on the most recent visit and found healthy enough to be vaccinated. Please call our office with any questions about this record.</p>
        <p>Sincerely,</p><div class='sig'>{E(c['vshort'])}</div><p>{E(c['vet'])}<br>License {E(c['lic'])}</p></div>"""
    else:
        raise ValueError(st)
    return page(body, css)


# ---------------------------------------------------------------- invoices
def invoice(spec):
    c, o, p = CLINICS[spec["clinic"]], OWNERS[spec["owner"]], spec["pet"]
    df = spec["datefmt"]
    css = """
    body { font-family: 'Liberation Sans', Arial, sans-serif; font-size: 13.5px }
    .h { display: flex; justify-content: space-between; padding: 48px 52px 0 }
    .h b { font-size: 21px } .h .r { text-align: right; font-size: 13px; line-height: 1.5 }
    .h .r b { font-size: 26px; letter-spacing: .08em; color: #555 }
    .to { margin: 22px 52px 0; display: flex; gap: 60px; font-size: 13.5px; line-height: 1.45 }
    .to small { display: block; font-size: 10.5px; text-transform: uppercase; letter-spacing: .1em; color: #666 }
    table.i { margin: 22px 52px 0; width: 712px }
    table.i th { text-align: left; font-size: 11px; text-transform: uppercase; letter-spacing: .08em; border-bottom: 2px solid #222; padding: 6px 8px }
    table.i td { padding: 7px 8px; border-bottom: 1px solid #ddd }
    table.i td.n, table.i th.n { text-align: right }
    .tot { margin: 10px 52px 0; display: flex; justify-content: flex-end } .tot table td { padding: 3px 8px; font-size: 14px } .tot table tr:last-child td { font-weight: bold; border-top: 2px solid #222 }
    .rem { margin: 26px 52px 0; border: 1px solid #999; padding: 12px 16px }
    .rem h2 { font-size: 13px; margin: 0 0 8px; letter-spacing: .08em; text-transform: uppercase }
    .rem table td { padding: 3px 18px 3px 0; font-size: 14px }
    .thanks { margin: 20px 52px 0; font-size: 12.5px; color: #333 }
    """
    trs = ""
    total = 0.0
    for it in spec["items"]:
        total += it["price"]
        if it.get("key") in ("rabies", "bordetella"):
            dcell = f(f"{it['key']}_date_given", fmt(it["date"], df))
        else:
            dcell = E(fmt(it["date"], df))
        trs += f"<tr><td>{dcell}</td><td>{E(it['label'])}</td><td>{E(it.get('staff', ''))}</td><td class='n'>1</td><td class='n'>{it['price']:.2f}</td></tr>"
    tax = round(total * spec.get("taxrate", 0.0), 2)
    rem = ""
    if spec.get("reminders"):
        rr = ""
        for r in spec["reminders"]:
            if r.get("key") in ("rabies", "bordetella"):
                dv = f(f"{r['key']}_next_due", fmt(r["due"], df))
            else:
                dv = E(fmt(r["due"], df))
            rr += f"<tr><td>{E(r['label'])}</td><td>{dv}</td></tr>"
        rem = f"<div class='rem'><h2>{E(spec.get('rem_title', 'Reminders for ' + p['name']))}</h2><table>{rr}</table></div>"
    body = f"""<div class='h'><div><b>{E(c['name'])}</b><div style='font-size:13px;line-height:1.5'>{E(c['addr'])}<br>{E(c['city'])}<br>{E(c['phone'])}</div></div>
    <div class='r'><b>INVOICE</b><br>Invoice no. {E(spec['invno'])}<br>Date: {E(fmt(spec['invdate'], df))}</div></div>
    <div class='to'><div><small>Bill to</small>{E(o[0])}<br>{E(o[1])}<br>{E(o[2])}<br>{E(o[3])}</div><div><small>Patient</small><b>{f('pet_name', p['name'])}</b><br>Canine, {E(p['breed'])}<br>{E(p['sex'])}, {E(p['age'])}<br>{E(p['weight'])}</div></div>
    <table class='i'><tr><th>Date</th><th>Description</th><th>Staff</th><th class='n'>Qty</th><th class='n'>Amount</th></tr>{trs}</table>
    <div class='tot'><table><tr><td>Subtotal</td><td class='n'>{total:.2f}</td></tr><tr><td>Tax</td><td class='n'>{tax:.2f}</td></tr><tr><td>Paid, card ending 0000</td><td class='n'>{total + tax:.2f}</td></tr><tr><td>Balance due</td><td class='n'>0.00</td></tr></table></div>
    {rem}
    <div class='thanks'>{E(spec.get('thanks', 'Thank you for trusting us with ' + p['name'] + '.'))}</div>"""
    return page(body, css)


# ---------------------------------------------------------------- handwritten cards
def card(spec):
    c, o, p = CLINICS[spec["clinic"]], OWNERS[spec["owner"]], spec["pet"]
    rnd = random.Random(spec["id"])
    hand = spec["hand"]  # font family
    ink = spec["ink"]
    size = spec.get("hsize", 27)

    def hw(text, name=None, sz=None):
        rot = rnd.uniform(-2.2, 2.2)
        dy = rnd.uniform(-2.5, 2.5)
        dx = rnd.uniform(-3, 5)
        inner = E(text)
        if name:
            inner = f"<span data-f='{name}'>{inner}</span>"
        return f"<span class='hw' style='font-size:{sz or size}px;transform:translate({dx:.1f}px,{dy:.1f}px) rotate({rot:.1f}deg)'>{inner}</span>"

    css = f"""
    body {{ font-family: 'Liberation Sans', Arial, sans-serif }}
    .hw {{ font-family: '{hand}', cursive; color: {ink}; display: inline-block; line-height: 1; white-space: nowrap }}
    .cardwrap {{ position: absolute; left: 58px; right: 58px; top: 54px; border: 2px solid #2d4a3e; border-radius: 10px; padding: 20px 24px 22px; background: #fbfaf4 }}
    .t {{ display: flex; justify-content: space-between; align-items: baseline; border-bottom: 2px solid #2d4a3e; padding-bottom: 8px }}
    .t h1 {{ font-size: 23px; margin: 0; color: #2d4a3e; letter-spacing: .05em }}
    .t span {{ font-size: 11.5px; color: #2d4a3e }}
    .who {{ display: grid; grid-template-columns: 1fr 1fr; gap: 10px 26px; margin: 16px 0 6px; font-size: 12px; color: #2d4a3e }}
    .who div {{ border-bottom: 1px solid #2d4a3e; height: 40px; display: flex; align-items: flex-end; gap: 8px; padding-bottom: 3px }}
    .who small {{ text-transform: uppercase; letter-spacing: .08em; font-size: 10px; white-space: nowrap; padding-bottom: 3px }}
    table.s {{ width: 100%; margin-top: 16px; table-layout: fixed }}
    table.s th {{ font-size: 10.5px; text-transform: uppercase; letter-spacing: .08em; color: #fff; background: #2d4a3e; padding: 6px 8px; text-align: left }}
    table.s td {{ border: 1px solid #2d4a3e; height: 50px; padding: 2px 8px; vertical-align: middle; font-size: 13.5px; color: #2d4a3e }}
    .stamp {{ position: absolute; right: 70px; top: {spec.get('stamp_top', 700)}px; transform: rotate(-7deg); border: 2.5px solid #9b2c2c; color: #9b2c2c; padding: 7px 12px; font: bold 13px 'Liberation Sans', Arial, sans-serif; letter-spacing: .06em; text-align: center; opacity: .82; line-height: 1.35 }}
    .tip {{ position: absolute; left: 58px; right: 58px; top: {spec.get('tip_top', 800)}px; font-size: 12px; color: #2d4a3e; line-height: 1.5 }}
    """
    df = spec["datefmt"]
    trs = ""
    for r in spec["rows"]:
        if r.get("blank"):
            trs += "<tr><td>" + E(r["label"]) + "</td><td></td><td></td><td></td></tr>"
            continue
        gk = f"{r['key']}_date_given" if r["key"] in ("rabies", "bordetella") else None
        dk = f"{r['key']}_next_due" if r["key"] in ("rabies", "bordetella") else None
        trs += f"<tr><td>{E(r['label'])}</td><td>{hw(fmt(r['given'], df), gk)}</td><td>{hw(fmt(r['due'], df), dk) if r['due'] else ''}</td><td>{hw(r['by'], None, size - 3)}</td></tr>"
    body = f"""<div class='cardwrap'><div class='t'><h1>PET HEALTH RECORD</h1><span>Keep this card with your pet's papers</span></div>
    <div class='who'><div><small>Pet's name</small>{hw(p['name'], 'pet_name', size + 5)}</div><div><small>Owner</small>{hw(o[0])}</div>
    <div><small>Breed</small>{hw(p['breed'])}</div><div><small>Born / age</small>{hw(p['age'])}</div>
    <div><small>Color</small>{hw(p['color'])}</div><div><small>Sex</small>{hw(p['sex'])}</div></div>
    <table class='s'><tr><th style='width:34%'>Vaccine</th><th style='width:22%'>Date given</th><th style='width:22%'>Next due</th><th>Vet / clinic initials</th></tr>{trs}</table></div>
    <div class='stamp'>{E(c['name'].upper())}<br>{E(c['phone'])}</div>
    <div class='tip'>Bring this card to every visit so we can keep it up to date. Boarding and grooming businesses may ask to see it.</div>"""
    return page(body, css)


# ---------------------------------------------------------------- the 14 base documents
def pet(name, breed, sex, age, weight, color, born=""):
    return dict(name=name, breed=breed, sex=sex, age=age, weight=weight, color=color, born=born)


def rab(given, due, years, tag, lot, certno, mfr="Northfield Biologics"):
    return dict(given=d(given), due=d(due), years=years, tag=tag, lot=lot, certno=certno, mfr=mfr)


DOCS = [
    # --- rabies certificates
    dict(id="c01", kind="cert", style="formal", clinic="mangrove", owner="reyes", datefmt="mdY", labels=("Date vaccinated", "Next vaccination due by"),
         pet=pet("Bella", "Labrador Retriever mix", "Female, spayed", "4 years", "62 lb", "Yellow"),
         rabies=rab("2024-06-14", "2027-06-14", 3, "24-018842", "R48213A", "MK-2024-03391"),
         booking=dict(pet_name="Bella", checkout="2026-12-27")),
    dict(id="c02", kind="cert", style="modern", clinic="osprey", owner="okafor", datefmt="MondY", labels=("Date given", "Expires"),
         pet=pet("Max", "Beagle", "Male, neutered", "6 years", "27 lb", "Tricolor"),
         rabies=rab("2025-11-18", "2026-11-18", 1, "25-331207", "N20771C", "OL-25-11877", "Calder Animal Health"),
         booking=dict(pet_name="Max", checkout="2026-12-28")),
    dict(id="c03", kind="cert", style="form", clinic="threepalms", owner="lindqvist", datefmt="mdY", labels=("Date vaccinated", "Next vaccination due by"),
         pet=pet("Luna", "Siberian Husky", "Female, spayed", "5 years", "48 lb", "Gray / white"),
         rabies=rab("2023-12-23", "2026-12-23", 3, "23-907115", "H7719Q2", "TP-0048213"),
         booking=dict(pet_name="Luna", checkout="2026-12-27")),
    dict(id="c04", kind="cert", style="mono", clinic="sandbar", owner="tran", datefmt="dMonY", labels=("Vaccination date", "Revaccination due"),
         pet=pet("Cooper", "Golden Retriever", "Male, neutered", "2 years", "71 lb", "Golden"),
         rabies=rab("2026-02-09", "2027-02-09", 1, "26-004418", "B5530K", "SV-26-00219", "Calder Animal Health"),
         booking=dict(pet_name="Cooper", checkout="2027-01-02")),
    dict(id="c05", kind="cert", style="half", clinic="mangrove", owner="castellano", datefmt="mdY", labels=("Vaccinated", "Due by"),
         pet=pet("Duke", "Boxer", "Male, neutered", "3 years", "66 lb", "Fawn"),
         rabies=rab("2025-08-30", "2028-08-30", 3, "25-118604", "R51907D", "MK-2025-07120"),
         booking=dict(pet_name="Daisy", checkout="2026-12-29")),
    # --- vaccine history tables
    dict(id="t01", kind="table", style="zebra", clinic="osprey", owner="abernathy", datefmt="mdY", printed=d("2026-12-02"),
         pet=pet("Milo", "Miniature Schnauzer", "Male, neutered", "5 years", "17 lb", "Salt and pepper", "03/2021"),
         rows=[dict(key="rabies", label="Rabies (3 year)", given=d("2025-03-22"), due=d("2028-03-22"), lot="N18802A", by="PR"),
               dict(key="da2pp", label="DA2PP", given=d("2025-03-22"), due=d("2028-03-22"), lot="D40117", by="PR"),
               dict(key="bordetella", label="Bordetella (oral)", given=d("2026-09-05"), due=d("2027-09-05"), lot="K7731B", by="LT"),
               dict(key="lepto", label="Leptospirosis 4-way", given=d("2026-09-05"), due=d("2027-09-05"), lot="L22094", by="LT")],
         booking=dict(pet_name="Milo", checkout="2026-12-26")),
    dict(id="t02", kind="table", style="report", clinic="sandbar", owner="haddad", datefmt="mdY", printed=d("2026-12-01"), overdue_note=False,
         pet=pet("Sadie", "Australian Shepherd", "Female, spayed", "7 years", "44 lb", "Blue merle", "05/14/2019"),
         rows=[dict(key="da2pp", label="DA2PP (3 yr)", given=d("2024-01-15"), due=d("2027-01-15"), lot="D33190", by="ES"),
               dict(key="rabies", label="Rabies (1 yr)", given=d("2025-01-15"), due=d("2026-01-15"), lot="B4417J", by="ES"),
               dict(key="bordetella", label="Bordetella intranasal", given=d("2026-07-20"), due=d("2027-07-20"), lot="K6120A", by="MC"),
               dict(key="lepto", label="Leptospirosis", given=d("2026-07-20"), due=d("2027-07-20"), lot="L19975", by="MC")],
         booking=dict(pet_name="Sadie", checkout="2026-12-30")),
    dict(id="t03", kind="table", style="letter", clinic="threepalms", owner="nguyen", datefmt="mdy", printed=d("2026-11-24"),
         pet=pet("Zoey", "French Bulldog", "Female, spayed", "3 year old", "22 lb", "Brindle", ""),
         rows=[dict(key="rabies", label="Rabies", given=d("2024-10-03"), due=d("2027-10-03"), lot="", by=""),
               dict(key="da2pp", label="Distemper / parvo (DA2PP)", given=d("2025-10-09"), due=d("2026-10-09"), lot="", by=""),
               dict(key="bordetella", label="Bordetella (kennel cough)", given=d("2026-04-11"), due=d("2026-10-11"), lot="", by=""),
               dict(key="flu", label="Canine influenza", given=None, due=None, lot="", by="")],
         booking=dict(pet_name="Zoey", checkout="2026-12-27")),
    dict(id="t04", kind="table", style="zebra", clinic="mangrove", owner="petrov", datefmt="mdY", printed=d("2026-12-03"),
         pet=pet("Rocky", "American Staffordshire mix", "Male, neutered", "1 year", "58 lb", "Blue / white", "11/2025"),
         rows=[dict(key="flu", label="Canine influenza (H3N2)", given=d("2026-05-02"), due=d("2026-05-23"), lot="F10442", by="JA"),
               dict(key="rabies", label="Rabies (3 year)", given=d("2026-05-02"), due=d("2029-05-02"), lot="R53310C", by="JA"),
               dict(key="bordetella", label="Bordetella (injectable)", given=d("2026-05-02"), due=d("2027-05-02"), lot="K8105D", by="JA"),
               dict(key="da2pp", label="DA2PP", given=d("2026-05-02"), due=d("2027-05-02"), lot="D45530", by="JA")],
         booking=dict(pet_name="Rocky", checkout="2026-12-28")),
    # --- invoices
    dict(id="i01", kind="invoice", clinic="sandbar", owner="morales", datefmt="mdY", invno="118204", invdate=d("2026-08-12"), taxrate=0.0,
         pet=pet("Ruby", "Cavalier King Charles Spaniel", "Female, spayed", "8 years", "18 lb", "Blenheim"),
         items=[dict(date=d("2026-08-12"), label="Annual wellness exam", staff="ES", price=68.00),
                dict(date=d("2026-08-12"), label="Rabies vaccine, 1 year", staff="ES", price=32.00, key="rabies"),
                dict(date=d("2026-08-12"), label="Bordetella vaccine, oral", staff="MC", price=29.50, key="bordetella"),
                dict(date=d("2026-08-12"), label="Heartworm test", staff="MC", price=48.00),
                dict(date=d("2026-08-12"), label="Nail trim", staff="MC", price=18.00)],
         reminders=[dict(label="DA2PP booster", due=d("2027-02-10")),
                    dict(label="Rabies vaccine", due=d("2027-08-12"), key="rabies"),
                    dict(label="Bordetella vaccine", due=d("2027-08-12"), key="bordetella"),
                    dict(label="Heartworm test", due=d("2027-08-12"))],
         booking=dict(pet_name="Ruby", checkout="2026-12-27")),
    dict(id="i02", kind="invoice", clinic="osprey", owner="bishop", datefmt="mdY", invno="093317", invdate=d("2026-11-30"), taxrate=0.065,
         pet=pet("Ollie", "Goldendoodle", "Male, neutered", "2 years", "54 lb", "Apricot"),
         items=[dict(date=d("2026-11-30"), label="Office visit, ear recheck", staff="PR", price=54.00),
                dict(date=d("2026-11-30"), label="Ear cytology", staff="LT", price=36.00),
                dict(date=d("2026-11-30"), label="Ear cleaning solution, 4 oz", staff="LT", price=21.75),
                dict(date=d("2026-11-30"), label="Nail trim", staff="LT", price=18.00)],
         reminders=[dict(label="Ear recheck appointment", due=d("2027-01-14")),
                    dict(label="Annual wellness exam", due=d("2027-04-20"))],
         rem_title="Upcoming for Ollie",
         booking=dict(pet_name="Ollie", checkout="2026-12-27")),
    # --- handwritten cards
    dict(id="h01", kind="card", clinic="threepalms", owner="delgado", datefmt="hw", hand="Patrick Hand", ink="#1d3f8f", hsize=27,
         pet=pet("Penny", "Dachshund", "F spayed", "6 yrs", "", "Red"),
         rows=[dict(key="da2pp", label="Distemper / Parvo (DHPP)", given=d("2025-04-18"), due=d("2028-04-18"), by="MW"),
               dict(key="rabies", label="Rabies", given=d("2025-04-18"), due=d("2028-04-18"), by="MW"),
               dict(key="bordetella", label="Bordetella", given=d("2026-10-02"), due=d("2027-10-02"), by="MW"),
               dict(key="lepto", label="Leptospirosis", given=d("2026-10-02"), due=d("2027-10-02"), by="MW"),
               dict(label="Other", blank=True)],
         booking=dict(pet_name="Penny", checkout="2026-12-28")),
    dict(id="h02", kind="card", clinic="sandbar", owner="sato", datefmt="hw", hand="Caveat", ink="#16181d", hsize=31,
         pet=pet("Gus", "Pug", "M neutered", "9 yrs", "", "Fawn"),
         rows=[dict(key="rabies", label="Rabies", given=d("2025-12-01"), due=d("2026-12-01"), by="ES"),
               dict(key="da2pp", label="Distemper / Parvo (DHPP)", given=d("2024-12-03"), due=d("2027-12-03"), by="ES"),
               dict(key="bordetella", label="Bordetella", given=d("2026-06-15"), due=d("2027-06-15"), by="MC"),
               dict(label="Leptospirosis", blank=True),
               dict(label="Other", blank=True)],
         booking=dict(pet_name="Gus", checkout="2026-12-27")),
    dict(id="h03", kind="card", clinic="mangrove", owner="walker", datefmt="hwlong", hand="Kalam", ink="#1c2f6e", hsize=22,
         pet=pet("Nala", "Border Collie mix", "F spayed", "4 yrs", "", "Black / white"),
         rows=[dict(key="da2pp", label="Distemper / Parvo (DHPP)", given=d("2026-01-09"), due=d("2029-01-09"), by="JA"),
               dict(key="bordetella", label="Bordetella", given=d("2026-07-10"), due=d("2027-01-10"), by="JA"),
               dict(key="rabies", label="Rabies", given=d("2026-01-09"), due=d("2027-01-09"), by="JA"),
               dict(label="Leptospirosis", blank=True),
               dict(label="Other", blank=True)],
         booking=dict(pet_name="Nala", checkout="2026-12-30")),
]

RENDER = dict(cert=cert, table=table, invoice=invoice, card=card)


def truth(spec):
    t = dict(pet_name=spec["pet"]["name"], rabies_date_given=None, rabies_next_due=None, bordetella_date_given=None, bordetella_next_due=None)
    if spec["kind"] == "cert":
        t["rabies_date_given"], t["rabies_next_due"] = spec["rabies"]["given"], spec["rabies"]["due"]
    elif spec["kind"] in ("table", "card"):
        for r in spec["rows"]:
            if r.get("key") in ("rabies", "bordetella") and not r.get("blank"):
                t[f"{r['key']}_date_given"], t[f"{r['key']}_next_due"] = r["given"], r["due"]
    elif spec["kind"] == "invoice":
        for it in spec["items"]:
            if it.get("key"):
                t[f"{it['key']}_date_given"] = it["date"]
        for r in spec.get("reminders", []):
            if r.get("key"):
                t[f"{r['key']}_next_due"] = r["due"]
    return {k: (v.isoformat() if isinstance(v, dt.date) else v) for k, v in t.items()}


specs = []
for spec in DOCS:
    with open(os.path.join(OUT, "html", spec["id"] + ".html"), "w") as fh:
        fh.write(RENDER[spec["kind"]](spec))
    specs.append(dict(id=spec["id"], kind=spec["kind"], style=spec.get("style", spec.get("hand", "")), datefmt=spec["datefmt"],
                      truth=truth(spec), booking=spec["booking"]))
with open(os.path.join(OUT, "specs.json"), "w") as fh:
    json.dump(specs, fh, indent=1)
print("wrote", len(specs), "documents")

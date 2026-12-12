"""Create comparison plates from verified, matched cameras and labelled model views."""

import hashlib, json, sys
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont


def sha(p):
    with p.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def load(p):
    return json.loads(p.read_text())


def font(size, bold=False):
    name = "DejaVuSans-Bold.ttf" if bold else "DejaVuSans.ttf"
    return ImageFont.truetype("/usr/share/fonts/truetype/dejavu/" + name, size)


base, current, out = map(lambda s: Path(s).resolve(), sys.argv[1:4])
out.mkdir(exist_ok=True, parents=True)
bmeta = load(base / "model.json")
cmeta = load(current / "model.json")
old = load(base / "render.json")
new = load(current / "render.json")
assert not cmeta["preview"]
release_master = out.parent / cmeta["name"]
if release_master.is_file() and sha(release_master) != cmeta["sha256"]:
    raise ValueError(
        "The release master changed during rendering. Refresh from the saved native master."
    )
bg = (248, 250, 251)
panel = (232, 237, 240)
ink = (27, 43, 55)
muted = (66, 84, 97)
edge = (208, 219, 224)


def composite(p, dim, full=False):
    with Image.open(p) as src:
        img = src.convert("RGBA")
        assert img.size == dim
        box = img.getchannel("A").getbbox()
        assert box
        if full:
            assert (
                box[0] > 2
                and box[1] > 2
                and dim[0] - box[2] > 2
                and dim[1] - box[3] > 2
            ), box
        plate = Image.new("RGB", dim, panel)
        plate.paste(img, (0, 0), img)
        return plate


record = {
    "source_models": {
        "R12": {
            k: bmeta[k] for k in ["name", "sha256", "freecad_version", "occt_version"]
        },
        "R13": {
            k: cmeta[k] for k in ["name", "sha256", "freecad_version", "occt_version"]
        },
    },
    "mesh_linear_deflection_mm": 0.025,
    "mesh_angular_deflection_degrees": 9,
    "blender": new["blender_version"],
    "matched_views": [],
    "full_views": [],
    "png_sha256": {},
}
assert old["end_a_sign_x"] == new["end_a_sign_x"] == 1
assert (old["samples"], old["blender_version"]) == (
    new["samples"],
    new["blender_version"],
)
for end in "ab":
    W, H = 1050, 845
    g = 20
    mar = 35
    y0 = 153
    sheet = Image.new("RGB", (W * 2 + g + mar * 2, y0 + (H + 39) * 2 + 23), bg)
    draw = ImageDraw.Draw(sheet)
    draw.text(
        (mar, 21),
        f"97302 Super Slug   /   End {end.upper()}",
        fill=ink,
        font=font(39, True),
    )
    draw.text(
        (mar, 78),
        f"Prototype No. {'2' if end == 'a' else '1'} end   ·   OO 1:76.2   ·   Fixed orthographic cameras",
        fill=muted,
        font=font(23),
    )
    for x, label in [(mar, "R12"), (mar + W + g, "R13")]:
        draw.text((x, 114), label, fill=ink, font=font(26, True))
    for row, view in enumerate(["frontal", "oblique"]):
        fields = (
            "end",
            "view",
            "camera_target_mm",
            "camera_direction",
            "vertical_field_mm",
        )
        old_row = next(
            r for r in old["views"] if r["end"] == end.upper() and r["view"] == view
        )
        new_row = next(
            r for r in new["views"] if r["end"] == end.upper() and r["view"] == view
        )
        assert all(old_row[k] == new_row[k] for k in fields), (old_row, new_row)
        record["matched_views"].append(
            {
                **{k: old_row[k] for k in fields},
                "R12_raw_sha256": old_row["raw_sha256"],
                "R13_raw_sha256": new_row["raw_sha256"],
            }
        )
        for col, (loc, entry, meta) in enumerate(
            [(base, old_row, bmeta), (current, new_row, cmeta)]
        ):
            raw = loc / f"{end}_{view}.png"
            assert (
                sha(raw) == entry["raw_sha256"]
                and entry["source_sha256"] == meta["sha256"]
            )
            x = mar + col * (W + g)
            y = y0 + row * (H + 39)
            sheet.paste(composite(raw, (W, H), view == "frontal"), (x, y))
            draw.rectangle((x, y, x + W - 1, y + H - 1), outline=edge, width=2)
        draw.text(
            (mar, y + H + 4),
            "Front elevation" if view == "frontal" else "Three-quarter end view",
            font=font(21),
            fill=muted,
        )
    outp = out / f"Class97302_R12_R13_End_{end.upper()}.png"
    sheet.save(outp, optimize=True)
    record["png_sha256"][outp.name] = sha(outp)
for mode, title, caption in [
    ("assembly", "Assembled", "Fitted geometry in the saved R13 master"),
    (
        "exploded",
        "Exploded",
        "Native exploded arrangement, including glazing and fitted hardware",
    ),
]:
    meta = load(current / (mode + "_render.json"))
    raw = current / (mode + ".png")
    assert meta["source_sha256"] == cmeta["sha256"] and meta["raw_sha256"] == sha(raw)
    tile = composite(raw, (1740, 850), True)
    mar = 34
    sheet = Image.new("RGB", (tile.width + 2 * mar, tile.height + 165), bg)
    draw = ImageDraw.Draw(sheet)
    draw.text(
        (mar, 20), f"97302 Super Slug   /   {title}", fill=ink, font=font(39, True)
    )
    draw.text((mar, 80), "R13   ·   OO 1:76.2", font=font(23), fill=muted)
    sheet.paste(tile, (mar, 120))
    draw.rectangle(
        (mar, 120, mar + tile.width - 1, 120 + tile.height - 1), outline=edge, width=2
    )
    draw.text((mar, 120 + tile.height + 7), caption, fill=muted, font=font(20))
    outp = out / f"Class97302_R13_{title}.png"
    sheet.save(outp, optimize=True)
    record["png_sha256"][outp.name] = sha(outp)
    record["full_views"].append(meta)
# The painted brass pins show their withdrawal direction. Shell geometry is untouched.
width, height = 1000, 850
margin, gap = 35, 22
sheet = Image.new("RGB", (2 * width + gap + 2 * margin, 1145), bg)
draw = ImageDraw.Draw(sheet)
draw.text(
    (margin, 22),
    "97302 Super Slug   /   Bonnet retention",
    font=font(42, True),
    fill=ink,
)
draw.text(
    (margin, 81),
    "End A   ·   Removable bonnet and cab bulkhead, seen from the mating faces",
    font=font(23),
    fill=muted,
)
for i, (mode, title) in enumerate(
    [("bonnet", "Inside the bonnet"), ("receiver", "Cab bulkhead")]
):
    column = margin + i * (width + gap)
    draw.text((column, 124), title, font=font(26, True), fill=ink)
    meta = load(current / (mode + "_render.json"))
    raw = current / (mode + ".png")
    assert meta["source_sha256"] == cmeta["sha256"] and meta["raw_sha256"] == sha(raw)
    tile = composite(raw, (width, height), True)
    sheet.paste(tile, (column, 171))
    draw.rectangle(
        (column, 171, column + width - 1, 171 + height - 1), outline=edge, width=2
    )
    record["full_views"].append(meta)
    # Number tags sit clear of the feature. The line terminates at its measured projection.
    marks = (
        [("tongue and bore", "1", 65, -55), ("removable pin", "2", 55, 55)]
        if mode == "bonnet"
        else [("socket", "3", 75, -72), ("second socket", "3", -75, -72)]
    )
    for name, num, dx, dy in marks:
        x, y = meta["landmark_pixels"][name]
        x += column
        y += 171
        cx, cy = x + dx, y + dy
        draw.line((x, y, cx, cy), fill="#97632f", width=2)
        draw.ellipse((x - 4, y - 4, x + 4, y + 4), outline="#97632f", width=2)
        draw.ellipse(
            (cx - 16, cy - 16, cx + 16, cy + 16),
            fill="#f8fafb",
            outline="#97632f",
            width=2,
        )
        draw.text((cx, cy), num, font=font(18, True), anchor="mm", fill="#633f21")
dim = cmeta["bonnet_fit_mm"]
notes = [
    f"1   Locating tongue, {dim['TongueWidth']:.2f} × {dim['TongueHeight']:.2f} mm. Bore Ø{dim['PinBore']:.2f} mm.",
    f"2   Brass pin Ø{dim['PinStock']:.2f} mm, shown withdrawn 7 mm.",
    f"3   Receiver slot with {dim['SocketAllowance']:.2f} mm total clearance in width and height.",
]
draw.text((margin, 1040), notes[0], font=font(22), fill=ink)
draw.text((margin, 1084), notes[1], font=font(22), fill=ink)
draw.text((margin + width + gap, 1040), notes[2], font=font(22), fill=ink)
outp = out / "Class97302_R13_Bonnet_Retention.png"
sheet.save(outp, optimize=True)
record["png_sha256"][outp.name] = sha(outp)
(out / "Class97302_R13_Render_Record.json").write_text(
    json.dumps(record, indent=2) + "\n"
)

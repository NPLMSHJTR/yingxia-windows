"""Generate crisp multi-resolution Windows .ico and .png app icons for YingXia."""

from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageDraw


def generate_icons(output_dir: Path) -> tuple[Path, Path]:
    output_dir.mkdir(parents=True, exist_ok=True)
    size = 512
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)

    # Outer Obsidian rounded tile
    margin = 24
    radius = 112
    draw.rounded_rectangle(
        [margin, margin, size - margin, size - margin],
        radius=radius,
        fill=(14, 19, 34, 255),
        outline=(37, 244, 238, 255),
        width=16,
    )

    # Inner glass frame
    inner = 92
    draw.rounded_rectangle(
        [inner, inner, size - inner, size - inner],
        radius=68,
        fill=(19, 27, 48, 255),
        outline=(254, 44, 85, 220),
        width=8,
    )

    # Neon cyan shadow offset triangle
    draw.polygon(
        [(196, 152), (196, 336), (354, 244)],
        fill=(37, 244, 238, 235),
    )

    # Primary coral-pink play prism
    draw.polygon(
        [(210, 164), (210, 348), (368, 256)],
        fill=(254, 44, 85, 255),
    )

    # Crisp bottom download bar
    draw.rounded_rectangle(
        [156, 376, 356, 400],
        radius=12,
        fill=(37, 244, 238, 255),
    )

    png_path = output_dir / "icon.png"
    ico_path = output_dir / "icon.ico"
    img.resize((256, 256), Image.Resampling.LANCZOS).save(png_path, format="PNG")
    img.save(
        ico_path,
        format="ICO",
        sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)],
    )
    return ico_path, png_path


if __name__ == "__main__":
    root = Path(__file__).resolve().parent.parent
    ico, png = generate_icons(root / "assets")
    print(f"Generated icons: {ico}, {png}")

from pathlib import Path
from PIL import Image


def is_empty_tile(tile: Image.Image, alpha_threshold: int = 1) -> bool:
    """
    Retourne True si la tuile est vide :
    - tous les pixels ont une alpha <= alpha_threshold.
    Donc si ton fond est transparent et les vraies tiles ont un contour alpha,
    on ne garde que celles qui ont des pixels avec alpha > alpha_threshold.
    """
    tile = tile.convert("RGBA")
    pixels = tile.getdata()

    for _, _, _, a in pixels:
        if a > alpha_threshold:
            # On a trouvé un pixel visible -> tuile NON vide
            return False

    # Aucun pixel visible -> tuile vide
    return True


def extract_tiles(
    image_path: str,
    tile_width: int = 16,
    tile_height: int = 16,
    output_dir: str = "tiles_out",
):
    img = Image.open(image_path).convert("RGBA")
    img_w, img_h = img.size

    tiles_x = img_w // tile_width
    tiles_y = img_h // tile_height

    out_dir = Path(output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    count = 0

    for ty in range(tiles_y):
        for tx in range(tiles_x):
            left = tx * tile_width
            top = ty * tile_height
            right = left + tile_width
            bottom = top + tile_height

            tile = img.crop((left, top, right, bottom))

            # On skip les tiles entièrement transparentes
            if is_empty_tile(tile):
                continue

            out_name = f"tile_{count:03d}.png"
            tile.save(out_dir / out_name)
            count += 1

    print(f"Export terminé : {count} tiles non vides sauvegardées dans '{out_dir}'")


def main():
    # À adapter :
    image_path = "mainlevbuild.png"  # ton PNG source
    tile_width = 16
    tile_height = 16
    output_dir = "tiles_out"

    extract_tiles(image_path, tile_width, tile_height, output_dir)


if __name__ == "__main__":
    main()